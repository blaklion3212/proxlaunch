"""Lectura de la config de una MV recién creada para componer sus órdenes (0.9.1, DU-3).

Solo LECTURA (``GET …/qemu/{vmid}/config``, ``VM.Audit``): nunca se ejecuta ninguna orden ni se
toca la MV (RF-T6.3). Se llama únicamente para MVs creadas en la ejecución actual (RF-T6.4).
"""

from __future__ import annotations

import logging
from typing import Any

from proxlaunch.nucleo.modelos.inventario import Inventario
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM
from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM, reservas_de_vm, storages_zfs_afectados

_log = logging.getLogger("proxlaunch.ocupacion.lectura")


def storages_con_reserva_posible(cfg: ConfiguracionVM, inv: Inventario) -> tuple[str, ...]:
    """Storages ZFS sin ``sparse`` confirmado donde la MV tiene algún disco propio.

    Los discos de un clon enlazado no cuentan: no reservan espacio (REG-T-2).
    """
    afectados = storages_zfs_afectados(inv, cfg.nodo)
    return tuple(
        dict.fromkeys(
            d.storage for d in ocupacion_vm(cfg, inv) if not d.enlazado and d.storage in afectados
        )
    )


def leer_reservas(
    cliente: Any, cfg: ConfiguracionVM, inv: Inventario, nodo: str | None = None
) -> tuple[ReservaVM, ...]:
    """Reservas de la MV creada ``cfg`` según su config REAL; ``()`` si no tiene discos en un ZFS
    afectado (no se hace ninguna petición). Nunca lanza: una lectura fallida (o una MV que ya no
    existe) da ``ReservaVM(error_config=True)`` y no se inventa ningún nombre de volumen.

    ``cliente`` es el ``ClienteProxmox`` (``config_vm_legible``); ``inv`` el inventario leído justo
    antes de crear (el estado de ``sparse`` en ese momento manda, RF-T4.8).
    """
    ids = storages_con_reserva_posible(cfg, inv)
    if not ids:
        return ()
    destino = nodo or cfg.nodo
    try:
        config = cliente.config_vm_legible(destino, cfg.vmid)
    except Exception as e:  # lectura opcional: nunca rompe el informe
        _log.warning("Sin config de la MV %s para sus órdenes ZFS: %s", cfg.vmid, type(e).__name__)
        config = None
    return reservas_de_vm(cfg.vmid, cfg.nombre, destino, config, inv, storages=ids)
