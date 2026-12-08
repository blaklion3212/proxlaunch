"""Apoyo de las pruebas de la versión 0.9.1 («discos thin»). Solo datos y dobles: sin aserciones.

Construye storages con ``sparse``/``pool``/``preallocation``, inventarios con ellos, plantillas
del catálogo y configuraciones de MV (individual, importación y clon). Los límites que se simulan
son la red y el servidor; todo lo demás es código real del núcleo.
"""

from __future__ import annotations

from typing import Any

from proxlaunch.nucleo.modelos.catalogo import (
    CatalogoServidor,
    DetallePlantilla,
    DiscoPlantilla,
    Plantilla,
)
from proxlaunch.nucleo.modelos.inventario import Inventario, Storage
from proxlaunch.nucleo.modelos.origen import (
    AjustesClon,
    DetalleClon,
    DetalleImportacion,
    ImagenDisco,
    ModoClon,
    RefPlantilla,
    RefVolumen,
)
from proxlaunch.nucleo.modelos.vm import (
    ConfiguracionVM,
    Disco,
    Firmware,
    InterfazRed,
    OrigenSO,
)

from .apoyo_lote import GIB, inventario, nodo

VOLID_IMAGEN = "local:import/cirros.qcow2"


def st(
    id_: str,
    tipo: str = "zfspool",
    libre_gib: float = 500,
    *,
    sparse: bool | None = None,
    pool: str | None = None,
    preallocation: str | None = None,
    portal: str | None = None,
    compartido: bool = False,
    activo: bool = True,
    contenido: str = "images",
) -> Storage:
    """Storage con los campos de 0.9.1 (``sparse=None`` = no leído)."""
    return Storage(
        id=id_,
        tipo=tipo,
        contenido=frozenset(contenido.split(",")),
        compartido=compartido,
        activo=activo,
        total_bytes=int(libre_gib * 4 * GIB),
        libre_bytes=int(libre_gib * GIB),
        sparse=sparse,
        pool=pool,
        preallocation=preallocation,
        portal=portal,
    )


def inv_con(
    *storages: Storage, nodos: tuple[str, ...] = ("pve1",), catalogo: CatalogoServidor | None = None
) -> Inventario:
    """Inventario con los mismos ``storages`` en cada nodo (más ``storages_todos`` igual)."""
    inv = inventario(tuple(nodo(n) for n in nodos), storages={n: tuple(storages) for n in nodos})
    inv.storages_todos = {n: tuple(storages) for n in nodos}
    if catalogo is not None:
        inv.catalogo = catalogo
    return inv


def cfg(*discos: Disco, nodo_: str = "pve1", vmid: int = 100, **cambios: Any) -> ConfiguracionVM:
    """MV con ``discos`` (por defecto, uno de 32 GiB en ``zfs1``) y una red."""
    base: dict[str, Any] = {
        "vmid": vmid,
        "nombre": f"srv-{vmid}",
        "nodo": nodo_,
        "memoria_mib": 2048,
        "discos": list(discos) or [Disco("zfs1", 32)],
        "redes": [InterfazRed("vmbr0")],
    }
    base.update(cambios)
    return ConfiguracionVM(**base)


def cfg_uefi_tpm(*discos: Disco, **cambios: Any) -> ConfiguracionVM:
    return cfg(*discos, firmware=Firmware.OVMF, tpm=True, **cambios)


def cfg_importar(
    *discos: Disco,
    ampliar_a_gib: int | None = None,
    tamano_virtual_bytes: int | None = 4 * GIB,
    otras: tuple[ImagenDisco, ...] = (),
    **cambios: Any,
) -> ConfiguracionVM:
    det = DetalleImportacion(
        imagen=RefVolumen("cirros.qcow2", VOLID_IMAGEN),
        ampliar_a_gib=ampliar_a_gib,
        tamano_virtual_bytes=tamano_virtual_bytes,
        otras=otras,
    )
    return cfg(*discos, origen=OrigenSO.IMPORTAR_DISCO, detalle_origen=det, **cambios)


def plantilla_catalogo(
    discos: tuple[DiscoPlantilla, ...],
    *,
    vmid: int = 9000,
    nombre: str = "base",
    nodo_: str = "pve1",
) -> Plantilla:
    detalle = DetallePlantilla(
        es_plantilla=True,
        bloqueo=None,
        discos=discos,
        bridges=("vmbr0",),
        sockets=1,
        cores=2,
        tipo_cpu="x86-64-v2-AES",
        memoria_mib=2048,
        etiquetas=frozenset(),
    )
    return Plantilla(vmid, nombre, nodo_, None, 8 * GIB, detalle)


def disco_pl(clave: str, storage: str, gib: int = 8, formato: str | None = "raw") -> DiscoPlantilla:
    return DiscoPlantilla(clave, storage, gib * GIB, formato)


def cfg_clon(
    modo: ModoClon = ModoClon.COMPLETO,
    *,
    storage_destino: str | None = None,
    nombre_plantilla: str = "base",
    **cambios: Any,
) -> ConfiguracionVM:
    det = DetalleClon(
        plantilla=RefPlantilla(nombre_plantilla, None, None),
        modo=modo,
        ajustes=AjustesClon(),
        storage_destino=storage_destino,
        modo_efectivo=modo if modo != ModoClon.AUTOMATICO else None,
    )
    return cfg(origen=OrigenSO.CLONAR_PLANTILLA, detalle_origen=det, **cambios)


def catalogo_con(*plantillas: Plantilla) -> CatalogoServidor:
    return CatalogoServidor(permisos=None, listados=(), plantillas=tuple(plantillas), formatos={})
