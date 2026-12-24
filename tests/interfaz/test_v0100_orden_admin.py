"""La orden para el administrador cuando falta un permiso (RF-D5.2, 0.10.0).

Derivadas de docs/requisitos/fase-d.md (RF-D5.2) y del encargo de la 0.10.0: con el permiso
ausente se ve la orden ``pveum`` con el usuario de la conexión (nunca el secreto del token) y un
botón que copia solo la orden en texto plano; con el permiso no aparece nada; un usuario o un id
no seguros dejan un marcador y ningún botón. Sin red.
"""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from proxlaunch.interfaz.vistas.formulario_vm import FormularioVM
from proxlaunch.interfaz.vistas.orden_admin import BloqueOrdenAdmin
from proxlaunch.interfaz.vistas.seccion_hardware_cluster import SeccionHardwareCluster
from proxlaunch.nucleo.capacidades import capacidades_para
from proxlaunch.nucleo.hardware_cluster.modelos import (
    AsignacionPCI,
    EntradaMapeo,
    HardwareCluster,
    InfoHardwareCluster,
    Mapeo,
    ModeloCpu,
    TipoMapeo,
)
from proxlaunch.nucleo.modelos.catalogo import PermisosEfectivos
from proxlaunch.nucleo.modelos.inventario import Version
from proxlaunch.nucleo.opciones.disponibilidad_c import disponibilidad_fase_c
from proxlaunch.nucleo.opciones.disponibilidad_d import disponibilidad_fase_d
from proxlaunch.nucleo.opciones.modelos import OpcionD

from . import test_ventana_principal as _base
from .apoyo import sesion_falsa
from .apoyo_fase_b import textos_visibles
from .apoyo_mvp4 import inv_origen
from .test_ventana_principal import conectar

entorno = _base.entorno  # fixture base de la ventana

USUARIO = "ana@pve"
ROL = "--roles PVEMappingUser --users"


def orden(ruta: str, usuario: str = USUARIO) -> str:
    return f"pveum acl modify {ruta} {ROL} {usuario}"


def permisos(*rutas: tuple[str, str]) -> PermisosEfectivos:
    d: dict[str, dict[str, int]] = {"/vms": {"VM.Config.CPU": 1}}
    for ruta, priv in rutas:
        d.setdefault(ruta, {})[priv] = 1
    return PermisosEfectivos(rutas=d)


SIN_NADA = permisos(("/", "VM.Audit"))


def pci(*ids: str) -> InfoHardwareCluster:
    return InfoHardwareCluster(
        mapeos=tuple(Mapeo(TipoMapeo.PCI, i, "", (EntradaMapeo("pve1"),)) for i in ids)
    )


def visible(bloque: BloqueOrdenAdmin) -> bool:
    return not bloque.isHidden()


def con_boton(bloque: BloqueOrdenAdmin) -> bool:
    return visible(bloque) and not bloque.boton_copiar.isHidden()


def copiar(bloque: BloqueOrdenAdmin) -> str:
    """Pulsa el botón y devuelve el portapapeles (comprobando que es solo texto plano)."""
    portapapeles = QApplication.clipboard()
    portapapeles.clear()
    bloque.boton_copiar.click()
    datos = portapapeles.mimeData()
    assert datos.hasText() and not datos.hasHtml()
    return portapapeles.text()


# --- Sección «Hardware del clúster» ---------------------------------------------------------------


@pytest.fixture
def seccion(qtbot):
    s = SeccionHardwareCluster()
    qtbot.addWidget(s)
    s.show()
    return s


def abrir(s: SeccionHardwareCluster, info, perms, usuario: str = USUARIO) -> None:
    s.chk_activar.setChecked(True)
    s.establecer_info(info, perms)
    s.establecer_usuario(usuario, perms)


def deshabilitar(s: SeccionHardwareCluster, usuario: str = USUARIO) -> None:
    s.establecer_disponibilidad(disponibilidad_fase_d(None, SIN_NADA, None)[OpcionD.MAPEOS])
    s.establecer_usuario(usuario, SIN_NADA)


def test_sin_permiso_en_mapping_se_ve_la_orden_general_y_se_copia_solo_la_orden(seccion):
    deshabilitar(seccion)
    bloque = seccion.bloque_admin_general
    assert visible(bloque) and USUARIO in bloque.texto.text()
    rutas = ("/mapping/pci", "/mapping/usb")
    assert all(orden(r) in bloque.texto.text() for r in rutas)
    assert bloque.boton_copiar.text() == "Copiar las órdenes"
    assert copiar(bloque).splitlines() == [orden(r) for r in rutas]


def test_sin_usuario_conocido_no_aparece_ninguna_orden(seccion):
    seccion.establecer_disponibilidad(disponibilidad_fase_d(None, SIN_NADA, None)[OpcionD.MAPEOS])
    assert not visible(seccion.bloque_admin_general) and not visible(seccion.bloque_admin)


def test_con_permiso_no_aparece_nada(seccion):
    perms = permisos(("/mapping", "Mapping.Use"))
    abrir(seccion, pci("gpu-a2", "gpu-b"), perms)
    assert not visible(seccion.bloque_admin) and not visible(seccion.bloque_admin_general)
    assert "pveum" not in textos_visibles(seccion)


def test_con_permisos_desconocidos_no_aparece_nada(seccion):
    abrir(seccion, pci("gpu-a2"), None)
    assert not visible(seccion.bloque_admin) and not visible(seccion.bloque_admin_general)


def test_al_concederse_el_permiso_la_orden_desaparece(seccion):
    abrir(seccion, pci("gpu-a2"), SIN_NADA)
    assert visible(seccion.bloque_admin)
    seccion.establecer_usuario(USUARIO, permisos(("/mapping/pci/gpu-a2", "Mapping.Use")))
    assert not visible(seccion.bloque_admin)


def test_un_mapeo_sin_mapping_use_lleva_su_orden_con_su_ruta(seccion):
    perms = permisos(("/mapping/pci/otro", "Mapping.Use"))
    abrir(seccion, pci("gpu-a2", "otro"), perms)
    bloque = seccion.bloque_admin
    assert orden("/mapping/pci/gpu-a2") in bloque.texto.text()
    assert "/mapping/pci/otro " not in bloque.texto.text()
    assert copiar(bloque) == orden("/mapping/pci/gpu-a2")
    assert bloque.boton_copiar.text() == "Copiar la orden"


def test_un_mapeo_usb_lleva_la_ruta_usb(seccion):
    info = InfoHardwareCluster(
        mapeos=(Mapeo(TipoMapeo.USB, "llave-hasp", "", (EntradaMapeo("pve1"),)),)
    )
    abrir(seccion, info, SIN_NADA)
    assert copiar(seccion.bloque_admin) == orden("/mapping/usb/llave-hasp")


def test_tres_mapeos_se_detallan_todos_sin_linea_de_mas(seccion):
    abrir(seccion, pci("a", "b", "c"), SIN_NADA)
    texto = seccion.bloque_admin.texto.text()
    assert all(orden(f"/mapping/pci/{i}") in texto for i in "abc")
    assert "Hay más" not in texto
    assert seccion.bloque_admin.boton_copiar.text() == "Copiar las órdenes"


@pytest.mark.parametrize("n", [4, 12])
def test_mas_de_tres_se_detallan_tres_y_el_boton_copia_todas(seccion, n):
    ids = [f"m{i:02d}" for i in range(n)]
    abrir(seccion, pci(*ids), SIN_NADA)
    bloque = seccion.bloque_admin
    texto = bloque.texto.text()
    assert texto.count("pveum acl modify") == 3
    assert "Hay más" in texto and f"({n - 3})" in texto
    assert copiar(bloque).splitlines() == [orden(f"/mapping/pci/{i}") for i in ids]


def test_un_mapeo_elegido_de_un_lote_que_no_esta_listado_tambien_se_pide(seccion):
    seccion.establecer_info(pci("gpu-a2"), permisos(("/mapping/pci/gpu-a2", "Mapping.Use")))
    seccion.establecer_usuario(USUARIO, permisos(("/mapping/pci/gpu-a2", "Mapping.Use")))
    seccion.establecer_valor(HardwareCluster(pci=(AsignacionPCI("borrado"),)))
    assert copiar(seccion.bloque_admin) == orden("/mapping/pci/borrado")


@pytest.mark.parametrize(
    "usuario",
    ["ana@pve; rm -r /", "$(id)@pve", "ana bo@pve", "ana@pve\nx", "a" * 200],
)
def test_usuario_no_seguro_deja_marcador_y_no_ofrece_copiar(seccion, usuario):
    deshabilitar(seccion, usuario)
    bloque = seccion.bloque_admin_general
    assert visible(bloque) and not con_boton(bloque)
    assert "usuario@pve" in bloque.texto.text() and usuario not in bloque.texto.text()
    QApplication.clipboard().setText("previo")
    bloque.copiar()
    assert QApplication.clipboard().text() == "previo"


@pytest.mark.parametrize("malo", ["a;b", "x y", "$(id)", "<b>", "a" * 100])
def test_id_no_seguro_deja_marcador_y_no_ofrece_copiar(seccion, malo):
    abrir(seccion, pci(malo), SIN_NADA)
    bloque = seccion.bloque_admin
    assert visible(bloque) and not con_boton(bloque)
    assert "/mapping/pci/<mapeo>" in bloque.texto.text()
    assert f"/mapping/pci/{malo}" not in bloque.texto.text()


def test_un_id_no_seguro_no_se_cuela_en_lo_copiado_junto_a_uno_seguro(seccion):
    abrir(seccion, pci("a;reboot", "bueno"), SIN_NADA)
    assert copiar(seccion.bloque_admin) == orden("/mapping/pci/bueno")


# --- «Tipo de CPU» en el formulario ---------------------------------------------------------------


@pytest.fixture
def formulario(qtbot):
    f = FormularioVM()
    qtbot.addWidget(f)
    f.show()
    return f


def preparar(f: FormularioVM, perms, version=(9, 2), usuario: str = USUARIO) -> None:
    v = Version(f"{version[0]}.{version[1]}", version[0], version[1], 0)
    inv = inv_origen(version=version, permisos_efectivos=perms)
    caps = capacidades_para(v, None)
    f.establecer_inventario(inv)
    f.establecer_modo(True)
    f.establecer_disponibilidad_c(disponibilidad_fase_c(perms, caps), caps)
    f.establecer_disponibilidad_d(disponibilidad_fase_d(caps, perms, inv))
    f.establecer_usuario_conexion(usuario)


def elegir_cpu(f: FormularioVM, nombre: str = "custom-gamer") -> None:
    modelos = (ModeloCpu(nombre, True),)
    f.establecer_cpus({"pve": modelos}, {})
    indice = f.combo_cpu.findData(nombre)
    assert indice >= 0, "la CPU personalizada debería estar en la lista"
    f.combo_cpu.setCurrentIndex(indice)


def test_92_cpu_personalizada_sin_permiso_muestra_la_orden_de_ese_modelo(formulario):
    preparar(formulario, permisos(("/mapping/cpu/otra", "Mapping.Use")))
    elegir_cpu(formulario)
    bloque = formulario.bloque_admin_cpu
    assert orden("/mapping/cpu/gamer") in bloque.texto.text()
    assert copiar(bloque) == orden("/mapping/cpu/gamer")


def test_al_volver_a_un_tipo_normal_la_orden_desaparece(formulario):
    preparar(formulario, permisos(("/mapping/cpu/otra", "Mapping.Use")))
    elegir_cpu(formulario)
    formulario.combo_cpu.setCurrentIndex(formulario.combo_cpu.findData("x86-64-v2-AES"))
    assert not visible(formulario.bloque_admin_cpu)


def test_92_cpu_personalizada_con_permiso_no_muestra_nada(formulario):
    preparar(formulario, permisos(("/mapping/cpu/gamer", "Mapping.Use")))
    elegir_cpu(formulario)
    assert not visible(formulario.bloque_admin_cpu)


def test_92_sin_permiso_en_ningun_modelo_pide_la_ruta_general(formulario):
    preparar(formulario, SIN_NADA)
    bloque = formulario.bloque_admin_cpu
    assert visible(bloque) and USUARIO in bloque.texto.text()
    assert copiar(bloque) == orden("/mapping/cpu")


@pytest.mark.parametrize("version", [(8, 4), (9, 1)])
def test_antes_de_92_se_explica_sys_audit_sin_boton(formulario, version):
    preparar(formulario, SIN_NADA, version)
    bloque = formulario.bloque_admin_cpu
    assert visible(bloque) and not con_boton(bloque)
    assert "Sys.Audit" in bloque.texto.text() and "/nodes" in bloque.texto.text()
    assert USUARIO in bloque.texto.text() and "/mapping" not in bloque.texto.text()


@pytest.mark.parametrize("version", [(8, 4), (9, 1)])
def test_antes_de_92_con_sys_audit_no_muestra_nada(formulario, version):
    preparar(formulario, permisos(("/nodes", "Sys.Audit")), version)
    assert not visible(formulario.bloque_admin_cpu)


def test_con_permisos_desconocidos_no_hay_orden_de_cpu(formulario):
    preparar(formulario, None)
    elegir_cpu(formulario)
    assert not visible(formulario.bloque_admin_cpu)


def test_la_orden_de_cpu_es_una_opcion_avanzada(formulario):
    preparar(formulario, SIN_NADA)
    formulario.establecer_modo(False)
    assert not visible(formulario.bloque_admin_cpu)
    formulario.establecer_modo(True)
    assert visible(formulario.bloque_admin_cpu)


def test_usuario_no_seguro_en_la_cpu_no_ofrece_copiar(formulario):
    preparar(formulario, SIN_NADA, usuario="ana@pve && reboot")
    bloque = formulario.bloque_admin_cpu
    assert visible(bloque) and not con_boton(bloque)
    assert "reboot" not in bloque.texto.text()


def test_tras_reiniciar_no_queda_la_orden_del_servidor_anterior(formulario):
    preparar(formulario, SIN_NADA)
    formulario.establecer_inventario(inv_origen(), reiniciar=True)
    assert not visible(formulario.bloque_admin_cpu)


# --- Ventana: el usuario de la conexión llega a las órdenes, sin el secreto del token -------------


@pytest.mark.parametrize("version", [(9, 2)])
def test_la_ventana_pone_el_usuario_de_la_conexion_y_la_orden_de_su_token(qtbot, entorno, version):
    perms = permisos(("/", "VM.Audit"))
    entorno.inv = inv_origen(version=version, permisos_efectivos=perms)
    conectar(qtbot, entorno, sesion_falsa(version=version))  # usuario efectivo: ana@pve!lab
    f = entorno.ventana.formulario
    general = f.seccion_hardware.bloque_admin_general
    casos = (
        (general, ("/mapping/pci", "/mapping/usb")),
        (f.bloque_admin_cpu, ("/mapping/cpu",)),
    )
    for bloque, rutas in casos:
        ordenes = [orden(r) for r in rutas]
        ordenes += [
            f"pveum acl modify {r} --roles PVEMappingUser --tokens ana@pve!lab" for r in rutas
        ]
        # El hardware del clúster llega en segundo plano: en Windows puede tardar algo más.
        qtbot.waitUntil(lambda b=bloque: bool(b.texto.text()), timeout=4000)
        assert all(o in bloque.texto.text() for o in ordenes)
        assert copiar(bloque).splitlines() == ordenes
