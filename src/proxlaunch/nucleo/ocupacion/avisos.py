"""Avisos V-T01 y V-T02: ZFS sin ``sparse`` (confirmado o ilegible) donde nace algún disco.

Una entrada por storage (no por disco ni por MV). Compartido por la validación individual y el
planificador del lote: aquí solo se calculan datos; cada llamador los convierte en su ``Problema``.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from proxlaunch.nucleo.lote.presupuesto import _gib_texto, _storage_de
from proxlaunch.nucleo.modelos.inventario import TIPOS_ZFS, Inventario
from proxlaunch.nucleo.ocupacion.modelos import DiscoOcupacion
from proxlaunch.nucleo.ocupacion.ordenes import orden_sparse

CODIGO_SPARSE_FALSO = "V-T01"  # ``sparse`` confirmado como desactivado
CODIGO_SPARSE_ILEGIBLE = "V-T02"  # no se pudo leer ``sparse``


@dataclass(frozen=True)
class AvisoSparse:
    """Datos de un V-T01/V-T02: ``orden`` es ``""`` si el id del storage no es seguro."""

    codigo: str
    storage: str
    discos: int
    gib: float
    orden: str

    @property
    def params(self) -> dict[str, str]:
        """Parámetros del ``Problema``: ``storage``, ``discos``, ``gib`` y ``orden``."""
        return {
            "storage": self.storage,
            "discos": str(self.discos),
            "gib": _gib_texto(round(self.gib, 1)),
            "orden": self.orden,
        }


def avisos_sparse(
    vms: Iterable[tuple[str, Sequence[DiscoOcupacion]]], inv: Inventario
) -> list[AvisoSparse]:
    """V-T01/V-T02 de ``vms`` = ``(nodo, discos de ocupacion_vm)``.

    Cuenta solo los discos que nacen (no los de clones enlazados) en un storage ZFS activo con
    ``sparse`` falso (V-T01) o ilegible (V-T02). Orden: por aparición.
    """
    acum: dict[tuple[str, str], list[float]] = {}
    ordenes: dict[tuple[str, str], str] = {}
    for nodo, discos in vms:
        for d in discos:
            st = _storage_de(inv, nodo, d.storage) if d.storage and not d.enlazado else None
            if st is None or st.tipo not in TIPOS_ZFS or not st.activo or st.sparse is True:
                continue
            codigo = CODIGO_SPARSE_ILEGIBLE if st.sparse is None else CODIGO_SPARSE_FALSO
            clave = (codigo, st.id)
            acc = acum.setdefault(clave, [0.0, 0.0])
            acc[0] += 1
            acc[1] += d.tamano_gib or 0.0
            ordenes[clave] = orden_sparse(st) or ""
    return [
        AvisoSparse(codigo, storage, int(n), gib, ordenes[(codigo, storage)])
        for (codigo, storage), (n, gib) in acum.items()
    ]
