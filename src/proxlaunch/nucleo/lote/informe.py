"""Informe estructurado del lote (RF-L19). Solo datos y códigos: sin textos de usuario.

La interfaz lo convierte en texto con una única función. Nunca incluye host, IP ni usuario
(CA-L19.3): los ``MetadatosInforme`` solo llevan el nombre del perfil (saneado igual que el
resto) y los UPID, errores y logs se sanean al construir el informe.
"""

from __future__ import annotations

import dataclasses
import ipaddress
import re
from collections.abc import Sequence
from dataclasses import dataclass
from urllib.parse import quote

from proxlaunch.nucleo.agente.modelos import EstadoIp, ResultadoIp
from proxlaunch.nucleo.errores import ErrorProxLaunch
from proxlaunch.nucleo.firewall.modelos import usa_firewall
from proxlaunch.nucleo.libvirt.validacion import conserva_mac
from proxlaunch.nucleo.lote.constantes import LINEAS_LOG_TAREA
from proxlaunch.nucleo.lote.libro import Libro
from proxlaunch.nucleo.lote.modelos import (
    ESTADOS_CREADA,
    ElementoPlan,
    EntradaLibro,
    EstadoMV,
    EstadoRollback,
    InformeLote,
    MetadatosInforme,
    Plan,
    Problema,
    ResultadoRollback,
)
from proxlaunch.nucleo.modelos.origen import DetalleImportacion
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM
from proxlaunch.nucleo.reloj import Reloj
from proxlaunch.nucleo.servicios.creacion import (
    AJUSTE_FIREWALL_OPCIONES,
    AJUSTE_FIREWALL_REGLA,
    AJUSTE_RED,
    AVISO_AJUSTE_PENDIENTE,
    ajustes_planeados,
)
from proxlaunch.nucleo.transferencias.modelos import RegistroTransferencia

_CON_PROBLEMA = frozenset({EstadoMV.CON_AVISOS, EstadoMV.ERROR, EstadoMV.PARCIAL})

# Claves de parámetros de error que identifican al servidor o al usuario (CA-L19.3).
_CLAVES_PROHIBIDAS = frozenset({"host", "ip", "usuario", "user", "servidor", "direccion", "url"})
_RE_IPV4 = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
# usuario@realm con !token opcional; el usuario admite cualquier carácter salvo separadores
# (p. ej. ``john+ci@pve!ci``), para que no queden restos como ``…!ci`` o ``john+…``.
_RE_USUARIO = re.compile(r"""[^\s@:/'"]+@[\w.\-]+(?:![\w.\-]+)?""")
# Candidatos a IPv6 (con corchetes y puerto opcionales); cada uno se valida con ``ipaddress``.
_RE_IPV6 = re.compile(
    r"(?<![\w:.])\[?([0-9A-Fa-f:.]*:[0-9A-Fa-f:.]*(?:%[\w.\-]+)?)\]?(?::\d{1,5}\b)?(?![\w:])"
)
_RE_UPID = re.compile(r"UPID:(?:[^:\s]*:){6}[^:\s]*:")
_OCULTO = "…"


def upid_sin_usuario(upid: str) -> str:
    """UPID sin el campo del usuario (``UPID:nodo:pid:inicio:hora:tipo:id:usuario:``)."""
    partes = upid.split(":")
    if len(partes) >= 8 and partes[0] == "UPID":
        partes[7] = _OCULTO
    return ":".join(partes)


def _ocultar_ipv6(texto: str) -> str:
    def _sustituir(m: re.Match[str]) -> str:
        candidato = m.group(1)
        if not any(c in "0123456789abcdefABCDEF" for c in candidato):
            return m.group(0)  # p. ej. «::» suelto: no es una dirección identificable
        try:
            ipaddress.IPv6Address(candidato)
        except ValueError:
            return m.group(0)
        return _OCULTO

    return _RE_IPV6.sub(_sustituir, texto)


def _sanear_texto(texto: str, ocultar: Sequence[str] = ()) -> str:
    """Quita de un texto libre los UPID completos, los ``usuario@realm[!token]``, los valores de
    ``ocultar`` (host y usuario del perfil, tal cual y codificados como URL, sin distinguir
    mayúsculas: el DNS no las distingue), las IPv6 (validadas, también entre corchetes y con
    puerto) y las IPv4."""
    texto = _RE_UPID.sub(lambda m: upid_sin_usuario(m.group(0)), texto)
    texto = _RE_USUARIO.sub(_OCULTO, texto)
    valores = {v for v in ocultar if v}
    valores |= {quote(v, safe="") for v in valores}
    for valor in sorted(valores, key=len, reverse=True):
        texto = re.sub(re.escape(valor), _OCULTO, texto, flags=re.IGNORECASE)
    texto = _ocultar_ipv6(texto)
    return _RE_IPV4.sub(_OCULTO, texto)


def _nombre_perfil_saneado(nombre: str, ocultar: Sequence[str]) -> str:
    """Nombre del perfil sin host, IP ni usuario; si queda vacío u oculto se usa «—»."""
    limpio = _sanear_texto(nombre, ocultar).strip()
    if not limpio.strip(_OCULTO + " "):
        return "—"
    return limpio


def _sanear_error(
    error: ErrorProxLaunch | None, ocultar: Sequence[str] = ()
) -> ErrorProxLaunch | None:
    """Copia del error sin host, IP ni usuario en sus parámetros ni en el detalle técnico."""
    if error is None:
        return None
    params = {
        k: _sanear_texto(v, ocultar)
        for k, v in error.params.items()
        if k.lower() not in _CLAVES_PROHIBIDAS
    }
    detalle = _sanear_texto(error.detalle_tecnico, ocultar)
    if params == error.params and detalle == error.detalle_tecnico:
        return error  # nada que ocultar: se conserva el mismo objeto
    return ErrorProxLaunch(error.codigo, params, detalle)


def _sin_cloudinit(cfg: ConfiguracionVM) -> ConfiguracionVM:
    """Copia de la configuración sin ningún valor de cloud-init (CA-B7.2.4, RF-B0.8).

    El libro conserva ``cfg.cloudinit`` en memoria (lo necesita «Reintentar ajustes»), pero lo que
    sale de él, el informe, nunca lleva usuario, claves, contraseña ni snippets.
    """
    if cfg.cloudinit is None and cfg.info_cloudinit is None:
        return cfg
    return dataclasses.replace(cfg, cloudinit=None, info_cloudinit=None)


def _ip_saneada(ip: ResultadoIp | None, ocultar: Sequence[str] = ()) -> ResultadoIp | None:
    """Las IPs de las MVs son datos del informe (RD-B5); solo se sanea el error del sondeo, cuyo
    detalle técnico puede traer la dirección del servidor."""
    if ip is None or ip.error is None:
        return ip
    return dataclasses.replace(ip, error=_sanear_error(ip.error, ocultar))


def _saneada(entrada: EntradaLibro, ocultar: Sequence[str] = ()) -> EntradaLibro:
    elemento = entrada.elemento
    cfg = _sin_cloudinit(elemento.cfg)
    return dataclasses.replace(
        entrada,
        elemento=elemento if cfg is elemento.cfg else dataclasses.replace(elemento, cfg=cfg),
        upid=upid_sin_usuario(entrada.upid) if entrada.upid else None,
        error=_sanear_error(entrada.error, ocultar),
        log_tarea=tuple(_sanear_texto(linea, ocultar) for linea in entrada.log_tarea),
        ip=_ip_saneada(entrada.ip, ocultar),
    )


def _rollback_saneado(r: ResultadoRollback, ocultar: Sequence[str] = ()) -> ResultadoRollback:
    return dataclasses.replace(
        r,
        upid=upid_sin_usuario(r.upid) if r.upid else None,
        error=_sanear_error(r.error, ocultar),
    )


def _problema_saneado(p: Problema, ocultar: Sequence[str]) -> Problema:
    """Los parámetros de un problema del plan también pueden traer host o usuario."""
    params = {
        k: _sanear_texto(v, ocultar)
        for k, v in p.params.items()
        if k.lower() not in _CLAVES_PROHIBIDAS
    }
    return p if params == p.params else dataclasses.replace(p, params=params)


def _transferencia_saneada(
    t: RegistroTransferencia, ocultar: Sequence[str] = ()
) -> RegistroTransferencia:
    """Registro de una subida o descarga sin host, IP ni usuario en sus textos (CA-O30.6).

    El modelo ya no tiene URL, ruta local ni checksum (INV-O6); aquí se sanea además el texto
    libre (nombre de archivo y volid) igual que el resto del informe.
    """
    return dataclasses.replace(
        t,
        nombre_archivo=_sanear_texto(t.nombre_archivo, ocultar),
        volid=None if t.volid is None else _sanear_texto(t.volid, ocultar),
    )


def _recortada(entrada: EntradaLibro) -> EntradaLibro:
    """Conserva el log de la tarea (últimas ``LINEAS_LOG_TAREA`` líneas) solo si la MV
    tiene avisos o error."""
    con_problema = (
        entrada.error is not None or bool(entrada.avisos) or entrada.estado in _CON_PROBLEMA
    )
    if not con_problema:
        return dataclasses.replace(entrada, log_tarea=())
    return dataclasses.replace(entrada, log_tarea=entrada.log_tarea[-LINEAS_LOG_TAREA:])


def construir_informe(
    plan: Plan,
    libro: Libro,
    metadatos: MetadatosInforme,
    *,
    rollback: Sequence[ResultadoRollback] = (),
    reloj: Reloj,
    ocultar: Sequence[str] = (),
    transferencias: Sequence[RegistroTransferencia] = (),
) -> InformeLote:
    """Construye el informe a partir del libro (única fuente de verdad, CA-L12.10).

    ``ocultar`` son valores literales (host y usuario del perfil) que se quitan de todo texto
    del informe (parámetros, detalle técnico y log); nunca pasan a ``MetadatosInforme``
    (CA-L19.3).

    ``duraciones_s`` incluye las MVs terminadas (``t_fin - t_inicio``) y, en un informe
    parcial (cierre de la aplicación), las que siguen en curso medidas hasta ``reloj.ahora()``.

    ``transferencias`` son los archivos subidos o descargados en la sesión (RF-O25); el
    informe los lista aparte y dice que no se eliminan al deshacer (CA-O30.3).
    """
    return informe_desde_entradas(
        plan,
        libro.instantanea(),
        metadatos,
        tuple(rollback),
        reloj.ahora(),
        ocultar,
        transferencias,
        libro.reservas(),
    )


def _reservas_vigentes(
    reservas: Sequence[ReservaVM],
    entradas: Sequence[EntradaLibro],
    rollback: Sequence[ResultadoRollback],
) -> tuple[ReservaVM, ...]:
    """Solo las reservas de MVs creadas y NO deshechas: las fallidas o borradas no aparecen."""
    creadas = {e.elemento.vmid for e in entradas if e.estado in ESTADOS_CREADA}
    deshechas = {
        r.vmid
        for r in rollback
        if r.estado in (EstadoRollback.ELIMINADA, EstadoRollback.YA_NO_EXISTIA)
    }
    return tuple(r for r in reservas if r.vmid in creadas and r.vmid not in deshechas)


def informe_desde_entradas(
    plan: Plan,
    entradas_crudas: Sequence[EntradaLibro],
    metadatos: MetadatosInforme,
    rollback: Sequence[ResultadoRollback],
    ahora: float,
    ocultar: Sequence[str] = (),
    transferencias: Sequence[RegistroTransferencia] = (),
    reservas: Sequence[ReservaVM] = (),
) -> InformeLote:
    """Informe a partir de una instantánea (también para el cierre de la aplicación o un fallo
    del motor), con el mismo saneado que ``construir_informe``."""
    metadatos = dataclasses.replace(
        metadatos, nombre_perfil=_nombre_perfil_saneado(metadatos.nombre_perfil, ocultar)
    )
    entradas = tuple(_saneada(_recortada(e), ocultar) for e in entradas_crudas)
    contadores = {estado.value: 0 for estado in EstadoMV}
    for entrada in entradas:
        contadores[entrada.estado.value] += 1
    duraciones: dict[int, float] = {}
    for entrada in entradas:
        if entrada.t_inicio is None:
            continue
        fin = entrada.t_fin if entrada.t_fin is not None else ahora
        duraciones[entrada.elemento.vmid] = max(0.0, fin - entrada.t_inicio)
    return InformeLote(
        metadatos=metadatos,
        id_lote=plan.id_lote,
        es_simulacion=plan.es_simulacion,
        pedidas=len(plan.elementos),
        contadores=contadores,
        entradas=entradas,
        duraciones_s=duraciones,
        plantilla=_sin_cloudinit(plan.definicion.plantilla),  # por filas: solo informativa
        rollback=tuple(_rollback_saneado(r, ocultar) for r in rollback),
        problemas_plan=tuple(_problema_saneado(p, ocultar) for p in plan.problemas),
        permisos_verificados=plan.permisos_verificados,
        por_filas=plan.definicion.es_por_filas,
        transferencias=tuple(_transferencia_saneada(t, ocultar) for t in transferencias),
        reservas=_reservas_vigentes(reservas, entradas, rollback),
    )


@dataclass(frozen=True)
class ResumenIps:
    """Resumen «n con IP / m sin IP / k no aplicable» del informe (RF-B3.6)."""

    con_ip: int
    sin_ip: int
    no_aplicable: int

    @property
    def hay_espera(self) -> bool:
        """``True`` si alguna MV pidió esperar la IP (si no, el informe no muestra el resumen)."""
        return self.con_ip + self.sin_ip > 0


def resumen_ips(entradas: Sequence[EntradaLibro]) -> ResumenIps:
    """Cuenta las MVs por resultado de IP.

    - con IP: hay IP principal (``obtenida`` u ``obtenida_parcial``);
    - no aplicable: no pidió esperar la IP o quedó ``omitida`` (no se encendió);
    - sin IP: pidió esperar y no la hay (agotó el plazo, sin agente, cancelada, pendiente…).
    """
    con_ip = sin_ip = no_aplicable = 0
    for e in entradas:
        ip = e.ip
        if ip is not None and ip.principal:
            con_ip += 1
        elif (ip is None and not e.elemento.cfg.esperar_ip) or (
            ip is not None and ip.estado == EstadoIp.OMITIDA
        ):
            no_aplicable += 1
        else:
            sin_ip += 1
    return ResumenIps(con_ip, sin_ip, no_aplicable)


def ajustes_pendientes_de(entrada: EntradaLibro) -> frozenset[str]:
    """Nombres de ajuste de los avisos ``ajuste_pendiente:*`` de la entrada."""
    prefijo = f"{AVISO_AJUSTE_PENDIENTE}:"
    return frozenset(a.removeprefix(prefijo) for a in entrada.avisos if a.startswith(prefijo))


def ajustes_aplicados(entrada: EntradaLibro) -> tuple[str, ...]:
    """Ajustes de B y C que el plan de la MV pedía y que ya constan aplicados (CA-C0.7.2).

    ``ajustes_planeados(cfg)`` menos los ``ajuste_pendiente:*``, en el orden de aplicación. Solo
    tiene sentido con la MV creada (``post_intentado``); si no se envió nada, es ``()``.
    """
    if not entrada.post_intentado:
        return ()
    pendientes = ajustes_pendientes_de(entrada)
    return tuple(a for a in ajustes_planeados(entrada.elemento.cfg) if a not in pendientes)


def riesgo_firewall_parcial(entrada: EntradaLibro) -> bool:
    """``True`` si la MV quedó ``PARCIAL`` con el firewall a medias (CA-C3.8.5).

    Con ``firewall=1`` ya puesto en las tarjetas pero sin las opciones o la regla aplicadas, la MV
    usa las políticas por defecto de Proxmox y puede quedar sin conexión entrante: la interfaz
    añade el texto de riesgo en llano. También si lo pendiente es la red (el ``firewall=1`` puede
    no estar en todas las tarjetas).
    """
    if entrada.estado != EstadoMV.PARCIAL or not usa_firewall(entrada.elemento.cfg.firewall):
        return False
    return bool(
        ajustes_pendientes_de(entrada)
        & {AJUSTE_RED, AJUSTE_FIREWALL_OPCIONES, AJUSTE_FIREWALL_REGLA}
    )


@dataclass(frozen=True)
class AnunciosFaseD:
    """Lo que la fase D añade al informe y a la simulación, solo cuando vale algo (RF-D0.1).

    Son datos y códigos (sin texto): la interfaz los escribe. Con un lote x86 sin hardware, MAC
    ni imágenes adicionales todo queda vacío y el informe no gana ninguna línea (CA-D0.1.2).
    ``adaptaciones`` son los V-D08 del plan (``params["lista"]`` y ``params["cambios"]``);
    ``hardware`` da, por ``vmid``, ``("pci:<mapeo>", "usb:<mapeo>"…)``; ``mac_conservada`` los
    ``vmid`` con alguna MAC fija; ``imagenes_adicionales`` el número de discos 1.. con imagen.
    """

    nodos_arm: tuple[str, ...] = ()
    adaptaciones: tuple[Problema, ...] = ()
    hardware: tuple[tuple[int, tuple[str, ...]], ...] = ()
    mac_conservada: tuple[int, ...] = ()
    imagenes_adicionales: tuple[tuple[int, int], ...] = ()

    @property
    def experimental(self) -> bool:
        """``True`` si algún nodo es ARM64: sale la etiqueta «experimental» (RF-D2.12)."""
        return bool(self.nodos_arm)

    @property
    def hay(self) -> bool:
        return bool(
            self.nodos_arm
            or self.adaptaciones
            or self.hardware
            or self.mac_conservada
            or self.imagenes_adicionales
        )


def anuncios_fase_d(
    problemas: Sequence[Problema], elementos: Sequence[ElementoPlan]
) -> AnunciosFaseD:
    """Anuncios de la fase D de un plan: nodos ARM64 (los V-D05 del plan, uno por nodo), valores
    adaptados (V-D08), hardware del clúster, MAC conservada e imágenes de discos adicionales."""
    nodos_arm = tuple(
        sorted({p.params["nodo"] for p in problemas if p.regla == "V-D05" and p.params.get("nodo")})
    )
    adaptaciones = tuple(p for p in problemas if p.regla == "V-D08")
    hardware: list[tuple[int, tuple[str, ...]]] = []
    macs: list[int] = []
    imagenes: list[tuple[int, int]] = []
    for e in elementos:
        hw = e.cfg.hardware_cluster
        if hw is not None and not hw.vacio:
            hardware.append(
                (
                    e.vmid,
                    (*(f"pci:{a.mapeo}" for a in hw.pci), *(f"usb:{u.mapeo}" for u in hw.usb)),
                )
            )
        if conserva_mac(e.cfg) and any(r.mac_conservada is not None for r in e.cfg.redes):
            macs.append(e.vmid)
        detalle = e.cfg.detalle_origen
        if isinstance(detalle, DetalleImportacion):
            n = sum(1 for otra in detalle.otras if otra.imagen is not None)
            if n:
                imagenes.append((e.vmid, n))
    return AnunciosFaseD(nodos_arm, adaptaciones, tuple(hardware), tuple(macs), tuple(imagenes))


def anuncios_de_informe(informe: InformeLote) -> AnunciosFaseD:
    """``anuncios_fase_d`` de un informe: sus problemas del plan y los elementos del libro."""
    return anuncios_fase_d(informe.problemas_plan, [e.elemento for e in informe.entradas])
