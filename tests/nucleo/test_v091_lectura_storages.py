# ruff: noqa: E501
"""Lectura de ``sparse``, ``pool`` y ``preallocation`` (0.9.1): RF-T1.1 a RF-T1.4, RF-T6.1, RF-T7.

Derivadas de docs/requisitos/version-0.9.1.md. El cliente y el descubrimiento son los reales; el
servidor es un ``TransporteFalso`` con respuestas sintéticas de ``GET /storage`` (sin red).
"""

from __future__ import annotations

import dataclasses
import logging

import pytest

from proxlaunch.nucleo.constructor_peticion import construir_parametros
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.modelos.inventario import ConfigStorage, Storage
from proxlaunch.nucleo.modelos.vm import Disco, Firmware
from proxlaunch.nucleo.origen.permisos import PRIVILEGIOS_OPCIONALES, ROL_PROXLAUNCH
from proxlaunch.nucleo.servicios.descubrimiento import (
    conservar_config_storages,
    descubrir,
    descubrir_nodo,
)

from .apoyo_api import TransporteFalso, crear_sesion, dato, rutas_inventario
from .apoyo_v091 import cfg, inv_con, st

GIB = 1024**3


def zfs_cfg(id_="local-zfs", **extra):
    base = {"storage": id_, "type": "zfspool", "content": "images,rootdir", "pool": "rpool/data"}
    base.update(extra)
    return base


def nodo_storage(id_: str, tipo: str, content: str = "images", compartido: int = 0) -> dict:
    return {
        "storage": id_, "type": tipo, "content": content, "active": 1, "enabled": 1,
        "shared": compartido, "total": 800 * GIB, "avail": 400 * GIB,
    }  # fmt: skip


def transporte(storages_nodo: list[dict], config: object, nodos: tuple[str, ...] = ("pve1",)):
    """Transporte con un clúster de ``nodos`` que ve ``storages_nodo`` y ``GET /storage`` = config."""
    t = TransporteFalso()
    rutas_inventario(t)
    for n in ("pve1", "pve2", "pve3"):
        t.en("GET", f"/nodes/{n}/storage", storages_nodo)
    t.en("GET", "/storage", config)
    return t


def sesion_de(storages_nodo: list[dict], config: object):
    t = transporte(storages_nodo, config)
    return t, crear_sesion(t)


def sparse_de(inv, id_="local-zfs", nodo="pve1"):
    return next(s for s in inv.storages[nodo] if s.id == id_)


# --- CA-T1.1.1: sparse y pool de un zfspool en todos sus nodos ---------------------------------


def test_ca_t1_1_1_sparse_y_pool_se_leen_en_todos_los_nodos():
    t, ses = sesion_de(
        [nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1, pool="rpool/data")]
    )
    inv = descubrir(ses)
    for nodo in ("pve1", "pve2", "pve3"):
        s = sparse_de(inv, nodo=nodo)
        assert s.sparse is True
        assert s.pool == "rpool/data"


def test_ca_t1_1_1_los_campos_se_emparejan_por_id_y_no_se_mezclan_entre_storages():
    t, ses = sesion_de(
        [nodo_storage("zfs-a", "zfspool"), nodo_storage("zfs-b", "zfspool")],
        [
            zfs_cfg("zfs-a", sparse=1, pool="tank/a"),
            zfs_cfg("zfs-b", sparse=0, pool="tank/b"),
        ],
    )
    inv = descubrir(ses)
    a, b = sparse_de(inv, "zfs-a"), sparse_de(inv, "zfs-b")
    assert (a.sparse, a.pool) == (True, "tank/a")
    assert (b.sparse, b.pool) == (False, "tank/b")


def test_ca_t1_1_1_los_storages_de_la_config_que_la_app_no_conoce_se_ignoran():
    t, ses = sesion_de(
        [nodo_storage("local-zfs", "zfspool")],
        [zfs_cfg(sparse=1), zfs_cfg("fantasma", sparse=1, pool="x/y")],
    )
    inv = descubrir(ses)
    assert [s.id for s in inv.storages["pve1"]] == ["local-zfs"]


# --- CA-T1.1.2: formas de sparse -----------------------------------------------------------------


@pytest.mark.parametrize("valor", [0, "0", False])
def test_ca_t1_1_2_sparse_desactivado_en_todas_sus_formas(valor):
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=valor)])
    assert sparse_de(descubrir(ses)).sparse is False


@pytest.mark.parametrize("valor", [1, "1", True])
def test_ca_t1_1_2_sparse_activado_en_todas_sus_formas(valor):
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=valor)])
    assert sparse_de(descubrir(ses)).sparse is True


def test_ca_t1_1_2_sparse_ausente_en_zfspool_con_lectura_correcta_es_falso():
    """S-T2: ausente = 0 (valor por defecto de Proxmox) si la lectura fue correcta."""
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg()])
    assert sparse_de(descubrir(ses)).sparse is False


def test_ca_t1_1_2_sparse_ausente_en_lvmthin_no_se_inventa():
    t, ses = sesion_de(
        [nodo_storage("local-lvm", "lvmthin")],
        [{"storage": "local-lvm", "type": "lvmthin", "content": "images"}],
    )
    assert sparse_de(descubrir(ses), "local-lvm").sparse is None


# --- CA-T1.1.3: tipos inesperados ---------------------------------------------------------------


@pytest.mark.parametrize("valor", [[1], {"a": 1}, "quizá", "2", 7, 1.5, ""])
def test_ca_t1_1_3_sparse_con_tipo_inesperado_queda_none_sin_excepcion(valor):
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=valor)])
    assert sparse_de(descubrir(ses)).sparse is None  # desconocido, nunca «falso»


@pytest.mark.parametrize("valor", [["rpool"], 5, {"p": 1}, True])
def test_ca_t1_1_3_pool_que_no_es_texto_queda_none(valor):
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1, pool=valor)])
    s = sparse_de(descubrir(ses))
    assert s.pool is None
    assert s.sparse is True  # el otro campo no se pierde


@pytest.mark.parametrize(
    "pool",
    ["rpool/data; rm -rf /", "a b", "$(x)", "../x", "a\nb", "`id`", "x|y", "a&b", "<b>", "'x'"],
)
def test_ca_t6_2_1_un_pool_peligroso_nunca_llega_al_inventario(pool):
    """RF-T6.2: el pool se valida al leerlo; lo que no pasa la lista blanca queda en None."""
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=0, pool=pool)])
    assert sparse_de(descubrir(ses)).pool is None


@pytest.mark.parametrize("pre", ["raro", 3, ["full"], "FULL", ""])
def test_ca_t1_1_3_preallocation_fuera_de_la_lista_queda_none(pre):
    t, ses = sesion_de(
        [nodo_storage("d1", "dir")],
        [{"storage": "d1", "type": "dir", "content": "images", "preallocation": pre}],
    )
    assert sparse_de(descubrir(ses), "d1").preallocation is None


@pytest.mark.parametrize("pre", ["off", "metadata", "falloc", "full"])
def test_ca_t1_1_preallocation_valida_se_conserva(pre):
    t, ses = sesion_de(
        [nodo_storage("d1", "dir")],
        [{"storage": "d1", "type": "dir", "content": "images", "preallocation": pre}],
    )
    assert sparse_de(descubrir(ses), "d1").preallocation == pre


def test_ca_t7_3_1_respuesta_8_4_sin_preallocation_y_con_o_sin_sparse_no_rompe():
    """RF-T7.3: 8.4 puede no traer ``preallocation``; la clasificación sigue la tabla sin errores."""
    from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_storage

    t, ses = sesion_de(
        [nodo_storage("d1", "dir"), nodo_storage("z", "zfspool")],
        [
            {"storage": "d1", "type": "dir", "content": "images"},
            {"storage": "z", "type": "zfspool", "content": "images", "pool": "tank"},
        ],
    )
    inv = descubrir(ses)
    d1, z = sparse_de(inv, "d1"), sparse_de(inv, "z")
    assert z.sparse is False  # ausente con lectura correcta
    assert ocupacion_storage(d1, "qcow2")[0].value in {"thin", "depende"}
    assert ocupacion_storage(z, "raw")[0].value == "reserva_total"


@pytest.mark.parametrize("cuerpo", [None, "texto", 5, {"storage": "x"}, [1, "a", None, []]])
def test_ca_t1_1_3_cuerpo_inesperado_de_get_storage_no_lanza(cuerpo):
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], cuerpo)
    s = sparse_de(descubrir(ses))
    # sin entrada del storage en una lectura correcta: desconocido (None), no «falso»
    assert s.sparse is None


# --- CA-T1.1.4 / RNF-T1: una sola petición nueva -----------------------------------------------


def test_ca_t1_1_4_una_sola_peticion_get_storage_aunque_haya_tres_nodos():
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1)])
    descubrir(ses)
    assert len(t.llamadas_a("GET", "/storage")) == 1


def test_ca_t1_1_4_el_resto_de_la_secuencia_de_peticiones_no_cambia():
    """La única diferencia con 0.9.0 es ``GET /storage`` (RF-T7.2): sin ella, las demás peticiones
    (como multiconjunto) son las mismas que cuando la lectura falla."""
    from collections import Counter

    t1, ses1 = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1)])
    descubrir(ses1)
    t2, ses2 = sesion_de(
        [nodo_storage("local-zfs", "zfspool")],
        ErrorProxLaunch(CodigoError.PERMISO_INSUFICIENTE, {"privilegio": "x", "ruta": "/"}),
    )
    descubrir(ses2)
    c1 = Counter((c.metodo, c.ruta) for c in t1.llamadas)
    c2 = Counter((c.metodo, c.ruta) for c in t2.llamadas)
    assert c1 == c2
    assert c1[("GET", "/storage")] == 1
    assert c1[("GET", "/nodes/pve1/storage")] == 1  # nada se repite por nodo
    assert all(m == "GET" for m, _ in c1)


def test_ca_t1_1_4_get_storage_no_se_pide_con_parametros_ni_cuerpo():
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1)])
    descubrir(ses)
    (llamada,) = t.llamadas_a("GET", "/storage")
    assert not llamada.params and not llamada.datos


def test_rnf_t1_los_nodos_siguen_consultandose_con_el_mismo_tope_de_hilos():
    from proxlaunch.nucleo.servicios import descubrimiento

    assert descubrimiento.MAX_HILOS == 8


def test_ca_t1_1_4_una_conexion_a_un_servidor_individual_tambien_lee_una_vez():
    t = TransporteFalso()
    t.en("GET", "/cluster/status", dato("9.2", "cluster_status_individual.json"))
    t.en("GET", "/nodes", dato("9.2", "nodes_individual.json"))
    t.en("GET", "/cluster/nextid", "101")
    t.en("GET", "/access/permissions", dato("9.2", "permisos_completos.json"))
    t.en("GET", "/nodes/pve1/storage", [nodo_storage("local-zfs", "zfspool")])
    t.en("GET", "/nodes/pve1/network", dato("9.2", "network.json"))
    t.en("GET", "/storage", [zfs_cfg(sparse=0)])
    inv = descubrir(crear_sesion(t))
    assert len(t.llamadas_a("GET", "/storage")) == 1
    assert sparse_de(inv).sparse is False


# --- CA-T1.3.x: la lectura falla --------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [
        ErrorProxLaunch(
            CodigoError.PERMISO_INSUFICIENTE, {"privilegio": "Datastore.Audit", "ruta": "/storage"}
        ),
        ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, "500 interno"),
        ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, "timeout"),
    ],
    ids=["403", "5xx", "tiempo-agotado"],
)
def test_ca_t1_3_1_un_fallo_de_get_storage_no_rompe_la_conexion_y_deja_sparse_none(error):
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], error)
    inv = descubrir(ses)  # no lanza
    assert sparse_de(inv).sparse is None
    assert sparse_de(inv).pool is None
    assert inv.error_config_storages is not None
    assert inv.error_config_storages.codigo == error.codigo
    assert [n.nombre for n in inv.topologia.nodos] == ["pve1", "pve2", "pve3"]


def test_ca_t1_3_1_un_fallo_inesperado_tampoco_rompe_el_descubrimiento():
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], RuntimeError("boom"))
    inv = descubrir(ses)
    assert sparse_de(inv).sparse is None
    assert inv.error_config_storages is not None


def test_ca_t1_3_1_lectura_correcta_no_deja_error_en_el_inventario():
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1)])
    assert descubrir(ses).error_config_storages is None


def test_ca_t1_3_1_el_fallo_afecta_a_todos_los_storages_pero_no_a_los_demas_campos():
    t, ses = sesion_de(
        [nodo_storage("local-zfs", "zfspool"), nodo_storage("local-lvm", "lvmthin")],
        ErrorProxLaunch(CodigoError.PERMISO_INSUFICIENTE, {"privilegio": "x", "ruta": "/"}),
    )
    inv = descubrir(ses)
    assert [s.sparse for s in inv.storages["pve1"]] == [None, None]
    assert [s.id for s in inv.storages["pve1"]] == ["local-zfs", "local-lvm"]
    assert inv.storages["pve1"][1].libre_bytes == 400 * GIB


def test_ca_t1_3_2_zfspool_ausente_de_get_storage_queda_desconocido_no_falso():
    t, ses = sesion_de(
        [nodo_storage("local-zfs", "zfspool"), nodo_storage("otro", "zfspool")],
        [zfs_cfg("otro", sparse=1)],
    )
    inv = descubrir(ses)
    assert sparse_de(inv, "local-zfs").sparse is None
    assert sparse_de(inv, "otro").sparse is True


def test_ca_t1_3_3_con_sparse_none_la_app_no_afirma_thin_ni_grueso():
    from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_storage
    from proxlaunch.nucleo.ocupacion.modelos import Ocupacion

    s = st("z", sparse=None)
    assert ocupacion_storage(s, "raw")[0] == Ocupacion.DESCONOCIDA
    assert s.es_thin is False


def test_rnf_t3_el_fallo_de_lectura_se_registra_sin_datos_del_servidor(caplog):
    secreto = "SENTINELA-datos-del-servidor-77"
    t, ses = sesion_de(
        [nodo_storage("local-zfs", "zfspool")],
        ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, secreto),
    )
    with caplog.at_level(logging.DEBUG):
        descubrir(ses)
    assert secreto not in caplog.text


# --- ConfigStorage y cliente.config_storages -------------------------------------------------


def test_config_storages_devuelve_dataclass_por_id_con_los_cuatro_campos():
    t, ses = sesion_de(
        [nodo_storage("z", "zfs")],
        [{"storage": "z", "type": "zfs", "pool": "tank", "sparse": 1, "portal": "10.0.0.9"}],
    )
    res = ses.cliente.config_storages()
    assert res == {
        "z": ConfigStorage(sparse=True, pool="tank", preallocation=None, portal="10.0.0.9")
    }


@pytest.mark.parametrize("portal", ["10.0.0.9; reboot", "a\nb", "x" * 400, 5, ["10.0.0.9"]])
def test_ca_t6_5_1_portal_del_servidor_no_confiable_se_sanea_o_se_descarta(portal):
    t, ses = sesion_de(
        [nodo_storage("z", "zfs")],
        [{"storage": "z", "type": "zfs", "pool": "tank", "sparse": 0, "portal": portal}],
    )
    res = ses.cliente.config_storages()["z"]
    assert res.portal is None or ("\n" not in res.portal and len(res.portal) <= 255)


def test_config_storages_entradas_que_no_son_diccionario_o_sin_id_se_saltan():
    t, ses = sesion_de(
        [nodo_storage("z", "zfspool")],
        [
            None,
            5,
            "x",
            {"type": "zfspool"},
            {"storage": ""},
            {"storage": 3},
            zfs_cfg("z", sparse=1),
        ],
    )
    assert list(ses.cliente.config_storages()) == ["z"]


# --- CA-T1.2.1: cada lectura del inventario recoge el cambio ---------------------------------


def test_ca_t1_2_1_una_nueva_lectura_recoge_el_cambio_de_sparse_sin_reconectar():
    from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm

    t, ses = sesion_de([nodo_storage("zfs1", "zfspool")], [zfs_cfg("zfs1", sparse=0)])
    inv1 = descubrir(ses)
    c = cfg(Disco("zfs1", 32))
    assert ocupacion_vm(c, inv1)[0].ocupacion.value == "reserva_total"
    t.en("GET", "/storage", [zfs_cfg("zfs1", sparse=1)])  # el administrador activó sparse
    inv2 = descubrir(ses)
    assert sparse_de(inv2, "zfs1").sparse is True
    assert ocupacion_vm(c, inv2)[0].ocupacion.value == "thin"
    assert len(t.llamadas_a("GET", "/storage")) == 2  # una por lectura


# --- Recarga parcial de un nodo: conservar la config -----------------------------------------


def test_conservar_config_storages_traslada_los_cuatro_campos_por_id():
    previos = [st("z", sparse=True, pool="tank/a", preallocation="off", portal="p")]
    nuevos = [st("z"), st("otro")]
    res = conservar_config_storages(nuevos, previos)
    assert (res[0].sparse, res[0].pool, res[0].preallocation, res[0].portal) == (
        True,
        "tank/a",
        "off",
        "p",
    )


def test_conservar_config_storages_un_storage_nuevo_queda_desconocido_none():
    res = conservar_config_storages([st("nuevo")], [st("z", sparse=True)])
    assert res[0].sparse is None


def test_conservar_config_storages_no_cambia_lo_leido_del_nodo():
    previos = [st("z", sparse=False, libre_gib=1)]
    nuevo = st("z", libre_gib=300)
    res = conservar_config_storages([nuevo], previos)[0]
    assert res.libre_bytes == nuevo.libre_bytes
    assert res.sparse is False


def test_conservar_config_storages_con_previos_vacios_devuelve_lo_nuevo_tal_cual():
    nuevos = [st("z", sparse=True)]
    assert conservar_config_storages(nuevos, []) == nuevos


def test_descubrir_nodo_no_pide_get_storage_y_conservar_config_lo_complementa():
    """La recarga de un nodo (``descubrir_nodo``) NO relee la config del clúster (RNF-T1)."""
    t, ses = sesion_de([nodo_storage("local-zfs", "zfspool")], [zfs_cfg(sparse=1)])
    inv = descubrir(ses)
    antes = len(t.llamadas_a("GET", "/storage"))
    recarga = descubrir_nodo(ses, "pve1")
    assert len(t.llamadas_a("GET", "/storage")) == antes
    nuevos = [s for s in recarga[0]] if isinstance(recarga, tuple) else list(recarga)
    nuevos = [s for s in nuevos if isinstance(s, Storage)]
    assert nuevos and all(s.sparse is None for s in nuevos)  # sin conservar, se pierde
    previos = tuple(inv.storages["pve1"])
    assert [s.sparse for s in conservar_config_storages(nuevos, previos)] == [True]


# --- RF-T1.4 / CA-T1.4.1: el cuerpo de creación no cambia ----------------------------------------


@pytest.mark.parametrize("sparse", [True, False, None])
@pytest.mark.parametrize("pool", [None, "rpool/data", "tank"])
def test_ca_t1_4_1_el_cuerpo_de_creacion_no_depende_de_sparse_ni_de_pool(sparse, pool):
    referencia = construir_parametros(
        cfg(Disco("zfs1", 32), firmware=Firmware.OVMF), inv_con(st("zfs1")), (9, 2)
    )
    con = construir_parametros(
        cfg(Disco("zfs1", 32), firmware=Firmware.OVMF),
        inv_con(st("zfs1", sparse=sparse, pool=pool, preallocation="full", portal="x")),
        (9, 2),
    )
    assert con == referencia


def test_ca_t1_4_1_el_cuerpo_incluye_el_disco_y_el_efi_en_zfs_sin_opciones_de_reserva():
    params = construir_parametros(
        cfg(Disco("zfs1", 32), firmware=Firmware.OVMF), inv_con(st("zfs1", sparse=False)), (9, 2)
    )
    assert params["scsi0"].startswith("zfs1:32")
    assert params["efidisk0"].startswith("zfs1:")
    assert not any("sparse" in v or "refreservation" in v for v in params.values())


# --- RF-T6.1: el rol no cambia ---------------------------------------------------------------


def test_ca_t6_1_1_el_rol_sigue_con_14_privilegios_y_sin_datastore_audit():
    assert len(ROL_PROXLAUNCH) == 14
    assert len(set(ROL_PROXLAUNCH)) == 14
    assert "Datastore.Audit" not in ROL_PROXLAUNCH
    assert ROL_PROXLAUNCH[:3] == ("VM.Allocate", "VM.Audit", "VM.Config.Options")


def test_ca_t6_1_1_los_privilegios_opcionales_no_cambian_sin_necesidad_probada():
    """Si [LAB] demostrara que ``GET /storage`` exige Datastore.Audit, sería opcional: aquí se fija
    el estado actual (un cambio debe ir acompañado de su evidencia de laboratorio)."""
    assert tuple(p for p, _ in PRIVILEGIOS_OPCIONALES) == ("VM.PowerMgmt", "Pool.Audit")


def test_storage_es_inmutable_y_replace_conserva_campos_nuevos():
    s = st("z", sparse=True, pool="tank")
    assert dataclasses.replace(s, libre_bytes=1).pool == "tank"
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.sparse = False  # type: ignore[misc]
