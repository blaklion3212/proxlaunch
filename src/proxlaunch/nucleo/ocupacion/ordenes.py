"""Órdenes que se muestran al administrador para que los discos sean thin (0.9.1).

La aplicación NUNCA ejecuta estas órdenes (RF-T6.3): solo compone texto para copiar. El id del
storage, el ``pool`` y los nombres de volumen vienen del servidor (texto no confiable): antes de
componer nada pasan por listas blancas estrictas (RF-T6.2). Lo que no pasa no se interpola.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from proxlaunch.nucleo.modelos.inventario import TIPOS_ZFS, Inventario, Storage

# Id de storage de Proxmox (``pve-storage-id``).
_RE_ID_STORAGE = re.compile(r"[A-Za-z][A-Za-z0-9_.-]*")
# Nombre de un conjunto de datos ZFS (con subniveles ``a/b``); sin espacios ni metacaracteres.
_RE_POOL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*(?:/[A-Za-z0-9][A-Za-z0-9_.:-]*)*")
# Volumen de una MV: ``vm-N-disk-M``, ``vm-N-cloudinit``, ``vm-N-state-M``, ``base-N-disk-M``.
# Sin guion final (``vm-1-disk-``): el grupo ``N`` es el VMID del volumen.
_RE_VOLUMEN = re.compile(r"(?:vm|base)-([0-9]+)-(?:disk-[0-9]+|cloudinit|state(?:-[0-9]+)?)")
# Claves de la config de la MV que pueden ser discos creados por la aplicación (nunca ``unusedN``).
_RE_CLAVE_DISCO = re.compile(r"(?:scsi|virtio|sata|ide)[0-9]+|efidisk0|tpmstate0")
_MAX_ID = 255
_MAX_POOL = 255


def id_storage_valido(valor: object) -> bool:
    """¿Es un id de storage con el formato de Proxmox?"""
    return (
        isinstance(valor, str)
        and len(valor) <= _MAX_ID
        and _RE_ID_STORAGE.fullmatch(valor) is not None
    )


def pool_valido(valor: object) -> bool:
    """¿Es un nombre de pool/dataset ZFS seguro para componer una orden? (sin ``..``)"""
    return (
        isinstance(valor, str)
        and len(valor) <= _MAX_POOL
        and ".." not in valor
        and _RE_POOL.fullmatch(valor) is not None
    )


def clave_de_disco_valida(clave: object) -> bool:
    """¿Es la clave de un disco que crea la aplicación (``scsiN``, ``efidisk0``…)?"""
    return isinstance(clave, str) and _RE_CLAVE_DISCO.fullmatch(clave) is not None


def _volumen_en(valor: str) -> str:
    """Parte «volumen» de ``<storage>:<volumen>[,opciones]`` (o de un volumen suelto)."""
    primero = valor.split(",", 1)[0].strip()
    return primero.split(":", 1)[1] if ":" in primero else primero


def storage_de(valor_config: object) -> str | None:
    """Id del storage de ``<storage>:<volumen>[,…]``; ``None`` si no tiene esa forma."""
    if not isinstance(valor_config, str):
        return None
    primero = valor_config.split(",", 1)[0].strip()
    if ":" not in primero:
        return None
    id_storage = primero.split(":", 1)[0]
    return id_storage if id_storage_valido(id_storage) else None


def es_volumen_enlazado(valor_config: object) -> bool:
    """¿Es un volumen de clon enlazado (``base-N-disk-M/vm-V-disk-M``)?"""
    return isinstance(valor_config, str) and "/" in _volumen_en(valor_config)


def volumen_de(valor_config: object) -> str | None:
    """Nombre del volumen de un valor de la config (``local-zfs:vm-103-disk-0,size=32G``).

    Acepta también el volumen solo. En un clon enlazado (``base-N-disk-M/vm-V-disk-M``) devuelve
    la parte posterior a ``/``. ``None`` si no pasa la lista blanca.
    """
    if not isinstance(valor_config, str):
        return None
    volumen = _volumen_en(valor_config).rsplit("/", 1)[-1]
    return volumen if _RE_VOLUMEN.fullmatch(volumen) is not None else None


def vmid_de_volumen(volumen: str) -> int | None:
    """VMID que lleva el nombre de un volumen válido (``vm-103-disk-0`` -> 103); ``None`` si no."""
    m = _RE_VOLUMEN.fullmatch(volumen)
    return int(m.group(1)) if m is not None else None


def orden_sparse(st: Storage) -> str | None:
    """``pvesm set <id> --sparse 1`` para el storage, o ``None`` si el id no es seguro."""
    if not id_storage_valido(st.id):
        return None
    return f"pvesm set {st.id} --sparse 1"


def orden_refreservation(pool: str | None, volumen: str | None) -> str | None:
    """``zfs set refreservation=none <pool>/<volumen>``; ``None`` si falta o no es seguro."""
    if pool is None or volumen is None or not pool_valido(pool):
        return None
    if _RE_VOLUMEN.fullmatch(volumen) is None:
        return None
    return f"zfs set refreservation=none {pool}/{volumen}"


@dataclass(frozen=True)
class ReservaVM:
    """Lo que hay que corregir en UN storage ZFS afectado de una MV creada.

    - ``ordenes``: ``zfs set refreservation=none <pool>/<volumen>`` por cada zvol propio;
    - ``volumenes_sin_pool``: volúmenes cuya orden no se puede componer (falta el ``pool`` o no
      es válido): la interfaz explica cómo averiguarlo y copia la lista;
    - ``enlazados``: sin uso desde 0.9.1: el clon enlazado en ZFS NO reserva espacio (comprobado
      en laboratorio, REG-T-2), así que sus volúmenes no generan ni orden ni bloque;
    - ``volumenes_invalidos``: cuántos discos tienen un nombre de volumen que no pasa la lista
      blanca (o que no es de esta MV): no se compone ninguna orden ni se muestra el valor; la
      interfaz da la explicación genérica (sin orden, con ``zfs list``);
    - ``error_config``: no se pudo leer la config de la MV (nunca se inventan nombres);
    - ``remoto``: ``None`` si el zvol está en el nodo; con ZFS sobre iSCSI, el portal del
      servidor de almacenamiento (``""`` si no consta), donde hay que ejecutar la orden.
    """

    vmid: int
    nombre: str
    nodo: str
    storage: str
    ordenes: tuple[str, ...] = ()
    volumenes_sin_pool: tuple[str, ...] = ()
    enlazados: tuple[str, ...] = ()
    error_config: bool = False
    volumenes_invalidos: int = 0
    remoto: str | None = None


def storages_zfs_afectados(inv: Inventario, nodo: str) -> dict[str, Storage]:
    """Storages ZFS de ``nodo`` sin ``sparse`` confirmado (falso o ilegible), por id."""
    return {
        s.id: s for s in inv.storages.get(nodo, ()) if s.tipo in TIPOS_ZFS and s.sparse is not True
    }


def _remoto_de(st: Storage) -> str | None:
    return (st.portal or "") if st.tipo == "zfs" else None


def reservas_de_vm(
    vmid: int,
    nombre: str,
    nodo: str,
    config: Mapping[str, object] | None,
    inv: Inventario,
    *,
    storages: Iterable[str] = (),
) -> tuple[ReservaVM, ...]:
    """Reservas de una MV creada, a partir de su config REAL (``GET …/qemu/{vmid}/config``).

    Una entrada por storage afectado (ZFS con ``sparse`` falso o ilegible) en el que la config
    tiene discos. Solo se miran ``scsiN|virtioN|sataN|ideN|efidisk0|tpmstate0``, nunca
    ``unusedN``. Con ``config=None`` (lectura fallida) se devuelve ``error_config=True`` por cada
    id de ``storages`` (los que el plan sabía afectados; sin ellos, una sola entrada con ``""``)
    y no se inventa ningún volumen.
    """
    afectados = storages_zfs_afectados(inv, nodo)
    if config is None:
        ids = [i for i in dict.fromkeys(storages) if i in afectados] or [""]
        return tuple(
            ReservaVM(
                vmid,
                nombre,
                nodo,
                i,
                error_config=True,
                remoto=_remoto_de(afectados[i]) if i else None,
            )
            for i in ids
        )
    propios: dict[str, list[str]] = {}
    sin_pool: dict[str, list[str]] = {}
    invalidos: dict[str, int] = {}
    orden_ids: list[str] = []
    for clave, valor in config.items():
        if not clave_de_disco_valida(clave):
            continue
        id_storage = storage_de(valor)
        st = afectados.get(id_storage) if id_storage is not None else None
        if st is None:
            continue
        volumen = volumen_de(valor)
        if volumen is None or vmid_de_volumen(volumen) != vmid:
            # Nombre sospechoso o de otra MV: no se descarta en silencio (REG-T-1) ni se interpola.
            if st.id not in orden_ids:
                orden_ids.append(st.id)
            invalidos[st.id] = invalidos.get(st.id, 0) + 1
            continue
        if es_volumen_enlazado(valor):
            continue  # un clon enlazado no reserva espacio (REG-T-2)
        if st.id not in orden_ids:
            orden_ids.append(st.id)
        orden = orden_refreservation(st.pool, volumen)
        if orden is None:
            sin_pool.setdefault(st.id, []).append(volumen)
        else:
            propios.setdefault(st.id, []).append(orden)
    return tuple(
        ReservaVM(
            vmid,
            nombre,
            nodo,
            i,
            ordenes=tuple(propios.get(i, ())),
            volumenes_sin_pool=tuple(sin_pool.get(i, ())),
            volumenes_invalidos=invalidos.get(i, 0),
            remoto=_remoto_de(afectados[i]),
        )
        for i in orden_ids
    )
