"""Modelos de la ocupación de discos (0.9.1). Solo datos y códigos: sin textos de usuario."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Ocupacion(StrEnum):
    """Cuánto espacio ocupa un disco que crea la aplicación."""

    THIN = "thin"  # ocupa solo lo que se escribe
    RESERVA_TOTAL = "reserva_total"  # reserva todo su tamaño
    DEPENDE = "depende"  # normalmente disperso; depende del sistema de archivos
    DESCONOCIDA = "desconocida"  # no se puede saber
    NO_APLICA = "no_aplica"  # no se crea disco (LUN que ya existe)


# Motivos de una clasificación (``DiscoOcupacion.motivo``); ``""`` = sin nada que añadir.
MOTIVO_SIN_SPARSE = "sin_sparse"
MOTIVO_SPARSE_ILEGIBLE = "sparse_ilegible"
MOTIVO_PREALLOCATION = "preallocation"
MOTIVO_RAW_DISPERSO = "raw_disperso"
MOTIVO_TIPO_DESCONOCIDO = "tipo_desconocido"
MOTIVO_LUN_EXISTENTE = "lun_existente"
MOTIVO_ZFS_REMOTO = "zfs_remoto"
MOTIVO_ENLAZADO = "enlazado"
MOTIVO_PLANTILLA_ILEGIBLE = "plantilla_ilegible"


@dataclass(frozen=True)
class DiscoOcupacion:
    """Un disco que la aplicación crea (o comparte, si es de un clon enlazado) y su ocupación.

    ``clave``: ``scsi0``, ``efidisk0``, ``tpmstate0``, ``cloudinit``, ``importado[i]`` o
    ``clon[<clave de la plantilla>]``. ``tamano_gib`` es ``None`` si no se conoce.
    """

    clave: str
    storage: str
    tamano_gib: float | None
    ocupacion: Ocupacion
    motivo: str
    enlazado: bool = False


@dataclass(frozen=True)
class OcupacionStorage:
    """Resumen por storage de un lote: discos que nacen en él, su suma y su ocupación."""

    storage: str
    discos: int
    gib: float
    ocupacion: Ocupacion
