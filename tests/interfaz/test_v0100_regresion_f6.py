"""Regresión de la revisión de la 0.10.0: las órdenes para el administrador (punto 1).

Usuario e identificadores seguros empiezan por alfanumérico ASCII, sin ``..`` y con ``@realm``;
si no, marcador y sin botón Copiar. La CPU solo se muestra con su nombre validado. Antes de 9.2
se pide el permiso que falta. Con token, siempre la segunda orden y nunca el secreto. Al cambiar
de conexión no queda el usuario anterior. Sin red.
"""

from __future__ import annotations

import re

import pytest
from PySide6.QtWidgets import QApplication

from proxlaunch.interfaz.textos_d import (
    orden_admin_cpu,
    orden_admin_cpus_todas,
    orden_admin_mapeo,
    orden_admin_mapeos_todos,
    texto_admin_cpu,
    texto_admin_cpus_todas,
    texto_admin_mapeo,
    texto_admin_mapeos_todos,
)
from proxlaunch.nucleo.hardware_cluster.modelos import TipoMapeo
from proxlaunch.nucleo.modelos.catalogo import PermisosEfectivos

from .apoyo_mvp4 import inv_origen
from .test_v0100_orden_admin import (
    SIN_NADA,
    abrir,
    con_boton,
    copiar,
    deshabilitar,
    elegir_cpu,
    formulario,  # noqa: F401  (fixture)
    orden,
    pci,
    preparar,
    seccion,  # noqa: F401  (fixture)
    visible,
)

USUARIOS_NO_SEGUROS = [
    "-x@pve",
    ".ana@pve",
    "_ana@pve",
    "+ana@pve",
    "@pve",
    "a..b@pve",
    "ana@pve..x",
    "ana",
    "ana@",
    "ana@-pve",
    "ana@.pve",
    "ñana@pve",
    "ａna@pve",  # «a» de ancho completo: alfanumérico, pero no ASCII
    "",
]
USUARIOS_SEGUROS = ["a@pve", "1ana@pam", "ana.b-c_d+e@ad.ejemplo.com", "ana@correo.com@ldap-1"]
IDS_NO_SEGUROS = ["-x", ".x", "_x", ".", "..", "a..b", "a b", "a/b", "ñ", "a\n", "", "x" * 65]
IDS_SEGUROS = ["a", "0", "gpu-a2", "a.b_c-1", "x" * 64]
SECRETO = "0a1b2c3d-1111-2222-3333-444455556666"
TOKEN = "ana@pve!lab"
FRASE_TOKEN = "separación de privilegios"


def orden_token(ruta: str, token: str = TOKEN) -> str:
    return f"pveum acl modify {ruta} --roles PVEMappingUser --tokens {token}"


def todas_las_vias(usuario: str):
    """``(texto, órdenes, rutas)`` de cada caso que ofrece órdenes."""
    return [
        (
            texto_admin_mapeo(TipoMapeo.PCI, "gpu", usuario),
            orden_admin_mapeo(TipoMapeo.PCI, "gpu", usuario),
            ("/mapping/pci/gpu",),
        ),
        (
            texto_admin_cpu("custom-gamer", usuario, por_mapeo=True),
            orden_admin_cpu("custom-gamer", usuario, por_mapeo=True),
            ("/mapping/cpu/gamer",),
        ),
        (
            texto_admin_mapeos_todos(usuario),
            orden_admin_mapeos_todos(usuario),
            ("/mapping/pci", "/mapping/usb"),
        ),
        (
            texto_admin_cpus_todas(usuario),
            orden_admin_cpus_todas(usuario),
            ("/mapping/cpu",),
        ),
    ]


# --- Usuario e identificadores seguros ------------------------------------------------------------


@pytest.mark.parametrize("usuario", USUARIOS_NO_SEGUROS)
def test_usuario_no_seguro_marcador_y_sin_ordenes_en_todas_las_vias(usuario):
    for texto, ordenes, _rutas in todas_las_vias(usuario):
        assert ordenes == ()
        assert "usuario@pve" in texto
        # Nada del usuario rechazado llega detrás de «--users».
        assert set(re.findall(r"--users (\S+?)[.;]?(?:\s|$)", texto)) == {"usuario@pve"}
        assert "--tokens" not in texto


@pytest.mark.parametrize("usuario", USUARIOS_SEGUROS)
def test_usuario_seguro_da_una_tupla_con_sus_ordenes(usuario):
    for texto, ordenes, rutas in todas_las_vias(usuario):
        assert isinstance(ordenes, tuple)
        assert ordenes == tuple(orden(r, usuario) for r in rutas)
        assert all(o in texto for o in ordenes)
        assert FRASE_TOKEN not in texto and "--tokens" not in texto


@pytest.mark.parametrize("malo", IDS_NO_SEGUROS)
def test_id_no_seguro_de_mapeo_o_cpu_marcador_y_sin_ordenes(malo):
    for tipo in TipoMapeo:
        assert orden_admin_mapeo(tipo, malo, TOKEN) == ()
        texto = texto_admin_mapeo(tipo, malo, TOKEN)
        assert f"/mapping/{tipo.value}/<mapeo>" in texto and "«<mapeo>»" in texto
    for nombre in (malo, f"custom-{malo}"):
        assert orden_admin_cpu(nombre, TOKEN, por_mapeo=True) == ()
        assert "/mapping/cpu/<modelo>" in texto_admin_cpu(nombre, TOKEN, por_mapeo=True)


@pytest.mark.parametrize("bueno", IDS_SEGUROS)
def test_id_seguro_en_el_limite_da_orden(bueno):
    assert orden_admin_mapeo(TipoMapeo.USB, bueno, "ana@pve") == (orden(f"/mapping/usb/{bueno}"),)
    assert orden_admin_cpu(f"custom-{bueno}", "ana@pve", por_mapeo=True) == (
        orden(f"/mapping/cpu/{bueno}"),
    )


@pytest.mark.parametrize("malo", ["-x", ".x", "a..b"])
def test_en_la_seccion_un_id_no_seguro_no_ofrece_copiar(seccion, malo):  # noqa: F811
    abrir(seccion, pci(malo), SIN_NADA)
    assert visible(seccion.bloque_admin) and not con_boton(seccion.bloque_admin)
    assert "<mapeo>" in seccion.bloque_admin.texto.text()


@pytest.mark.parametrize("usuario", ["-x@pve", "a..b@pve", "ana"])
def test_en_la_seccion_un_usuario_no_seguro_no_ofrece_copiar(seccion, usuario):  # noqa: F811
    abrir(seccion, pci("gpu"), SIN_NADA, usuario)
    assert visible(seccion.bloque_admin) and not con_boton(seccion.bloque_admin)
    assert "usuario@pve" in seccion.bloque_admin.texto.text()


# --- CPU: solo el nombre validado -----------------------------------------------------------------

HOSTILES = ["custom-<b>x</b>", "custom-a;reboot", "custom-$(id)", "custom--x", "custom-a..b"]


@pytest.mark.parametrize("crudo", HOSTILES)
@pytest.mark.parametrize("por_mapeo", [True, False])
def test_la_cpu_nunca_se_muestra_con_el_nombre_crudo_del_servidor(crudo, por_mapeo):
    texto = texto_admin_cpu(crudo, "ana@pve", por_mapeo=por_mapeo)
    assert crudo not in texto
    assert crudo.removeprefix("custom-") not in texto
    assert orden_admin_cpu(crudo, "ana@pve", por_mapeo=por_mapeo) == ()


def test_la_cpu_valida_se_muestra_con_su_nombre():
    assert "«custom-gamer»" in texto_admin_cpu("custom-gamer", "ana@pve", por_mapeo=True)


# --- Antes de 9.2: se pide el permiso que falta ---------------------------------------------------


@pytest.mark.parametrize("version", [(8, 4), (9, 1)])
@pytest.mark.parametrize(
    ("rutas", "pide", "no_pide"),
    [
        ({"/nodes": {"Sys.Audit": 1}}, "VM.Config.CPU", "Sys.Audit"),
        ({"/vms": {"VM.Config.CPU": 1}}, "Sys.Audit", "VM.Config.CPU"),
        ({"/": {"VM.Audit": 1}}, "Sys.Audit", "VM.Config.CPU"),
    ],
    ids=["falta_cpu", "falta_audit", "faltan_ambos"],
)
def test_antes_de_92_se_pide_el_permiso_que_falta(formulario, version, rutas, pide, no_pide):  # noqa: F811
    preparar(formulario, PermisosEfectivos(rutas=rutas), version)
    bloque = formulario.bloque_admin_cpu
    assert visible(bloque) and not con_boton(bloque)
    assert f"«{pide}»" in bloque.texto.text()
    assert no_pide not in bloque.texto.text()
    assert "pveum" not in bloque.texto.text()


# --- Token: siempre la segunda orden, nunca el secreto --------------------------------------------


def test_con_token_todas_las_vias_llevan_las_dos_ordenes_y_la_frase():
    for texto, ordenes, rutas in todas_las_vias(TOKEN):
        assert ordenes == tuple(orden(r) for r in rutas) + tuple(orden_token(r) for r in rutas)
        assert FRASE_TOKEN in texto
        assert all(o in texto for o in ordenes)


@pytest.mark.parametrize("usuario", [f"{TOKEN}={SECRETO}", f"{TOKEN} {SECRETO}"])
def test_si_llegara_un_secreto_no_aparece_en_textos_ni_ordenes(usuario):
    for texto, ordenes, _rutas in todas_las_vias(usuario):
        assert SECRETO not in texto
        assert all(SECRETO not in o for o in ordenes)


def test_con_token_copiar_las_ordenes_incluye_la_del_usuario_y_la_del_token(seccion):  # noqa: F811
    abrir(seccion, pci("gpu"), SIN_NADA, TOKEN)
    bloque = seccion.bloque_admin
    assert copiar(bloque).splitlines() == [
        orden("/mapping/pci/gpu"),
        orden_token("/mapping/pci/gpu"),
    ]
    assert bloque.boton_copiar.text() == "Copiar las órdenes"
    assert FRASE_TOKEN in bloque.texto.text()


def test_con_token_la_cpu_elegida_copia_las_dos_ordenes(formulario):  # noqa: F811
    preparar(formulario, SIN_NADA, usuario=TOKEN)
    assert copiar(formulario.bloque_admin_cpu).splitlines() == [
        orden("/mapping/cpu"),
        orden_token("/mapping/cpu"),
    ]
    preparar_cpu = PermisosEfectivos(rutas={"/mapping/cpu/otra": {"Mapping.Use": 1}})
    preparar(formulario, preparar_cpu, usuario=TOKEN)
    elegir_cpu(formulario)
    assert orden_token("/mapping/cpu/gamer") in formulario.bloque_admin_cpu.texto.text()


# --- Sin permiso general: pci y usb, no /mapping --------------------------------------------------


@pytest.mark.parametrize("usuario", ["ana@pve", TOKEN])
def test_sin_permiso_general_no_se_pide_la_raiz_mapping(seccion, usuario):  # noqa: F811
    deshabilitar(seccion, usuario)
    bloque = seccion.bloque_admin_general
    lineas = copiar(bloque).splitlines()
    rutas = [linea.split()[3] for linea in lineas]
    assert rutas == ["/mapping/pci", "/mapping/usb"] * (2 if "!" in usuario else 1)
    assert not re.search(r"acl modify /mapping(?!/(pci|usb))", bloque.texto.text())


# --- Cambio de conexión ---------------------------------------------------------------------------


def _sin_rastro(bloque, anterior: str) -> None:
    QApplication.clipboard().setText("previo")
    bloque.copiar()
    assert anterior not in QApplication.clipboard().text()
    assert not visible(bloque) or anterior not in bloque.texto.text()


def test_tras_reiniciar_la_seccion_no_queda_el_usuario_anterior(seccion):  # noqa: F811
    abrir(seccion, pci("gpu"), SIN_NADA, TOKEN)
    deshabilitar(seccion, TOKEN)
    seccion.reiniciar()
    for bloque in (seccion.bloque_admin, seccion.bloque_admin_general):
        assert not visible(bloque)
        _sin_rastro(bloque, "ana@pve")
    seccion.establecer_usuario("bea@pam", SIN_NADA)
    general = seccion.bloque_admin_general
    assert copiar(general).splitlines() == [
        orden("/mapping/pci", "bea@pam"),
        orden("/mapping/usb", "bea@pam"),
    ]
    assert "ana@pve" not in general.texto.text()


def test_tras_reconectar_el_formulario_solo_lleva_el_usuario_nuevo(formulario):  # noqa: F811
    preparar(formulario, SIN_NADA, usuario=TOKEN)
    general = formulario.seccion_hardware.bloque_admin_general
    assert visible(formulario.bloque_admin_cpu) and visible(general)
    formulario.establecer_inventario(inv_origen(permisos_efectivos=SIN_NADA), reiniciar=True)
    for bloque in (formulario.bloque_admin_cpu, general):
        _sin_rastro(bloque, "ana@pve")
    formulario.establecer_usuario_conexion("bea@pam")
    for bloque in (formulario.bloque_admin_cpu, general):
        assert visible(bloque)
        assert "ana@pve" not in bloque.texto.text() and "bea@pam" in bloque.texto.text()
        assert "ana@pve" not in copiar(bloque) and "bea@pam" in copiar(bloque)
