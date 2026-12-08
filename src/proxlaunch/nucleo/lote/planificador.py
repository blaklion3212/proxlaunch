"""Planificación del lote: reserva de VMIDs (E/S) y construcción del plan (función pura).

``Planificador.planificar`` es el ÚNICO camino de planificación: lo usan la creación real y
la simulación (CA-L11.3). ``construir_plan`` no hace E/S y es determinista (RNF-L09).
"""

import copy
import secrets
from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import replace
from typing import Any

from proxlaunch import __version__ as VERSION_APP
from proxlaunch.nucleo.arquitectura.modelos import arquitectura_efectiva
from proxlaunch.nucleo.arquitectura.perfil import CambioArquitectura, adaptar_a_arquitectura
from proxlaunch.nucleo.arquitectura.validacion import avisos_arquitectura, validar_mezcla
from proxlaunch.nucleo.capacidades import Capacidades
from proxlaunch.nucleo.cloudinit.modelos import INFO_DESCONOCIDA
from proxlaunch.nucleo.cloudinit.serie import expandir_serie, problemas_serie_lote
from proxlaunch.nucleo.cloudinit.snippets import volid_snippet_valido
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.hardware_cluster.validacion import validar_hardware_servidor
from proxlaunch.nucleo.libvirt.validacion import conserva_mac, normalizar_mac, validar_importacion_d
from proxlaunch.nucleo.lote import presupuesto
from proxlaunch.nucleo.lote.constantes import (
    ETIQUETA_APP,
    MAX_CONSULTAS_SIMULTANEAS,
    MAX_LOTE,
    MAX_SALTO_VMID,
    PREFIJO_ETIQUETA_LOTE,
    VMID_MAXIMO,
    VMID_MINIMO,
)
from proxlaunch.nucleo.lote.filas import filas_efectivas, validar_filas
from proxlaunch.nucleo.lote.filas import usa_nombre_de_plantilla as _usa_nombre_de_plantilla
from proxlaunch.nucleo.lote.modelos import (
    ClavePresupuesto,
    DefinicionLote,
    ElementoPlan,
    ModoDestino,
    Plan,
    Problema,
    Severidad,
    UsoStorage,
)
from proxlaunch.nucleo.lote.nombres import validar_patron
from proxlaunch.nucleo.lote.reparto import repartir_filas
from proxlaunch.nucleo.modelos.catalogo import DetallePlantilla
from proxlaunch.nucleo.modelos.inventario import Inventario, VMRemota
from proxlaunch.nucleo.modelos.origen import DetalleClon
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM, OrigenSO
from proxlaunch.nucleo.ocupacion.avisos import avisos_sparse
from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm
from proxlaunch.nucleo.opciones.modelos import ContextoNotas, OpcionesLote
from proxlaunch.nucleo.opciones.notas import usuario_para_notas
from proxlaunch.nucleo.opciones.preparacion import aplicar_opciones_lote, preparar_elemento
from proxlaunch.nucleo.origen.resolucion import necesidades_catalogo, resolver_origen
from proxlaunch.nucleo.reloj import Reloj, RelojCalendario, RelojCalendarioSistema
from proxlaunch.nucleo.servicios.catalogo import ServicioCatalogo, con_catalogo
from proxlaunch.nucleo.servicios.conexion import Sesion, permisos_faltantes_detalle
from proxlaunch.nucleo.validacion import Problema as ProblemaM1
from proxlaunch.nucleo.validacion import Severidad as SeveridadM1
from proxlaunch.nucleo.validacion import validar_vm

# Reglas de M1 que el espacio acumulado del lote (V-L09/V-L10) ya cubre y supera.
# V-T01/V-T02 (ZFS sin ``sparse``) se calculan una vez por storage con todo el lote.
_REGLAS_M1_SUBSUMIDAS = frozenset({"V-14", "V-14.thin", "V-T01", "V-T02"})
# V-D05 la emite ``validar_arquitectura`` por MV y ``avisos_arquitectura`` una vez por nodo: en el
# plan solo cuenta la segunda (sin duplicados). V-D33 se evalúa aparte con la cantidad del lote.
_REGLAS_D_APARTE = frozenset({"V-D05", "V-D33"})
# Límites de Proxmox para ``cicustom`` (V-B52): 1 MiB por archivo y 3 MiB en total.
MAX_BYTES_SNIPPET = 1024 * 1024
MAX_BYTES_SUMA_SNIPPETS = 3 * 1024 * 1024
# Reglas que solo bloquean la creación real; la simulación sigue disponible (CA-L09.3, CA-L11.7).
REGLAS_SOLO_CREACION = frozenset({"V-L15", "V-L16"})


def _es_entero(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def _id_aleatorio() -> str:
    """Id de lote: 8 hexadecimales en minúsculas (CA-L20.3)."""
    return secrets.token_hex(4)


def usa_nombre_de_plantilla(definicion: DefinicionLote) -> bool:
    """N=1 con prefijo vacío: el nombre es el de la plantilla, igual que en M1 (CA-L04.1).

    Ese nombre se valida con V-01 de M1, no con V-L02/V-L04. Siempre falso en un lote por
    filas: cada fila trae su nombre.
    """
    return _usa_nombre_de_plantilla(definicion)


# --- Validación de la definición (pura, sin E/S) -----------------------------------


def validar_definicion(
    definicion: DefinicionLote, inv: Inventario, version_validacion: tuple[int, int]
) -> list[Problema]:
    """V-L01, V-L02..V-L04, V-L07, V-L13 y V-L15: lo que se decide sin consultar al servidor."""
    p: list[Problema] = []
    n = definicion.cantidad
    por_filas = definicion.es_por_filas
    if por_filas:
        # V-L01, V-M07, V-M10, V-02 y V-L13; el patrón se ignora (D-22).
        p.extend(validar_filas(definicion))
        n = len(definicion.filas)
        automaticas = sum(1 for f in definicion.filas if f.vmid is None)
    else:
        if not _es_entero(n) or not 1 <= n <= MAX_LOTE:
            p.append(Problema("V-L01", Severidad.ERROR, "cantidad", {"max": str(MAX_LOTE)}))
        if not usa_nombre_de_plantilla(definicion):
            p.extend(validar_patron(definicion.patron, n if _es_entero(n) else 0))
        automaticas = n if _es_entero(n) else 0

    inicio = definicion.vmid_inicial
    if inicio is not None and (not _es_entero(inicio) or not VMID_MINIMO <= inicio <= VMID_MAXIMO):
        p.append(
            Problema(
                "V-L07",
                Severidad.ERROR,
                "vmid_inicial",
                {"minimo": str(VMID_MINIMO), "maximo": str(VMID_MAXIMO)},
            )
        )
    elif _es_entero(n) and automaticas >= 1:
        primero = inicio if inicio is not None else inv.vmid_sugerido
        if _es_entero(primero) and primero + automaticas - 1 > VMID_MAXIMO:
            p.append(
                Problema(
                    "V-L07",
                    Severidad.ERROR,
                    "vmid_inicial",
                    {"ultimo": str(primero + automaticas - 1), "maximo": str(VMID_MAXIMO)},
                )
            )

    destino = definicion.destino
    en_linea = {nd.nombre for nd in inv.topologia.nodos if nd.en_linea}
    if por_filas:
        pass  # V-L13 (destino siempre Automático) ya lo evaluó validar_filas
    elif destino.modo == ModoDestino.UN_NODO:
        if len(destino.nodos) != 1 or destino.nodos[0] not in en_linea:
            p.append(Problema("V-L13", Severidad.ERROR, "destino", {"modo": "un_nodo"}))
    elif destino.modo == ModoDestino.NODOS_ELEGIDOS and not any(
        nombre in en_linea for nombre in destino.nodos
    ):
        p.append(Problema("V-L13", Severidad.ERROR, "destino", {"modo": "nodos_elegidos"}))

    detectada = (inv.version.mayor, inv.version.menor)
    if version_validacion > detectada:
        p.append(
            Problema(
                "V-L15",
                Severidad.ERROR,
                "version",
                {
                    "forzada": f"{version_validacion[0]}.{version_validacion[1]}",
                    "detectada": f"{detectada[0]}.{detectada[1]}",
                    "codigo": CodigoError.VERSION_FORZADA_MAYOR.value,
                },
            )
        )
    return p


# --- Construcción del plan (pura) ---------------------------------------------------


def _etiquetas(base: Sequence[str], etiquetar: bool, id_lote: str) -> tuple[str, ...]:
    """Etiquetas de una MV: las propias de su configuración más las del lote si se etiqueta."""
    propias_cfg = tuple(base)
    if not etiquetar:
        return propias_cfg
    del_lote = (ETIQUETA_APP, f"{PREFIJO_ETIQUETA_LOTE}{id_lote}")
    return propias_cfg + tuple(e for e in del_lote if e not in propias_cfg)


def _detalle_de_plantilla(cfg: ConfiguracionVM, inv: Inventario) -> DetallePlantilla | None:
    """Detalle (config leída) de la plantilla de un clon en el catálogo; ``None`` si no consta."""
    detalle = cfg.detalle_origen
    if inv.catalogo is None or not isinstance(detalle, DetalleClon):
        return None
    ref = detalle.plantilla
    for p in inv.catalogo.plantillas or ():
        if (ref.vmid is not None and p.vmid == ref.vmid) or (
            ref.vmid is None and p.nombre == ref.nombre
        ):
            return p.detalle
    return None


def _usa_pool_o_etiquetas(definicion: DefinicionLote) -> bool:
    """¿Algún elemento pide un pool o etiquetas propias? (hay que leer pools y política)."""
    de_lote = definicion.opciones
    if de_lote is not None and (de_lote.pool or de_lote.etiquetas_usuario):
        return True
    for fila in filas_efectivas(definicion):
        if fila.cfg.pool or fila.cfg.etiquetas_usuario:
            return True
        o = fila.opciones
        if o is not None and (o.pool or o.etiquetas_usuario):
            return True
    return False


def _agrupar_m1(problemas: Sequence[Problema]) -> list[Problema]:
    """Une los problemas de M1 iguales de varios elementos (primer índice + ``elementos``)."""
    cuenta: Counter[tuple[str, str | None, tuple[tuple[str, str], ...]]] = Counter()
    primeros: dict[tuple[str, str | None, tuple[tuple[str, str], ...]], Problema] = {}
    for pr in problemas:
        k = (pr.regla, pr.campo, tuple(sorted(pr.params.items())))
        cuenta[k] += 1
        primeros.setdefault(k, pr)
    resultado: list[Problema] = []
    for k, pr in primeros.items():
        if cuenta[k] > 1:
            pr = replace(pr, params={**pr.params, "elementos": str(cuenta[k])})
        resultado.append(pr)
    return resultado


def _agrupar_va03(problemas: Sequence[Problema]) -> list[Problema]:
    """Une los V-A03 de una misma etiqueta y motivo en uno solo (primera fila + ``elementos``)."""
    cuenta: Counter[tuple[str, str]] = Counter()
    for pr in problemas:
        if pr.regla == "V-A03":
            cuenta[(pr.params.get("etiqueta", ""), pr.params.get("motivo", ""))] += 1
    vistos: set[tuple[str, str]] = set()
    resultado: list[Problema] = []
    for pr in problemas:
        if pr.regla == "V-A03":
            k = (pr.params.get("etiqueta", ""), pr.params.get("motivo", ""))
            if k in vistos:
                continue
            vistos.add(k)
            if cuenta[k] > 1:
                pr = replace(pr, params={**pr.params, "elementos": str(cuenta[k])})
        resultado.append(pr)
    return resultado


def _agrupar_vb20(problemas: Sequence[Problema]) -> list[Problema]:
    """Une los V-B20 de una misma plantilla en uno solo (primera fila + ``elementos``, CA-B14.2)."""
    cuenta: Counter[tuple[str, str, str]] = Counter()

    def clave(pr: Problema) -> tuple[str, str, str]:
        return (pr.severidad.value, pr.params.get("plantilla", ""), pr.params.get("motivo", ""))

    for pr in problemas:
        if pr.regla == "V-B20":
            cuenta[clave(pr)] += 1
    vistos: set[tuple[str, str, str]] = set()
    resultado: list[Problema] = []
    for pr in problemas:
        if pr.regla == "V-B20":
            k = clave(pr)
            if k in vistos:
                continue
            vistos.add(k)
            if cuenta[k] > 1:
                pr = replace(pr, params={**pr.params, "elementos": str(cuenta[k])})
        resultado.append(pr)
    return resultado


# V-D07, V-D58 y V-D58b (fase D) se agrupan por plantilla como V-C19 y V-C35 (CA-D11.2).
_REGLAS_POR_PLANTILLA = frozenset({"V-C19", "V-C35", "V-D07", "V-D58", "V-D58b"})


def _agrupar_vc_por_plantilla(problemas: Sequence[Problema]) -> list[Problema]:
    """Une los V-C19, V-C35, V-D07, V-D58 y V-D58b iguales (misma severidad y mismos ``params``,
    o sea, de la misma plantilla y motivo) en uno solo: primera fila + ``elementos`` (CA-C12.2,
    CA-D11.2)."""
    Clave = tuple[str, str, tuple[tuple[str, str], ...]]

    def clave(pr: Problema) -> Clave:
        params = tuple(sorted((k, v) for k, v in pr.params.items() if k != "elementos"))
        return (pr.regla, pr.severidad.value, params)

    cuenta: Counter[Clave] = Counter(
        clave(pr) for pr in problemas if pr.regla in _REGLAS_POR_PLANTILLA
    )
    vistos: set[Clave] = set()
    resultado: list[Problema] = []
    for pr in problemas:
        if pr.regla in _REGLAS_POR_PLANTILLA:
            k = clave(pr)
            if k in vistos:
                continue
            vistos.add(k)
            if cuenta[k] > 1:
                pr = replace(pr, params={**pr.params, "elementos": str(cuenta[k])})
        resultado.append(pr)
    return resultado


def _problemas_snippets(elementos: Sequence[ElementoPlan], inv: Inventario) -> list[Problema]:
    """V-B51 y V-B52 de los snippets elegidos, contra los listados del catálogo (DT-B11).

    V-B51: el snippet debe existir en el listado del nodo **de esa MV** (un storage compartido
    tiene un único listado). V-B52: cada snippet ≤ 1 MiB y la suma de los elegidos ≤ 3 MiB.
    Sin listado (no se leyó o falló) no se juzga: la entrada manual avisa en el formulario.
    """
    catalogo = inv.catalogo
    if catalogo is None or not catalogo.snippets:
        return []
    p: list[Problema] = []
    for e in elementos:
        ci = e.cfg.cloudinit
        if ci is None:
            continue
        suma = 0
        sumable = True
        for tipo, volid in ci.snippets.elegidos().items():
            if not volid_snippet_valido(volid):
                continue  # V-B54 ya lo señala
            storage = volid.partition(":")[0]
            campo = f"cloudinit.snippets.{tipo}"
            listado = catalogo.snippets_en(e.nodo, storage)
            if listado is None:
                tiene_datos = e.nodo in inv.storages_todos
                en_nodo = any(s.id == storage for s in inv.storages_todos.get(e.nodo, ()))
                if tiene_datos and not en_nodo:
                    p.append(
                        Problema(
                            "V-B51",
                            Severidad.ERROR,
                            campo,
                            {
                                "nodo": e.nodo,
                                "tipo": tipo,
                                "snippet": volid,
                                "motivo": "sin_almacen",
                            },
                            e.indice,
                        )
                    )
                sumable = False
                continue
            if listado.error is not None:
                sumable = False
                continue
            encontrado = next((sn for sn in listado.snippets if sn.volid == volid), None)
            if encontrado is None:
                p.append(
                    Problema(
                        "V-B51",
                        Severidad.ERROR,
                        campo,
                        {"nodo": e.nodo, "tipo": tipo, "snippet": volid, "motivo": "no_existe"},
                        e.indice,
                    )
                )
                sumable = False
                continue
            if encontrado.tamano is None:
                sumable = False
                continue
            suma += encontrado.tamano
            if encontrado.tamano > MAX_BYTES_SNIPPET:
                p.append(
                    Problema(
                        "V-B52",
                        Severidad.ERROR,
                        campo,
                        {"motivo": "individual", "tipo": tipo, "snippet": volid},
                        e.indice,
                    )
                )
        if sumable and suma > MAX_BYTES_SUMA_SNIPPETS:
            p.append(
                Problema(
                    "V-B52",
                    Severidad.ERROR,
                    "cloudinit.snippets",
                    {"motivo": "suma", "tamano": str(suma)},
                    e.indice,
                )
            )
    return p


def _problemas_memoria_y_cpu(elementos: Sequence[ElementoPlan], inv: Inventario) -> list[Problema]:
    """V-L12: aviso por nodo si lo pedido de memoria supera la libre; aviso de CPUs (CA-L09.2)."""
    p: list[Problema] = []
    por_nodo: dict[str, list[ElementoPlan]] = {}
    for e in elementos:
        por_nodo.setdefault(e.nodo, []).append(e)
    nodos = {n.nombre: n for n in inv.topologia.nodos}
    for nombre in sorted(por_nodo):
        nodo = nodos.get(nombre)
        if nodo is None:
            continue
        pedido = sum(e.cfg.memoria_mib for e in por_nodo[nombre])
        if nodo.mem_libre_mib is not None and pedido > nodo.mem_libre_mib:
            p.append(
                Problema(
                    "V-L12",
                    Severidad.AVISO,
                    "memoria_mib",
                    {
                        "nodo": nombre,
                        "pedido_mib": str(pedido),
                        "libre_mib": str(nodo.mem_libre_mib),
                    },
                )
            )
        vcpu = max(e.cfg.sockets * e.cfg.cores for e in por_nodo[nombre])
        if nodo.cpus is not None and vcpu > nodo.cpus:
            p.append(
                Problema(
                    "V-L12.cpu",
                    Severidad.AVISO,
                    "cores",
                    {"nodo": nombre, "vcpus": str(vcpu), "cpus_nodo": str(nodo.cpus)},
                )
            )
    return p


def _avisos_nombres_existentes(
    elementos: Sequence[ElementoPlan], visibles: Sequence[VMRemota]
) -> list[Problema]:
    """V-L06: un nombre del plan coincide con una MV visible (no bloquea, CA-L02.7)."""
    por_nombre: dict[str, VMRemota] = {}
    for vm in sorted(visibles, key=lambda v: v.vmid):
        por_nombre.setdefault(vm.nombre.lower(), vm)  # los nombres DNS no distinguen mayúsculas
    p: list[Problema] = []
    for e in elementos:
        existente = por_nombre.get(e.nombre.lower())
        if existente is not None:
            p.append(
                Problema(
                    "V-L06",
                    Severidad.AVISO,
                    "nombre",
                    {
                        "nombre": e.nombre,
                        "vmid": str(existente.vmid),
                        "nodo": existente.nodo,
                        "calificado": "1",  # puede haber otras que el usuario no ve (LAB-L11)
                    },
                    indice=e.indice,
                )
            )
    return p


def _problema_de_m1(pm: ProblemaM1, indice: int) -> Problema:
    """Convierte un problema de validación de formulario (M1 / V-O) en uno del lote."""
    if pm.severidad == SeveridadM1.ERROR:
        sev = Severidad.ERROR
    elif pm.severidad == SeveridadM1.AVISO_CONFIRMABLE:
        sev = Severidad.AVISO_CONFIRMABLE
    else:
        sev = Severidad.AVISO
    return Problema(pm.codigo, sev, pm.campo, dict(pm.params), indice)


def _problema_de_adaptacion(
    cambios: Sequence[CambioArquitectura], nodo: str, indice: int
) -> Problema:
    """V-D08 (aviso): lo que se adaptó de la configuración x86 para un nodo ARM64 (DT-D8).

    ``params``: ``nodo``, ``lista`` (campos cambiados, separados por coma) y ``cambios``
    (``campo:antes>despues`` separados por ``;``, para que la interfaz escriba cada cambio).
    """
    return Problema(
        "V-D08",
        Severidad.AVISO,
        cambios[0].campo,
        {
            "nodo": nodo,
            "lista": ", ".join(c.campo for c in cambios),
            "cambios": ";".join(f"{c.campo}:{c.antes}>{c.despues}" for c in cambios),
        },
        indice=indice,
    )


def _problemas_mac(elementos: Sequence[ElementoPlan], por_filas: bool) -> list[Problema]:
    """V-D33: una MAC conservada solo vale con una sola máquina (DT-D15).

    Lote homogéneo: con más de una copia, todas llevan la misma MAC. Por filas: la misma MAC en
    más de una fila. ``validar_vm`` evalúa cada MV con ``cantidad=1``, así que esto va aparte.
    """
    if not elementos:
        return []
    p: list[Problema] = []
    if not por_filas:
        n = len(elementos)
        if n > 1:
            for pm in validar_importacion_d(elementos[0].cfg, n):
                if pm.codigo == "V-D33":
                    p.append(_problema_de_m1(pm, elementos[0].indice))
        return p
    por_mac: dict[str, list[ElementoPlan]] = {}
    for e in elementos:
        for r in e.cfg.redes:
            if r.mac_conservada is not None and conserva_mac(e.cfg):
                por_mac.setdefault(r.mac_conservada, []).append(e)
    for repetidos in por_mac.values():
        if len(repetidos) > 1:
            for e in repetidos:
                for pm in validar_importacion_d(e.cfg, len(repetidos)):
                    if pm.codigo == "V-D33":
                        p.append(_problema_de_m1(pm, e.indice))
                        break
    return p


def _avisos_mac_existente(
    elementos: Sequence[ElementoPlan], por_filas: bool, inv: Inventario
) -> list[Problema]:
    """V-D33b (aviso): una MAC conservada ya figura en un ``netN`` de una MV ya leída.

    Solo se mira lo ya leído (las plantillas del catálogo con su config); sin MAC conservada no
    se hace nada y nunca se piden lecturas nuevas. Params: ``mac`` (minúsculas) y ``vmid`` de la
    MV que la tiene. Por filas, un aviso por fila; lote homogéneo, uno solo (todas las copias
    comparten la configuración).
    """
    catalogo = inv.catalogo
    if not elementos or catalogo is None or not catalogo.plantillas:
        return []
    existentes: dict[str, list[int]] = {}
    for pl in catalogo.plantillas:
        if pl.detalle is None:
            continue
        for t in pl.detalle.tarjetas:
            if t.legible and t.mac:
                vmids = existentes.setdefault(t.mac.lower(), [])
                if pl.vmid not in vmids:
                    vmids.append(pl.vmid)
    if not existentes:
        return []
    p: list[Problema] = []
    for e in elementos if por_filas else elementos[:1]:
        if not conserva_mac(e.cfg):
            continue
        for i, r in enumerate(e.cfg.redes):
            if r.mac_conservada is None:
                continue
            mac = normalizar_mac(r.mac_conservada)
            for vmid in existentes.get(mac or "", ()):
                p.append(
                    Problema(
                        "V-D33b",
                        Severidad.AVISO,
                        f"redes[{i}].mac_conservada",
                        {"mac": mac or "", "vmid": str(vmid)},
                        indice=e.indice,
                    )
                )
    return p


def _problemas_hardware_servidor(
    elementos: Sequence[ElementoPlan], inv: Inventario
) -> list[Problema]:
    """V-D50..V-D63 del lote (mapeos y CPU), una vez por mapeo o nodo, no por MV (RF-D3)."""
    por_nodo: dict[str, list[ConfiguracionVM]] = {}
    for e in elementos:
        por_nodo.setdefault(e.nodo, []).append(e.cfg)
    catalogo = inv.catalogo
    encontrados = validar_hardware_servidor(
        por_nodo,
        catalogo.hardware if catalogo is not None else None,
        catalogo.permisos if catalogo is not None else None,
    )
    return [
        Problema(
            pm.codigo,
            Severidad.ERROR if pm.severidad == SeveridadM1.ERROR else Severidad.AVISO,
            pm.campo,
            dict(pm.params),
        )
        for pm in encontrados
    ]


def construir_plan(
    definicion: DefinicionLote,
    inv: Inventario,
    vmids: Sequence[int],
    saltados: Sequence[int],
    *,
    id_lote: str,
    ahora: float,
    version_validacion: tuple[int, int],
    vms_visibles: Sequence[VMRemota] | None,
    problemas_extra: Sequence[Problema] = (),
    contexto_notas: ContextoNotas | None = None,
) -> Plan:
    """Construye y valida el plan completo sin hacer E/S (pura y determinista).

    Aplica V-L01..V-L16 y ``validar_vm`` de M1 a cada elemento en su nodo. ``vmids`` debe
    traer uno por MV (``Planificador.reservar_vmids``); ``vms_visibles=None`` omite el
    aviso V-L06; ``problemas_extra`` añade los que dependen de E/S (V-L16). Con errores
    de definición, de destino o de capacidad el plan sale bloqueado y sin elementos.

    Fase A (0.6): a cada MV se le aplican las opciones del lote (``definicion.opciones`` o, sin
    ellas, las de su propia configuración, y encima las de su fila) y se calcula su descripción
    final con ``contexto_notas`` (``id_lote`` ``None`` se completa con el del plan; el usuario
    solo se incluye si la MV lo pide). Sin ``contexto_notas`` no se calcula la descripción: el
    plan sigue siendo puro y determinista (``Planificador.planificar`` siempre lo aporta).
    """

    def plan(
        elementos: Sequence[ElementoPlan],
        problemas: Sequence[Problema],
        reparto: dict[str, tuple[int, str]] | None = None,
        uso: dict[ClavePresupuesto, UsoStorage] | None = None,
        capacidad: int | None = None,
        excedentes: Sequence[int] = (),
    ) -> Plan:
        return Plan(
            id_lote=id_lote,
            definicion=definicion,
            elementos=tuple(elementos),
            vmids_saltados=tuple(saltados),
            reparto=dict(reparto or {}),
            uso=dict(uso or {}),
            problemas=tuple([*problemas, *problemas_extra]),
            capacidad_maxima=capacidad,
            generado_en=ahora,
            version_validacion=version_validacion,
            filas_excedentes=tuple(excedentes),
        )

    problemas = validar_definicion(definicion, inv, version_validacion)
    # V-L15 solo bloquea la creación real: no impide planificar para simular.
    if any(p.severidad == Severidad.ERROR and p.regla != "V-L15" for p in problemas):
        return plan([], problemas)

    filas = filas_efectivas(definicion)  # camino único: homogéneo y por filas (D-22)
    por_filas = definicion.es_por_filas
    n = len(filas)
    if len(vmids) != n:
        raise ValueError(f"se esperaban {n} VMIDs y llegaron {len(vmids)}")
    if len(set(vmids)) != len(vmids):  # defensa de INV-L1: nunca dos MVs con el mismo VMID
        raise ValueError("los VMIDs del plan deben ser únicos")
    nodos, reparto, p_reparto = repartir_filas(filas, definicion.destino, inv, por_filas=por_filas)
    problemas.extend(p_reparto)

    # Sin sitio para alguna MV o sin nodos (E-L01): plan bloqueado y sin elementos. Si fue por
    # espacio se calcula cuántas caben (CA-L07.7); por filas, qué filas no caben (CA-C08.6).
    if any(not nodo for nodo in nodos):
        por_espacio = any(
            p.regla == "E-L01" and p.params.get("motivo") == "sin_espacio" for p in p_reparto
        )
        sin_sitio = tuple(
            p.indice
            for p in p_reparto
            if por_filas
            and p.regla == "E-L01"
            and p.params.get("motivo") == "sin_espacio"
            and p.indice is not None
        )
        return plan(
            [],
            problemas,
            dict(reparto),
            presupuesto.uso_de_filas(filas, nodos, inv),
            presupuesto.capacidad_maxima(definicion, inv)
            if por_espacio and not por_filas
            else None,
            sin_sitio,
        )

    elementos: list[ElementoPlan] = []
    de_origen: list[Problema] = []
    adaptaciones: list[Problema] = []
    hay_origen = False
    for i, fila in enumerate(filas):
        cfg = copy.deepcopy(fila.cfg)
        cfg.vmid, cfg.nombre, cfg.nodo = vmids[i], fila.nombre, nodos[i]
        cfg.etiquetas = _etiquetas(fila.cfg.etiquetas, definicion.etiquetar, id_lote)
        # Fase A: opciones del lote y de la fila sobre la configuración de la MV.
        base = definicion.opciones or OpcionesLote.desde_config(cfg)
        cfg = aplicar_opciones_lote(cfg, base, fila.opciones)
        if cfg.origen != OrigenSO.DISCO_VACIO:
            # MVP 4 (§4.4): fuente, drivers, plantilla y modo del clon, resueltos en el nodo.
            hay_origen = True
            cfg, resueltos = resolver_origen(cfg, inv, nodos[i])
            de_origen.extend(_problema_de_m1(pm, i) for pm in resueltos)
        if cfg.origen != OrigenSO.CLONAR_PLANTILLA:
            # Fase D (DT-D8): fuente única para crear y simular. Con un nodo ARM64 los valores x86
            # se adaptan aquí; con x86 o arquitectura no legible no se toca nada (golden 0.8.0).
            cpus = (
                None
                if inv.catalogo is None or inv.catalogo.hardware is None
                else (inv.catalogo.hardware.cpus.get(nodos[i]))
            )
            cfg, cambios = adaptar_a_arquitectura(
                cfg, arquitectura_efectiva(inv, nodos[i]), cpus_nodo=cpus
            )
            if cambios:
                adaptaciones.append(_problema_de_adaptacion(cambios, nodos[i], i))
        if contexto_notas is not None:
            # La descripción se calcula ANTES de validar (V-A07/V-A08 miden ``cfg.descripcion``).
            ctx_mv = replace(
                contexto_notas,
                id_lote=contexto_notas.id_lote or id_lote,
                perfil=fila.perfil or contexto_notas.perfil,  # QA-A-09: el perfil de cada fila
                usuario=contexto_notas.usuario if cfg.notas_usuario else None,
            )
            cfg = preparar_elemento(
                cfg, ctx_mv, _detalle_de_plantilla(cfg, inv), version_validacion
            )
        elif cfg.origen == OrigenSO.CLONAR_PLANTILLA and (cfg.cloudinit or cfg.esperar_ip):
            # Sin contexto de notas ``preparar_elemento`` no corre: cloud-init se calcula igual.
            detalle_p = _detalle_de_plantilla(cfg, inv)
            info = detalle_p.cloudinit if detalle_p is not None else None
            cfg = replace(cfg, info_cloudinit=INFO_DESCONOCIDA if info is None else info)
        if cfg.cloudinit is not None:
            # DT-B3: la IP en serie se expande aquí, con el índice del elemento (el del sufijo).
            cfg = replace(cfg, cloudinit=expandir_serie(cfg.cloudinit, i))
        elementos.append(ElementoPlan(i, fila.nombre, vmids[i], nodos[i], cfg))

    nombres = [fila.nombre for fila in filas]
    if len(set(nombres)) != len(nombres):  # V-L05: imposible por construcción
        problemas.append(Problema("V-L05", Severidad.ERROR, "patron"))

    uso = presupuesto.uso_por_clave(elementos, inv)
    p_espacio = presupuesto.evaluar_espacio(uso, definicion.politica_thin)
    capacidad: int | None = None
    excedentes: tuple[int, ...] = ()
    if any(p.severidad == Severidad.ERROR for p in p_espacio):
        if por_filas:  # «Reducir a N» no aplica: se indica qué filas no caben
            excedentes = presupuesto.filas_que_exceden(elementos, inv, definicion.politica_thin)
        else:
            capacidad = presupuesto.capacidad_maxima(definicion, inv)
            p_espacio = [
                replace(p, params={**p.params, "n": str(n), "max": str(capacidad)})
                for p in p_espacio
            ]
    problemas.extend(p_espacio)
    # 0.9.1: V-T01/V-T02, una entrada por storage ZFS sin ``sparse`` donde nace algún disco.
    problemas.extend(
        Problema(a.codigo, Severidad.AVISO_CONFIRMABLE, "discos", a.params)
        for a in avisos_sparse([(e.nodo, ocupacion_vm(e.cfg, inv)) for e in elementos], inv)
    )

    if vms_visibles is not None:
        problemas.extend(_avisos_nombres_existentes(elementos, vms_visibles))
    problemas.extend(_problemas_memoria_y_cpu(elementos, inv))

    # M1 (V-01..V-24) en el nodo de CADA elemento, contra la tabla de capacidades efectiva.
    detectada = (inv.version.mayor, inv.version.menor)
    caps = Capacidades(version=version_validacion, forzada=version_validacion != detectada)
    de_m1: list[Problema] = []
    for e in elementos:
        for pm in validar_vm(e.cfg, inv, caps):
            if pm.codigo in _REGLAS_M1_SUBSUMIDAS or pm.codigo in _REGLAS_D_APARTE:
                continue
            de_m1.append(_problema_de_m1(pm, e.indice))
    de_m1.extend(_problemas_snippets(elementos, inv))  # V-B51 y V-B52 (fase B, B4)
    # Por filas cada problema conserva su fila (``indice``), salvo V-A03: «una por etiqueta y
    # lote» (CA-A3.4.11), que se agrupa con la primera fila afectada.
    problemas.extend(
        _agrupar_vc_por_plantilla(_agrupar_vb20(_agrupar_va03(de_m1)))
        if por_filas
        else _agrupar_m1(de_m1)
    )
    # Fase D: adaptaciones ARM (V-D08), mezcla de arquitecturas (V-D06), avisos de arquitectura
    # (V-D04/V-D05, una vez por nodo), MAC conservada (V-D33) y hardware del clúster del servidor.
    problemas.extend(adaptaciones)
    problemas.extend(validar_mezcla({e.indice: e.nodo for e in elementos}, inv))
    # Un nodo sin entrada en ``inv.arquitecturas`` no se detectó nunca (inventario anterior a D):
    # no se avisa; el descubrimiento deja entrada, aunque sea ``DESCONOCIDA`` (V-D04).
    detectados = {e.nodo for e in elementos if e.nodo in inv.arquitecturas}
    problemas.extend(avisos_arquitectura(inv, detectados, caps))
    problemas.extend(_problemas_mac(elementos, por_filas))
    problemas.extend(_avisos_mac_existente(elementos, por_filas, inv))
    problemas.extend(_problemas_hardware_servidor(elementos, inv))
    # Fase B (DT-B3): V-B30, V-B31 y V-B38 miran todas las IP del lote ya expandidas.
    problemas.extend(problemas_serie_lote(elementos))
    # Los problemas de resolución del origen llevan siempre su fila (V-O02, V-O03, V-O04...).
    problemas.extend(_agrupar_vc_por_plantilla(de_origen))  # V-D58/V-D58b: una por plantilla

    resultado = plan(elementos, problemas, dict(reparto), uso, capacidad, excedentes)
    # El catálogo viaja con el plan solo si hubo orígenes: sin ellos el plan es el de M3.
    return replace(resultado, catalogo=inv.catalogo) if hay_origen else resultado


# --- Planificador (con E/S) ----------------------------------------------------------


def params_v03_de_vmid(cliente: Any, vmid: int) -> dict[str, str] | None:
    """``None`` si el VMID está libre o los parámetros del problema V-03 si no lo está.

    Ocupado: ``{}``; «usado antes» (9.3): ``{"motivo": "usado_antes"}``; fuera del rango que
    permite el clúster: ``motivo="fuera_de_politica"`` con ``limite`` y ``lower``/``upper``.
    Cualquier otro error de la consulta se propaga.
    """
    try:
        leer = getattr(cliente, "estado_vmid", None)
        if leer is None:  # cliente sin ``estado_vmid`` (dobles de prueba): solo libre u ocupado
            return None if cliente.vmid_libre(vmid) else {}
        resultado = leer(vmid)
    except ErrorProxLaunch as e:
        if e.codigo != CodigoError.VMID_FUERA_DE_POLITICA:
            raise
        extra = {k: x for k, x in e.params.items() if k in ("limite", "lower", "upper")}
        return {"motivo": "fuera_de_politica", **extra}
    if resultado == "libre":
        return None
    return {"motivo": "usado_antes"} if resultado == "usado_antes" else {}


class Planificador:
    """Reserva VMIDs y arma el plan consultando al servidor solo con lecturas (GET)."""

    def __init__(
        self,
        sesion: Sesion,
        reloj: Reloj,
        *,
        generador_id: Callable[[], str] | None = None,
        reloj_calendario: RelojCalendario | None = None,
        version_app: str | None = None,
    ) -> None:
        """``reloj_calendario`` (fecha de las notas de origen; por defecto la hora local) y
        ``version_app`` (por defecto la del paquete) se inyectan para las pruebas."""
        self._sesion = sesion
        self._reloj = reloj
        self._generador_id = generador_id or _id_aleatorio
        self._calendario: RelojCalendario = reloj_calendario or RelojCalendarioSistema()
        self._version_app = version_app or VERSION_APP

    def _contexto_notas(self) -> ContextoNotas:
        """Contexto por defecto de las notas de origen: sin perfil y con el usuario de la sesión
        (solo se incluye en las MVs que lo piden). ``id_lote`` lo completa ``construir_plan``."""
        return ContextoNotas(
            version_app=self._version_app,
            fecha=self._calendario.ahora(),
            id_lote=None,
            perfil=None,
            usuario=usuario_para_notas(self._sesion.usuario_efectivo) or None,
        )

    def reservar_vmids(
        self, inicio: int, cantidad: int, *, excluir: frozenset[int] = frozenset()
    ) -> tuple[list[int], list[int]]:
        """Confirma ``cantidad`` VMIDs libres desde ``inicio`` con ``GET /cluster/nextid?vmid=``.

        Devuelve ``(vmids, saltados)`` en orden: los saltados son los ocupados que quedaron
        por debajo del último VMID asignado. Consulta en tandas de hasta
        ``MAX_CONSULTAS_SIMULTANEAS`` y nunca más candidatos de los que aún faltan, así que
        hace como máximo ``cantidad + saltos`` consultas (CA-L03.7). La ventana es de
        ``MAX_SALTO_VMID`` números. Los VMIDs de ``excluir`` (los fijos de un lote por
        filas) no se consultan ni cuentan como saltados.

        Raises:
            ErrorProxLaunch: ``LOTE_VMIDS_INSUFICIENTES`` (E-L02) si la ventana no alcanza;
                cualquier error de red de la consulta aborta sin plan parcial; un VMID
                nunca se da por libre sin confirmarlo. ``VMID_FUERA_DE_POLITICA`` (9.3,
                ``next-id`` con ``enforce``) también aborta: el candidato no está «ocupado»,
                está fuera del rango del clúster, y seguir escaneando la ventana no sirve.
        """
        if cantidad < 1:
            return [], []
        ultimo = min(inicio + MAX_SALTO_VMID, VMID_MAXIMO + 1)
        candidatos = (v for v in range(inicio, ultimo) if v not in excluir)
        libres: list[int] = []
        saltados: list[int] = []
        pendientes: dict[Future[bool], int] = {}
        cliente = self._sesion.cliente
        with ThreadPoolExecutor(max_workers=MAX_CONSULTAS_SIMULTANEAS) as pool:
            try:
                while True:
                    # Ventana deslizante: solo se consulta un candidato si, aun siendo libres
                    # todos los que están en vuelo, todavía faltarían VMIDs (así el total de
                    # consultas es exactamente cantidad + saltos).
                    while (
                        len(libres) + len(pendientes) < cantidad
                        and len(pendientes) < MAX_CONSULTAS_SIMULTANEAS
                    ):
                        candidato = next(candidatos, None)
                        if candidato is None:
                            break
                        pendientes[pool.submit(cliente.vmid_libre, candidato)] = candidato
                    if not pendientes:
                        break
                    hechos, _ = wait(pendientes, return_when=FIRST_COMPLETED)
                    for futuro in hechos:
                        candidato = pendientes.pop(futuro)
                        # Un error de red aborta aquí: nunca se da un VMID por libre sin confirmar.
                        (libres if futuro.result() else saltados).append(candidato)
            except BaseException:
                for futuro in pendientes:
                    futuro.cancel()
                raise
        if len(libres) < cantidad:
            raise ErrorProxLaunch(
                CodigoError.LOTE_VMIDS_INSUFICIENTES,
                {"n": str(cantidad), "inicio": str(inicio)},
            )
        return sorted(libres), sorted(saltados)

    def comprobar_vmids(self, vmids: Sequence[int]) -> dict[int, bool]:
        """Comprueba con ``GET /cluster/nextid?vmid=`` cada VMID dado (solo lecturas).

        Devuelve ``{vmid: libre}`` (``True`` = libre en todo el clúster). Las consultas van
        en paralelo (``MAX_CONSULTAS_SIMULTANEAS``); un error de red aborta sin resultado
        parcial. No reasigna nada: decidir qué hacer con un VMID ocupado es del usuario.
        """
        unicos = sorted(set(vmids))
        if not unicos:
            return {}
        cliente = self._sesion.cliente
        with ThreadPoolExecutor(max_workers=MAX_CONSULTAS_SIMULTANEAS) as pool:
            futuros = {v: pool.submit(cliente.vmid_libre, v) for v in unicos}
            try:
                return {v: futuros[v].result() for v in unicos}
            except BaseException:
                for futuro in futuros.values():
                    futuro.cancel()
                raise

    def _estado_vmids(self, vmids: Sequence[int]) -> dict[int, dict[str, str] | None]:
        """Estado de cada VMID: ``None`` si está libre o los parámetros del problema V-03.

        Ocupado: ``{}``; «usado antes» (9.3): ``{"motivo": "usado_antes"}``; fuera del rango que
        permite el clúster: ``motivo="fuera_de_politica"`` con ``limite`` y ``lower``/``upper``.
        Un VMID fuera de política solo afecta a su fila; otro error de red aborta sin resultado
        parcial.
        """
        unicos = sorted(set(vmids))
        if not unicos:
            return {}
        cliente = self._sesion.cliente

        with ThreadPoolExecutor(max_workers=MAX_CONSULTAS_SIMULTANEAS) as pool:
            futuros = {v: pool.submit(params_v03_de_vmid, cliente, v) for v in unicos}
            try:
                return {v: futuros[v].result() for v in unicos}
            except BaseException:
                for futuro in futuros.values():
                    futuro.cancel()
                raise

    def _reservar_automaticos(
        self, inicio: int, cantidad: int, *, excluir: frozenset[int] = frozenset()
    ) -> tuple[list[int], list[int]]:
        """``reservar_vmids`` para la reserva automática de un lote: si el clúster rechaza un
        candidato por su política (``next-id`` con ``enforce``), el error es del lote («no hay N
        números libres dentro del rango»), no un «elige uno más bajo» de un VMID suelto."""
        try:
            return self.reservar_vmids(inicio, cantidad, excluir=excluir)
        except ErrorProxLaunch as e:
            if e.codigo != CodigoError.VMID_FUERA_DE_POLITICA:
                raise
            params = {"n": str(cantidad), "inicio": str(inicio)}
            params.update({k: x for k, x in e.params.items() if k in ("lower", "upper")})
            raise ErrorProxLaunch(CodigoError.LOTE_VMIDS_FUERA_DE_POLITICA, params) from e

    def _vmids_por_filas(
        self, definicion: DefinicionLote, inv: Inventario
    ) -> tuple[list[int], list[int], list[Problema]]:
        """VMIDs de un lote por filas: los fijos se comprueban aparte y no se reasignan
        (V-03 por fila si están ocupados, usados antes o fuera de la política del clúster); los
        demás se reservan excluyendo los fijos."""
        filas = definicion.filas
        fijos = [f.vmid for f in filas if f.vmid is not None]
        estados = self._estado_vmids(fijos)
        problemas = [
            Problema(
                "V-03",
                Severidad.ERROR,
                "vmid",
                {"vmid": str(f.vmid), **(estados[f.vmid] or {})},
                indice=i,
            )
            for i, f in enumerate(filas)
            if f.vmid is not None and estados[f.vmid] is not None
        ]
        inicio = (
            definicion.vmid_inicial if definicion.vmid_inicial is not None else inv.vmid_sugerido
        )
        automaticos, saltados = self._reservar_automaticos(
            inicio, len(filas) - len(fijos), excluir=frozenset(fijos)
        )
        siguiente = iter(automaticos)
        vmids = [f.vmid if f.vmid is not None else next(siguiente) for f in filas]
        return vmids, saltados, problemas

    def _con_catalogo_fresco(self, definicion: DefinicionLote, inv: Inventario) -> Inventario:
        """Lee el catálogo del servidor (solo GET) si hay filas con origen distinto de disco
        vacío; si no, devuelve ``inv`` intacto sin ninguna lectura nueva (CA-O03.1, INV-O8)."""
        necesidades = necesidades_catalogo(filas_efectivas(definicion), definicion.opciones)
        # Fase A: con pool o etiquetas del usuario se refrescan también pools y política (2 GET).
        opciones = _usa_pool_o_etiquetas(definicion)
        if necesidades.vacias and not opciones:
            return inv
        catalogo = ServicioCatalogo(self._sesion, self._reloj).leer_para(
            inv, necesidades, self._nodos_del_catalogo(definicion, inv), opciones=opciones
        )
        previo = inv.catalogo
        if catalogo.permisos is None and previo is not None and previo.permisos is not None:
            catalogo = replace(catalogo, permisos=previo.permisos)  # se reutiliza la respuesta
        return con_catalogo(inv, catalogo)

    @staticmethod
    def _nodos_del_catalogo(definicion: DefinicionLote, inv: Inventario) -> list[str]:
        """Nodos en línea donde puede caer una MV: los candidatos del destino y los fijos."""
        en_linea = {n.nombre for n in inv.topologia.nodos if n.en_linea}
        if definicion.es_por_filas or definicion.destino.modo == ModoDestino.AUTOMATICO:
            candidatos = set(en_linea)
        else:
            candidatos = en_linea & set(definicion.destino.nodos)
        candidatos |= {f.nodo for f in definicion.filas if f.nodo and f.nodo in en_linea}
        return sorted(candidatos)

    def planificar(
        self,
        definicion: DefinicionLote,
        inv: Inventario,
        *,
        version_forzada: tuple[int, int] | None = None,
        contexto_notas: ContextoNotas | None = None,
    ) -> Plan:
        """Valida el lote, reserva VMIDs y devuelve el plan (V-L01..V-L16, RF-L01..RF-L09).

        ``contexto_notas`` (fase A) fija la fecha, el perfil y el usuario de las notas de origen;
        sin él se usa el del planificador (hora del ``RelojCalendario`` inyectado, versión de la
        app, sin perfil y con el usuario de la sesión). ``id_lote`` ``None`` se completa con el
        id del plan.

        Errores de la definición salen como plan bloqueado SIN consultar al servidor. Un
        fallo de red al reservar VMIDs lanza ``ErrorProxLaunch`` (sin plan parcial).
        """
        version_validacion = (
            version_forzada if version_forzada is not None else self._sesion.capacidades.version
        )
        id_lote = self._generador_id()
        ahora = self._reloj.ahora()
        bloqueo = validar_definicion(definicion, inv, version_validacion)
        if any(p.severidad == Severidad.ERROR and p.regla != "V-L15" for p in bloqueo):
            return construir_plan(
                definicion,
                inv,
                [],
                [],
                id_lote=id_lote,
                ahora=ahora,
                version_validacion=version_validacion,
                vms_visibles=None,
            )

        extra: list[Problema] = []
        if definicion.es_por_filas:
            vmids, saltados, ocupados = self._vmids_por_filas(definicion, inv)
            extra.extend(ocupados)
        else:
            inicio = (
                definicion.vmid_inicial
                if definicion.vmid_inicial is not None
                else inv.vmid_sugerido
            )
            vmids, saltados = self._reservar_automaticos(inicio, definicion.cantidad)

        try:
            visibles: list[VMRemota] | None = self._sesion.cliente.vms_visibles()
        except ErrorProxLaunch:
            visibles = None  # sin el aviso V-L06; no bloquea

        faltan = permisos_faltantes_detalle(self._sesion)  # None si no se pudo verificar
        for privilegio, ruta in faltan or []:
            if privilegio == "VM.Allocate":
                extra.append(
                    Problema(
                        "V-L16",
                        Severidad.ERROR,
                        None,
                        {"privilegio": privilegio, "ruta": ruta},
                    )
                )

        inv_trabajo = self._con_catalogo_fresco(definicion, inv)
        plan = construir_plan(
            definicion,
            inv_trabajo,
            vmids,
            saltados,
            id_lote=id_lote,
            ahora=self._reloj.ahora(),
            version_validacion=version_validacion,
            vms_visibles=visibles,
            problemas_extra=extra,
            contexto_notas=contexto_notas or self._contexto_notas(),
        )
        # Si no se pudieron leer los permisos no se bloquea, pero el plan queda marcado.
        return replace(plan, permisos_verificados=faltan is not None)
