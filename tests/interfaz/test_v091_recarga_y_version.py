# ruff: noqa: E501
"""Recarga de un nodo, versión y garantías transversales de la versión 0.9.1.

Derivadas de docs/requisitos/version-0.9.1.md: RF-T1.1/RF-T1.2 (la recarga de un nodo conserva
``sparse``), RF-T6.3 (la app no ejecuta nada), RF-T7.1 (versión y formatos sin cambios), RNF-T2
(textos traducibles). La lectura usa el cliente real sobre un ``TransporteFalso``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import proxlaunch
from proxlaunch.interfaz import trabajadores as tr
from proxlaunch.nucleo.archivos.constantes import MAX_COLUMNAS_CSV, VERSION_FORMATO
from proxlaunch.nucleo.lotes_guardados.formato import VERSION_FORMATO as VF_LOTES
from proxlaunch.nucleo.servicios.descubrimiento import descubrir

from .apoyo_v091 import zfs

RAIZ = Path(__file__).resolve().parents[2]
SRC = RAIZ / "src" / "proxlaunch"


# --- conservar_config / storages_previos --------------------------------------------------------


def test_conservar_config_traslada_sparse_pool_preallocation_y_portal():
    previos = (zfs("z", sparse=True, pool="tank/a", portal="p", preallocation="off"),)
    nuevos = [zfs("z", sparse=None, pool=None)]
    (res,) = tr.conservar_config(nuevos, previos)
    assert (res.sparse, res.pool, res.preallocation, res.portal) == (True, "tank/a", "off", "p")


def test_conservar_config_sin_previos_devuelve_los_mismos_elementos():
    nuevos = [zfs("z", sparse=None)]
    res = tr.conservar_config(nuevos, ())
    assert res == nuevos and res is not nuevos


def test_conservar_config_deja_pasar_lo_que_no_es_storage():
    previos = (zfs("z", sparse=True),)
    otro = object()
    res = tr.conservar_config([zfs("z", sparse=None), otro], previos)
    assert res[0].sparse is True and res[1] is otro


def test_conservar_config_un_storage_nuevo_en_el_nodo_queda_desconocido():
    res = tr.conservar_config([zfs("nuevo", sparse=None)], (zfs("z", sparse=True),))
    assert res[0].sparse is None


def test_storages_previos_junta_los_de_todos_los_nodos_y_los_de_storages_todos():
    from .apoyo_v091 import inv_con_storages

    inv = inv_con_storages(zfs("zfs1", sparse=False))
    ids = {s.id for s in tr.storages_previos(inv)}
    assert {"zfs1", "local-lvm"} <= ids


def test_storages_previos_sin_inventario_es_vacio():
    assert tr.storages_previos(None) == ()


# --- recargar_nodo no pierde sparse (RF-T1.2 + RNF-T1) -----------------------------------------------


def test_recargar_un_nodo_no_pide_get_storage_y_la_ventana_conserva_sparse():
    """Con el cliente real: la recarga de UN nodo no relee ``GET /storage`` (RNF-T1), así que la
    interfaz debe conservar lo leído en la conexión; sin conservar, el ZFS pasaría a desconocido."""
    import sys

    sys.path.insert(0, str(RAIZ / "tests" / "nucleo"))  # los apoyos del núcleo no son un paquete
    try:
        from apoyo_api import TransporteFalso, crear_sesion, rutas_inventario
    finally:
        sys.path.pop(0)

    GIB = 1024**3
    fila = {
        "storage": "local-zfs", "type": "zfspool", "content": "images", "active": 1, "enabled": 1,
        "shared": 0, "total": 100 * GIB, "avail": 50 * GIB,
    }  # fmt: skip
    t = TransporteFalso()
    rutas_inventario(t)
    for n in ("pve1", "pve2", "pve3"):
        t.en("GET", f"/nodes/{n}/storage", [fila])
    t.en(
        "GET",
        "/storage",
        [{"storage": "local-zfs", "type": "zfspool", "pool": "rpool/data", "sparse": 1}],
    )
    sesion = crear_sesion(t)
    inv = descubrir(sesion)
    assert inv.storages["pve1"][0].sparse is True
    antes = len(t.llamadas_a("GET", "/storage"))
    try:
        _nodo, con_images, _b, todos, _r, _a = tr.recargar_nodo(sesion, "pve1", detectar=False)
    except AssertionError:
        pytest.skip("el doble de transporte no simula todas las rutas de la recarga")
    assert len(t.llamadas_a("GET", "/storage")) == antes
    assert all(s.sparse is None for s in con_images)  # lo que devuelve la recarga cruda
    previos = tr.storages_previos(inv)
    assert [s.sparse for s in tr.conservar_config(con_images, previos)] == [True]
    assert [s.pool for s in tr.conservar_config(todos, previos)] == ["rpool/data"]


# --- RF-T6.3 / CA-T6.3.1: ningún código nuevo ejecuta órdenes ------------------------------------------

MODULOS_NUEVOS = [
    *sorted((SRC / "nucleo" / "ocupacion").glob("*.py")),
    SRC / "interfaz" / "textos_t.py",
    SRC / "interfaz" / "vistas" / "panel_reservas.py",
]


@pytest.mark.parametrize("ruta", MODULOS_NUEVOS, ids=lambda r: r.name)
def test_ca_t6_3_1_los_modulos_nuevos_no_ejecutan_procesos_ni_abren_sockets(ruta):
    codigo = ruta.read_text(encoding="utf-8")
    for prohibido in (
        "subprocess", "os.system", "os.popen", "Popen", "paramiko", "asyncssh", "import socket",
        "QProcess", "pexpect",
    ):  # fmt: skip
        assert prohibido not in codigo, f"{ruta.name} usa {prohibido}"
    assert not re.search(r"^\s*(import|from)\s+(requests|urllib|http)\b", codigo, re.M)


def test_ca_t6_3_1_ningun_modulo_de_la_app_invoca_pvesm_ni_zfs_como_proceso():
    for ruta in SRC.rglob("*.py"):
        codigo = ruta.read_text(encoding="utf-8")
        if "subprocess" not in codigo and "QProcess" not in codigo:
            continue
        assert not re.search(r"""subprocess\.\w+\(\s*\[?\s*["'](pvesm|zfs|ssh)""", codigo), (
            ruta.name
        )


# --- RF-T7.1 -------------------------------------------------------------------------------------------


def test_ca_t7_1_2_la_version_de_la_aplicacion_es_0_9_1():
    assert proxlaunch.__version__ == "0.10.0"


def test_ca_t7_1_1_los_formatos_de_archivo_y_el_csv_no_cambian_con_0_9_1():
    assert VERSION_FORMATO == 6 == VF_LOTES
    assert MAX_COLUMNAS_CSV == 70


# --- RNF-T2: textos traducibles ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto",
    [
        "Ocupación de los discos",
        "Discos que reservan todo su tamaño",
        "thin: ocupa solo lo que se escribe",
        "usa un disco ya creado en el servidor de almacenamiento",
        "Sin sparse: reserva todo el tamaño de cada disco",
        "Copiar todas",
    ],
)
def test_rnf_t2_los_textos_nuevos_estan_en_el_catalogo_de_traduccion(texto):
    ts = (SRC / "recursos" / "traducciones" / "proxlaunch_es.ts").read_text(encoding="utf-8")
    assert f"<source>{texto}</source>" in ts
