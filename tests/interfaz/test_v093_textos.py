"""Textos y diálogo de conexión para Proxmox VE 9.3 (investigación §2.7, §5 y LAB-11/LAB-12).

- Cada código nuevo (``VMID_FUERA_DE_POLITICA``, ``VMID_RANGO_AGOTADO``,
  ``NODO_DESTINO_DESACTUALIZADO``
  y ``VMID_OCUPADO`` con ``motivo="usado_antes"``) se explica en español con sus datos.
- Un 401 con token añade la posible caducidad por política de tokens; con contraseña no.
- Una huella cambiada nombra la rotación de la CA del clúster (``pvecm ca rotate``).
- El selector de versión forzada ofrece 9.3.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QDialog, QLabel

from proxlaunch.interfaz.dialogos.conexion import DialogoConexion
from proxlaunch.interfaz.dialogos.huella import DialogoHuella
from proxlaunch.interfaz.textos import texto_error, texto_problema
from proxlaunch.interfaz.trabajadores import Lanzador
from proxlaunch.nucleo.errores import CodigoError as C
from proxlaunch.nucleo.errores import ErrorProxLaunch
from proxlaunch.nucleo.servicios.conexion import EstadoHuella

from .apoyo import info_huella

TOKEN = "ana@pve!lab=11111111-2222-3333-4444-555555555555"


def _texto(codigo: C, **params: str) -> str:
    return texto_error(ErrorProxLaunch(codigo, dict(params)))


# --- Textos de los códigos nuevos -----------------------------------------------------------------


def test_fuera_de_politica_por_abajo_dice_el_numero_y_el_minimo():
    t = _texto(C.VMID_FUERA_DE_POLITICA, vmid="9110", limite="inferior", lower="9120")
    assert "9110" in t and "9120" in t
    assert "menor" in t and "mínimo" in t


def test_fuera_de_politica_por_arriba_dice_el_numero_y_el_maximo():
    t = _texto(C.VMID_FUERA_DE_POLITICA, vmid="9130", limite="superior", upper="9125")
    assert "9130" in t and "9125" in t
    assert "máximo" in t


def test_fuera_de_politica_no_se_presenta_como_ocupado():
    for limite, extra in (("inferior", {"lower": "9120"}), ("superior", {"upper": "9125"})):
        t = _texto(C.VMID_FUERA_DE_POLITICA, vmid="9130", limite=limite, **extra)
        assert "ya lo usa otra máquina" not in t


def test_rango_agotado_dice_los_dos_limites_y_a_quien_acudir():
    t = _texto(C.VMID_RANGO_AGOTADO, lower="9120", upper="9125")
    assert "9120" in t and "9125" in t
    assert "administrador" in t


def test_nodo_destino_desactualizado_dice_nodo_version_y_requerida():
    t = _texto(C.NODO_DESTINO_DESACTUALIZADO, nodo="pve2", version="9.2.30", requerida="9.2.33")
    assert "pve2" in t and "9.2.30" in t and "9.2.33" in t
    assert "Actualiza" in t


def test_usado_antes_se_distingue_de_ocupado():
    antes = _texto(C.VMID_OCUPADO, vmid="9121", motivo="usado_antes")
    ocupado = _texto(C.VMID_OCUPADO, vmid="9121")
    assert "9121" in antes and "antes" in antes
    assert antes != ocupado
    assert "antes" not in ocupado


def test_usado_antes_con_siguiente_sugiere_otro_numero():
    t = _texto(C.VMID_OCUPADO, vmid="9121", motivo="usado_antes", siguiente="9123")
    assert "9121" in t and "9123" in t


@pytest.mark.parametrize(
    "codigo", [C.VMID_FUERA_DE_POLITICA, C.VMID_RANGO_AGOTADO, C.NODO_DESTINO_DESACTUALIZADO]
)
def test_los_textos_nuevos_no_fallan_sin_parametros(codigo):
    """Un servidor distinto puede dar menos datos: el texto sale igual (nunca una excepción)."""
    t = texto_error(ErrorProxLaunch(codigo))
    assert isinstance(t, str) and t.strip()


def test_el_texto_nuevo_no_deja_llaves_sin_resolver_con_los_parametros_reales():
    pruebas = [
        (C.VMID_FUERA_DE_POLITICA, {"vmid": "1", "limite": "inferior", "lower": "2"}),
        (C.VMID_FUERA_DE_POLITICA, {"vmid": "1", "limite": "superior", "upper": "2"}),
        (C.VMID_RANGO_AGOTADO, {"lower": "1", "upper": "2"}),
        (C.NODO_DESTINO_DESACTUALIZADO, {"nodo": "n", "version": "9.2", "requerida": "9.3"}),
        (C.VMID_OCUPADO, {"vmid": "1", "motivo": "usado_antes"}),
    ]
    for codigo, params in pruebas:
        t = texto_error(ErrorProxLaunch(codigo, params))
        assert "{" not in t and "}" not in t, t


def test_el_texto_del_401_con_token_habla_de_caducidad_y_sin_token_no():
    base = _texto(C.CREDENCIALES_INVALIDAS)
    con_token = _texto(C.CREDENCIALES_INVALIDAS, token="1")
    assert "credenciales no son válidas" in base and "caduc" not in base
    assert con_token.startswith(base)
    assert "caduc" in con_token and "token" in con_token and "administrador" in con_token


# --- Diálogo de conexión -------------------------------------------------------------------------


@pytest.fixture
def lanzador(qtbot):
    lz = Lanzador()
    yield lz
    lz.esperar(2000)


@pytest.fixture
def crear(qtbot, deps, lanzador):
    def _crear(avanzado=True, **kw):
        d = DialogoConexion(
            deps.servicio_conexion,
            deps.perfiles,
            deps.huellas,
            deps.secretos,
            lanzador,
            avanzado=avanzado,
            **kw,
        )
        qtbot.addWidget(d)
        d.show()
        return d

    return _crear


def _esperar(qtbot, lanzador):
    qtbot.waitUntil(lambda: not lanzador.hay_activos, timeout=4000)


def test_el_selector_de_version_forzada_ofrece_9_3_como_ultima(crear):
    d = crear()
    textos = [d.combo_version.itemText(i) for i in range(d.combo_version.count())]
    assert textos[-1] == "9.3" and "9.2" in textos
    assert d.combo_version.itemData(d.combo_version.count() - 1) == (9, 3)


def test_una_version_forzada_9_3_guardada_queda_seleccionada(crear):
    d = crear(version_forzada=(9, 3))
    assert d.combo_version.currentData() == (9, 3)


def test_un_401_con_token_muestra_el_texto_de_caducidad(qtbot, crear, servicio_falso, lanzador):
    servicio_falso.infos = [info_huella(EstadoHuella.CONFIRMADA)]
    servicio_falso.resultado_conectar = ErrorProxLaunch(C.CREDENCIALES_INVALIDAS)
    d = crear()
    d.nombre.setText("Lab")
    d.hosts.setPlainText("10.0.0.5")
    d.token.setText(TOKEN)
    d.btn_conectar.click()
    _esperar(qtbot, lanzador)
    assert "credenciales no son válidas" in d._estado.text()
    assert "caduc" in d._estado.text()
    assert d.btn_conectar.isEnabled() and d.sesion is None


def test_un_401_con_contrasena_no_habla_de_tokens(qtbot, crear, servicio_falso, lanzador):
    servicio_falso.infos = [info_huella(EstadoHuella.CONFIRMADA)]
    servicio_falso.resultado_conectar = ErrorProxLaunch(C.CREDENCIALES_INVALIDAS)
    d = crear()
    d.hosts.setPlainText("10.0.0.5")
    d.radio_clave.setChecked(True)
    d.usuario.setText("ana")
    d.contrasena.setText("mala")
    d.btn_conectar.click()
    _esperar(qtbot, lanzador)
    assert "credenciales no son válidas" in d._estado.text()
    assert "caduc" not in d._estado.text()


def test_huella_cambiada_rechazada_nombra_la_rotacion_de_la_ca(
    qtbot, crear, servicio_falso, lanzador, monkeypatch
):
    servicio_falso.infos = [info_huella(EstadoHuella.CAMBIADA)]
    monkeypatch.setattr(DialogoHuella, "exec", lambda self: QDialog.DialogCode.Rejected)
    d = crear()
    d.nombre.setText("Lab")
    d.hosts.setPlainText("10.0.0.5")
    d.token.setText(TOKEN)
    d.btn_conectar.click()
    _esperar(qtbot, lanzador)
    texto = d._estado.text()
    assert "certificado del servidor cambió" in texto
    assert "pvecm ca rotate" in texto
    assert "suplantación" in texto  # sigue advirtiendo del riesgo
    assert [ll[0] for ll in servicio_falso.llamadas] == ["consultar_huellas"]  # no se conectó


def test_el_dialogo_de_huella_cambiada_muestra_el_texto_de_la_rotacion(qtbot):
    d = DialogoHuella(info_huella(EstadoHuella.CAMBIADA), True, None)
    qtbot.addWidget(d)
    textos = " ".join(w.text() for w in d.findChildren(QLabel))
    assert "pvecm ca rotate" in textos


# --- Lote: reserva fuera de política y V-03 por motivo ------------------------------------------


@pytest.mark.parametrize(
    ("params", "fragmentos"),
    [
        pytest.param({"n": "5", "inicio": "9122", "upper": "9125"}, ["5", "9125"], id="con-maximo"),
        pytest.param({"n": "5", "inicio": "9122", "lower": "9120"}, ["5", "9120"], id="con-minimo"),
        pytest.param(
            {"n": "5", "inicio": "9122", "lower": "9120", "upper": "9125"},
            ["5", "9120", "9125"],
            id="con-ambos",
        ),
        pytest.param({"n": "5", "inicio": "9122"}, ["5"], id="sin-limites"),
    ],
)
def test_el_error_del_lote_fuera_de_politica_explica_la_causa_y_las_salidas(params, fragmentos):
    t = texto_error(ErrorProxLaunch(C.LOTE_VMIDS_FUERA_DE_POLITICA, params))
    assert all(f in t for f in fragmentos), t
    assert "rango" in t and "administrador" in t
    assert "{" not in t


def test_v_03_distingue_ocupado_usado_antes_y_fuera_de_politica():
    from proxlaunch.nucleo.validacion import Problema, Severidad

    def texto(**params):
        return texto_problema(Problema("vmid", "V-03", Severidad.ERROR, params))

    ocupado = texto(vmid="9123")
    antes = texto(vmid="9122", motivo="usado_antes")
    bajo = texto(vmid="9110", motivo="fuera_de_politica", limite="inferior", lower="9120")
    alto = texto(vmid="9140", motivo="fuera_de_politica", limite="superior", upper="9130")
    assert "9123" in ocupado and "antes" not in ocupado
    assert "9122" in antes and "antes" in antes
    assert "9110" in bajo and "9120" in bajo and "mínimo" in bajo
    assert "9140" in alto and "9130" in alto and "máximo" in alto
