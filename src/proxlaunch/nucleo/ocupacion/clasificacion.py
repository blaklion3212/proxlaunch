"""Clasificación de la ocupación de los discos que crea la aplicación (0.9.1, DU-2).

Funciones puras. Nunca se afirma «thin» si no se sabe (RF-T3.3): un tipo desconocido, un
``sparse`` ilegible o un ``preallocation`` ilegible dan ``DESCONOCIDA`` o ``DEPENDE``. Es una
clasificación para MOSTRAR; si el espacio se puede sobreasignar lo decide ``Storage.es_thin``.
"""

from __future__ import annotations

from collections.abc import Iterable

from proxlaunch.nucleo.constructor_peticion import _claves_discos
from proxlaunch.nucleo.errores import ErrorProxLaunch
from proxlaunch.nucleo.lote.constantes import TAM_EFIDISK_MIB
from proxlaunch.nucleo.lote.presupuesto import (
    _imagen_adicional,
    _modo_del_clon,
    _plantilla_del_clon,
    _storage_de,
    _tamano_imagen_adicional,
    _tamano_importacion,
    discos_de_clon_completo,
)
from proxlaunch.nucleo.modelos.inventario import TIPOS_ZFS, Inventario, Storage
from proxlaunch.nucleo.modelos.origen import DetalleClon, DetalleImportacion, ModoClon
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM, Firmware, FormatoDisco, OrigenSO
from proxlaunch.nucleo.ocupacion.modelos import (
    MOTIVO_ENLAZADO,
    MOTIVO_LUN_EXISTENTE,
    MOTIVO_PLANTILLA_ILEGIBLE,
    MOTIVO_PREALLOCATION,
    MOTIVO_RAW_DISPERSO,
    MOTIVO_SIN_SPARSE,
    MOTIVO_SPARSE_ILEGIBLE,
    MOTIVO_TIPO_DESCONOCIDO,
    MOTIVO_ZFS_REMOTO,
    DiscoOcupacion,
    Ocupacion,
    OcupacionStorage,
)
from proxlaunch.nucleo.origen.constantes import TAM_TPM_MIB
from proxlaunch.nucleo.validacion import (
    TIPOS_STORAGE_QCOW2,
    formatos_permitidos,
    storage_efi_efectivo,
)

_GIB = 1024**3
_MIB_POR_GIB = 1024.0
_PREALLOCATION_RESERVA = frozenset({"full", "falloc"})
# Orden de «gravedad» para resumir varios discos de un mismo storage.
_PESO = {
    Ocupacion.RESERVA_TOTAL: 4,
    Ocupacion.DESCONOCIDA: 3,
    Ocupacion.DEPENDE: 2,
    Ocupacion.THIN: 1,
    Ocupacion.NO_APLICA: 0,
}


def _de_archivos(st: Storage, formato: str | None) -> tuple[Ocupacion, str]:
    """``dir``/``nfs``/``cifs``/``btrfs``: archivo disperso salvo ``preallocation`` completa."""
    if st.preallocation in _PREALLOCATION_RESERVA:
        return Ocupacion.RESERVA_TOTAL, MOTIVO_PREALLOCATION
    if st.tipo in TIPOS_STORAGE_QCOW2 and formato == "qcow2":
        if st.preallocation is None:
            return Ocupacion.DEPENDE, MOTIVO_PREALLOCATION  # no se pudo leer: no se afirma thin
        return Ocupacion.THIN, ""
    return Ocupacion.DEPENDE, MOTIVO_RAW_DISPERSO


def ocupacion_storage(st: Storage | None, formato: str | None) -> tuple[Ocupacion, str]:
    """Ocupación de un disco nuevo en ``st`` con el formato efectivo (``qcow2``, ``raw`` o
    ``None`` si no se conoce) y su motivo. Tabla de la sección 3 de los requisitos."""
    if st is None:
        return Ocupacion.DESCONOCIDA, MOTIVO_TIPO_DESCONOCIDO
    tipo = st.tipo
    if tipo in ("lvmthin", "rbd"):
        return Ocupacion.THIN, ""
    if tipo == "lvm":
        return Ocupacion.RESERVA_TOTAL, ""
    if tipo in TIPOS_ZFS:
        if st.sparse is True:
            return Ocupacion.THIN, MOTIVO_ZFS_REMOTO if tipo == "zfs" else ""
        if st.sparse is False:
            return Ocupacion.RESERVA_TOTAL, MOTIVO_SIN_SPARSE
        return Ocupacion.DESCONOCIDA, MOTIVO_SPARSE_ILEGIBLE
    if tipo in TIPOS_STORAGE_QCOW2 or tipo == "btrfs":
        return _de_archivos(st, formato)
    if tipo == "iscsi":
        return Ocupacion.NO_APLICA, MOTIVO_LUN_EXISTENTE
    return Ocupacion.DESCONOCIDA, MOTIVO_TIPO_DESCONOCIDO


def _formato_efectivo(st: Storage | None, formato: FormatoDisco) -> str | None:
    """Formato que resultaría: ``qcow2`` por defecto en dir/nfs/cifs (P-06); ``raw`` en el resto."""
    if st is None:
        return None
    if st.tipo in TIPOS_STORAGE_QCOW2:
        if formato == FormatoDisco.AUTO:
            return FormatoDisco.QCOW2.value
        return formato.value if formato in formatos_permitidos(st.tipo) else None
    return FormatoDisco.RAW.value


def _disco(
    inv: Inventario,
    nodo: str,
    clave: str,
    storage: str,
    tamano_gib: float | None,
    formato: str | None,
    *,
    enlazado: bool = False,
) -> DiscoOcupacion:
    st = _storage_de(inv, nodo, storage)
    ocupacion, motivo = ocupacion_storage(st, formato)
    return DiscoOcupacion(
        clave, storage, tamano_gib, ocupacion, MOTIVO_ENLAZADO if enlazado else motivo, enlazado
    )


def _gib_o_none(bytes_: int | None) -> float | None:
    return bytes_ / _GIB if bytes_ else None


def _del_clon(cfg: ConfiguracionVM, inv: Inventario) -> tuple[DiscoOcupacion, ...]:
    """Discos de un clon: el destino y el formato resultante (completo) o los de la plantilla
    con ``enlazado=True`` (enlazado). Plantilla no leída: una entrada ``plantilla_ilegible``."""
    detalle = cfg.detalle_origen
    plantilla = (
        _plantilla_del_clon(detalle, cfg.nodo, inv) if isinstance(detalle, DetalleClon) else None
    )
    if not isinstance(detalle, DetalleClon) or plantilla is None or plantilla.detalle is None:
        destino = detalle.storage_destino if isinstance(detalle, DetalleClon) else None
        return (
            DiscoOcupacion(
                "clon", destino or "", None, Ocupacion.DESCONOCIDA, MOTIVO_PLANTILLA_ILEGIBLE
            ),
        )
    det_pl = plantilla.detalle
    if _modo_del_clon(detalle, plantilla, det_pl, inv) == ModoClon.ENLAZADO:
        return tuple(
            _disco(
                inv,
                cfg.nodo,
                f"clon[{d.clave}]",
                d.storage,
                _gib_o_none(d.tamano_bytes),
                d.formato,
                enlazado=True,
            )
            for d in det_pl.discos
        )
    discos = [
        _disco(
            inv,
            cfg.nodo,
            f"clon[{d.clave}]",
            destino,
            _gib_o_none(tam),
            # El formato de la plantilla solo se conserva si el disco no cambia de storage.
            d.formato if destino == d.storage else None,
        )
        for d, destino, tam in discos_de_clon_completo(cfg, inv)
    ]
    info = cfg.info_cloudinit or det_pl.cloudinit
    if info is not None and info.unidad is True and det_pl.discos:
        # La unidad de cloud-init (CD-ROM, no consta en ``discos``) se copia con el clon.
        origen = next((d.storage for d in det_pl.discos), "")
        discos.append(
            _disco(inv, cfg.nodo, "cloudinit", detalle.storage_destino or origen, None, "raw")
        )
    return tuple(discos)


def ocupacion_vm(cfg: ConfiguracionVM, inv: Inventario) -> tuple[DiscoOcupacion, ...]:
    """Todos los discos que la aplicación crea para ``cfg``, en el orden de la configuración.

    Discos normales, EFI, TPM, importados, y los de un clon completo (storage y formato
    destino) o enlazado (``enlazado=True``). Usa la misma lógica que el presupuesto (mismos
    discos y tamaños) sin alterar sus resultados.
    """
    if cfg.origen == OrigenSO.CLONAR_PLANTILLA:
        return _del_clon(cfg, inv)
    resultado: list[DiscoOcupacion] = []
    discos = cfg.discos if cfg.con_disco else []
    try:
        claves = _claves_discos(cfg, list(discos))
    except ErrorProxLaunch:  # la validación ya lo marca (V-O06); aquí solo se etiqueta
        claves = [f"{d.bus.value}{i}" for i, d in enumerate(discos)]
    importado = (
        cfg.detalle_origen
        if cfg.origen == OrigenSO.IMPORTAR_DISCO
        and isinstance(cfg.detalle_origen, DetalleImportacion)
        else None
    )
    for i, d in enumerate(discos):
        st = _storage_de(inv, cfg.nodo, d.storage)
        formato = _formato_efectivo(st, d.formato)
        tam: float | None = (
            float(d.tamano_gib) if isinstance(d.tamano_gib, int) and d.tamano_gib > 0 else None
        )
        clave = claves[i]
        if importado is not None and i == 0:
            clave = "importado[0]"
            tam = _gib_o_none(_tamano_importacion(cfg, importado, inv)) or tam
        else:
            otra = _imagen_adicional(importado, i) if importado is not None else None
            if otra is not None:
                clave = f"importado[{i}]"
                tam = _gib_o_none(_tamano_imagen_adicional(cfg, otra, inv)) or tam
        resultado.append(_disco(inv, cfg.nodo, clave, d.storage, tam, formato))
    id_efi: str | None = None
    if cfg.firmware == Firmware.OVMF:
        id_efi = storage_efi_efectivo(cfg, inv, discos)
        if id_efi is not None:
            st_efi = _storage_de(inv, cfg.nodo, id_efi)
            resultado.append(
                _disco(
                    inv,
                    cfg.nodo,
                    "efidisk0",
                    id_efi,
                    TAM_EFIDISK_MIB / _MIB_POR_GIB,
                    _formato_efectivo(st_efi, FormatoDisco.AUTO),
                )
            )
    if cfg.tpm:
        id_tpm = id_efi or storage_efi_efectivo(cfg, inv, discos)
        if id_tpm is not None:
            resultado.append(
                _disco(inv, cfg.nodo, "tpmstate0", id_tpm, TAM_TPM_MIB / _MIB_POR_GIB, "raw")
            )
    return tuple(resultado)


def ocupacion_por_storage(
    vms: Iterable[tuple[DiscoOcupacion, ...]],
) -> tuple[OcupacionStorage, ...]:
    """Resumen por storage de los discos que NACEN (no cuenta clones enlazados ni entradas sin
    storage), en el orden de aparición. ``ocupacion`` es la más grave de sus discos."""
    cuenta: dict[str, list[float]] = {}
    clase: dict[str, Ocupacion] = {}
    for discos in vms:
        for d in discos:
            if d.enlazado or not d.storage:
                continue
            acc = cuenta.setdefault(d.storage, [0.0, 0.0])
            acc[0] += 1
            acc[1] += d.tamano_gib or 0.0
            previa = clase.get(d.storage)
            if previa is None or _PESO[d.ocupacion] > _PESO[previa]:
                clase[d.storage] = d.ocupacion
    return tuple(
        OcupacionStorage(storage, int(n), gib, clase[storage])
        for storage, (n, gib) in cuenta.items()
    )
