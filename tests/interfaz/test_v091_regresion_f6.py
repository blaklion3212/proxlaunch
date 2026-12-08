# ruff: noqa: E501
"""Regresiones de la fase 6 de 0.9.1 (discos thin) y de la compatibilidad con Proxmox 9.3, en la interfaz.

Cada prueba fija un hallazgo corregido tras las pruebas y la revisión. Los textos, el resumen, el
formulario y la ventana son los reales; solo se simulan la red y el servidor.
"""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from proxlaunch.interfaz import textos, textos_t
from proxlaunch.interfaz import ventana_principal as vp
from proxlaunch.interfaz.trabajadores import comprobar_vmid
from proxlaunch.interfaz.vistas.formulario_vm import FormularioVM
from proxlaunch.interfaz.vistas.resumen import ResumenVM
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.lote.modelos import (
    ElementoPlan,
    EntradaLibro,
    EstadoMV,
    Plan,
    Problema,
    Severidad,
)
from proxlaunch.nucleo.modelos.inventario import ConfigStorage
from proxlaunch.nucleo.ocupacion.modelos import DiscoOcupacion, Ocupacion, OcupacionStorage
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM
from proxlaunch.nucleo.servicios.conexion import Aviso, CodigoAviso
from proxlaunch.nucleo.validacion import Problema as ProblemaVM

from . import test_ventana_principal as _base
from .apoyo_v091 import cfg_en, inv_con_storages, pintar, reserva, zfs
from .apoyo_ventana_lote import crear_lote, esperar_fin, preparar_lote, ver_resumen
from .test_lote_ventana_uno import crear_incierto
from .test_ventana_principal import conectar, crear_y_esperar, poner_nombre
from .test_ventana_principal_f7 import _comprobar_y_esperar

entorno = _base.entorno
EM = EstadoMV


@pytest.fixture
def resumen(qtbot):
    r = ResumenVM()
    qtbot.addWidget(r)
    r.show()
    return r


@pytest.fixture
def formulario(qtbot, inv_cluster):
    f = FormularioVM()
    qtbot.addWidget(f)
    f.show()
    f.establecer_inventario(inv_cluster)
    return f


# =====================================================================================================
# 1: ALTO-1 diferencia_planes con avisos de confirmación nuevos o mayores
# =====================================================================================================


def plan_con(*problemas: Problema) -> Plan:
    return Plan(
        id_lote="x",
        definicion=None,  # type: ignore[arg-type]
        elementos=(),
        vmids_saltados=(),
        reparto={},
        uso={},
        problemas=tuple(problemas),
        capacidad_maxima=None,
        generado_en=0.0,
        version_validacion=(9, 2),
    )


def vt(regla="V-T01", storage="zfs1", discos="2", gib="64") -> Problema:
    return Problema(
        regla,
        Severidad.AVISO_CONFIRMABLE,
        "discos",
        {"storage": storage, "discos": discos, "gib": gib, "orden": ""},
    )


def vl10(pedido="1000") -> Problema:
    return Problema(
        "V-L10",
        Severidad.AVISO_CONFIRMABLE,
        "discos",
        {"ambito": "nodo", "storage": "lvm1", "pedido_bytes": pedido},
    )


def test_alto_1_un_vt01_nuevo_en_el_plan_replanificado_es_una_diferencia():
    texto = vp.diferencia_planes(plan_con(), plan_con(vt()))
    assert "sparse" in texto and "confirmar" in texto


def test_alto_1_un_vt02_nuevo_tambien_es_una_diferencia():
    assert vp.diferencia_planes(plan_con(), plan_con(vt("V-T02")))


def test_alto_1_mas_discos_o_mas_gib_en_el_mismo_storage_es_una_diferencia():
    antes = plan_con(vt(discos="2", gib="64"))
    assert vp.diferencia_planes(antes, plan_con(vt(discos="3", gib="64")))
    assert vp.diferencia_planes(antes, plan_con(vt(discos="2", gib="96")))


def test_alto_1_un_storage_distinto_con_el_mismo_aviso_es_una_diferencia():
    assert vp.diferencia_planes(plan_con(vt(storage="a")), plan_con(vt(storage="b")))


def test_alto_1_el_mismo_aviso_o_uno_menor_no_es_una_diferencia():
    antes = plan_con(vt(discos="2", gib="64"))
    assert vp.diferencia_planes(antes, plan_con(vt(discos="2", gib="64"))) == ""
    assert vp.diferencia_planes(antes, plan_con(vt(discos="1", gib="32"))) == ""
    assert vp.diferencia_planes(antes, plan_con()) == ""


def test_alto_1_un_vl10_confirmable_nuevo_o_mayor_es_una_diferencia():
    assert "espacio" in vp.diferencia_planes(plan_con(), plan_con(vl10()))
    assert vp.diferencia_planes(plan_con(vl10("1000")), plan_con(vl10("2000")))
    assert vp.diferencia_planes(plan_con(vl10("1000")), plan_con(vl10("1000"))) == ""


def test_alto_1_un_vl10_que_solo_advierte_no_pide_volver_a_confirmar():
    aviso = dataclasses.replace(vl10(), severidad=Severidad.AVISO)
    assert vp.diferencia_planes(plan_con(), plan_con(aviso)) == ""


def test_alto_1_un_dato_ilegible_se_trata_como_distinto():
    assert vp.diferencia_planes(plan_con(vt()), plan_con(vt(discos="x")))


# =====================================================================================================
# 5: BAJO-2 la casilla de V-T01/V-T02 depende de storage, discos y GiB
# =====================================================================================================


def test_bajo_2_si_crece_lo_que_reserva_la_casilla_marcada_se_desmarca(resumen):
    inv = inv_con_storages(zfs(sparse=False))
    pintar(resumen, cfg_en("zfs1", 32), inv)
    resumen.casilla_sparse.setChecked(True)
    pintar(resumen, cfg_en("zfs1", 32), inv)
    assert resumen.casilla_sparse.isChecked()  # lo mismo: la marca se conserva
    pintar(resumen, cfg_en("zfs1", 64), inv)  # mismo storage y un disco, el doble de GiB
    assert not resumen.casilla_sparse.isChecked()
    assert not resumen.boton_crear.isEnabled()


def test_bajo_2_la_clave_incluye_el_storage_los_discos_y_los_gib(resumen):
    pintar(resumen, cfg_en("zfs1", 32), inv_con_storages(zfs(sparse=False)))
    assert resumen.clave_sparse == (("V-T01", "zfs1", "1", "32"),)


def test_bajo_2_sin_zfs_afectado_no_hay_clave(resumen):
    pintar(resumen, cfg_en("local-lvm", 32), inv_con_storages(zfs(sparse=False)))
    assert resumen.clave_sparse == ()


def test_bajo_2_clave_sparse_ignora_otros_codigos():
    otros = [ProblemaVM("disco", "V-06", Severidad.AVISO_CONFIRMABLE, {})]
    assert textos_t.clave_sparse(otros) == ()


# =====================================================================================================
# 4 / 5: la ventana relee GET /storage y revalida V-T antes de crear, simular o lanzar un lote
# =====================================================================================================


def con_zfs(entorno, sparse=True):
    """Añade un ZFS a pve1: sin ningún ZFS la ventana no relee ``GET /storage``."""
    z = zfs("zfs1", sparse=sparse)
    entorno.inv.storages["pve1"] = (*entorno.inv.storages["pve1"], z)
    entorno.inv.storages_todos["pve1"] = entorno.inv.storages["pve1"]


def _espiar_relectura(monkeypatch, config=None):
    llamadas: list[object] = []

    def releer(sesion):
        llamadas.append(sesion)
        return config

    monkeypatch.setattr(vp, "releer_config_storages", releer)
    return llamadas


def test_medio_2_crear_una_maquina_relee_get_storage_una_vez_antes_de_enviar(
    qtbot, entorno, monkeypatch
):
    con_zfs(entorno)
    llamadas = _espiar_relectura(monkeypatch)
    v = entorno.ventana
    conectar(qtbot, entorno)
    poner_nombre(qtbot, v)
    crear_y_esperar(qtbot, v)
    assert len(llamadas) == 1
    assert entorno.creacion.llamadas_crear == 1


def test_medio_2_si_la_relectura_falla_se_conserva_lo_anterior_y_se_crea(
    qtbot, entorno, monkeypatch
):
    con_zfs(entorno)

    def falla(sesion):
        raise RuntimeError("sin red")

    monkeypatch.setattr(vp, "releer_config_storages", falla)
    v = entorno.ventana
    conectar(qtbot, entorno)
    poner_nombre(qtbot, v)
    crear_y_esperar(qtbot, v)
    assert entorno.creacion.llamadas_crear == 1


def test_bajo_2_crear_revalida_y_no_envia_si_lo_que_reserva_ya_no_es_lo_confirmado(
    qtbot, entorno, monkeypatch
):
    _espiar_relectura(monkeypatch)
    v = entorno.ventana
    conectar(qtbot, entorno)
    poner_nombre(qtbot, v)
    qtbot.waitUntil(lambda: v.resumen.boton_crear.isEnabled(), timeout=2000)
    # Entre la última validación y el clic el formulario pasó a reservar espacio en un ZFS.
    monkeypatch.setattr(
        v, "_clave_sparse_de", lambda cfg, sesion, inv: (("V-T01", "zfs1", "1", "64"),)
    )
    v.resumen.boton_crear.click()
    qtbot.waitUntil(lambda: not v._creando, timeout=2000)
    assert entorno.creacion.llamadas_crear == 0
    assert "cambiaron" in v.statusBar().currentMessage()
    assert v.resumen.boton_crear.isEnabled() or v._timer_validar.isActive()


def test_bajo_2_crear_con_la_misma_clave_confirmada_envia(qtbot, entorno, monkeypatch):
    _espiar_relectura(monkeypatch)
    v = entorno.ventana
    conectar(qtbot, entorno)
    poner_nombre(qtbot, v)
    visto = []
    original = v._clave_sparse_de

    def espiar(cfg, sesion, inv):
        clave = original(cfg, sesion, inv)
        visto.append(clave)
        return clave

    monkeypatch.setattr(v, "_clave_sparse_de", espiar)
    crear_y_esperar(qtbot, v)
    assert visto == [()] and entorno.creacion.llamadas_crear == 1


def test_medio_2_releer_sparse_aplica_el_cambio_al_inventario_y_avisa(qtbot, entorno, monkeypatch):
    con_zfs(entorno, sparse=False)
    _espiar_relectura(monkeypatch, {"zfs1": ConfigStorage(sparse=True, pool="rpool/data")})
    v = entorno.ventana
    conectar(qtbot, entorno)
    cambios: list[bool] = []
    v._releer_sparse_y(cambios.append)
    qtbot.waitUntil(lambda: bool(cambios), timeout=2000)
    assert cambios == [True]
    assert next(s for s in v._inv.storages["pve1"] if s.id == "zfs1").sparse is True


def test_medio_2_sin_ningun_zfs_no_hay_peticion_y_se_sigue_en_el_acto(qtbot, entorno, monkeypatch):
    llamadas = _espiar_relectura(monkeypatch, {"local-lvm": ConfigStorage()})
    v = entorno.ventana
    conectar(qtbot, entorno)
    cambios: list[bool] = []
    v._releer_sparse_y(cambios.append)
    assert cambios == [False] and llamadas == []


def test_medio_2_releer_sparse_sin_cambios_avisa_falso(qtbot, entorno, monkeypatch):
    con_zfs(entorno)
    _espiar_relectura(monkeypatch, {"local-lvm": ConfigStorage()})
    v = entorno.ventana
    conectar(qtbot, entorno)
    cambios: list[bool] = []
    v._releer_sparse_y(cambios.append)
    qtbot.waitUntil(lambda: bool(cambios), timeout=2000)
    assert cambios == [False]


def test_medio_2_ver_el_resumen_del_lote_relee_get_storage_antes_de_planificar(
    qtbot, entorno, monkeypatch
):
    con_zfs(entorno)
    llamadas = _espiar_relectura(monkeypatch)
    preparar_lote(qtbot, entorno, cantidad=3)
    ver_resumen(qtbot, entorno.ventana)
    assert len(llamadas) == 1  # una petición por planificación


def test_medio_2_simular_relee_get_storage_antes_de_simular(qtbot, entorno, monkeypatch):
    con_zfs(entorno)
    llamadas = _espiar_relectura(monkeypatch)
    v = entorno.ventana
    preparar_lote(qtbot, entorno, cantidad=3)
    ver_resumen(qtbot, v)
    antes = len(llamadas)
    v.resumen_lote.boton_simular.click()
    qtbot.waitUntil(lambda: v.resumen_lote.es_simulacion and not v._planificando, timeout=4000)
    assert len(llamadas) == antes + 1


def test_medio_2_crear_el_lote_con_plan_vigente_relee_y_sigue_si_nada_cambio(
    qtbot, entorno, monkeypatch
):
    con_zfs(entorno)
    llamadas = _espiar_relectura(monkeypatch)
    v = entorno.ventana
    preparar_lote(qtbot, entorno, cantidad=2)
    ver_resumen(qtbot, v)
    antes = len(llamadas)
    crear_lote(qtbot, v)
    esperar_fin(qtbot, v)
    assert len(llamadas) == antes + 1
    assert v._lote is not None and not v._lote.modo_uno


def test_medio_2_si_sparse_cambio_antes_de_crear_el_lote_se_vuelve_a_planificar(
    qtbot, entorno, monkeypatch
):
    v = entorno.ventana
    preparar_lote(qtbot, entorno, cantidad=2)
    ver_resumen(qtbot, v)
    plan = v.resumen_lote.plan
    replanificados, iniciados = [], []
    monkeypatch.setattr(v, "_replanificar", replanificados.append)
    monkeypatch.setattr(v, "_confirmar_e_iniciar", iniciados.append)
    monkeypatch.setattr(v, "_releer_sparse_y", lambda continuar: continuar(True))
    v._crear_lote_solicitado()
    assert replanificados == [plan] and iniciados == []
    v._iniciando_lote = False
    monkeypatch.setattr(v, "_releer_sparse_y", lambda continuar: continuar(False))
    v._crear_lote_solicitado()
    assert iniciados == [plan]


# =====================================================================================================
# 3: MEDIO-1 la ventana aplica la config guardada en el inventario al recuperar un nodo
# =====================================================================================================


def test_medio_1_un_nodo_recuperado_conserva_sparse_aunque_no_hubiera_previos(qtbot, entorno):
    v = entorno.ventana
    entorno.inv.errores_por_nodo = {}
    conectar(qtbot, entorno)
    inv = v._inv
    inv.config_storages = {"zfs9": ConfigStorage(sparse=True, pool="tank/x")}
    inv.errores_por_nodo = {"pve2": ErrorProxLaunch(CodigoError.NODO_NO_DISPONIBLE)}
    crudo = [zfs("zfs9", sparse=None, pool=None)]
    v._tras_reintento(
        v._sesion, ({"pve2": (crudo, [], crudo, SimpleNamespace(vnets=(), error=None))}, {})
    )
    (st,) = inv.storages["pve2"]
    assert (st.sparse, st.pool) == (True, "tank/x")
    assert inv.storages_todos["pve2"][0].sparse is True


# =====================================================================================================
# 2: ALTO-2 una MV individual dudosa que resulta creada muestra sus órdenes ZFS
# =====================================================================================================


def test_alto_2_comprobar_una_maquina_individual_dudosa_que_existe_lee_sus_reservas(
    qtbot, entorno, monkeypatch
):
    leidas = []

    def leer(sesion, cfg, inv, nodo):
        leidas.append((cfg.vmid, nodo))
        return (
            reserva(
                cfg.vmid,
                storage="zfs1",
                ordenes=(f"zfs set refreservation=none rpool/data/vm-{cfg.vmid}-disk-0",),
            ),
        )

    monkeypatch.setattr(vp, "leer_reservas_de_vm", leer)
    v = crear_incierto(qtbot, entorno, existe=None)
    assert v._lote.libro.instantanea()[0].estado == EM.CONEXION_PERDIDA
    assert not v.progreso.panel_reservas.isVisible()
    entorno.cliente.configs[101] = {
        "name": "srv-web-01",
        "tags": f"proxlaunch;lote-{v._lote.plan.id_lote}",
    }
    entorno.creacion.respuesta_existe_vm = True
    _comprobar_y_esperar(qtbot, v)
    qtbot.waitUntil(lambda: v.progreso.panel_reservas.isVisible(), timeout=3000)
    assert leidas == [(101, "pve1")]
    assert [r.vmid for r in v._lote.libro.reservas()] == [101]
    assert any("refreservation=none" in o for o in v.progreso.panel_reservas.ordenes_todas())


def test_alto_2_comprobar_una_dudosa_que_no_existe_no_lee_reservas(qtbot, entorno, monkeypatch):
    leidas = []
    monkeypatch.setattr(vp, "leer_reservas_de_vm", lambda *a: leidas.append(a) or ())
    v = crear_incierto(qtbot, entorno, existe=None)
    entorno.creacion.respuesta_existe_vm = False
    _comprobar_y_esperar(qtbot, v)
    assert leidas == [] and not v.progreso.panel_reservas.isVisible()


# =====================================================================================================
# 12: aviso breve en el progreso del lote que remite al informe
# =====================================================================================================


def test_texto_aviso_de_reservas_del_lote_remite_al_informe():
    uno = textos_t.texto_aviso_reservas_lote(1)
    varios = textos_t.texto_aviso_reservas_lote(5)
    assert uno.startswith("1 máquina tiene") and varios.startswith("5 máquinas tienen")
    assert "informe" in uno and "informe" in varios


def test_el_progreso_del_lote_avisa_al_terminar_si_hay_reservas(qtbot, entorno, monkeypatch):
    v = entorno.ventana
    preparar_lote(qtbot, entorno, cantidad=2)
    ver_resumen(qtbot, v)
    crear_lote(qtbot, v)
    esperar_fin(qtbot, v)
    assert "informe" not in v.progreso_lote._aviso.text()  # sin reservas, sin aviso
    for e in v._lote.libro.instantanea():
        v._lote.libro.registrar_reservas(e.elemento.vmid, (reserva(e.elemento.vmid),))
    v._finalizar_lote()
    assert "2 máquinas tienen discos que reservan" in v.progreso_lote._aviso.text()


# =====================================================================================================
# 11 / 7: textos de la fase (EFI/TPM, dónde ejecutar las órdenes, clon enlazado, volúmenes no válidos)
# =====================================================================================================


def test_bajo_5_efi_o_tpm_solos_no_dicen_0_gib():
    prm = {"storage": "zfs1", "discos": "1", "gib": "0", "orden": ""}
    texto = textos_t.texto_problema_t(
        ProblemaVM("discos", "V-T01", Severidad.AVISO_CONFIRMABLE, prm)
    )
    assert "1 disco pequeño (menos de 1 GiB)" in texto and "0 GiB" not in texto


def test_bajo_5_dos_discos_pequenos_tampoco_dicen_0_gib():
    prm = {"storage": "zfs1", "discos": "2", "gib": "0", "orden": ""}
    texto = textos_t.texto_problema_t(
        ProblemaVM("discos", "V-T02", Severidad.AVISO_CONFIRMABLE, prm)
    )
    assert "2 discos pequeños (menos de 1 GiB en total)" in texto and "0 GiB" not in texto


def test_bajo_5_un_disco_normal_conserva_el_formato_con_gib():
    prm = {"storage": "zfs1", "discos": "2", "gib": "40", "orden": ""}
    texto = textos_t.texto_problema_t(
        ProblemaVM("discos", "V-T01", Severidad.AVISO_CONFIRMABLE, prm)
    )
    assert "2 discos, 40 GiB en total" in texto


def test_bajo_5_el_resumen_por_storage_y_la_linea_de_disco_dicen_menos_de_1_gib():
    t = textos_t.texto_ocupacion_storage(OcupacionStorage("zfs1", 1, 0.0, Ocupacion.RESERVA_TOTAL))
    assert "menos de 1 GiB" in t and "0 GiB" not in t
    d = DiscoOcupacion("efidisk0", "zfs1", 0.004, Ocupacion.RESERVA_TOTAL, "sin_sparse")
    assert "reserva todo su tamaño (menos de 1 GiB)" in textos_t.texto_ocupacion(d)


def test_bajo_5_la_nota_de_ejecucion_dice_nodo_proxmox_sin_zfs_remoto():
    r = reserva(101, storage="local-zfs")
    assert "en el nodo Proxmox" in textos_t.texto_nota_no_ejecuta([r])
    assert textos_t.texto_nota_no_ejecuta() == textos_t.texto_nota_no_ejecuta([r])


def test_bajo_5_la_nota_de_ejecucion_con_zfs_sobre_iscsi_nombra_el_servidor_de_almacenamiento():
    r = reserva(101, storage="san", remoto="10.0.0.9")
    nota = textos_t.texto_nota_no_ejecuta([r])
    assert "servidor de almacenamiento 10.0.0.9" in nota
    assert "en el nodo Proxmox." not in nota  # no contradice la nota de cada máquina


def test_bajo_5_la_nota_con_remoto_sin_portal_no_inventa_un_servidor():
    nota = textos_t.texto_nota_no_ejecuta([reserva(101, storage="san", remoto="")])
    assert "servidor de almacenamiento;" in nota


def test_bajo_5_la_nota_mezclada_remite_a_lo_que_dice_cada_maquina():
    nota = textos_t.texto_nota_no_ejecuta([reserva(101), reserva(102, storage="san", remoto="p")])
    assert "donde indica su máquina" in nota


def test_bajo_5_el_bloque_en_texto_plano_usa_la_nota_segun_el_remoto():
    texto = "\n".join(textos_t.texto_bloque_reservas([reserva(101, storage="san", remoto="p")]))
    assert "servidor de almacenamiento p" in texto


def test_reg_t_2_la_etiqueta_del_clon_enlazado_no_promete_reserva():
    d = DiscoOcupacion(
        "clon[scsi0]", "zfs1", 8.0, Ocupacion.RESERVA_TOTAL, "enlazado", enlazado=True
    )
    assert textos_t.texto_ocupacion(d) == "comparte el disco base; no reserva espacio"


def test_reg_t_1_los_volumenes_no_validos_se_explican_sin_interpolar_nada():
    r = ReservaVM(1, "m", "pve1", "local-zfs", volumenes_invalidos=2)
    (linea,) = textos_t.lineas_reserva(r)
    assert "«local-zfs»" in linea.texto and "2 disco(s)" in linea.texto and linea.copiar is None
    assert "pvesm set" not in linea.texto


# =====================================================================================================
# 13 a 20: Proxmox 9.3 en la interfaz
# =====================================================================================================


def test_medio_3_el_aviso_de_rango_agotado_tiene_texto_claro():
    t = textos.texto_aviso(Aviso(CodigoAviso.VMID_RANGO_AGOTADO, {"lower": "100", "upper": "200"}))
    assert "100 a 200" in t and "administrador" in t


def test_medio_4_el_error_de_lote_fuera_de_politica_dice_el_rango_y_no_elige_uno_mas_bajo():
    e = ErrorProxLaunch(
        CodigoError.LOTE_VMIDS_FUERA_DE_POLITICA, {"n": "5", "inicio": "102", "upper": "105"}
    )
    t = textos.texto_error(e)
    assert t.startswith("No hay 5 números libres dentro del rango que permite el clúster")
    assert "menores que 105" in t and "Elige uno más bajo" not in t


def test_medio_4_con_los_dos_limites_el_texto_dice_de_l_a_u():
    e = ErrorProxLaunch(
        CodigoError.LOTE_VMIDS_FUERA_DE_POLITICA,
        {"n": "5", "inicio": "102", "lower": "100", "upper": "105"},
    )
    assert "(100 a 105)" in textos.texto_error(e)


def test_medio_4_sin_limites_conocidos_no_deja_un_parentesis_vacio():
    e = ErrorProxLaunch(CodigoError.LOTE_VMIDS_FUERA_DE_POLITICA, {"n": "5", "inicio": "102"})
    t = textos.texto_error(e)
    assert "()" not in t and "{" not in t


def test_medio_5_una_sesion_caducada_con_token_explica_la_politica_de_tokens():
    e = ErrorProxLaunch(CodigoError.CREDENCIALES_INVALIDAS, {"token": "1"})
    assert "caducado" in textos.texto_error(e) and "política de tokens" in textos.texto_error(e)


def test_bajo_1_el_vmid_usado_antes_en_un_lote_tiene_su_propio_texto():
    t = textos.texto_vmid_ocupado_en_lote("9120", "usado_antes")
    assert t == (
        "El número 9120 ya se usó antes en el clúster y no se puede repetir. Esta máquina no se creó."
    )
    assert "lo usó otra persona" in textos.texto_vmid_ocupado_en_lote("9120")


def test_bajo_1_la_tabla_del_lote_usa_el_texto_de_usado_antes():
    from proxlaunch.interfaz.modelos_tabla import detalle_entrada

    el = ElementoPlan(0, "web-01", 9120, "pve1", cfg_en("local-lvm", 8))
    error = ErrorProxLaunch(CodigoError.VMID_OCUPADO, {"vmid": "9120", "motivo": "usado_antes"})
    entrada = dataclasses.replace(EntradaLibro(el), estado=EstadoMV.ERROR, error=error)
    assert "ya se usó antes en el clúster y no se puede repetir" in detalle_entrada(entrada)
    ocupado = dataclasses.replace(
        entrada, error=ErrorProxLaunch(CodigoError.VMID_OCUPADO, {"vmid": "9120"})
    )
    assert "lo usó otra persona" in detalle_entrada(ocupado)


def test_bajo_1_v03_conserva_el_motivo_usado_antes():
    p = ProblemaVM("vmid", "V-03", Severidad.ERROR, {"vmid": "9120", "motivo": "usado_antes"})
    assert "ya se usó antes" in textos.texto_problema(p)


def test_bajo_1_v03_fuera_de_politica_dice_el_limite():
    p = ProblemaVM(
        "vmid",
        "V-03",
        Severidad.ERROR,
        {"vmid": "9130", "motivo": "fuera_de_politica", "limite": "superior", "upper": "9125"},
    )
    t = textos.texto_problema(p)
    assert "9125" in t and "máximo" in t


def test_qa_bajo_5_el_error_de_registro_del_vmid_tiene_texto_claro():
    t = textos.texto_error(ErrorProxLaunch(CodigoError.VMID_NO_REGISTRADO, {"vmid": "9120"}))
    assert "9120" in t and "no creó la máquina" in t


def test_seg_bajo_4_la_huella_cambiada_pide_comparar_con_pvenode_cert_info():
    t = textos.texto_error(ErrorProxLaunch(CodigoError.HUELLA_CAMBIADA))
    assert "pvenode cert info" in t and "SHA-256" in t and "antes de aceptar" in t
    assert "pvecm ca rotate" in t  # lo que ya decía se conserva


# --- 20: comprobación en vivo del VMID del formulario --------------------------------------------


class _ClienteNextId:
    def __init__(self, error=None, siguiente="9130"):
        self.error = error
        self.siguiente = siguiente

    def proximo_vmid(self, sugerido=None):
        if sugerido is not None and self.error is not None:
            raise self.error
        if sugerido is None and isinstance(self.siguiente, BaseException):
            raise self.siguiente
        return self.siguiente


def _sesion_nextid(**kw):
    return SimpleNamespace(cliente=_ClienteNextId(**kw))


def test_comprobar_vmid_libre_devuelve_none_en_el_motivo():
    assert comprobar_vmid(_sesion_nextid(), 9120) == (9120, None, None)


def test_comprobar_vmid_ocupado_sugiere_el_siguiente_sin_motivo():
    err = ErrorProxLaunch(CodigoError.VMID_OCUPADO, {"vmid": "9120"})
    assert comprobar_vmid(_sesion_nextid(error=err), 9120) == (9120, "9130", {})


def test_comprobar_vmid_usado_antes_lleva_el_motivo():
    err = ErrorProxLaunch(CodigoError.VMID_OCUPADO, {"vmid": "9120", "motivo": "usado_antes"})
    assert comprobar_vmid(_sesion_nextid(error=err), 9120) == (
        9120,
        "9130",
        {"motivo": "usado_antes"},
    )


def test_comprobar_vmid_fuera_de_politica_lleva_los_limites_y_no_sugiere():
    err = ErrorProxLaunch(
        CodigoError.VMID_FUERA_DE_POLITICA,
        {"vmid": "9130", "limite": "superior", "upper": "9125", "otro": "x"},
    )
    assert comprobar_vmid(_sesion_nextid(error=err), 9130) == (
        9130,
        None,
        {"motivo": "fuera_de_politica", "limite": "superior", "upper": "9125"},
    )


def test_comprobar_vmid_con_el_rango_agotado_no_rompe_y_sigue_marcando_el_ocupado():
    err = ErrorProxLaunch(CodigoError.VMID_OCUPADO, {"vmid": "9120"})
    agotado = ErrorProxLaunch(CodigoError.VMID_RANGO_AGOTADO, {"lower": "1", "upper": "2"})
    assert comprobar_vmid(_sesion_nextid(error=err, siguiente=agotado), 9120) == (9120, None, {})


def test_comprobar_vmid_otro_error_se_propaga():
    err = ErrorProxLaunch(CodigoError.SERVIDOR_NO_RESPONDE, {"host": "x"})
    with pytest.raises(ErrorProxLaunch):
        comprobar_vmid(_sesion_nextid(error=err), 9120)


def test_el_formulario_muestra_el_motivo_usado_antes_en_v03(formulario):
    formulario.vmid.setText("9120")
    formulario.marcar_vmid_ocupado(9120, "9130", {"motivo": "usado_antes"})
    (p,) = [p for p in formulario.problemas_extra() if p.codigo == "V-03"]
    assert p.params["motivo"] == "usado_antes" and p.params["siguiente"] == "9130"
    t = textos.texto_problema(p)
    assert "ya se usó antes" in t and "Prueba con 9130" in t


def test_el_formulario_muestra_los_limites_del_cluster_en_v03(formulario):
    formulario.vmid.setText("9130")
    formulario.marcar_vmid_ocupado(
        9130, None, {"motivo": "fuera_de_politica", "limite": "superior", "upper": "9125"}
    )
    (p,) = [p for p in formulario.problemas_extra() if p.codigo == "V-03"]
    assert "9125" in textos.texto_problema(p)


def test_el_formulario_limpia_el_motivo_al_limpiar_el_vmid_ocupado(formulario):
    formulario.vmid.setText("9120")
    formulario.marcar_vmid_ocupado(9120, "9130", {"motivo": "usado_antes"})
    formulario.limpiar_vmid_ocupado()
    formulario.vmid.setText("9120")
    formulario.marcar_vmid_ocupado(9120, "9130")
    (p,) = [p for p in formulario.problemas_extra() if p.codigo == "V-03"]
    assert "motivo" not in p.params


def test_la_ventana_acepta_tanto_la_tupla_antigua_como_la_nueva_de_comprobar_vmid(qtbot, entorno):
    v = entorno.ventana
    conectar(qtbot, entorno)
    v.formulario.vmid.setText("150")
    v._tras_comprobar_vmid((150, "151"))  # forma antigua
    assert any(p.codigo == "V-03" for p in v.formulario.problemas_extra())
    v._tras_comprobar_vmid((150, None, None))  # libre
    assert not any(p.codigo == "V-03" for p in v.formulario.problemas_extra())
    v._tras_comprobar_vmid(
        (150, None, {"motivo": "fuera_de_politica", "limite": "inferior", "lower": "9000"})
    )
    assert any(p.codigo == "V-03" for p in v.formulario.problemas_extra())


def test_medio_5_la_ventana_ofrece_reconectar_con_un_401_de_token(qtbot, entorno):
    v = entorno.ventana
    conectar(qtbot, entorno)
    abiertas = []
    v.abrir_conexion = abiertas.append  # type: ignore[method-assign]
    v._manejar_fallo(ErrorProxLaunch(CodigoError.CREDENCIALES_INVALIDAS, {"token": "1"}))
    assert len(abiertas) == 1 and "caducado" in abiertas[0]


def test_medio_5_otras_credenciales_invalidas_no_reabren_la_conexion(qtbot, entorno):
    v = entorno.ventana
    conectar(qtbot, entorno)
    abiertas = []
    v.abrir_conexion = abiertas.append  # type: ignore[method-assign]
    v._manejar_fallo(ErrorProxLaunch(CodigoError.CREDENCIALES_INVALIDAS))
    assert abiertas == []
