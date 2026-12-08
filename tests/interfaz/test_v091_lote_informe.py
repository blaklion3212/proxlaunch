# ruff: noqa: E501
"""Lote, informe y panel de órdenes de la versión 0.9.1 («discos thin»): RF-T3.5, RF-T4.1, RF-T4.5 a
RF-T4.9, RF-T6.2 a RF-T6.5, RF-T2.8, CL-T13.

Derivadas de docs/requisitos/version-0.9.1.md. Los planes salen del ``Planificador`` real sobre un
cliente falso; el informe, el diálogo y el panel son los reales (sin pantalla ni red).
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from proxlaunch.interfaz import informe_lote as il
from proxlaunch.interfaz import textos_t
from proxlaunch.interfaz.dialogos.elegir_storage import DialogoElegirStorage
from proxlaunch.interfaz.dialogos.informe import DialogoInforme
from proxlaunch.interfaz.vistas.panel_reservas import PanelReservas
from proxlaunch.interfaz.vistas.progreso import PanelProgreso
from proxlaunch.interfaz.vistas.resumen_lote import ResumenLote, texto_ocupacion_del_plan
from proxlaunch.interfaz.vistas.tabla_discos import TablaDiscos
from proxlaunch.nucleo.lote.modelos import EstadoMV, Problema, Severidad
from proxlaunch.nucleo.lote.simulacion import simular
from proxlaunch.nucleo.modelos.catalogo import Contenido
from proxlaunch.nucleo.modelos.vm import Disco
from proxlaunch.nucleo.reloj import RelojSimulado

from .apoyo import ClienteLoteFalso, sesion_falsa
from .apoyo_lote import cfg_simple, definicion, entrada, informe_de, planificar
from .apoyo_v091 import cfg_en, inv_con_storages, reserva, zfs


@pytest.fixture
def resumen(qtbot):
    r = ResumenLote()
    qtbot.addWidget(r)
    r.show()
    return r


def plan_zfs(inv, n=3, gib=10, storage="zfs1", **cfg_kw):
    c = cfg_en(storage, gib, **cfg_kw)
    return planificar(inv, definicion(n, plantilla=c))


# --- Lote: etiquetas, resumen por storage, casilla --------------------------------------------------


def test_ca_t3_5_1_resumen_por_storage_de_dos_storages_uno_thin_y_otro_grueso(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    plan = plan_zfs(inv, 3, 10)
    c2 = cfg_simple(gib=5)  # local-lvm
    mixto = planificar(inv, definicion(3, plantilla=c2))
    texto_grueso = texto_ocupacion_del_plan(plan, inv)
    assert "«zfs1»: 3 discos que reservan todo su tamaño (30 GiB)" in texto_grueso
    assert "«local-lvm»: 3 discos thin (15 GiB)" in texto_ocupacion_del_plan(mixto, inv)


def test_ca_t3_5_1_con_dos_storages_en_el_mismo_plan_hay_dos_lineas():
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    c = cfg_en("zfs1", 10)
    c.discos.append(Disco("local-lvm", 4))
    plan = planificar(inv, definicion(2, plantilla=c))
    texto = texto_ocupacion_del_plan(plan, inv)
    assert "«zfs1»: 2 discos que reservan todo su tamaño (20 GiB)" in texto
    assert "«local-lvm»: 2 discos thin (8 GiB)" in texto


def test_ca_t3_5_2_la_simulacion_incluye_las_mismas_etiquetas_que_el_plan(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    defn = definicion(2, plantilla=cfg_en("zfs1", 10))
    sesion = sesion_falsa(cliente=ClienteLoteFalso())
    sim = simular(sesion, defn, inv, version_forzada=None, reloj=RelojSimulado())
    resumen.mostrar_plan(sim.plan, simulacion=sim, inventario=inv)
    plan = planificar(inv, defn)
    assert resumen._ocupacion.isVisible()
    assert resumen._ocupacion.text() == texto_ocupacion_del_plan(plan, inv)
    assert "reserva todo su tamaño (10 GiB)" in resumen._ocupacion.text()


def test_ca_t2_5_2_lote_v_t01_bloquea_crear_hasta_marcar_la_casilla_propia(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    plan = plan_zfs(inv)
    assert plan.requiere_confirmacion_sparse and not plan.bloqueado
    resumen.mostrar_plan(plan, inventario=inv)
    assert resumen.casilla_sparse.isVisible()
    assert not resumen.casilla_thin.isVisible()
    assert "«zfs1»" in resumen.casilla_sparse.text()
    assert not resumen.boton_crear.isEnabled()
    assert not resumen.puede_crear
    assert resumen.boton_simular.isEnabled()  # Simular es solo lectura: se permite
    resumen.casilla_sparse.setChecked(True)
    assert resumen.boton_crear.isEnabled() and resumen.puede_crear
    resumen.casilla_sparse.setChecked(False)
    assert not resumen.boton_crear.isEnabled()


def test_ca_t2_5_2_la_casilla_de_sparse_no_sustituye_a_la_de_thin(resumen):
    """Un plan con V-L10 (thin sobreasignado) y V-T01 pide las dos casillas."""
    inv = inv_con_storages(zfs("zfs1", sparse=True, libre_gib=100), zfs("zfs2", sparse=False))
    c = cfg_en("zfs1", 30)
    c.discos.append(Disco("zfs2", 1))
    plan = planificar(inv, definicion(5, plantilla=c))
    resumen.mostrar_plan(plan, inventario=inv)
    assert resumen.casilla_thin.isVisible() and resumen.casilla_sparse.isVisible()
    resumen.casilla_thin.setChecked(True)
    assert not resumen.boton_crear.isEnabled()  # falta la de sparse
    resumen.casilla_sparse.setChecked(True)
    assert resumen.boton_crear.isEnabled()


def test_ca_t2_5_3_con_sparse_true_el_lote_no_pide_casilla(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=True))
    resumen.mostrar_plan(plan_zfs(inv), inventario=inv)
    assert not resumen.casilla_sparse.isVisible() and resumen.boton_crear.isEnabled()


def test_ca_t2_6_1_lote_v_t02_pide_casilla_con_texto_de_duda(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=None))
    resumen.mostrar_plan(plan_zfs(inv), inventario=inv)
    assert resumen.casilla_sparse.isVisible() and "puede que" in resumen.casilla_sparse.text()
    assert not resumen.boton_crear.isEnabled()


def test_p_t4_la_casilla_de_sparse_se_desmarca_en_cada_plan_nuevo(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    resumen.mostrar_plan(plan_zfs(inv), inventario=inv)
    resumen.casilla_sparse.setChecked(True)
    resumen.mostrar_plan(plan_zfs(inv), inventario=inv)
    assert not resumen.casilla_sparse.isChecked() and not resumen.boton_crear.isEnabled()


def test_ca_t2_4_1_zfs_sin_sparse_que_no_cabe_bloquea_y_la_casilla_no_lo_desbloquea(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False, libre_gib=50))
    plan = plan_zfs(inv, 3, 30)
    assert plan.bloqueado
    resumen.mostrar_plan(plan, inventario=inv)
    resumen.casilla_sparse.setChecked(True)
    assert not resumen.boton_crear.isEnabled()


def test_ca_t6_2_3_el_boton_copiar_orden_del_lote_copia_texto_plano(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    resumen.mostrar_plan(plan_zfs(inv), inventario=inv)
    assert resumen.boton_copiar_orden.isVisible()
    QApplication.clipboard().clear()
    resumen.boton_copiar_orden.click()
    assert QApplication.clipboard().text() == "pvesm set zfs1 --sparse 1"
    assert not QApplication.clipboard().mimeData().hasHtml()


def test_ca_t6_2_2_lote_con_id_invalido_no_ofrece_boton_de_copiar(resumen):
    inv = inv_con_storages(zfs("a;b", sparse=False))
    resumen.mostrar_plan(plan_zfs(inv, storage="a;b"), inventario=inv)
    assert not resumen.boton_copiar_orden.isVisible()


def test_ca_t2_7_1_lote_en_lvmthin_no_muestra_casilla_de_sparse(resumen):
    inv = inv_con_storages()
    resumen.mostrar_plan(
        planificar(inv, definicion(3, plantilla=cfg_simple(gib=5))), inventario=inv
    )
    assert not resumen.casilla_sparse.isVisible()


def test_cl_t12_lote_sin_discos_no_tiene_bloque_de_ocupacion(resumen):
    inv = inv_con_storages(zfs("zfs1", sparse=False))
    c = cfg_en("zfs1", 10, con_disco=False)
    resumen.mostrar_plan(planificar(inv, definicion(2, plantilla=c)), inventario=inv)
    assert not resumen._ocupacion.isVisible()


def test_ca_t6_5_1_el_resumen_del_lote_no_interpreta_html_del_id(resumen):
    inv = inv_con_storages(zfs("z<b>1</b>", sparse=False))
    resumen.mostrar_plan(plan_zfs(inv, storage="z<b>1</b>"), inventario=inv)
    texto = resumen._ocupacion
    assert texto.textFormat().name in ("PlainText", "AutoText") or "<b>" not in texto.text()


# --- Informe de texto: órdenes en el texto y NO en el CSV ---------------------------------------


def informe_con_reservas(*reservas, estados=(EstadoMV.OK, EstadoMV.OK)):
    from dataclasses import replace

    base = informe_de(
        tuple(entrada(i, e) for i, e in enumerate(estados)),
    )
    return replace(base, reservas=tuple(reservas))


def test_ca_t4_9_1_el_texto_del_informe_trae_el_bloque_con_las_mismas_ordenes():
    r1, r2 = reserva(101), reserva(102)
    t = il.texto_informe(informe_con_reservas(r1, r2))
    assert "Discos que reservan todo su tamaño" in t
    for o in (*r1.ordenes, *r2.ordenes):
        assert o in t
    assert "pvesm set local-zfs --sparse 1" in t
    assert "ProxLaunch no ejecuta estas órdenes" in t
    assert "Ejecuta estas órdenes como administrador en el nodo Proxmox" in t


def test_ca_t4_1_2_sin_reservas_el_informe_no_trae_el_bloque():
    t = il.texto_informe(informe_con_reservas())
    assert "Discos que reservan" not in t and "refreservation" not in t


def test_p_t5_las_ordenes_no_van_en_el_csv_del_informe(tmp_path: Path):
    informe = informe_con_reservas(reserva(101))
    filas = il.filas_informe_csv(informe)
    plano = "\n".join(",".join(str(c) for c in f) for f in filas)
    assert "zfs set" not in plano and "refreservation" not in plano and "pvesm" not in plano
    ruta = tmp_path / "informe.csv"
    il.guardar_informe_csv(ruta, informe)
    contenido = ruta.read_text(encoding="utf-8")
    assert "zfs set" not in contenido and "refreservation" not in contenido
    # el esquema del CSV no cambia con las reservas (columnas iguales que sin ellas)
    sin = il.filas_informe_csv(informe_con_reservas())
    assert [len(f) for f in filas] == [len(f) for f in sin]
    assert len(list(csv.reader(io.StringIO(contenido)))) >= 1


def test_ca_t4_5_1_sin_pool_el_texto_no_trae_orden_con_pool_literal_y_si_la_lista():
    r = reserva(
        103,
        ordenes=(),
        volumenes_sin_pool=("vm-103-disk-0", "vm-103-cloudinit"),
        storage="datos-zfs",
    )
    t = il.texto_informe(informe_con_reservas(r))
    assert "zfs set refreservation=none <pool>" not in t.lower()
    assert "No se pudo leer el pool de «datos-zfs»" in t
    assert "vm-103-disk-0" in t and "vm-103-cloudinit" in t
    assert "pvesm status" in t and "/etc/pve/storage.cfg" in t


def test_ca_t4_2_3_config_ilegible_texto_de_ayuda_sin_nombres_inventados():
    r = reserva(104, ordenes=(), error_config=True)
    t = il.texto_informe(informe_con_reservas(r))
    assert "No se pudo leer la configuración de la máquina 104" in t
    assert "zfs list -t volume" in t
    assert "vm-104-disk" not in t


def test_ca_t4_4_clon_enlazado_lleva_la_nota_de_comprobar_y_no_orden():
    r = reserva(105, ordenes=(), enlazados=("vm-105-disk-0",))
    t = il.texto_informe(informe_con_reservas(r))
    assert "vm-105-disk-0" in t and "zfs list" in t
    assert "refreservation=none rpool" not in t


def test_ca_t4_6_zfs_sobre_iscsi_indica_que_se_ejecuta_en_el_servidor_de_almacenamiento():
    r = reserva(106, storage="san", remoto="10.9.9.9")
    t = il.texto_informe(informe_con_reservas(r))
    assert "servidor de almacenamiento (10.9.9.9)" in t and "no en el nodo Proxmox" in t


def test_ca_t4_6_remoto_sin_portal_tambien_avisa_que_no_es_el_nodo():
    t = il.texto_informe(informe_con_reservas(reserva(106, storage="san", remoto="")))
    assert "ejecuta la orden allí, no en el nodo Proxmox" in t


def test_ca_t6_2_2_un_id_de_storage_invalido_no_genera_pvesm_en_el_informe():
    r = reserva(107, storage="a;b")
    t = il.texto_informe(informe_con_reservas(r))
    assert "pvesm set a;b" not in t


def test_ca_t4_1_3_el_informe_no_lista_mvs_sin_reservas_vigentes():
    t = il.texto_informe(informe_con_reservas(reserva(101)))
    assert "VMID 101" in t and "VMID 102" not in t


def test_cl_t13_cien_ordenes_en_el_texto_no_se_truncan():
    rs = [
        reserva(
            200 + i,
            ordenes=tuple(
                f"zfs set refreservation=none rpool/data/vm-{200 + i}-disk-{n}" for n in range(10)
            ),
        )
        for i in range(10)
    ]
    t = il.texto_informe(informe_con_reservas(*rs))
    assert sum(1 for ln in t.splitlines() if ln.strip().startswith("zfs set")) == 100


# --- Panel con botones Copiar -----------------------------------------------------------------------


@pytest.fixture
def panel(qtbot):
    p = PanelReservas()
    qtbot.addWidget(p)
    p.show()
    return p


def test_panel_oculto_sin_reservas(panel):
    panel.establecer(())
    assert not panel.isVisible() and panel.botones_copiar == []


def test_ca_t4_7_1_el_panel_muestra_las_ordenes_con_boton_copiar(panel, qtbot):
    r = reserva(101)
    panel.establecer((r,))
    assert panel.isVisible()
    # una fila copiable por orden y una por «pvesm set»
    assert len(panel.botones_copiar) == len(r.ordenes) + 1
    qtbot.waitUntil(
        panel.boton_copiar_todas.isVisible, timeout=2000
    )  # visible con el bucle de eventos


def test_ca_t6_2_3_copiar_una_orden_copia_texto_plano_exacto(panel):
    r = reserva(101)
    panel.establecer((r,))
    QApplication.clipboard().clear()
    panel.botones_copiar[0].click()
    assert QApplication.clipboard().text() == r.ordenes[0]
    assert not QApplication.clipboard().mimeData().hasHtml()


def test_ca_t4_1_copiar_todas_incluye_las_ordenes_y_pvesm_una_por_linea(panel):
    r1, r2 = reserva(101), reserva(102)
    panel.establecer((r1, r2))
    panel.boton_copiar_todas.click()
    lineas = QApplication.clipboard().text().splitlines()
    assert lineas == [*r1.ordenes, *r2.ordenes, "pvesm set local-zfs --sparse 1"]
    assert not QApplication.clipboard().mimeData().hasHtml()


def test_cl_t13_copiar_todas_con_cien_ordenes_no_trunca(panel):
    rs = [
        reserva(
            300 + i,
            ordenes=tuple(
                f"zfs set refreservation=none p/vm-{300 + i}-disk-{n}" for n in range(10)
            ),
        )
        for i in range(10)
    ]
    panel.establecer(tuple(rs))
    panel.boton_copiar_todas.click()
    lineas = QApplication.clipboard().text().splitlines()
    assert len(lineas) == 101 and len(set(lineas)) == 101


def test_ca_t4_5_1_panel_sin_pool_copia_la_lista_de_volumenes_no_una_orden_incompleta(panel):
    r = reserva(103, ordenes=(), volumenes_sin_pool=("vm-103-disk-0", "vm-103-disk-1"))
    panel.establecer((r,))
    assert not panel.ordenes_todas()[:-1]  # solo el pvesm de futuras creaciones
    boton = panel.botones_copiar[0]
    boton.click()
    assert QApplication.clipboard().text() == "vm-103-disk-0\nvm-103-disk-1"


def test_ca_t6_5_1_panel_no_interpreta_html_de_datos_del_servidor(panel):
    r = reserva(
        103, ordenes=(), error_config=True, storage="<b>x</b>", remoto="<img src=x onerror=1>"
    )
    panel.establecer((r,))
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel

    con_texto = [lbl for lbl in panel.findChildren(QLabel) if lbl.text()]
    assert con_texto
    for lbl in con_texto:  # todo lo que lleva datos del servidor se pinta como texto plano
        assert lbl.textFormat() == Qt.TextFormat.PlainText


def test_panel_se_reconstruye_sin_acumular_botones(panel):
    panel.establecer((reserva(101),))
    n1 = len(panel.botones_copiar)
    panel.establecer((reserva(101),))
    assert len(panel.botones_copiar) == n1
    panel.limpiar()
    assert not panel.isVisible() and panel.botones_copiar == []


def test_ca_t6_2_1_el_panel_no_muestra_ordenes_que_no_vengan_del_nucleo_validadas():
    """El panel solo pinta ``ReservaVM.ordenes``: con volumen sospechoso no hay nada que copiar."""
    from .apoyo_v091 import cfg_en as _  # noqa: F401  (el apoyo de núcleo no es importable aquí)

    assert textos_t.ordenes_sparse_de([reserva(1, storage="a;b")]) == []


# --- Diálogo de informe y progreso individual -----------------------------------------------------


def test_ca_t4_9_1_el_dialogo_muestra_el_panel_y_el_mismo_texto(qtbot):
    informe = informe_con_reservas(reserva(101))
    d = DialogoInforme(informe, Path("."))
    qtbot.addWidget(d)
    d.show()
    assert d.panel_reservas.isVisible()
    assert "zfs set refreservation=none rpool/data/vm-101-disk-0" in d.editor.toPlainText()
    assert d.texto == il.texto_informe(informe)


def test_ca_t4_1_2_el_dialogo_sin_reservas_oculta_el_panel(qtbot):
    d = DialogoInforme(informe_con_reservas(), Path("."))
    qtbot.addWidget(d)
    d.show()
    assert not d.panel_reservas.isVisible()


def test_ca_t4_7_1_el_panel_de_progreso_individual_muestra_ordenes_y_las_limpia(qtbot):
    p = PanelProgreso()
    qtbot.addWidget(p)
    p.show()
    p.mostrar_reservas((reserva(101),))
    assert p.panel_reservas.isVisible() and p.panel_reservas.botones_copiar
    p.mostrar_reservas(())
    assert not p.panel_reservas.isVisible()


# --- RF-T2.8: selector de almacenamiento y tabla de discos -------------------------------------------


@pytest.mark.parametrize(
    ("sparse", "frase"),
    [
        (False, "Sin sparse: reserva todo el tamaño de cada disco"),
        (None, "No se pudo comprobar sparse"),
    ],
)
def test_ca_t2_8_1_tooltip_solo_si_sparse_es_falso_o_desconocido(sparse, frase):
    assert frase in textos_t.texto_tooltip_storage(zfs("z", sparse=sparse))


@pytest.mark.parametrize(
    "st",
    [
        zfs("z", sparse=True),
        zfs("l", tipo="lvmthin", sparse=None),
        zfs("d", tipo="dir", sparse=None),
    ],
)
def test_ca_t2_8_1_sin_aviso_cuando_no_aplica(st):
    assert textos_t.texto_tooltip_storage(st) == ""


def test_ca_t2_8_1_el_dialogo_elegir_almacenamiento_avisa_solo_del_zfs_sin_sparse(qtbot):
    candidatos = [
        zfs("zfs-a", sparse=False),
        zfs("zfs-b", sparse=True),
        zfs("l", tipo="lvmthin", sparse=None),
    ]
    d = DialogoElegirStorage(Contenido.IMAGENES, candidatos)
    qtbot.addWidget(d)
    notas = {d.tabla.item(f, 0).text(): d.tabla.item(f, 4).text() for f in range(3)}
    assert "Sin sparse" in notas["zfs-a"]
    assert "Sin sparse" not in notas["zfs-b"] and "sparse" not in notas["zfs-b"]
    assert notas["l"] == "" or "sparse" not in notas["l"]


def test_ca_t2_8_1_la_tabla_de_discos_no_presenta_un_zfs_sin_sparse_como_thin(qtbot):
    t = TablaDiscos()
    qtbot.addWidget(t)
    t.establecer_storages([zfs("zfs-a", sparse=False), zfs("zfs-b", sparse=True)])
    t.establecer_discos([Disco("zfs-a", 10)])
    f = t._filas[0]
    assert "Sin sparse" in f.storage.toolTip()
    idx = f.storage.findData("zfs-a")
    assert "thin" not in f.storage.itemText(idx).lower()
    f.storage.setCurrentIndex(f.storage.findData("zfs-b"))
    assert f.storage.toolTip() == ""


# --- Problemas V-T01 / V-T02 en la lista de avisos ------------------------------------------------


def test_ca_t2_5_6_el_texto_del_problema_menciona_el_storage_discos_y_la_guia():
    from proxlaunch.interfaz.textos import texto_problema_lote

    p = Problema(
        "V-T01",
        Severidad.AVISO_CONFIRMABLE,
        "discos",
        {
            "storage": "local-zfs",
            "discos": "6",
            "gib": "96",
            "orden": "pvesm set local-zfs --sparse 1",
        },
    )
    t = texto_problema_lote(p)
    assert "«local-zfs»" in t and "6 discos" in t and "96 GiB" in t
    assert "pvesm set local-zfs --sparse 1" in t
    assert "Discos thin y gruesos" in t


def test_ca_t2_6_2_v_t02_distingue_no_se_pudo_leer_de_no_tiene_sparse():
    from proxlaunch.interfaz.textos import texto_problema_lote

    prm = {"storage": "z", "discos": "1", "gib": "8", "orden": "pvesm set z --sparse 1"}
    t01 = texto_problema_lote(Problema("V-T01", Severidad.AVISO_CONFIRMABLE, "discos", prm))
    t02 = texto_problema_lote(Problema("V-T02", Severidad.AVISO_CONFIRMABLE, "discos", prm))
    assert "no tiene activada" in t01 and "No se ha podido leer" not in t01
    assert "No se ha podido leer" in t02 and "Si no lo tiene activado" in t02
