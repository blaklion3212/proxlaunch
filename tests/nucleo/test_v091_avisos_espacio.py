"""V-T01 / V-T02 y el efecto de ZFS sin sparse en el espacio (0.9.1): RF-T2.2 a RF-T2.7.

Derivadas de docs/requisitos/version-0.9.1.md: CA-T2.4.x (V-L09/V-L10, compartidos, capacidad
máxima, V-14), CA-T2.5.x (V-T01 en lote e individual), CA-T2.6.x (V-T02), CA-T2.7.1, CA-T2.5.6.
Funciones puras (``construir_plan``, ``validar_vm``); sin red.
"""

from __future__ import annotations

import pytest

from proxlaunch.nucleo.capacidades import capacidades_para
from proxlaunch.nucleo.lote.modelos import (
    COMPARTIDO,
    ClavePresupuesto,
    ModoDestino,
    PoliticaThin,
    Severidad,
)
from proxlaunch.nucleo.lote.planificador import construir_plan
from proxlaunch.nucleo.lote.presupuesto import capacidad_maxima, libre_de_clave
from proxlaunch.nucleo.modelos import Disco, Firmware, Version
from proxlaunch.nucleo.modelos.origen import ModoClon
from proxlaunch.nucleo.ocupacion.avisos import avisos_sparse
from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm
from proxlaunch.nucleo.validacion import Severidad as SevM1
from proxlaunch.nucleo.validacion import validar_vm

from .apoyo_lote import definicion, inventario, nodo, plantilla, storage
from .apoyo_v091 import catalogo_con, cfg, cfg_clon, disco_pl, inv_con, plantilla_catalogo, st

VERSION = (9, 2)
CAPS = capacidades_para(Version("9.2.1", 9, 2, 1), None)


def inv_un_nodo(*storages, nodos=("pve1",)):
    return inventario(
        tuple(nodo(n, 64) for n in nodos), storages={n: tuple(storages) for n in nodos}
    )


def plan(d, inv, **kw):
    n = d.cantidad
    return construir_plan(
        d, inv, list(range(100, 100 + n)), [], id_lote="abcd1234", ahora=0.0,
        version_validacion=VERSION, vms_visibles=None, **kw,
    )  # fmt: skip


def reglas(p, regla):
    return [x for x in p.problemas if x.regla == regla]


def lote(cantidad, gib, storage_id, *, politica=PoliticaThin.CONFIRMAR_CON_TOPE, **cambios):
    pl = plantilla(discos=[Disco(storage_id, gib)], **cambios)
    return definicion(cantidad, plantilla_vm=pl, politica_thin=politica)


# --- CA-T2.4.x: espacio ---------------------------------------------------------------------


def test_ca_t2_4_1_zfs_sin_sparse_que_no_cabe_es_v_l09_error_y_no_v_l10():
    inv = inv_un_nodo(st("zfs1", libre_gib=100, sparse=False, pool="t"))
    p = plan(lote(5, 30, "zfs1"), inv)  # 150 GiB en 100 libres
    assert len(reglas(p, "V-L09")) == 1
    assert reglas(p, "V-L09")[0].severidad == Severidad.ERROR
    assert reglas(p, "V-L10") == []
    assert p.bloqueado


def test_ca_t2_4_2_zfs_con_sparse_que_no_cabe_es_v_l10_confirmable():
    inv = inv_un_nodo(st("zfs1", libre_gib=100, sparse=True, pool="t"))
    p = plan(lote(5, 30, "zfs1"), inv)
    assert reglas(p, "V-L09") == []
    (aviso,) = reglas(p, "V-L10")
    assert aviso.severidad == Severidad.AVISO_CONFIRMABLE
    assert reglas(p, "V-T01") == []


def test_ca_t2_4_3_lote_que_cabe_en_zfs_sin_sparse_no_tiene_v_l09_ni_v_l10_pero_si_v_t01():
    inv = inv_un_nodo(st("zfs1", libre_gib=500, sparse=False, pool="t"))
    p = plan(lote(3, 100, "zfs1"), inv)  # 300 GiB en 500 libres
    assert reglas(p, "V-L09") == [] and reglas(p, "V-L10") == []
    assert len(reglas(p, "V-T01")) == 1
    assert not p.bloqueado


def test_ca_t2_4_1_zfs_con_sparse_ilegible_cuenta_como_grueso_para_el_espacio_p_t1():
    inv = inv_un_nodo(st("zfs1", libre_gib=100, sparse=None))
    p = plan(lote(5, 30, "zfs1"), inv)
    assert len(reglas(p, "V-L09")) == 1  # CA-T2.6.3: grueso
    assert reglas(p, "V-L10") == []
    assert len(reglas(p, "V-T02")) == 1
    assert reglas(p, "V-T01") == []


@pytest.mark.parametrize("sparse", [True, False, None])
def test_ca_t2_4_4_capacidad_maxima_de_zfs_sin_sparse_igual_a_la_de_un_storage_no_thin(sparse):
    zfs = inv_un_nodo(st("datos", libre_gib=100, sparse=sparse))
    ref = inv_un_nodo(storage("datos", "dir", 100))
    d = lote(5, 30, "datos")
    if sparse is True:
        assert capacidad_maxima(d, zfs) == 5  # thin: el aviso confirmable no cuenta como error
    else:
        assert capacidad_maxima(d, zfs) == capacidad_maxima(d, ref) == 3


def test_ca_t2_4_4_el_reparto_entre_nodos_es_el_de_un_storage_no_thin():
    inv_z = inv_un_nodo(st("datos", libre_gib=60, sparse=False), nodos=("pve1", "pve2"))
    inv_d = inv_un_nodo(storage("datos", "dir", 60), nodos=("pve1", "pve2"))
    d = definicion(
        4, plantilla_vm=plantilla(discos=[Disco("datos", 30)]), modo=ModoDestino.AUTOMATICO
    )
    pz, pd = plan(d, inv_z), plan(d, inv_d)
    assert [(e.nodo, e.nombre) for e in pz.elementos] == [(e.nodo, e.nombre) for e in pd.elementos]
    assert len(reglas(pz, "V-L09")) == len(reglas(pd, "V-L09"))


def test_ca_t2_4_5_storage_compartido_con_sparse_distinto_no_es_thin():
    a = st("zc", libre_gib=100, sparse=True, compartido=True)
    b = st("zc", libre_gib=100, sparse=False, compartido=True)
    inv = inventario((nodo("pve1"), nodo("pve2")), storages={"pve1": (a,), "pve2": (b,)})
    libre, thin = libre_de_clave(inv, ClavePresupuesto(COMPARTIDO, "zc"))
    assert thin is False
    assert libre == 100 * 1024**3


def test_ca_t2_4_5_storage_compartido_con_sparse_igual_si_es_thin():
    a = st("zc", libre_gib=100, sparse=True, compartido=True)
    inv = inventario((nodo("pve1"), nodo("pve2")), storages={"pve1": (a,), "pve2": (a,)})
    assert libre_de_clave(inv, ClavePresupuesto(COMPARTIDO, "zc"))[1] is True


def test_ca_t2_4_5_el_orden_de_los_nodos_no_cambia_el_resultado_prudente():
    a = st("zc", sparse=True, compartido=True)
    b = st("zc", sparse=False, compartido=True)
    for p1, p2 in ((a, b), (b, a)):
        inv = inventario((nodo("pve1"), nodo("pve2")), storages={"pve1": (p1,), "pve2": (p2,)})
        assert libre_de_clave(inv, ClavePresupuesto(COMPARTIDO, "zc"))[1] is False


def test_ca_t2_4_5_compartido_con_un_nodo_desconocido_sparse_none_es_prudente():
    a = st("zc", sparse=True, compartido=True)
    b = st("zc", sparse=None, compartido=True)
    inv = inventario((nodo("pve1"), nodo("pve2")), storages={"pve1": (a,), "pve2": (b,)})
    assert libre_de_clave(inv, ClavePresupuesto(COMPARTIDO, "zc"))[1] is False


def test_ca_t2_4_5_un_storage_compartido_se_avisa_una_sola_vez_cl_t1():
    z = st("zc", libre_gib=900, sparse=False, compartido=True, pool="t")
    inv = inventario((nodo("pve1"), nodo("pve2")), storages={"pve1": (z,), "pve2": (z,)})
    d = definicion(4, plantilla_vm=plantilla(discos=[Disco("zc", 10)]), modo=ModoDestino.AUTOMATICO)
    p = plan(d, inv)
    assert len(reglas(p, "V-T01")) == 1


@pytest.mark.parametrize(
    ("tipo", "kw", "esperada_regla"),
    [("zfspool", {"sparse": False}, "V-14"), ("zfspool", {"sparse": None}, "V-14")],
)
def test_ca_t2_4_6_validacion_individual_zfs_sin_sparse_que_no_cabe_es_v14_error(
    tipo, kw, esperada_regla
):
    inv = inv_con(st("zfs1", tipo, libre_gib=10, **kw))
    p = validar_vm(cfg(Disco("zfs1", 30)), inv, CAPS)
    codigos = {(x.codigo, x.severidad) for x in p}
    assert ("V-14", SevM1.ERROR) in codigos
    assert not any(x.codigo == "V-14.thin" for x in p)


def test_ca_t2_4_6_validacion_individual_zfs_con_sparse_es_v14_thin_aviso():
    inv = inv_con(st("zfs1", libre_gib=10, sparse=True))
    p = validar_vm(cfg(Disco("zfs1", 30)), inv, CAPS)
    assert any(x.codigo == "V-14.thin" and x.severidad == SevM1.AVISO for x in p)
    assert not any(x.codigo == "V-14" for x in p)


def test_ca_t2_3_1_zfs_ya_no_es_thin_solo_por_su_tipo_en_el_inventario_de_0_9_0():
    """El inventario sin ``sparse`` leído (None) deja de tratar zfspool como thin (RF-T2.3)."""
    inv = inv_con(st("zfs1", libre_gib=10))  # sparse=None, como en 0.9.0
    p = validar_vm(cfg(Disco("zfs1", 30)), inv, CAPS)
    assert any(x.codigo == "V-14" for x in p)


# --- CA-T2.5.x: V-T01 en el lote -----------------------------------------------------------------


def test_ca_t2_5_1_tres_mvs_de_32_gib_con_efi_una_entrada_con_seis_discos_y_la_orden():
    inv = inv_un_nodo(st("local-zfs", sparse=False, pool="rpool/data"))
    d = lote(3, 32, "local-zfs", firmware=Firmware.OVMF)
    p = plan(d, inv)
    (v,) = reglas(p, "V-T01")
    assert v.severidad == Severidad.AVISO_CONFIRMABLE
    assert v.params["storage"] == "local-zfs"
    assert v.params["discos"] == "6"
    assert v.params["orden"] == "pvesm set local-zfs --sparse 1"
    assert float(v.params["gib"]) == pytest.approx(96, abs=1)
    assert p.requiere_confirmacion_sparse is True
    assert p.requiere_confirmacion_thin is False  # casilla propia, distinta de la thin
    assert not p.bloqueado  # no bloquea: se confirma


def test_ca_t2_5_3_con_sparse_true_no_hay_v_t01_ni_confirmacion():
    inv = inv_un_nodo(st("local-zfs", sparse=True, pool="t"))
    p = plan(lote(3, 32, "local-zfs"), inv)
    assert reglas(p, "V-T01") == [] and reglas(p, "V-T02") == []
    assert p.requiere_confirmacion_sparse is False


def test_ca_t2_5_4_clon_enlazado_puro_en_zfs_sin_sparse_no_emite_v_t01():
    pl = plantilla_catalogo((disco_pl("scsi0", "zfs1", 8),))
    inv = inv_con(st("zfs1", sparse=False, pool="t"), catalogo=catalogo_con(pl))
    a = avisos_sparse([("pve1", ocupacion_vm(cfg_clon(ModoClon.ENLAZADO), inv))], inv)
    assert a == []


def test_ca_t2_5_4_clon_completo_en_zfs_sin_sparse_si_emite_v_t01_por_sus_discos():
    pl = plantilla_catalogo((disco_pl("scsi0", "zfs1", 8), disco_pl("scsi1", "zfs1", 4)))
    inv = inv_con(st("zfs1", sparse=False, pool="t"), catalogo=catalogo_con(pl))
    (a,) = avisos_sparse([("pve1", ocupacion_vm(cfg_clon(ModoClon.COMPLETO), inv))], inv)
    assert (a.codigo, a.storage, a.discos) == ("V-T01", "zfs1", 2)
    assert a.gib == pytest.approx(12)


def test_ca_t2_5_4_lote_vacio_no_emite_nada():
    inv = inv_con(st("zfs1", sparse=False))
    assert avisos_sparse([], inv) == []


def test_cl_t12_mv_sin_disco_no_emite_v_t01():
    inv = inv_con(st("zfs1", sparse=False))
    assert (
        avisos_sparse([("pve1", ocupacion_vm(cfg(Disco("zfs1", 8), con_disco=False), inv))], inv)
        == []
    )


@pytest.mark.parametrize("id_", ["datos-zfs", "Local_ZFS", "zfs.fast"])
def test_ca_t2_5_5_el_id_del_texto_y_de_la_orden_es_exactamente_el_del_inventario(id_):
    inv = inv_un_nodo(st(id_, sparse=False, pool="t"))
    p = plan(lote(2, 10, id_), inv)
    (v,) = reglas(p, "V-T01")
    assert v.params["storage"] == id_
    assert v.params["orden"] == f"pvesm set {id_} --sparse 1"


def test_ca_t2_5_5_un_id_no_valido_da_aviso_sin_orden_ejecutable():
    inv = inv_con(st("a;b", sparse=False, pool="t"))
    (a,) = avisos_sparse([("pve1", ocupacion_vm(cfg(Disco("a;b", 8)), inv))], inv)
    assert a.codigo == "V-T01" and a.orden == ""
    assert "pvesm" not in str(a.params)


def test_ca_t2_5_6_v_t01_aparece_en_la_simulacion_y_en_el_plan_como_los_demas_avisos():
    inv = inv_un_nodo(st("zfs1", sparse=False, pool="t"))
    p = plan(lote(2, 10, "zfs1"), inv)
    assert any(x.regla == "V-T01" for x in p.problemas)
    # el plan exportado conserva el problema con su severidad confirmable
    (v,) = reglas(p, "V-T01")
    assert v.campo == "discos" and v.severidad == Severidad.AVISO_CONFIRMABLE


def test_cl_t3_v_t01_se_emite_una_vez_por_storage_con_dos_zfs():
    inv = inv_un_nodo(
        st("za", sparse=False, pool="a"), st("zb", sparse=False, pool="b"), st("ok", sparse=True)
    )
    pl = plantilla(discos=[Disco("za", 5), Disco("zb", 6), Disco("ok", 7)])
    p = plan(definicion(2, plantilla_vm=pl), inv)
    ids = sorted(x.params["storage"] for x in reglas(p, "V-T01"))
    assert ids == ["za", "zb"]


def test_cl_t4_v_t01_solo_nombra_el_storage_afectado_cuando_la_mv_mezcla():
    inv = inv_un_nodo(st("zfs1", sparse=False, pool="t"), storage("thin", "lvmthin", 500))
    pl = plantilla(discos=[Disco("thin", 10), Disco("zfs1", 20)])
    p = plan(definicion(1, plantilla_vm=pl), inv)
    (v,) = reglas(p, "V-T01")
    assert v.params["storage"] == "zfs1" and v.params["discos"] == "1"


def test_cl_t9_v_t01_se_emite_aunque_falte_el_pool():
    inv = inv_un_nodo(st("zfs1", sparse=False, pool=None))
    assert len(reglas(plan(lote(2, 10, "zfs1"), inv), "V-T01")) == 1


def test_cl_t10_storage_inactivo_no_emite_v_t01():
    inv = inv_con(st("zfs1", sparse=False, activo=False))
    assert avisos_sparse([("pve1", ocupacion_vm(cfg(Disco("zfs1", 8)), inv))], inv) == []


# --- CA-T2.6.x: V-T02 ---------------------------------------------------------------------------


def test_ca_t2_6_1_sparse_none_emite_v_t02_cuenta_como_grueso_y_no_hay_v_t01():
    inv = inv_un_nodo(st("zfs1", libre_gib=500, sparse=None, pool="t"))
    p = plan(lote(2, 10, "zfs1"), inv)
    (v,) = reglas(p, "V-T02")
    assert v.severidad == Severidad.AVISO_CONFIRMABLE
    assert v.params["orden"] == "pvesm set zfs1 --sparse 1"
    assert reglas(p, "V-T01") == []
    assert p.requiere_confirmacion_sparse is True


def test_ca_t2_6_1_la_validacion_individual_distingue_v_t01_de_v_t02():
    t01 = validar_vm(cfg(Disco("zfs1", 8)), inv_con(st("zfs1", sparse=False)), CAPS)
    t02 = validar_vm(cfg(Disco("zfs1", 8)), inv_con(st("zfs1", sparse=None)), CAPS)
    assert [x.codigo for x in t01 if x.codigo.startswith("V-T")] == ["V-T01"]
    assert [x.codigo for x in t02 if x.codigo.startswith("V-T")] == ["V-T02"]


# --- CA-T2.5.x individual (P-T3) ------------------------------------------------------------------


def test_ca_t2_5_individual_v_t01_es_aviso_confirmable_con_params():
    inv = inv_con(st("local-zfs", sparse=False, pool="rpool/data"))
    p = validar_vm(cfg(Disco("local-zfs", 32), firmware=Firmware.OVMF), inv, CAPS)
    (v,) = [x for x in p if x.codigo == "V-T01"]
    assert v.severidad == SevM1.AVISO_CONFIRMABLE
    assert v.params["storage"] == "local-zfs" and v.params["discos"] == "2"
    assert v.params["orden"] == "pvesm set local-zfs --sparse 1"
    assert not any(x.severidad == SevM1.ERROR for x in p)


def test_ca_t2_5_3_individual_con_sparse_no_hay_aviso():
    inv = inv_con(st("zfs1", sparse=True))
    assert not any(
        x.codigo in ("V-T01", "V-T02") for x in validar_vm(cfg(Disco("zfs1", 8)), inv, CAPS)
    )


# --- CA-T2.7.1: otros tipos no emiten ------------------------------------------------------------


@pytest.mark.parametrize(
    "tipo", ["lvmthin", "rbd", "lvm", "dir", "nfs", "cifs", "btrfs", "iscsi", "cephfs", ""]
)
def test_ca_t2_7_1_ningun_otro_tipo_emite_v_t01_ni_v_t02(tipo):
    inv = inv_un_nodo(st("s1", tipo, sparse=False if tipo else None, preallocation="full"))
    p = plan(lote(2, 10, "s1"), inv)
    assert reglas(p, "V-T01") == [] and reglas(p, "V-T02") == []
    assert p.requiere_confirmacion_sparse is False
    v = validar_vm(cfg(Disco("s1", 10)), inv_con(st("s1", tipo, sparse=False)), CAPS)
    assert not any(x.codigo in ("V-T01", "V-T02") for x in v)


def test_ca_t2_7_1_zfs_sobre_iscsi_tambien_emite_porque_comparte_logica_con_zfspool():
    inv = inv_un_nodo(st("san", "zfs", sparse=False, pool="t", portal="10.0.0.9"))
    assert len(reglas(plan(lote(2, 10, "san"), inv), "V-T01")) == 1


def test_el_aviso_de_confirmacion_thin_no_se_confunde_con_el_de_sparse():
    """Un plan con V-L10 (thin) y V-T01 distintos pide cada casilla por separado."""
    inv = inv_un_nodo(st("zfs1", libre_gib=100, sparse=True, pool="t"), st("zfs2", sparse=False))
    pl = plantilla(discos=[Disco("zfs1", 30), Disco("zfs2", 1)])
    p = plan(definicion(5, plantilla_vm=pl), inv)
    assert p.requiere_confirmacion_thin is True
    assert p.requiere_confirmacion_sparse is True
