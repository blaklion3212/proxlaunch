# ruff: noqa: E501
"""Resumen de una máquina con la ocupación de cada disco y la casilla de V-T01/V-T02 (0.9.1).

Derivadas de docs/requisitos/version-0.9.1.md: RF-T3.1 a RF-T3.4, RF-T3.6, CA-T2.5.2, RF-T6.5,
RNF-T2. La validación y la ocupación son las reales del núcleo (como las calcula la ventana).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from proxlaunch.interfaz import textos_t
from proxlaunch.interfaz.vistas.resumen import ResumenVM
from proxlaunch.nucleo.modelos.vm import Disco, FormatoDisco
from proxlaunch.nucleo.ocupacion.modelos import DiscoOcupacion, Ocupacion

from .apoyo_v091 import cfg_efi, cfg_en, inv_con_storages, pintar, zfs

SRC = Path(__file__).resolve().parents[2] / "src" / "proxlaunch"


@pytest.fixture
def resumen(qtbot):
    r = ResumenVM()
    qtbot.addWidget(r)
    r.show()
    return r


def lineas_ocupacion(html: str) -> list[str]:
    """Líneas «• …» de la sección «Ocupación de los discos»."""
    m = re.search(r"Ocupación de los discos:</b><br>(.*?)(?:<br><b>|$)", html)
    assert m, html
    return [x for x in m.group(1).split("<br>") if x.startswith("•")]


# --- RF-T3.1: etiquetas ------------------------------------------------------------------------


def test_ca_t3_1_1_disco_de_32_gib_en_lvmthin_dice_thin(resumen):
    html = pintar(resumen, cfg_en("local-lvm", 32), inv_con_storages())
    (linea,) = lineas_ocupacion(html)
    assert "scsi0" in linea and "«local-lvm»" in linea
    assert "thin: ocupa solo lo que se escribe" in linea


def test_ca_t3_1_2_zfspool_sin_sparse_dice_reserva_todo_su_tamano_con_gib(resumen):
    html = pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    (linea,) = lineas_ocupacion(html)
    assert "reserva todo su tamaño (32 GiB)" in linea
    assert "thin:" not in linea


def test_ca_t3_1_3_zfspool_con_sparse_ilegible_dice_no_se_pudo_comprobar(resumen):
    html = pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=None)))
    (linea,) = lineas_ocupacion(html)
    assert "no se pudo comprobar" in linea
    assert "thin:" not in linea and "ocupa solo lo que se escribe" not in linea


def test_ca_t3_1_2_zfspool_con_sparse_dice_thin(resumen):
    html = pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=True)))
    assert "thin: ocupa solo lo que se escribe" in lineas_ocupacion(html)[0]


def test_ca_t3_1_5_dir_con_qcow2_y_preallocation_full_reserva_todo_su_tamano(resumen):
    d = zfs("dir1", tipo="dir", sparse=None, preallocation="full")
    c = cfg_en("dir1", 16)
    c.discos[0] = Disco("dir1", 16, formato=FormatoDisco.QCOW2)
    html = pintar(resumen, c, inv_con_storages(d))
    assert "reserva todo su tamaño (16 GiB)" in lineas_ocupacion(html)[0]


def test_ca_t3_1_dir_qcow2_con_metadata_dice_thin(resumen):
    d = zfs("dir1", tipo="dir", sparse=None, preallocation="metadata")
    html = pintar(resumen, cfg_en("dir1", 16), inv_con_storages(d))
    assert "thin: ocupa solo lo que se escribe" in lineas_ocupacion(html)[0]


# CA-T3.1.4: una etiqueta por cada fila de la tabla de la sección 3 (función pura de textos).
ETIQUETAS = [
    (Ocupacion.THIN, "", "thin: ocupa solo lo que se escribe"),
    (Ocupacion.RESERVA_TOTAL, "sin_sparse", "reserva todo su tamaño (32 GiB)"),
    (Ocupacion.RESERVA_TOTAL, "preallocation", "reserva todo su tamaño (32 GiB)"),
    (Ocupacion.RESERVA_TOTAL, "", "reserva todo su tamaño (32 GiB)"),
    (Ocupacion.DEPENDE, "raw_disperso", "normalmente thin (archivo disperso); depende del sistema de archivos"),
    (Ocupacion.DESCONOCIDA, "sparse_ilegible", "no se pudo comprobar"),
    (Ocupacion.DESCONOCIDA, "tipo_desconocido", "no se puede saber con este tipo de almacenamiento"),
    (Ocupacion.NO_APLICA, "lun_existente", "usa un disco ya creado en el servidor de almacenamiento"),
    (Ocupacion.DESCONOCIDA, "plantilla_ilegible", "no se conoce la ocupación de los discos de la plantilla"),
]  # fmt: skip


@pytest.mark.parametrize(("ocupacion", "motivo", "esperado"), ETIQUETAS)
def test_ca_t3_1_4_cada_ocupacion_tiene_su_etiqueta(ocupacion, motivo, esperado):
    d = DiscoOcupacion("scsi0", "s1", 32.0, ocupacion, motivo)
    assert esperado in textos_t.texto_ocupacion(d)


@pytest.mark.parametrize(
    ("ocupacion", "motivo"),
    [
        (Ocupacion.DESCONOCIDA, "tipo_desconocido"),
        (Ocupacion.DESCONOCIDA, "sparse_ilegible"),
        (Ocupacion.DEPENDE, "raw_disperso"),
        (Ocupacion.DEPENDE, "preallocation"),
        (Ocupacion.RESERVA_TOTAL, "sin_sparse"),
        (Ocupacion.NO_APLICA, "lun_existente"),
    ],
)
def test_ca_t3_3_1_nunca_se_afirma_thin_si_no_se_sabe(ocupacion, motivo):
    d = DiscoOcupacion("scsi0", "s1", 32.0, ocupacion, motivo)
    assert "thin: ocupa solo" not in textos_t.texto_ocupacion(d)


def test_cl_t3_la_etiqueta_no_promete_bytes_exactos():
    """CL-T3: habla de «reserva todo su tamaño», no de un valor exacto de refreservation."""
    d = DiscoOcupacion("scsi0", "s1", 32.0, Ocupacion.RESERVA_TOTAL, "sin_sparse")
    assert "refreservation" not in textos_t.texto_ocupacion(d)


# --- RF-T3.2: todos los discos que crea la app --------------------------------------------------


def test_ca_t3_2_1_ocupacion_incluye_efi_con_su_storage(resumen):
    html = pintar(resumen, cfg_efi("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    ls = lineas_ocupacion(html)
    assert len(ls) == 2
    assert "scsi0" in ls[0] and "UEFI (efidisk0)" in ls[1]
    assert all("«zfs1»" in x for x in ls)


def test_ca_t3_2_2_sin_ovmf_ni_tpm_no_aparecen_lineas_efi_ni_tpm(resumen):
    html = pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    assert "efidisk0" not in html and "tpmstate0" not in html
    assert len(lineas_ocupacion(html)) == 1


def test_ca_t3_2_1_con_tpm_hay_linea_de_tpm(resumen):
    c = cfg_efi("zfs1", 32)
    c.tpm = True
    html = pintar(resumen, c, inv_con_storages(zfs(sparse=False)))
    assert len(lineas_ocupacion(html)) == 3
    assert "TPM (tpmstate0)" in html


def test_cl_t12_maquina_sin_disco_no_muestra_la_seccion(resumen):
    c = cfg_en("zfs1", 32, con_disco=False)
    html = pintar(resumen, c, inv_con_storages(zfs(sparse=False)))
    assert "Ocupación de los discos" not in html


def test_ca_t3_2_sin_ocupacion_el_resumen_no_la_muestra(resumen):
    resumen.actualizar(
        cfg_en("zfs1"), ["scsi0"], [], avanzado=True, motivo_nodo="", bloqueo=None, ocupado=False
    )
    assert "Ocupación de los discos" not in resumen.texto_html


# --- RF-T6.5: escapado HTML ------------------------------------------------------------------------


def test_ca_t6_5_1_un_id_de_storage_con_html_se_escapa_en_el_resumen(resumen):
    malo = zfs("zfs<b>1</b>", sparse=False)
    html = pintar(resumen, cfg_en("zfs<b>1</b>", 8), inv_con_storages(malo))
    assert "<b>1</b>" not in html
    assert "zfs&lt;b&gt;1&lt;/b&gt;" in html


def test_ca_t6_5_1_pool_o_portal_con_script_no_llegan_al_html_del_resumen(resumen):
    malo = zfs("zfs1", sparse=False, pool="<script>alert(1)</script>", portal="<img src=x>")
    html = pintar(resumen, cfg_en("zfs1", 8), inv_con_storages(malo))
    assert "<script>" not in html and "<img" not in html


# --- CA-T2.5.2: casilla propia de V-T01 / V-T02 ------------------------------------------------------


def test_ca_t2_5_2_v_t01_exige_la_casilla_y_marcarla_habilita_crear(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    assert resumen.casilla_sparse.isVisible()
    assert "«zfs1»" in resumen.casilla_sparse.text()
    assert "reservarán todo su espacio" in resumen.casilla_sparse.text()
    assert not resumen.boton_crear.isEnabled()
    resumen.casilla_sparse.setChecked(True)
    assert resumen.boton_crear.isEnabled()
    resumen.casilla_sparse.setChecked(False)
    assert not resumen.boton_crear.isEnabled()


def test_ca_t2_5_2_el_motivo_explica_la_casilla_mientras_no_se_marca(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    assert "casilla" in resumen._motivo.text().lower()
    resumen.casilla_sparse.setChecked(True)
    assert resumen._motivo.text() == ""


def test_ca_t2_5_3_con_sparse_true_no_hay_casilla_y_crear_esta_habilitado(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=True)))
    assert not resumen.casilla_sparse.isVisible()
    assert resumen.boton_crear.isEnabled()


def test_ca_t2_6_1_v_t02_tambien_pide_casilla_con_texto_de_duda(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=None)))
    assert resumen.casilla_sparse.isVisible()
    assert "puede que" in resumen.casilla_sparse.text()
    assert not resumen.boton_crear.isEnabled()


def test_ca_t2_7_1_lvmthin_y_dir_no_piden_casilla(resumen):
    for id_ in ("local-lvm", "local"):
        pintar(resumen, cfg_en(id_, 8), inv_con_storages())
        assert not resumen.casilla_sparse.isVisible()
        assert resumen.boton_crear.isEnabled()


def test_p_t4_la_confirmacion_no_se_recuerda_tras_liberar(resumen):
    inv = inv_con_storages(zfs(sparse=False))
    pintar(resumen, cfg_en("zfs1", 32), inv)
    resumen.casilla_sparse.setChecked(True)
    resumen.liberar()
    assert not resumen.casilla_sparse.isChecked()
    pintar(resumen, cfg_en("zfs1", 32), inv)
    assert not resumen.boton_crear.isEnabled()


def test_ca_t2_5_2_si_cambia_el_storage_afectado_la_casilla_se_desmarca(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False), zfs("zfs2", sparse=False))
    pintar(resumen, cfg_en("zfs1", 32), inv)
    resumen.casilla_sparse.setChecked(True)
    pintar(resumen, cfg_en("zfs2", 32), inv)
    assert not resumen.casilla_sparse.isChecked()
    assert not resumen.boton_crear.isEnabled()


def test_ca_t1_2_1_al_activar_sparse_desaparece_el_aviso_y_el_disco_pasa_a_thin(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    assert resumen.casilla_sparse.isVisible()
    html = pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=True)))
    assert not resumen.casilla_sparse.isVisible()
    assert "thin: ocupa solo" in lineas_ocupacion(html)[0]
    assert resumen.boton_crear.isEnabled()


def test_rnf_t2_la_casilla_tiene_nombre_accesible(resumen):
    assert resumen.casilla_sparse.accessibleName()
    assert "sparse" in resumen.casilla_sparse.accessibleName()


def test_ca_t2_5_la_casilla_no_oculta_otros_bloqueos(resumen):
    """Un error de espacio (V-14) sigue bloqueando aunque se marque la casilla."""
    inv = inv_con_storages(zfs(sparse=False, libre_gib=10))
    pintar(resumen, cfg_en("zfs1", 32), inv)
    resumen.casilla_sparse.setChecked(True)
    assert not resumen.boton_crear.isEnabled()


# --- Copiar la orden de sparse (texto plano) ---------------------------------------------------------


def test_ca_t6_2_3_el_boton_copiar_orden_copia_texto_plano(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    assert resumen.boton_copiar_orden.isVisible()
    QApplication.clipboard().clear()
    resumen.boton_copiar_orden.click()
    mime = QApplication.clipboard().mimeData()
    assert QApplication.clipboard().text() == "pvesm set zfs1 --sparse 1"
    assert not mime.hasHtml()


def test_ca_t2_5_5_el_aviso_menciona_el_id_real_y_la_orden(resumen):
    inv = inv_con_storages(zfs("Local_ZFS", sparse=False))
    pintar(resumen, cfg_en("Local_ZFS", 32), inv)
    avisos = resumen._avisos.text()
    assert "«Local_ZFS»" in avisos
    assert "pvesm set Local_ZFS --sparse 1" in avisos
    assert "Discos thin y gruesos" in avisos  # remite a la guía por su título (CA-T5.1.4)


def test_ca_t6_2_2_id_invalido_no_ofrece_orden_ni_boton_de_copiar(resumen):
    inv = inv_con_storages(zfs("a;b", sparse=False))
    pintar(resumen, cfg_en("a;b", 8), inv)
    assert not resumen.boton_copiar_orden.isVisible()
    assert "pvesm set" not in resumen._avisos.text()


# --- RF-T3.4: clon enlazado ---------------------------------------------------------------------


def test_ca_t3_4_texto_de_clon_enlazado_comparte_el_disco_base():
    d = DiscoOcupacion("clon[scsi0]", "local-lvm", 8.0, Ocupacion.THIN, "enlazado", enlazado=True)
    t = textos_t.texto_ocupacion(d)
    assert t == "comparte el disco base; no reserva espacio"


def test_ca_t3_4_2_clon_enlazado_en_zfs_sin_sparse_no_afirma_thin():
    d = DiscoOcupacion(
        "clon[scsi0]", "zfs1", 8.0, Ocupacion.RESERVA_TOTAL, "enlazado", enlazado=True
    )
    t = textos_t.texto_ocupacion(d)
    assert "comparte el disco base" in t and "no reserva espacio" in t and "thin" not in t


# --- RF-T3.6 / CA-T3.6.1: las etiquetas viven en textos*.py ------------------------------------------


@pytest.mark.parametrize(
    "literal",
    ["ocupa solo lo que se escribe", "reserva todo su tamaño", "archivo disperso"],
)
def test_ca_t3_6_1_ningun_literal_de_etiquetas_fuera_de_textos(literal):
    fuera = []
    for ruta in (SRC / "interfaz").rglob("*.py"):
        if ruta.name.startswith("textos"):
            continue
        if literal in ruta.read_text(encoding="utf-8"):
            fuera.append(ruta.name)
    assert fuera == []
