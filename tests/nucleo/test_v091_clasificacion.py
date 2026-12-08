# ruff: noqa: E501
"""Clasificación de ocupación de discos (0.9.1): RF-T2.1, RF-T2.2, RF-T3.2, RF-T3.3, RF-T3.5.

Derivadas de docs/requisitos/version-0.9.1.md (tabla de la sección 3 y CA-T*), no del código.
Los tipos que no se pueden probar en el laboratorio (rbd, zfs sobre iSCSI, btrfs, cephfs) salen
marcados «sin probar» en el id de la prueba: la fila de la tabla es una hipótesis [A].
"""

from __future__ import annotations

import dataclasses

import pytest

from proxlaunch.nucleo.modelos.origen import ImagenDisco, ModoClon, RefVolumen
from proxlaunch.nucleo.modelos.vm import Disco, FormatoDisco
from proxlaunch.nucleo.ocupacion.clasificacion import (
    ocupacion_por_storage,
    ocupacion_storage,
    ocupacion_vm,
)
from proxlaunch.nucleo.ocupacion.modelos import (
    MOTIVO_ENLAZADO,
    MOTIVO_PLANTILLA_ILEGIBLE,
    MOTIVO_SIN_SPARSE,
    MOTIVO_SPARSE_ILEGIBLE,
    DiscoOcupacion,
    Ocupacion,
    OcupacionStorage,
)

from .apoyo_lote import GIB
from .apoyo_v091 import (
    catalogo_con,
    cfg,
    cfg_clon,
    cfg_importar,
    cfg_uefi_tpm,
    disco_pl,
    inv_con,
    plantilla_catalogo,
    st,
)

THIN, RES, DEP, DESC, NOAP = (
    Ocupacion.THIN,
    Ocupacion.RESERVA_TOTAL,
    Ocupacion.DEPENDE,
    Ocupacion.DESCONOCIDA,
    Ocupacion.NO_APLICA,
)

# --- CA-T2.1.1: la tabla completa de la sección 3 ----------------------------------------------

# (tipo, kwargs del storage, formato efectivo, ocupación esperada)
TABLA = [
    pytest.param("lvmthin", {}, "raw", THIN, id="lvmthin"),
    pytest.param("lvm", {}, "raw", RES, id="lvm-normal"),
    pytest.param("zfspool", {"sparse": True}, "raw", THIN, id="zfspool-sparse1"),
    pytest.param("zfspool", {"sparse": False}, "raw", RES, id="zfspool-sparse0"),
    pytest.param("zfspool", {"sparse": None}, "raw", DESC, id="zfspool-sparse-ilegible"),
    pytest.param("rbd", {}, "raw", THIN, id="rbd-sin-probar"),
    pytest.param("dir", {"preallocation": "off"}, "qcow2", THIN, id="dir-qcow2-off"),
    pytest.param("dir", {"preallocation": "metadata"}, "qcow2", THIN, id="dir-qcow2-metadata"),
    pytest.param("dir", {"preallocation": "falloc"}, "qcow2", RES, id="dir-qcow2-falloc"),
    pytest.param("dir", {"preallocation": "full"}, "qcow2", RES, id="dir-qcow2-full"),
    pytest.param("nfs", {"preallocation": "metadata"}, "qcow2", THIN, id="nfs-qcow2-metadata"),
    pytest.param("nfs", {"preallocation": "full"}, "qcow2", RES, id="nfs-qcow2-full"),
    pytest.param("cifs", {"preallocation": "off"}, "qcow2", THIN, id="cifs-qcow2-off"),
    pytest.param("cifs", {"preallocation": "falloc"}, "qcow2", RES, id="cifs-qcow2-falloc"),
    pytest.param("dir", {"preallocation": "off"}, "raw", DEP, id="dir-raw-off"),
    pytest.param("dir", {"preallocation": "metadata"}, "raw", DEP, id="dir-raw-metadata"),
    pytest.param("dir", {"preallocation": "full"}, "raw", RES, id="dir-raw-full"),
    pytest.param("nfs", {"preallocation": "falloc"}, "raw", RES, id="nfs-raw-falloc"),
    pytest.param("cifs", {"preallocation": "metadata"}, "raw", DEP, id="cifs-raw-metadata"),
    pytest.param("btrfs", {"preallocation": "metadata"}, "raw", DEP, id="btrfs-sin-probar"),
    pytest.param("btrfs", {}, "qcow2", DEP, id="btrfs-qcow2-sin-probar"),
    pytest.param("iscsi", {}, None, NOAP, id="iscsi-lun-directo"),
    pytest.param("zfs", {"sparse": True}, "raw", THIN, id="zfs-iscsi-sparse1-sin-probar"),
    pytest.param("zfs", {"sparse": False}, "raw", RES, id="zfs-iscsi-sparse0-sin-probar"),
    pytest.param("zfs", {"sparse": None}, "raw", DESC, id="zfs-iscsi-ilegible-sin-probar"),
    pytest.param("cephfs", {}, "raw", DESC, id="cephfs-sin-probar"),
    pytest.param("glusterfs", {}, "raw", DESC, id="glusterfs"),
    pytest.param("pbs", {}, "raw", DESC, id="pbs"),
    pytest.param("linstor", {}, "raw", DESC, id="CL-T14-otro-plugin-linstor"),
    pytest.param("drbd", {}, "raw", DESC, id="CL-T14-otro-plugin-drbd"),
    pytest.param("", {}, "raw", DESC, id="tipo-vacio"),
    pytest.param("inventado", {}, None, DESC, id="tipo-desconocido"),
]


@pytest.mark.parametrize(("tipo", "kw", "formato", "esperado"), TABLA)
def test_ca_t2_1_1_tabla_de_clasificacion_por_tipo(tipo, kw, formato, esperado):
    ocupacion, _motivo = ocupacion_storage(st("s1", tipo, **kw), formato)
    assert ocupacion == esperado


def test_ca_t2_1_1_storage_inexistente_no_se_afirma_thin():
    assert ocupacion_storage(None, "raw")[0] == DESC


@pytest.mark.parametrize("tipo", ["dir", "nfs", "cifs"])
def test_ca_t3_3_1_preallocation_ilegible_nunca_afirma_thin_en_qcow2(tipo):
    """RF-T3.3: un preallocation ilegible (None) produce DEPENDE, no THIN."""
    ocupacion, _ = ocupacion_storage(st("s1", tipo, preallocation=None), "qcow2")
    assert ocupacion == DEP


@pytest.mark.parametrize("sparse", [True, False, None])
@pytest.mark.parametrize(
    "tipo", ["lvmthin", "lvm", "dir", "nfs", "cifs", "btrfs", "iscsi", "cephfs", "pbs", ""]
)
def test_ca_t3_3_1_nunca_thin_para_tipos_no_thin_aunque_sparse_sea_true(tipo, sparse):
    """``sparse`` solo cuenta en ZFS: en otros tipos no cambia la clasificación."""
    base = ocupacion_storage(st("s1", tipo, sparse=None), "raw")
    con = ocupacion_storage(st("s1", tipo, sparse=sparse), "raw")
    assert con == base


@pytest.mark.parametrize("tipo", ["lvm", "dir", "nfs", "cifs", "btrfs", "iscsi", "cephfs", "pbs"])
def test_ca_t3_3_1_en_raw_solo_lvmthin_rbd_y_zfs_sparse_son_thin(tipo):
    assert ocupacion_storage(st("s1", tipo, preallocation="off"), "raw")[0] != THIN


def test_ca_t2_1_1_los_motivos_distinguen_sin_sparse_de_sparse_ilegible():
    """CA-T2.6.2 (parte automática): el motivo distingue «no se pudo leer» de «no tiene sparse»."""
    assert ocupacion_storage(st("z", sparse=False), "raw") == (RES, MOTIVO_SIN_SPARSE)
    assert ocupacion_storage(st("z", sparse=None), "raw") == (DESC, MOTIVO_SPARSE_ILEGIBLE)


# --- RF-T2.2: es_thin (sobreasignable) -------------------------------------------------------


@pytest.mark.parametrize(
    ("tipo", "sparse", "esperado"),
    [
        ("zfspool", True, True),
        ("zfspool", False, False),
        ("zfspool", None, False),
        ("lvmthin", None, True),
        ("lvmthin", False, True),
        ("lvmthin", True, True),
        ("rbd", None, True),
        ("rbd", False, True),
        ("zfs", True, True),
        ("zfs", False, False),
        ("zfs", None, False),
        ("lvm", True, False),
        ("dir", True, False),
        ("nfs", None, False),
        ("btrfs", None, False),
        ("cephfs", True, False),
        ("", None, False),
    ],
)
def test_ca_t2_2_1_y_t2_2_2_es_thin_solo_lvmthin_rbd_o_zfs_con_sparse(tipo, sparse, esperado):
    assert st("s1", tipo, sparse=sparse).es_thin is esperado


def test_ca_t2_1_storage_gana_campos_nuevos_con_valor_por_defecto_none():
    """RF-T2.1: los campos nuevos van al final con ``None``: las construcciones previas no rompen."""
    from proxlaunch.nucleo.modelos.inventario import Storage

    s = Storage("a", "dir", frozenset({"images"}), False, True, 10, 5)
    assert (s.sparse, s.pool, s.preallocation) == (None, None, None)
    assert s.formatos is None


# --- RF-T3.2: ocupacion_vm lista todos los discos que la app crea ---------------------------------


def _claves(discos) -> list[str]:
    return [d.clave for d in discos]


def test_ca_t3_2_1_discos_efi_y_tpm_en_su_storage_cada_uno_con_su_linea():
    inv = inv_con(st("zfs1", sparse=False, pool="rpool/data"), st("thin1", "lvmthin"))
    c = cfg_uefi_tpm(Disco("zfs1", 32), Disco("thin1", 10), storage_efi="thin1")
    discos = ocupacion_vm(c, inv)
    assert _claves(discos) == ["scsi0", "scsi1", "efidisk0", "tpmstate0"]
    assert [d.storage for d in discos] == ["zfs1", "thin1", "thin1", "thin1"]
    assert [d.ocupacion for d in discos] == [RES, THIN, THIN, THIN]
    assert discos[0].tamano_gib == 32


def test_ca_t3_2_1_efi_y_tpm_sin_storage_explicito_siguen_al_primer_disco():
    inv = inv_con(st("zfs1", sparse=False))
    discos = ocupacion_vm(cfg_uefi_tpm(Disco("zfs1", 32)), inv)
    assert [(d.clave, d.storage, d.ocupacion) for d in discos] == [
        ("scsi0", "zfs1", RES),
        ("efidisk0", "zfs1", RES),
        ("tpmstate0", "zfs1", RES),
    ]


def test_ca_t3_2_2_sin_ovmf_ni_tpm_no_hay_lineas_efi_ni_tpm():
    inv = inv_con(st("zfs1", sparse=True))
    assert _claves(ocupacion_vm(cfg(Disco("zfs1", 32)), inv)) == ["scsi0"]


def test_cl_t12_maquina_sin_disco_no_tiene_etiquetas():
    inv = inv_con(st("zfs1", sparse=False))
    assert ocupacion_vm(cfg(Disco("zfs1", 32), con_disco=False), inv) == ()


def test_ca_t3_2_3_importar_con_tres_discos_en_storages_distintos_tres_lineas():
    inv = inv_con(
        st("zfs1", sparse=False), st("thin1", "lvmthin"), st("dir1", "dir", preallocation="full")
    )
    otras = (
        ImagenDisco(1, RefVolumen("b.qcow2", "local:import/b.qcow2"), tamano_virtual_bytes=2 * GIB),
        ImagenDisco(2, RefVolumen("c.qcow2", "local:import/c.qcow2"), tamano_virtual_bytes=1 * GIB),
    )
    c = cfg_importar(
        Disco("zfs1", 4),
        Disco("thin1", 2),
        Disco("dir1", 1),
        otras=otras,
        tamano_virtual_bytes=4 * GIB,
    )
    discos = ocupacion_vm(c, inv)
    assert _claves(discos) == ["importado[0]", "importado[1]", "importado[2]"]
    assert [d.storage for d in discos] == ["zfs1", "thin1", "dir1"]
    assert [d.ocupacion for d in discos] == [RES, THIN, RES]
    assert [d.tamano_gib for d in discos] == [4, 2, 1]


def test_cl_t5_importado_ampliado_usa_el_tamano_final_pedido():
    inv = inv_con(st("zfs1", sparse=False))
    c = cfg_importar(Disco("zfs1", 20), ampliar_a_gib=20, tamano_virtual_bytes=4 * GIB)
    assert ocupacion_vm(c, inv)[0].tamano_gib == 20


def test_ca_t3_2_importado_a_zfs_sparse_queda_thin():
    inv = inv_con(st("zfs1", sparse=True))
    assert ocupacion_vm(cfg_importar(Disco("zfs1", 4)), inv)[0].ocupacion == THIN


# --- Clones -------------------------------------------------------------------------------------


def _inv_clon(*storages, discos_plantilla=None):
    pl = plantilla_catalogo(
        discos_plantilla or (disco_pl("scsi0", "thin1", 8), disco_pl("scsi1", "thin1", 4))
    )
    return inv_con(*storages, catalogo=catalogo_con(pl))


def test_ca_t3_2_4_clon_completo_usa_la_ocupacion_del_destino_no_la_del_origen():
    inv = _inv_clon(st("thin1", "lvmthin"), st("zfs1", sparse=False))
    discos = ocupacion_vm(cfg_clon(ModoClon.COMPLETO, storage_destino="zfs1"), inv)
    assert _claves(discos) == ["clon[scsi0]", "clon[scsi1]"]
    assert [d.storage for d in discos] == ["zfs1", "zfs1"]
    assert [d.ocupacion for d in discos] == [RES, RES]
    assert [d.tamano_gib for d in discos] == [8, 4]
    assert not any(d.enlazado for d in discos)


def test_ca_t3_2_4_clon_completo_sin_destino_elegido_sigue_al_storage_de_la_plantilla():
    inv = _inv_clon(st("thin1", "lvmthin"), st("zfs1", sparse=False))
    discos = ocupacion_vm(cfg_clon(ModoClon.COMPLETO), inv)
    assert [(d.storage, d.ocupacion) for d in discos] == [("thin1", THIN)] * 2


def test_ca_t3_4_1_clon_enlazado_en_lvmthin_comparte_base_y_marca_enlazado():
    inv = _inv_clon(st("thin1", "lvmthin"))
    discos = ocupacion_vm(cfg_clon(ModoClon.ENLAZADO), inv)
    assert all(d.enlazado and d.motivo == MOTIVO_ENLAZADO for d in discos)
    assert all(d.ocupacion == THIN for d in discos)


def test_ca_t3_4_2_clon_enlazado_en_zfs_sin_sparse_lleva_la_ocupacion_base_de_su_tipo():
    inv = _inv_clon(
        st("zfs1", sparse=False),
        discos_plantilla=(disco_pl("scsi0", "zfs1", 8),),
    )
    d = ocupacion_vm(cfg_clon(ModoClon.ENLAZADO), inv)[0]
    assert d.enlazado is True
    assert d.ocupacion == RES  # la base del tipo; el aviso V-T01 no se emite por enlazados puros


def test_ca_t3_2_5_clon_con_plantilla_ilegible_una_sola_entrada_sin_inventar_lineas():
    pl = plantilla_catalogo((disco_pl("scsi0", "thin1"),))
    pl_ilegible = dataclasses.replace(pl, detalle=None)
    inv = inv_con(st("thin1", "lvmthin"), catalogo=catalogo_con(pl_ilegible))
    discos = ocupacion_vm(cfg_clon(ModoClon.COMPLETO), inv)
    assert len(discos) == 1
    assert discos[0].motivo == MOTIVO_PLANTILLA_ILEGIBLE
    assert discos[0].ocupacion == DESC


def test_ca_t3_2_5_clon_sin_catalogo_tampoco_inventa_lineas():
    inv = inv_con(st("thin1", "lvmthin"))
    discos = ocupacion_vm(cfg_clon(ModoClon.COMPLETO), inv)
    assert [d.motivo for d in discos] == [MOTIVO_PLANTILLA_ILEGIBLE]


def test_ca_t3_2_clon_completo_con_unidad_cloudinit_la_lista_al_final():
    """RF-T3.2: la unidad cloud-init de la plantilla se copia con el clon completo."""
    from proxlaunch.nucleo.cloudinit.modelos import InfoCloudInitPlantilla

    pl = plantilla_catalogo((disco_pl("scsi0", "zfs1", 8),))
    det = dataclasses.replace(
        pl.detalle, cloudinit=InfoCloudInitPlantilla(unidad=True, clave_unidad="ide2")
    )
    pl = dataclasses.replace(pl, detalle=det)
    inv = inv_con(st("zfs1", sparse=False), catalogo=catalogo_con(pl))
    discos = ocupacion_vm(cfg_clon(ModoClon.COMPLETO), inv)
    assert _claves(discos) == ["clon[scsi0]", "cloudinit"]
    assert [d.ocupacion for d in discos] == [RES, RES]


# --- Formato de disco efectivo ------------------------------------------------------------------


def test_ca_t3_1_5_dir_con_qcow2_y_preallocation_full_es_reserva_total():
    inv = inv_con(st("dir1", "dir", preallocation="full"))
    d = ocupacion_vm(cfg(Disco("dir1", 32, formato=FormatoDisco.QCOW2)), inv)[0]
    assert d.ocupacion == RES


def test_ca_t3_1_dir_formato_auto_cuenta_como_qcow2_y_raw_explicito_como_raw():
    inv = inv_con(st("dir1", "dir", preallocation="metadata"))
    auto = ocupacion_vm(cfg(Disco("dir1", 32)), inv)[0]
    raw = ocupacion_vm(cfg(Disco("dir1", 32, formato=FormatoDisco.RAW)), inv)[0]
    assert (auto.ocupacion, raw.ocupacion) == (THIN, DEP)


# --- CA-T3.5.1 / CL-T1: resumen por storage ----------------------------------------------------


def test_ca_t3_5_1_resumen_por_storage_con_dos_storages_uno_thin_y_otro_grueso():
    inv = inv_con(st("zfs1", sparse=False), st("thin1", "lvmthin"))
    unos = [ocupacion_vm(cfg_uefi_tpm(Disco("zfs1", 32), vmid=100 + i), inv) for i in range(3)]
    otros = [ocupacion_vm(cfg(Disco("thin1", 10), vmid=200 + i), inv) for i in range(3)]
    res = ocupacion_por_storage([*unos, *otros])
    por_id = {r.storage: r for r in res}
    assert list(por_id) == ["zfs1", "thin1"]  # orden de aparición
    assert por_id["zfs1"].discos == 9 and por_id["zfs1"].ocupacion == RES
    assert por_id["zfs1"].gib == pytest.approx(3 * 32, abs=1.0)  # EFI y TPM son de MiB
    assert por_id["thin1"] == OcupacionStorage("thin1", 3, 30.0, THIN)


def test_ca_t3_5_1_el_resumen_por_storage_no_cuenta_clones_enlazados_ni_entradas_sin_storage():
    d_enl = DiscoOcupacion("clon[scsi0]", "zfs1", 8.0, RES, MOTIVO_ENLAZADO, enlazado=True)
    d_sin = DiscoOcupacion("clon", "", None, DESC, MOTIVO_PLANTILLA_ILEGIBLE)
    assert ocupacion_por_storage([(d_enl, d_sin)]) == ()


def test_ca_t3_5_1_un_storage_mezcla_se_resume_con_la_ocupacion_mas_grave():
    discos = (
        DiscoOcupacion("scsi0", "s", 1.0, THIN, ""),
        DiscoOcupacion("scsi1", "s", 1.0, RES, ""),
    )
    assert ocupacion_por_storage([discos])[0].ocupacion == RES


def test_cl_t4_maquina_con_discos_en_varios_storages_cada_disco_su_etiqueta():
    inv = inv_con(st("zfs1", sparse=False), st("thin1", "lvmthin"))
    discos = ocupacion_vm(cfg(Disco("thin1", 10), Disco("zfs1", 20)), inv)
    assert [(d.storage, d.ocupacion) for d in discos] == [("thin1", THIN), ("zfs1", RES)]
