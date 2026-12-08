"""Motor del lote: colas por nodo, pausa, cancelación y reconciliación (RF-L12..L17).

Núcleo sin Qt. ``MotorLote.ejecutar`` es bloqueante: la interfaz lo llama en un hilo de
trabajo y recibe el avance por el ``observador`` (que se invoca desde los hilos del motor).

Invariante crítico (INV-L1): para un mismo elemento del plan ``ServicioCreacion.crear`` se
llama como máximo una vez y el motor jamás reintenta un envío.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from proxlaunch.nucleo.agente.espera import EsperaIp
from proxlaunch.nucleo.agente.modelos import EstadoIp, ResultadoIp
from proxlaunch.nucleo.api.traductor_errores import CODIGOS_DE_RED
from proxlaunch.nucleo.cloudinit.modelos import ModoTarjeta
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.lote.constantes import (
    CONCURRENCIA_ENLAZADO_POR_NODO,
    CONCURRENCIA_PESADA_POR_STORAGE,
    MAX_NODOS_PARALELOS,
    UMBRAL_PAUSA_ERRORES,
)
from proxlaunch.nucleo.lote.cupos import ClaseCarga, CuposEjecucion, clase_de
from proxlaunch.nucleo.lote.libro import Libro
from proxlaunch.nucleo.lote.modelos import (
    ESTADOS_CREADA,
    ESTADOS_DUDOSOS,
    ElementoPlan,
    EntradaLibro,
    EstadoMV,
    MotivoNoEnviada,
    MotivoPausa,
)
from proxlaunch.nucleo.lote.politica_pausa import AJUSTES_SIN_PAUSA, PoliticaPausa
from proxlaunch.nucleo.lote.reconciliacion import reconciliar_incierta
from proxlaunch.nucleo.modelos.inventario import Inventario
from proxlaunch.nucleo.modelos.tarea import Desenlace, Etapa, ResultadoCreacion
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM, OrigenSO
from proxlaunch.nucleo.ocupacion.lectura import leer_reservas
from proxlaunch.nucleo.red.modelos import usa_red_clon
from proxlaunch.nucleo.registro import enmascarar
from proxlaunch.nucleo.reloj import Reloj
from proxlaunch.nucleo.servicios.catalogo import con_catalogo
from proxlaunch.nucleo.servicios.conexion import Sesion
from proxlaunch.nucleo.servicios.creacion import (
    AVISO_ENCENDIDO_FALLIDO,
    AVISO_ENCENDIDO_OMITIDO,
    ServicioCreacion,
)

_log = logging.getLogger("proxlaunch.lote.motor")

Observador = Callable[[EntradaLibro], None]
FabricaCreacion = Callable[[Sesion, Reloj], ServicioCreacion]

_MAX_DETALLE_LOG = 300
# Aviso de una importación fallida tras el POST: pudo quedar un volumen suelto (E-L21, CA-O30.4).
AVISO_DISCOS_SUELTOS = "discos_sueltos_posibles"


def enlazar_espera(libro: Libro, observador: Observador) -> Callable[[int, ResultadoIp], None]:
    """``al_resultado`` listo para ``EsperaIp``: anota el resultado de IP en el libro (con su
    aviso) y avisa al observador del lote. No pasa por la política de pausa (RF-B3.5)."""

    def al_resultado(vmid: int, resultado: ResultadoIp) -> None:
        entrada = libro.registrar_ip(vmid, resultado)
        if entrada is None:
            return
        try:
            observador(entrada)
        except Exception:
            _log.exception("El observador del lote falló (vmid=%s)", vmid)

    return al_resultado


def _ip_fija_net0(cfg: ConfiguracionVM) -> str | None:
    """IP fija (CIDR) de ``net0`` si cloud-init la fijó (ya expandida si iba en serie)."""
    ci = cfg.cloudinit
    if ci is None:
        return None
    tarjeta = ci.tarjeta(0)
    if tarjeta is None or tarjeta.modo != ModoTarjeta.FIJA:
        return None
    return tarjeta.ip


def _avisos_con_encendido(
    cfg: ConfiguracionVM, estado: EstadoMV, avisos: tuple[str, ...]
) -> tuple[str, ...]:
    """Añade ``encendido_omitido`` si se pedía encender y la MV quedó bien sin haberse encendido
    (una comprobación o una reconciliación solo leen: nunca encienden; QA-A-02)."""
    if (
        cfg.encender
        and estado in (EstadoMV.OK, EstadoMV.CON_AVISOS)
        and AVISO_ENCENDIDO_OMITIDO not in avisos
    ):
        return (*avisos, AVISO_ENCENDIDO_OMITIDO)
    return avisos


# Privilegios de las escrituras del MVP 4: un 403 por cualquiera de ellos a mitad del lote es un
# error global y pausa de inmediato (D-20.8, CA-O30.7); el resto de 403 no detiene el lote.
PRIVILEGIOS_DE_ESCRITURA = frozenset(
    {
        "VM.Clone",
        "VM.Config.Disk",
        "VM.Config.CPU",
        "VM.Config.Memory",
        "VM.Config.Options",
        "VM.Config.CDROM",
        "VM.Config.Network",
        "Datastore.AllocateSpace",
        "Datastore.Audit",
        "Datastore.AllocateTemplate",
        "SDN.Use",
        "Mapping.Use",  # fase D: un mapeo PCI/USB prohibido en el POST se repetiría en cada MV
    }
)

_ESTADO_POR_ETAPA: dict[Etapa, EstadoMV] = {
    Etapa.VALIDANDO: EstadoMV.VALIDANDO,
    Etapa.ENVIANDO: EstadoMV.ENVIANDO,
    Etapa.CREANDO: EstadoMV.CREANDO,
    Etapa.COMPROBANDO: EstadoMV.COMPROBANDO,
    Etapa.AJUSTANDO: EstadoMV.AJUSTANDO,
    # Fase A: encender no tiene estado propio en el libro; se muestra como «ajustando» (la MV
    # ya existe y se está terminando de dejar como se pidió).
    Etapa.ENCENDIENDO: EstadoMV.AJUSTANDO,
}
_ESTADO_POR_DESENLACE: dict[Desenlace, EstadoMV] = {
    Desenlace.OK: EstadoMV.OK,
    Desenlace.CON_AVISOS: EstadoMV.CON_AVISOS,
    Desenlace.ERROR: EstadoMV.ERROR,
    Desenlace.PARCIAL: EstadoMV.PARCIAL,
    Desenlace.TIEMPO_AGOTADO: EstadoMV.TIEMPO_AGOTADO,
    Desenlace.CONEXION_PERDIDA: EstadoMV.CONEXION_PERDIDA,
}


class ControlLote:
    """Control compartido entre la interfaz y los hilos del motor (seguro entre hilos).

    - ``cancelar()``: no se envía ninguna MV más; las ya enviadas siguen esperando su
      desenlace (CA-L16.2).
    - ``dejar_de_esperar()``: además deja de esperar las tareas en vuelo (quedan
      ``CONEXION_PERDIDA`` con su UPID). No detiene ninguna tarea en Proxmox.
    - ``pausar``/``reanudar``: pausa del envío; las MVs sin enviar siguen ``PENDIENTE``.
    - ``suspender()``: hace que el motor salga sin cancelar, dejando las MVs sin enviar como
      ``PENDIENTE`` (para continuar después con ``ejecutar_pendientes``, p. ej. con una
      sesión nueva).

    Una operación nueva (comprobar, ejecutar pendientes, deshacer) debe usar un
    ``ControlLote`` nuevo: un control cancelado no se puede rearmar.
    """

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._cancelado = threading.Event()
        self._abandono = threading.Event()
        self._suspendido = False
        self._motivo: MotivoPausa | None = None
        self._error: ErrorProxLaunch | None = None
        self._ignoradas: set[CodigoError] = set()

    @property
    def cancelado(self) -> threading.Event:
        """Se activa con ``cancelar()`` o ``dejar_de_esperar()``."""
        return self._cancelado

    @property
    def evento_abandono(self) -> threading.Event:
        """Evento que se entrega a ``ServicioCreacion``: solo ``dejar_de_esperar()`` lo activa."""
        return self._abandono

    @property
    def suspendido(self) -> bool:
        return self._suspendido

    @property
    def motivo_pausa(self) -> MotivoPausa | None:
        return self._motivo

    @property
    def error_pausa(self) -> ErrorProxLaunch | None:
        return self._error

    @property
    def causas_ignoradas(self) -> frozenset[CodigoError]:
        with self._cond:
            return frozenset(self._ignoradas)

    def cancelar(self) -> None:
        with self._cond:
            self._cancelado.set()
            self._cond.notify_all()

    def dejar_de_esperar(self) -> None:
        with self._cond:
            self._abandono.set()
            self._cancelado.set()
            self._cond.notify_all()

    def suspender(self) -> None:
        with self._cond:
            self._suspendido = True
            self._cond.notify_all()

    def pausar(self, motivo: MotivoPausa, error: ErrorProxLaunch | None = None) -> bool:
        """Pausa el envío. Conserva la primera causa si ya estaba en pausa.

        Devuelve ``True`` si esta llamada provocó la pausa.
        """
        with self._cond:
            if self._motivo is not None or self._cancelado.is_set():
                return False
            self._motivo = motivo
            self._error = error
            return True

    def reanudar(self, ignorar_causa: bool = False) -> None:
        """Reanuda el envío. Con ``ignorar_causa`` no se vuelve a pausar por la misma
        causa (``CodigoError`` del error de la pausa) en este lote (CA-L14.4)."""
        with self._cond:
            if ignorar_causa and self._error is not None:
                self._ignoradas.add(self._error.codigo)
            self._motivo = None
            self._error = None
            self._cond.notify_all()

    def esperar_si_pausado(self, timeout: float | None = None) -> bool:
        """Bloquea mientras el lote esté en pausa (y no cancelado ni suspendido).

        Devuelve ``True`` si ya puede continuar (o se canceló/suspendió: quien llama debe
        mirar ``cancelado``/``suspendido``) y ``False`` si venció ``timeout`` en pausa.
        """
        with self._cond:
            return self._cond.wait_for(
                lambda: self._motivo is None or self._cancelado.is_set() or self._suspendido,
                timeout,
            )


def _respuesta_2xx_sin_upid(error: ErrorProxLaunch | None) -> bool:
    """``True`` si el POST obtuvo una respuesta 2xx inservible (sin UPID válido o no JSON)."""
    if error is None:
        return False
    if error.codigo == CodigoError.UPID_INVALIDO:
        return True
    return error.codigo == CodigoError.DESCONOCIDO and error.params.get(
        "estado_http", ""
    ).startswith("2")


def _es_permiso_de_escritura(error: ErrorProxLaunch) -> bool:
    """``True`` si es un 403 por un privilegio de las escrituras del MVP 4 (VM.Clone, ajustes
    de la MV, lectura/escritura de la fuente): el mismo fallo se repetiría en todo el lote.
    Un 403 de cloud-init o de la contraseña (``params["ajuste"]``) no pausa: la MV queda PARCIAL
    y las demás siguen, aunque en 8.x nombre ``VM.Config.Network`` (arquitectura §0)."""
    return (
        error.codigo == CodigoError.PERMISO_INSUFICIENTE
        and error.params.get("ajuste", "") not in AJUSTES_SIN_PAUSA
        and error.params.get("privilegio", "") in PRIVILEGIOS_DE_ESCRITURA
    )


class _Turno(StrEnum):
    SEGUIR = "seguir"
    CANCELADO = "cancelado"
    PAUSA = "pausa"
    SUSPENDER = "suspender"
    NODO_CAIDO = "nodo_caido"


@dataclass
class _Corrida:
    """Estado de una ejecución del motor."""

    libro: Libro
    inv: Inventario
    observador: Observador
    control: ControlLote
    politica: PoliticaPausa
    cupos: CuposEjecucion
    cerrojo: threading.Lock = field(default_factory=threading.Lock)
    intentados: set[int] = field(default_factory=set)  # vmids para los que se llamó a crear
    espera_ip: EsperaIp | None = None  # fase B: a quién se entrega cada MV encendida (B3)


@dataclass
class _Cola:
    """Elementos por procesar de un nodo (o de todos, en modo secuencial) y el estado de sus
    nodos, compartido entre los carriles que la atienden."""

    pendientes: deque[ElementoPlan]
    cerrojo: threading.Lock = field(default_factory=threading.Lock)
    caidos: set[str] = field(default_factory=set)
    sondeados: set[str] = field(default_factory=set)

    def tomar(self, cupos: CuposEjecucion) -> ElementoPlan | None:
        """Siguiente elemento en el orden del plan; reserva su turno de cupo al sacarlo para
        que el orden de llegada sea el del plan aunque haya varios carriles."""
        with self.cerrojo:
            if not self.pendientes:
                return None
            elemento = self.pendientes.popleft()
            cupos.encolar(elemento)
            return elemento

    def vaciar(self) -> list[ElementoPlan]:
        with self.cerrojo:
            resto = list(self.pendientes)
            self.pendientes.clear()
            return resto

    def esta_caido(self, nodo: str) -> bool:
        with self.cerrojo:
            return nodo in self.caidos

    def marcar_caido(self, nodo: str) -> None:
        with self.cerrojo:
            self.caidos.add(nodo)


class MotorLote:
    """Ejecuta un ``Plan`` con una cola por nodo y como máximo ``max_nodos`` nodos a la vez."""

    def __init__(
        self,
        sesion: Sesion,
        reloj: Reloj,
        *,
        fabrica_creacion: FabricaCreacion = ServicioCreacion,
        max_nodos: int = MAX_NODOS_PARALELOS,
        umbral_pausa: int = UMBRAL_PAUSA_ERRORES,
        concurrencia_enlazado: int = CONCURRENCIA_ENLAZADO_POR_NODO,
        concurrencia_pesada_storage: int = CONCURRENCIA_PESADA_POR_STORAGE,
    ) -> None:
        self._sesion = sesion
        self._reloj = reloj
        self._fabrica = fabrica_creacion
        self._max_nodos = max(1, max_nodos)
        self._umbral = umbral_pausa
        self._concurrencia_enlazado = max(1, concurrencia_enlazado)
        self._concurrencia_pesada = max(1, concurrencia_pesada_storage)

    def _corrida(
        self,
        libro: Libro,
        inv: Inventario,
        observador: Observador,
        control: ControlLote,
        espera_ip: EsperaIp | None = None,
    ) -> _Corrida:
        """Estado de una ejecución: el inventario lleva el catálogo leído al planificar
        (permisos, fuentes, plantillas) para construir las peticiones."""
        if libro.plan.catalogo is not None:
            inv = con_catalogo(inv, libro.plan.catalogo)
        libro.inventario_reservas = inv  # para las reservas de una MV dudosa resuelta más tarde
        cupos = CuposEjecucion(
            inv,
            por_nodo=self._concurrencia_enlazado,
            pesadas_por_storage=self._concurrencia_pesada,
        )
        return _Corrida(
            libro,
            inv,
            observador,
            control,
            PoliticaPausa(self._umbral),
            cupos,
            espera_ip=espera_ip,
        )

    # --- API pública ------------------------------------------------------------------

    def ejecutar(
        self,
        plan: Any,
        inv: Inventario,
        observador: Observador,
        control: ControlLote,
        *,
        libro: Libro | None = None,
        espera_ip: EsperaIp | None = None,
    ) -> Libro:
        """Ejecuta el plan completo y devuelve el libro. Bloqueante.

        Si el lote se pausa, bloquea hasta ``control.reanudar()``, ``cancelar()`` o
        ``suspender()``. Con ``libro`` (creado antes con ``Libro(plan)``, p. ej. por la
        interfaz) se usa ese en vez de crear uno.

        Fase B: con ``espera_ip`` el motor entrega a esa espera cada MV encendida que la pidió
        (``cfg.esperar_ip``) y descarta las demás; al terminar avisa con ``sin_mas_objetivos``.
        La espera corre en otro hilo (``espera_ip.ejecutar()``): el motor nunca la aguarda.
        """
        if libro is None:
            libro = Libro(plan)
        corrida = self._corrida(libro, inv, observador, control, espera_ip)
        try:
            self._correr(corrida, [e.elemento for e in libro.instantanea()])
        finally:
            if espera_ip is not None:
                espera_ip.sin_mas_objetivos()
        return libro

    def ejecutar_pendientes(
        self,
        libro: Libro,
        inv: Inventario,
        observador: Observador,
        control: ControlLote,
        *,
        espera_ip: EsperaIp | None = None,
    ) -> Libro:
        """Envía solo las MVs ``PENDIENTE`` que nunca se intentaron (CA-L17.3).

        Nunca toca una MV ya intentada (INV-L1/INV-L3). Devuelve el mismo libro. ``espera_ip``
        como en ``ejecutar`` (una instancia NUEVA: la anterior ya recibió su aviso final).
        """
        corrida = self._corrida(libro, inv, observador, control, espera_ip)
        try:
            self._correr(corrida, [e.elemento for e in libro.pendientes()])
        finally:
            if espera_ip is not None:
                espera_ip.sin_mas_objetivos()
        return libro

    def comprobar_dudosas(
        self,
        libro: Libro,
        observador: Observador,
        control: ControlLote,
        vmids: frozenset[int] | None = None,
    ) -> None:
        """Comprueba las MVs ``CONEXION_PERDIDA``/``TIEMPO_AGOTADO``. Solo lecturas (CA-L15.7).

        Con UPID usa ``comprobar_ahora``; sin UPID, la reconciliación por existencia. Si se
        indica ``vmids``, solo se comprueban esas (CA-L15.6: «Comprobar ahora» por máquina).
        """
        dudosas = [
            e
            for e in libro.instantanea()
            if e.estado in ESTADOS_DUDOSOS and (vmids is None or e.elemento.vmid in vmids)
        ]
        if not dudosas:
            return
        trabajadores = max(1, min(self._max_nodos, len(dudosas)))
        with ThreadPoolExecutor(max_workers=trabajadores, thread_name_prefix="dudosas") as pool:
            futuros = [
                pool.submit(self._comprobar_una, libro, e, observador, control) for e in dudosas
            ]
        for futuro in futuros:
            if (exc := futuro.exception()) is not None:
                raise exc

    # --- Ejecución --------------------------------------------------------------------

    def _correr(self, c: _Corrida, elementos: list[ElementoPlan]) -> None:
        if not elementos:
            return
        if self._max_nodos == 1:
            # Modo secuencial (CA-L12.3): un solo hilo y el orden global del plan.
            self._carril(c, _Cola(deque(elementos)))
            return
        colas: dict[str, list[ElementoPlan]] = {}
        for elemento in elementos:
            colas.setdefault(elemento.nodo, []).append(elemento)
        trabajadores = max(1, min(self._max_nodos, len(colas)))
        with ThreadPoolExecutor(max_workers=trabajadores, thread_name_prefix="lote") as pool:
            futuros = [pool.submit(self._procesar_nodo, c, cola) for cola in colas.values()]
        for futuro in futuros:
            if (exc := futuro.exception()) is not None:
                raise exc

    def _procesar_nodo(self, c: _Corrida, elementos: list[ElementoPlan]) -> None:
        """Atiende la cola de un nodo con uno o varios carriles.

        Solo hay más de un carril si la cola tiene clones enlazados (operación ligera, hasta
        ``concurrencia_enlazado`` a la vez); los cupos garantizan que disco vacío, ISO,
        importación y clon completo sigan siendo exclusivos por nodo (arquitectura §10).
        """
        cola = _Cola(deque(elementos))
        ligeras = sum(1 for e in elementos if clase_de(e.cfg) == ClaseCarga.LIGERA)
        carriles = max(1, min(self._concurrencia_enlazado, ligeras, len(elementos)))
        if carriles == 1:
            self._carril(c, cola)
            return
        with ThreadPoolExecutor(max_workers=carriles, thread_name_prefix="carril") as pool:
            futuros = [pool.submit(self._carril, c, cola) for _ in range(carriles)]
        for futuro in futuros:
            if (exc := futuro.exception()) is not None:
                raise exc

    def _carril(self, c: _Corrida, cola: _Cola) -> None:
        """Procesa elementos de la cola, en el orden del plan, hasta vaciarla.

        Con ``max_nodos == 1`` la cola mezcla nodos: si uno cae, solo se saltan las MVs de ese nodo.
        Antes de la primera MV de cada nodo, y tras cada fallo dudoso o de conexión en él, se
        sondea el nodo (``GET /nodes/{n}/status``): si no responde (595/596) se vacía su cola
        (CA-L14.5).
        """
        servicio = self._fabrica(self._sesion, self._reloj)
        while (elemento := cola.tomar(c.cupos)) is not None:
            if cola.esta_caido(elemento.nodo):
                c.cupos.descartar(elemento)
                self._no_enviadas(c, [elemento], MotivoNoEnviada.NODO_CAIDO)
                continue
            turno = self._obtener_turno(c, cola, elemento)
            if turno == _Turno.SUSPENDER:
                c.cupos.descartar(elemento)
                return
            if turno == _Turno.NODO_CAIDO:
                c.cupos.descartar(elemento)
                self._no_enviadas(c, [elemento], MotivoNoEnviada.NODO_CAIDO)
                continue
            if turno != _Turno.SEGUIR:
                motivo = (
                    MotivoNoEnviada.CANCELADO
                    if turno == _Turno.CANCELADO
                    else MotivoNoEnviada.PAUSA
                )
                c.cupos.descartar(elemento)
                for resto in [elemento, *cola.vaciar()]:
                    c.cupos.descartar(resto)
                    if cola.esta_caido(resto.nodo):
                        self._no_enviadas(c, [resto], MotivoNoEnviada.NODO_CAIDO)
                    else:
                        self._no_enviadas(c, [resto], motivo)
                return
            try:
                if cola.esta_caido(elemento.nodo):
                    # Cayó mientras esperaba su cupo: no se envía.
                    self._no_enviadas(c, [elemento], MotivoNoEnviada.NODO_CAIDO)
                elif self._procesar_elemento(c, servicio, elemento):
                    # Nodo caído: solo se vacía la cola de este nodo (CA-L14.5).
                    cola.marcar_caido(elemento.nodo)
            finally:
                c.cupos.liberar(elemento)

    def _obtener_turno(self, c: _Corrida, cola: _Cola, elemento: ElementoPlan) -> _Turno:
        """Espera el turno del lote (pausa, cancelación, suspensión), sondea el nodo la primera
        vez y adquiere el cupo del elemento. Devuelve ``SEGUIR`` con el cupo ya adquirido."""
        while True:
            turno = self._esperar_turno(c.control)
            if turno != _Turno.SEGUIR:
                return turno
            if self._nodo_recien_caido(cola, elemento.nodo):
                return _Turno.NODO_CAIDO
            if c.cupos.adquirir(elemento, c.control):
                return _Turno.SEGUIR
            # No hubo cupo porque el lote se canceló, suspendió o pausó mientras esperaba:
            # se vuelve a decidir con el estado del control (sin girar en vacío).
            c.cupos.encolar(elemento)

    def _nodo_recien_caido(self, cola: _Cola, nodo: str) -> bool:
        """Sondea el nodo una sola vez (los demás carriles esperan su resultado)."""
        with cola.cerrojo:
            if nodo in cola.caidos:
                return True
            if nodo in cola.sondeados:
                return False
            cola.sondeados.add(nodo)
            if self._nodo_caido(nodo):
                cola.caidos.add(nodo)
                return True
            return False

    def _nodo_caido(self, nodo: str) -> bool:
        """Sonda barata del nodo: ``True`` solo si responde 595/596 (``NODO_NO_DISPONIBLE``).

        Cualquier otro resultado (incluido un permiso insuficiente en ``/status``) no prueba
        que el nodo esté caído y se sigue adelante.
        """
        try:
            self._sesion.cliente.estado_nodo(nodo)
        except ErrorProxLaunch as e:
            return e.codigo == CodigoError.NODO_NO_DISPONIBLE
        except Exception:
            _log.debug("No se pudo sondear el nodo %s", nodo, exc_info=True)
        return False

    @staticmethod
    def _esperar_turno(control: ControlLote) -> _Turno:
        """Decide si se puede enviar la siguiente MV; espera mientras haya pausa."""
        espero = False
        while True:
            if control.suspendido:
                return _Turno.SUSPENDER
            if control.cancelado.is_set():
                return _Turno.PAUSA if espero else _Turno.CANCELADO
            if control.motivo_pausa is None:
                return _Turno.SEGUIR
            espero = True
            control.esperar_si_pausado(None)

    def _no_enviadas(
        self, c: _Corrida, elementos: list[ElementoPlan], motivo: MotivoNoEnviada
    ) -> None:
        for elemento in elementos:
            entrada = c.libro.marcar_no_enviada(elemento.vmid, motivo, self._reloj.ahora())
            self._emitir(c, entrada)
            self._descartar_espera(c, elemento)

    def _procesar_elemento(self, c: _Corrida, servicio: ServicioCreacion, el: ElementoPlan) -> bool:
        """Crea una MV. Devuelve ``True`` si hay que vaciar la cola del nodo (nodo caído)."""
        bloqueo: list[MotivoNoEnviada] = []

        def puede_enviar() -> bool:
            # Última puerta antes del POST: una cancelación o pausa posterior al inicio de la
            # validación debe impedir el envío (la suspensión no: deja seguir lo ya iniciado).
            if c.control.cancelado.is_set():
                bloqueo.append(MotivoNoEnviada.CANCELADO)
            elif c.control.motivo_pausa is not None:
                bloqueo.append(MotivoNoEnviada.PAUSA)
            return not bloqueo

        libro = c.libro
        with c.cerrojo:
            if el.vmid in c.intentados:
                raise AssertionError(f"INV-L1: segundo intento de crear el VMID {el.vmid}")
            c.intentados.add(el.vmid)
        self._emitir(c, libro.iniciar(el.vmid, self._reloj.ahora()))

        def al_cambiar_etapa(etapa: Etapa) -> None:
            if etapa == Etapa.ENVIANDO:
                # Justo antes del POST: desde aquí la MV nunca se considera "no enviada".
                self._emitir(c, libro.marcar_post_intentado(el.vmid, self._reloj.ahora()))
            estado = _ESTADO_POR_ETAPA.get(etapa)
            if estado is not None:
                self._emitir(c, libro.actualizar_estado(el.vmid, estado))

        def al_enviar(upid: str) -> None:
            self._emitir(c, libro.registrar_upid(el.vmid, upid))

        try:
            # Solo con red personalizada se pasan las MAC originales (el resto, igual que en 0.7.0).
            extra_c: dict[str, Any] = {}
            if usa_red_clon(el.cfg.red_clon):
                extra_c = {
                    "macs_originales": dict(libro.entrada(el.vmid).macs_originales),
                    "al_leer_macs": lambda m: libro.registrar_macs_originales(el.vmid, m),
                }
            resultado = servicio.crear(
                el.cfg,
                c.inv,
                al_cambiar_etapa,
                c.control.evento_abandono,
                al_enviar=al_enviar,
                puede_enviar=puede_enviar,
                **extra_c,
            )
        except AssertionError:
            raise
        except Exception as exc:  # CA-L12.8: un fallo inesperado no aborta el lote
            _log.exception(
                "Fallo inesperado al procesar la MV (lote=%s vmid=%s)", libro.id_lote, el.vmid
            )
            error = ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, type(exc).__name__)
            enviado = libro.entrada(el.vmid).post_intentado
            resultado = ResultadoCreacion(
                Desenlace.CONEXION_PERDIDA if enviado else Desenlace.ERROR,
                el.vmid,
                el.nodo,
                libro.entrada(el.vmid).upid,
                error,
            )
        return self._cerrar(c, servicio, el, resultado, bloqueo[0] if bloqueo else None)

    def _cerrar(
        self,
        c: _Corrida,
        servicio: ServicioCreacion,
        el: ElementoPlan,
        res: ResultadoCreacion,
        motivo_bloqueo: MotivoNoEnviada | None = None,
    ) -> bool:
        """Traduce el ``ResultadoCreacion`` al estado final del libro y evalúa la pausa.

        Devuelve ``True`` si el nodo debe darse por caído (fallo dudoso o de conexión y el
        sondeo del nodo no responde).
        """
        libro = c.libro
        vmid = el.vmid
        if res.upid is not None and not libro.entrada(vmid).post_intentado:
            # Una fábrica ajena puede no avisar de la etapa de envío: hubo POST igualmente.
            self._emitir(c, libro.marcar_post_intentado(vmid, self._reloj.ahora()))
        enviado = libro.entrada(vmid).post_intentado
        upid = res.upid
        error = res.error
        avisos: tuple[str, ...] = tuple(res.avisos)

        if res.desenlace == Desenlace.CANCELADO:
            if upid is None and not enviado:
                motivo = motivo_bloqueo or MotivoNoEnviada.CANCELADO
                self._emitir(c, libro.marcar_no_enviada(vmid, motivo, self._reloj.ahora()))
                self._descartar_espera(c, el)
                return False
            estado = EstadoMV.CONEXION_PERDIDA  # dejó de esperarse una tarea en vuelo
            if upid is None:
                error = ErrorProxLaunch(
                    CodigoError.LOTE_ENVIO_INCIERTO, {"nombre": el.nombre, "vmid": str(vmid)}
                )
        else:
            estado = _ESTADO_POR_DESENLACE[res.desenlace]
            if (
                estado == EstadoMV.ERROR
                and enviado
                and upid is None
                and _respuesta_2xx_sin_upid(error)
            ):
                # Respuesta 2xx sin UPID válido (o sin JSON): el POST llegó y Proxmox pudo crear
                # la MV, así que no es «nada creado» (RF-L15): se trata como envío incierto.
                estado = EstadoMV.CONEXION_PERDIDA
            if estado == EstadoMV.CONEXION_PERDIDA and upid is None:
                if enviado:
                    estado, aviso, error_rec = reconciliar_incierta(
                        servicio,
                        el.cfg,
                        self._reloj,
                        c.control.evento_abandono,
                        id_lote=libro.id_lote,
                        etiquetar=libro.plan.definicion.etiquetar,
                        cliente=self._sesion.cliente,
                    )
                    avisos = _avisos_con_encendido(
                        el.cfg, estado, (*avisos, *((aviso,) if aviso else ()))
                    )
                    if estado == EstadoMV.CONEXION_PERDIDA:
                        error = error_rec
                    elif estado == EstadoMV.OK:
                        error = None
                else:
                    # Falló la red antes del POST: no se envió nada, la MV no se creó.
                    estado = EstadoMV.ERROR

        if (
            el.cfg.origen == OrigenSO.IMPORTAR_DISCO
            and estado in (EstadoMV.ERROR, EstadoMV.PARCIAL)
            and upid is not None
            and not any(a.startswith("ajuste_pendiente") for a in avisos)
        ):
            # La importación falló tras el POST: pudo quedar un volumen suelto (E-L21, CA-O30.4).
            # No se busca ni se borra nada: solo se avisa en el informe.
            avisos = (*avisos, AVISO_DISCOS_SUELTOS)

        entrada = libro.finalizar(
            vmid,
            estado,
            t_fin=self._reloj.ahora(),
            upid=upid,
            error=error,
            log=res.log_tarea,
            avisos=avisos,
            red_final=res.red_final,
        )
        self._registrar(libro, entrada)
        self._emitir(c, entrada)  # el estado de la MV no espera a la lectura de sus reservas
        self._leer_reservas(c, el, entrada)
        self._entregar_a_espera(c, el, entrada)
        self._evaluar_pausa(c, entrada)
        return self._fallo_de_nodo(entrada)

    def _leer_reservas(self, c: _Corrida, el: ElementoPlan, entrada: EntradaLibro) -> None:
        """Lee la config REAL de una MV recién creada con discos en un ZFS sin ``sparse`` y guarda
        sus órdenes de ``refreservation`` en el libro (0.9.1). Una sola lectura, solo de MVs
        creadas en esta ejecución, y nunca rompe el lote."""
        if entrada.estado not in ESTADOS_CREADA:
            return
        self._guardar_reservas(c.libro, c.inv, el)

    def _guardar_reservas(self, libro: Libro, inv: Inventario, el: ElementoPlan) -> None:
        try:
            reservas = leer_reservas(self._sesion.cliente, el.cfg, inv, el.nodo)
        except Exception:  # defensa: leer_reservas ya es tolerante
            _log.exception("Fallo inesperado al leer las reservas ZFS (vmid=%s)", el.vmid)
            return
        if reservas:
            libro.registrar_reservas(el.vmid, reservas)

    @staticmethod
    def _descartar_espera(c: _Corrida, el: ElementoPlan) -> None:
        """La MV no llegó a existir o encenderse: su IP queda ``omitida`` (RF-B3.2)."""
        if c.espera_ip is not None and el.cfg.esperar_ip:
            try:
                c.espera_ip.omitir(el.vmid)
            except Exception:
                _log.exception("Fallo al descartar la espera de IP (vmid=%s)", el.vmid)

    def _entregar_a_espera(self, c: _Corrida, el: ElementoPlan, entrada: EntradaLibro) -> None:
        """Entrega la MV a ``EsperaIp`` si se encendió bien; si no, la descarta (§3.3).

        Solo con ``cfg.esperar_ip`` y una espera conectada: sin eso no se hace nada y la
        secuencia de peticiones es la de 0.6.0 (CA-B3.1.4). Nunca lanza ni espera.
        """
        espera = c.espera_ip
        if espera is None or not el.cfg.esperar_ip:
            return
        encendida = (
            el.cfg.encender
            and entrada.estado in (EstadoMV.OK, EstadoMV.CON_AVISOS)
            and AVISO_ENCENDIDO_FALLIDO not in entrada.avisos
            and AVISO_ENCENDIDO_OMITIDO not in entrada.avisos
        )
        try:
            if encendida:
                espera.anadir(el.vmid, el.nodo, el.cfg.plazo_ip_s, _ip_fija_net0(el.cfg))
            else:
                espera.omitir(el.vmid)
        except Exception:
            _log.exception("Fallo al entregar la MV a la espera de IP (vmid=%s)", el.vmid)

    def _fallo_de_nodo(self, entrada: EntradaLibro) -> bool:
        """``True`` si el nodo de la MV debe darse por caído tras este resultado.

        Solo un fallo dudoso o de red dispara el sondeo del nodo (``GET`` barato): un 595/596
        aislado en una petición no basta. Un 595/596 en el POST sigue siendo un envío incierto de
        la MV (criterio conservador); aquí solo se decide qué pasa con las MVs aún sin enviar.
        """
        error = entrada.error
        dudoso = entrada.estado in ESTADOS_DUDOSOS or (
            error is not None and error.codigo in CODIGOS_DE_RED
        )
        return dudoso and self._nodo_caido(entrada.elemento.nodo)

    def _evaluar_pausa(self, c: _Corrida, entrada: EntradaLibro) -> None:
        """Alimenta la política de pausa y pausa el lote si corresponde (RF-L14, E-L09)."""
        for causa in c.control.causas_ignoradas:
            c.politica.ignorar(causa)
        error = entrada.error
        estado = entrada.estado
        motivo: MotivoPausa | None = None
        if estado in (EstadoMV.OK, EstadoMV.CON_AVISOS):
            motivo = c.politica.registrar(None)
        elif error is not None and error.codigo != CodigoError.NODO_NO_DISPONIBLE:
            motivo = c.politica.registrar(error)
            if (
                motivo is None
                and error.codigo not in c.control.causas_ignoradas
                and _es_permiso_de_escritura(error)
            ):
                motivo = MotivoPausa.ERROR_GLOBAL  # 403 de una escritura del MVP 4 (CA-O30.7)
        if motivo is not None:
            c.control.pausar(motivo, error)
        elif estado == EstadoMV.CONEXION_PERDIDA and entrada.upid is not None:
            # Pérdida sostenida con una tarea en vuelo: no se envía nada más (E-L09).
            c.control.pausar(MotivoPausa.CONEXION, error)

    def _emitir(self, c: _Corrida, entrada: EntradaLibro) -> None:
        """Avisa al observador sin dejar que un fallo suyo afecte al lote."""
        try:
            c.observador(entrada)
        except Exception:
            _log.exception("El observador del lote falló (vmid=%s)", entrada.elemento.vmid)

    @staticmethod
    def _registrar(libro: Libro, entrada: EntradaLibro) -> None:
        """Línea de registro por MV (RF-L20): sin secretos, detalle enmascarado y acotado."""
        error = entrada.error
        _log.info(
            "Lote %s: vmid=%s nodo=%s upid=%s estado=%s codigo=%s detalle=%s",
            libro.id_lote,
            entrada.elemento.vmid,
            entrada.elemento.nodo,
            entrada.upid,
            entrada.estado,
            error.codigo if error else "-",
            enmascarar(error.detalle_tecnico)[:_MAX_DETALLE_LOG] if error else "-",
        )

    # --- Comprobación de dudosas ------------------------------------------------------

    def _comprobar_una(
        self, libro: Libro, entrada: EntradaLibro, observador: Observador, control: ControlLote
    ) -> None:
        elemento = entrada.elemento
        try:
            servicio = self._fabrica(self._sesion, self._reloj)
            if entrada.upid is not None:
                res = servicio.comprobar_ahora(elemento.cfg, entrada.upid)
                estado = _ESTADO_POR_DESENLACE.get(res.desenlace, EstadoMV.CONEXION_PERDIDA)
                terminal = estado not in ESTADOS_DUDOSOS
                nueva = libro.resolver(
                    elemento.vmid,
                    estado,
                    t_fin=self._reloj.ahora() if terminal else None,
                    upid=entrada.upid,
                    error=res.error,
                    log=res.log_tarea,
                    avisos=_avisos_con_encendido(elemento.cfg, estado, tuple(res.avisos)),
                    red_final=res.red_final,
                )
            else:
                estado, aviso, error = reconciliar_incierta(
                    servicio,
                    elemento.cfg,
                    self._reloj,
                    control.cancelado,
                    id_lote=libro.id_lote,
                    etiquetar=libro.plan.definicion.etiquetar,
                    cliente=self._sesion.cliente,
                )
                nueva = libro.resolver(
                    elemento.vmid,
                    estado,
                    t_fin=self._reloj.ahora() if estado not in ESTADOS_DUDOSOS else None,
                    error=error,
                    avisos=_avisos_con_encendido(elemento.cfg, estado, (aviso,) if aviso else ()),
                )
        except Exception:
            _log.exception("Fallo al comprobar la MV dudosa (vmid=%s)", elemento.vmid)
            return
        if (
            entrada.estado in ESTADOS_DUDOSOS
            and nueva.estado in ESTADOS_CREADA
            and libro.inventario_reservas is not None
        ):
            # Una MV dudosa que resulta creada también puede tener discos que reservan espacio.
            self._guardar_reservas(libro, libro.inventario_reservas, elemento)
        if elemento.cfg.esperar_ip and nueva.estado not in ESTADOS_DUDOSOS and nueva.ip is None:
            # QA-B3: la MV se resolvió tarde y nadie la sondeará: su IP queda «omitida», no vacía.
            nueva = libro.registrar_ip(elemento.vmid, ResultadoIp(EstadoIp.OMITIDA)) or nueva
        self._registrar(libro, nueva)
        try:
            observador(nueva)
        except Exception:
            _log.exception("El observador del lote falló (vmid=%s)", elemento.vmid)
