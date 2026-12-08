"""Apoyo de las pruebas de interfaz de la versión 0.9.1 («discos thin»). Sin aserciones.

Inventarios del clúster de pruebas con storages ZFS (``sparse`` configurable), validación y
ocupación tal como las calcula la ventana principal, y reservas de ejemplo para el informe.
"""

from __future__ import annotations

import dataclasses
from typing import Any

from proxlaunch.nucleo.capacidades import capacidades_para
from proxlaunch.nucleo.modelos.inventario import Inventario, Storage, Version
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM, Disco, Firmware
from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM
from proxlaunch.nucleo.validacion import validar_vm

from .apoyo import GIB, inventario_cluster
from .apoyo_lote import cfg_simple

CAPS = capacidades_para(Version("9.2", 9, 2, 0), None)


def zfs(
    id_: str = "zfs1",
    *,
    sparse: bool | None = False,
    pool: str | None = "rpool/data",
    tipo: str = "zfspool",
    libre_gib: float = 500,
    portal: str | None = None,
    preallocation: str | None = None,
) -> Storage:
    return Storage(
        id=id_,
        tipo=tipo,
        contenido=frozenset({"images"}),
        compartido=False,
        activo=True,
        total_bytes=int(libre_gib * 2 * GIB),
        libre_bytes=int(libre_gib * GIB),
        sparse=sparse,
        pool=pool,
        portal=portal,
        preallocation=preallocation,
    )


def inv_con_storages(*extra: Storage) -> Inventario:
    """El clúster de ``apoyo.inventario_cluster`` con ``extra`` añadidos a pve1 y pve3."""
    inv = inventario_cluster()
    almacenes = dict(inv.storages)
    for nodo in ("pve1", "pve3"):
        almacenes[nodo] = (*almacenes[nodo], *extra)
    return dataclasses.replace(inv, storages=almacenes)


def cfg_en(storage_id: str, gib: int = 32, **cambios: Any) -> ConfiguracionVM:
    c = cfg_simple(100, "srv", "pve1", gib, **cambios)
    c.discos[0] = Disco(storage_id, gib)
    return c


def cfg_efi(storage_id: str, gib: int = 32) -> ConfiguracionVM:
    return cfg_en(storage_id, gib, firmware=Firmware.OVMF)


def pintar(resumen, cfg: ConfiguracionVM, inv: Inventario, **kw: Any) -> str:
    """Actualiza un ``ResumenVM`` como la ventana: validación y ocupación reales."""
    etiquetas = [f"scsi{i}" for i in range(max(1, len(cfg.discos)))]
    resumen.actualizar(
        cfg,
        etiquetas,
        validar_vm(cfg, inv, CAPS),
        avanzado=True,
        motivo_nodo="",
        bloqueo=None,
        ocupado=False,
        ocupacion=ocupacion_vm(cfg, inv),
        **kw,
    )
    return resumen.texto_html


def reserva(
    vmid: int = 101,
    *,
    storage: str = "local-zfs",
    ordenes: tuple[str, ...] | None = None,
    **kw: Any,
) -> ReservaVM:
    if ordenes is None and not any(
        k in kw for k in ("volumenes_sin_pool", "error_config", "enlazados")
    ):
        ordenes = (
            f"zfs set refreservation=none rpool/data/vm-{vmid}-disk-0",
            f"zfs set refreservation=none rpool/data/vm-{vmid}-disk-1",
        )
    return ReservaVM(vmid, f"web-{vmid}", "pve1", storage, ordenes or (), **kw)
