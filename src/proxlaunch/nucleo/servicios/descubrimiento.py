"""Descubrimiento del inventario a partir de una Sesion."""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Collection, Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor

from proxlaunch.nucleo.arquitectura.deteccion import detectar_nodo, normalizar
from proxlaunch.nucleo.arquitectura.modelos import (
    Arquitectura,
    ArquitecturaNodo,
    FuenteArquitectura,
)
from proxlaunch.nucleo.capacidades import Funcion
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.modelos.catalogo import CatalogoServidor
from proxlaunch.nucleo.modelos.inventario import (
    Bridge,
    ConfigStorage,
    Inventario,
    Nodo,
    RedVirtual,
    Storage,
    Topologia,
)
from proxlaunch.nucleo.red.redes_nodo import RedesNodo, filtrar_vnets
from proxlaunch.nucleo.servicios.catalogo import leer_politica_etiquetas, leer_pools
from proxlaunch.nucleo.servicios.conexion import Aviso, CodigoAviso, Sesion, leer_permisos
from proxlaunch.nucleo.validacion import TIPOS_BRIDGE

_log = logging.getLogger("proxlaunch.servicios.descubrimiento")

# Solo estos errores marcan un nodo como sin conexión (CA-11.8).
_CODIGOS_DE_NODO = frozenset(
    {
        CodigoError.NODO_NO_DISPONIBLE,
        CodigoError.SERVIDOR_NO_RESPONDE,
        CodigoError.PERMISO_INSUFICIENTE,  # solo se propaga si es global (ver más abajo)
    }
)

MAX_HILOS = 8  # tope de nodos consultados a la vez


def descubrir_nodo_completo(
    sesion: Sesion, nodo: str
) -> tuple[list[Storage], list[Storage], list[Bridge]]:
    """``(con_images, todos, bridges)`` de UN nodo con las mismas peticiones que M3.

    ``todos`` sale de la misma respuesta de ``GET /nodes/{n}/storage`` (cero GET nuevos,
    MVP 4); ``con_images`` es el filtro histórico y ``bridges`` solo ``bridge`` y ``OVSBridge``.
    """
    todos = list(sesion.cliente.storages(nodo))
    bridges = [b for b in sesion.cliente.bridges(nodo) if b.tipo in TIPOS_BRIDGE]
    return [s for s in todos if "images" in s.contenido], todos, bridges


def descubrir_redes_sdn(sesion: Sesion, nodo: str, interfaces: Collection[str]) -> RedesNodo:
    """VNets de SDN de UN nodo con ``GET /nodes/{n}/network?type=any_bridge`` (C2, DT-C3).

    ``interfaces`` son los nombres de la lista normal de redes del nodo: una entrada sin ``type``
    que ya esté ahí es un bridge conocido, no una VNet. Nunca lanza: un fallo (400/403/500/red)
    queda en ``RedesNodo.error`` y no afecta al resto del descubrimiento (CA-C2.1.3).
    """
    try:
        entradas = sesion.cliente.redes_any_bridge(nodo)
    except ErrorProxLaunch as e:
        _log.warning("Sin lectura de VNets en el nodo %s: %s", nodo, e.codigo)
        return RedesNodo(vnets=(), error=e)
    except Exception as e:  # el descubrimiento no debe romperse por una lectura opcional
        _log.warning("Fallo inesperado leyendo las VNets del nodo %s: %s", nodo, type(e).__name__)
        return RedesNodo(
            vnets=(), error=ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, type(e).__name__)
        )
    return RedesNodo(vnets=filtrar_vnets(entradas, interfaces))


def descubrir_nodo_c(
    sesion: Sesion, nodo: str
) -> tuple[list[Storage], list[Storage], list[Bridge], RedesNodo]:
    """``(con_images, todos, bridges, redes)`` de UN nodo, con las VNets de la fase C.

    Mismas peticiones que ``descubrir_nodo_completo`` pero con la lista de redes leída UNA vez
    (todas las interfaces, que además sirven de filtro para las VNets) y la consulta nueva
    ``?type=any_bridge``, tolerante a errores. No detecta la arquitectura: para eso,
    ``descubrir_nodo_d``.
    """
    todos = list(sesion.cliente.storages(nodo))
    interfaces = list(sesion.cliente.bridges(nodo))
    bridges = [b for b in interfaces if b.tipo in TIPOS_BRIDGE]
    redes = descubrir_redes_sdn(sesion, nodo, {b.nombre for b in interfaces})
    return [s for s in todos if "images" in s.contenido], todos, bridges, redes


def descubrir_nodo_d(
    sesion: Sesion, nodo: str, *, recursos: Mapping[str, str | None] | None = None
) -> tuple[list[Storage], list[Storage], list[Bridge], RedesNodo, ArquitecturaNodo | None]:
    """Como ``descubrir_nodo_c`` más la arquitectura del nodo (D2, DT-D6), en el mismo hilo.

    El 5.º elemento es ``None`` si ``recursos`` (``host-arch``, 9.2) ya la trae para este nodo; si
    no, se lee el estado del nodo. Nunca lanza por la arquitectura (fallo → ``DESCONOCIDA``).
    """
    con_images, todos, bridges, redes = descubrir_nodo_c(sesion, nodo)
    arquitectura: ArquitecturaNodo | None = None
    if recursos is None or normalizar(recursos.get(nodo)) == Arquitectura.DESCONOCIDA:
        arquitectura = detectar_nodo(sesion.cliente, nodo, recursos=recursos)
    return con_images, todos, bridges, redes, arquitectura


def descubrir_nodo(sesion: Sesion, nodo: str) -> tuple[list[Storage], list[Bridge]]:
    """Storages con contenido ``images`` y bridges de UN nodo (CA-11.7).

    Los storages inactivos se conservan (la interfaz los muestra deshabilitados,
    CA-11.3). De la red solo se devuelven los tipos ``bridge`` y ``OVSBridge`` (CA-11.5).
    """
    con_images, _, bridges = descubrir_nodo_completo(sesion, nodo)
    return con_images, bridges


def _topologia(sesion: Sesion, nodos: list[Nodo]) -> Topologia:
    """Topología según ``/cluster/status``; ante un 403 queda degradada (A-6)."""
    try:
        estado = sesion.cliente.estado_cluster()
    except ErrorProxLaunch as e:
        if e.codigo != CodigoError.PERMISO_INSUFICIENTE:
            raise
        aviso = Aviso(CodigoAviso.TOPOLOGIA_DEGRADADA, {"nodos": str(len(nodos))})
        if aviso not in sesion.avisos:
            sesion.avisos.append(aviso)
        _log.warning("Sin permiso para /cluster/status: topología degradada")
        return Topologia(es_cluster=False, nombre_cluster=None, nodos=tuple(nodos))
    return Topologia(
        es_cluster=estado.es_cluster, nombre_cluster=estado.nombre_cluster, nodos=tuple(nodos)
    )


def _leer_recursos_arquitectura(sesion: Sesion) -> dict[str, str | None] | None:
    """``host-arch`` de todos los nodos con UNA lectura (solo 9.2); ``None`` si no hay o falla."""
    if not sesion.capacidades.tiene(Funcion.HOST_ARCH_EN_RESOURCES):
        return None
    try:
        return sesion.cliente.recursos_nodos()
    except Exception as e:  # lectura opcional: nunca rompe el descubrimiento (DT-D6)
        _log.warning("Sin host-arch en /cluster/resources: %s", type(e).__name__)
        return None


def _leer_config_storages(
    sesion: Sesion,
) -> tuple[dict[str, ConfigStorage] | None, ErrorProxLaunch | None]:
    """``GET /storage`` UNA vez (``sparse``, ``pool``, ``preallocation``). Nunca lanza (RF-T1.3).

    Un fallo (403, 5xx, red) devuelve ``(None, error)``: los storages quedan con ``sparse=None``
    (desconocido) y el error se guarda en el inventario.
    """
    try:
        return sesion.cliente.config_storages(), None
    except ErrorProxLaunch as e:
        _log.warning("Sin lectura de la configuración de storages: %s", e.codigo)
        return None, e
    except Exception as e:  # lectura opcional: nunca rompe el descubrimiento
        _log.warning("Fallo inesperado leyendo la configuración de storages: %s", type(e).__name__)
        return None, ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, type(e).__name__)


def con_config_storages(
    storages: Iterable[Storage], config: Mapping[str, ConfigStorage] | None
) -> list[Storage]:
    """``storages`` con ``sparse``, ``pool``, ``preallocation`` y ``portal`` de ``config`` por
    ``id``; sin lectura o sin entrada del storage quedan como estaban (desconocido, nunca
    «falso»)."""
    if config is None:
        return list(storages)
    resultado: list[Storage] = []
    for st in storages:
        c = config.get(st.id)
        resultado.append(
            st
            if c is None
            else dataclasses.replace(
                st,
                sparse=c.sparse,
                pool=c.pool,
                preallocation=c.preallocation,
                portal=c.portal,
            )
        )
    return resultado


def _con_config(
    por_nodo: dict[str, tuple[Storage, ...]], config: dict[str, ConfigStorage] | None
) -> dict[str, tuple[Storage, ...]]:
    """Aplica la configuración del clúster a los storages de cada nodo."""
    if config is None:
        return por_nodo
    return {nodo: tuple(con_config_storages(lista, config)) for nodo, lista in por_nodo.items()}


def releer_config_storages(sesion: Sesion) -> dict[str, ConfigStorage] | None:
    """``GET /storage`` otra vez (una petición) para notar cambios hechos fuera (RF-T4.8).

    Nunca lanza: si la lectura falla devuelve ``None`` y quien llama conserva lo anterior.
    """
    config, _error = _leer_config_storages(sesion)
    return config


def conservar_config_storages(
    nuevos: Iterable[Storage], previos: Iterable[Storage]
) -> list[Storage]:
    """``nuevos`` (releídos de un nodo sin ``GET /storage``) con ``sparse``, ``pool``,
    ``preallocation`` y ``portal`` de los ``previos`` del mismo ``id``.

    La recarga parcial de un nodo no vuelve a pedir la configuración del clúster: así no se
    pierde lo leído en la conexión (un storage nuevo queda desconocido, ``None``).
    """
    por_id = {s.id: s for s in previos}
    resultado: list[Storage] = []
    for st in nuevos:
        ant = por_id.get(st.id)
        resultado.append(
            st
            if ant is None
            else dataclasses.replace(
                st,
                sparse=ant.sparse,
                pool=ant.pool,
                preallocation=ant.preallocation,
                portal=ant.portal,
            )
        )
    return resultado


def _proximo_vmid(sesion: Sesion) -> int | None:
    """Próximo VMID libre; ``None`` si el rango de ``next-id`` está agotado (9.3).

    Un rango agotado no es un fallo de la conexión: se deja un aviso (sin duplicarlo) y la
    interfaz sigue funcionando; el error real aparecerá al elegir o reservar un número.
    """
    sesion.avisos[:] = [a for a in sesion.avisos if a.codigo != CodigoAviso.VMID_RANGO_AGOTADO]
    try:
        return sesion.cliente.proximo_vmid()
    except ErrorProxLaunch as e:
        if e.codigo != CodigoError.VMID_RANGO_AGOTADO:
            raise
        _log.warning("El rango de next-id del clúster está agotado")
        params = {k: v for k, v in e.params.items() if k in ("lower", "upper")}
        sesion.avisos.append(Aviso(CodigoAviso.VMID_RANGO_AGOTADO, params))
        return None


def actualizar_config_storages(inv: Inventario, config: Mapping[str, ConfigStorage]) -> bool:
    """Aplica ``config`` (``GET /storage`` recién leído) a TODOS los storages de ``inv``, en
    el sitio. Devuelve ``True`` si cambió algo que afecta a la clasificación de los discos
    (``sparse``, ``pool``, ``preallocation`` o ``portal``)."""
    cambio = False
    for almacen in (inv.storages, inv.storages_todos):
        for nodo, lista in almacen.items():
            nuevos = tuple(con_config_storages(lista, config))
            cambio = cambio or nuevos != lista
            almacen[nodo] = nuevos
    inv.config_storages = dict(config)
    inv.error_config_storages = None
    return cambio


def descubrir(sesion: Sesion) -> Inventario:
    """Descubre nodos, storages, bridges y el próximo VMID (RF-11).

    Los nodos en línea se consultan en paralelo. Si un nodo falla, queda registrado en
    ``errores_por_nodo``, se marca fuera de línea y el resto sigue siendo utilizable
    (CA-11.8).
    """
    # Los avisos de topología se recalculan en cada descubrimiento (sin duplicados).
    sesion.avisos[:] = [a for a in sesion.avisos if a.codigo != CodigoAviso.TOPOLOGIA_DEGRADADA]
    nodos = sesion.cliente.nodos()
    topologia = _topologia(sesion, nodos)
    proximo_vmid = _proximo_vmid(sesion)

    consultables = [n.nombre for n in topologia.nodos if n.en_linea]
    storages: dict[str, tuple[Storage, ...]] = {n.nombre: () for n in topologia.nodos}
    storages_todos: dict[str, tuple[Storage, ...]] = {n.nombre: () for n in topologia.nodos}
    bridges: dict[str, tuple[Bridge, ...]] = {n.nombre: () for n in topologia.nodos}
    errores: dict[str, ErrorProxLaunch] = {}
    redes_sdn: dict[str, tuple[RedVirtual, ...]] = {}
    errores_sdn: dict[str, ErrorProxLaunch] = {}
    arquitecturas: dict[str, ArquitecturaNodo] = {}
    recursos = _leer_recursos_arquitectura(sesion) if consultables else None

    if consultables:
        with ThreadPoolExecutor(max_workers=min(len(consultables), MAX_HILOS)) as pool:
            futuros = {
                nombre: pool.submit(descubrir_nodo_d, sesion, nombre, recursos=recursos)
                for nombre in consultables
            }
            for nombre, futuro in futuros.items():
                try:
                    st, todos, br, redes, arq = futuro.result()
                except ErrorProxLaunch as e:
                    if e.codigo not in _CODIGOS_DE_NODO:
                        # Un error de sesión o de permisos no es un nodo caído: se propaga.
                        raise
                    errores[nombre] = e
                    _log.warning("Nodo %s no disponible en el descubrimiento: %s", nombre, e.codigo)
                else:
                    storages[nombre] = tuple(st)
                    storages_todos[nombre] = tuple(todos)
                    bridges[nombre] = tuple(br)
                    if arq is not None:
                        arquitecturas[nombre] = arq
                    if redes.error is not None:
                        errores_sdn[nombre] = redes.error
                    else:
                        redes_sdn[nombre] = redes.vnets

    for nombre in consultables:
        if nombre in errores or nombre in arquitecturas:
            continue
        # Cubierto por ``host-arch`` (sin llamada por nodo); ``detectar_nodo`` no lanza.
        arquitecturas[nombre] = detectar_nodo(sesion.cliente, nombre, recursos=recursos)
    for n in topologia.nodos:
        if n.nombre not in arquitecturas:
            # Fuera de línea o con error: sin llamadas, ``DESCONOCIDA`` con V-D04 (CA-D2.5.6).
            arquitecturas[n.nombre] = ArquitecturaNodo(
                Arquitectura.DESCONOCIDA, FuenteArquitectura.NINGUNA, "no_responde"
            )

    if errores and len(errores) == len(consultables):
        permiso = [e for e in errores.values() if e.codigo == CodigoError.PERMISO_INSUFICIENTE]
        if len(permiso) == len(errores):
            # Falta el permiso en todos los nodos: es un problema global, no nodos caídos.
            raise permiso[0]

    # 0.9.1: ``GET /storage`` UNA vez (cluster-wide), tras los storages por nodo.
    config_storages, error_config_storages = (
        _leer_config_storages(sesion) if consultables else (None, None)
    )
    storages = _con_config(storages, config_storages)
    storages_todos = _con_config(storages_todos, config_storages)

    if errores:
        # Un nodo que falla se marca fuera de línea: así tampoco lo elige el modo Automático.
        topologia = dataclasses.replace(
            topologia,
            nodos=tuple(
                dataclasses.replace(n, en_linea=False) if n.nombre in errores else n
                for n in topologia.nodos
            ),
        )
    # Los permisos efectivos se leen UNA vez aquí (antes los pedía RF-12 por su cuenta). El
    # resto del catálogo (listados, plantillas, formatos) se lee bajo demanda con
    # ``ServicioCatalogo``. Si la consulta falla quedan como desconocidos (``None``).
    # Fase A: pools y política de etiquetas (dos GET por conexión, nunca por MV).
    permisos = leer_permisos(sesion)
    politica, politica_fallida = leer_politica_etiquetas(sesion.cliente)
    return Inventario(
        version=sesion.version,
        topologia=topologia,
        proximo_vmid=proximo_vmid,
        storages=storages,
        bridges=bridges,
        errores_por_nodo=errores,
        redes_sdn=redes_sdn,
        errores_sdn=errores_sdn,
        storages_todos=storages_todos,
        arquitecturas=arquitecturas,
        recursos_arquitectura=recursos,
        error_config_storages=error_config_storages,
        config_storages=config_storages,
        catalogo=CatalogoServidor(
            permisos=permisos,
            pools=leer_pools(sesion.cliente, permisos),
            politica_etiquetas=politica,
            politica_etiquetas_fallida=politica_fallida,
        ),
    )
