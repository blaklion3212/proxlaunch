# ruff: noqa: E501
"""Regresiones de la fase 6 de 0.9.1 (discos thin) y de la compatibilidad con Proxmox 9.3.

Cada prueba fija un hallazgo corregido tras las pruebas y la revisión (ALTO/MEDIO/BAJO, REG-T,
seguridad y QA). Núcleo real; el servidor es el ``Cluster`` simulado o un ``TransporteFalso``.
"""

from __future__ import annotations

import dataclasses
import re

import pytest

from proxlaunch.interfaz import trabajadores as tr
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch, es_sesion_caducada
from proxlaunch.nucleo.lote.modelos import EstadoMV
from proxlaunch.nucleo.lote.motor import ControlLote
from proxlaunch.nucleo.lote.planificador import Planificador, params_v03_de_vmid
from proxlaunch.nucleo.modelos.inventario import ConfigStorage, Inventario
from proxlaunch.nucleo.modelos.vm import Disco
from proxlaunch.nucleo.ocupacion.lectura import leer_reservas
from proxlaunch.nucleo.ocupacion.ordenes import (
    reservas_de_vm,
    vmid_de_volumen,
    volumen_de,
)
from proxlaunch.nucleo.servicios.conexion import CodigoAviso
from proxlaunch.nucleo.servicios.descubrimiento import (
    actualizar_config_storages,
    descubrir,
    releer_config_storages,
)

from .apoyo_api import TransporteFalso, crear_sesion, rutas_inventario
from .apoyo_lote import NORMAL, crear_banco, definicion, envio_incierto, nodo_caido, plantilla
from .apoyo_mvp3 import definicion_filas, fila
from .apoyo_v091 import cfg_clon, inv_con, st

GIB = 1024**3
POOL = "rpool/data"


def inv_zfs(*extra, sparse=False):
    return inv_con(st("local-zfs", sparse=sparse, pool=POOL), *extra)


# =====================================================================================================
# 6 / 7 / 8: REG-T-1, REG-T-2 y nombres de volumen (ordenes.py)
# =====================================================================================================


def test_reg_t_1_un_volumen_con_nombre_invalido_va_a_la_explicacion_generica():
    conf = {"scsi0": "local-zfs:vm-1-disk-0;ls,size=32G", "scsi1": "local-zfs:vm-1-disk-1,size=8G"}
    (r,) = reservas_de_vm(1, "m", "pve1", conf, inv_zfs())
    assert r.volumenes_invalidos == 1
    assert r.ordenes == ("zfs set refreservation=none rpool/data/vm-1-disk-1",)
    assert ";ls" not in repr(r)


def test_reg_t_1_el_texto_generico_no_interpola_el_valor_sospechoso():
    from proxlaunch.interfaz.textos_t import lineas_reserva

    conf = {"scsi0": "local-zfs:vm-1-disk-0;rm -rf /,size=32G"}
    (r,) = reservas_de_vm(1, "m", "pve1", conf, inv_zfs())
    lineas = lineas_reserva(r)
    assert len(lineas) == 1 and lineas[0].copiar is None  # explicación sin botón Copiar
    assert "rm -rf" not in lineas[0].texto and "disk-0" not in lineas[0].texto
    assert "zfs list -t volume" in lineas[0].texto and "«local-zfs»" in lineas[0].texto


def test_reg_t_2_un_clon_enlazado_puro_no_genera_ningun_bloque():
    conf = {"scsi0": "local-zfs:base-9000-disk-0/vm-103-disk-0,size=8G"}
    assert reservas_de_vm(103, "m", "pve1", conf, inv_zfs()) == ()


def test_reg_t_2_leer_reservas_de_un_clon_enlazado_ni_siquiera_lee_la_config():
    from proxlaunch.nucleo.modelos.origen import ModoClon

    from .apoyo_v091 import catalogo_con, disco_pl, plantilla_catalogo

    pl = plantilla_catalogo((disco_pl("scsi0", "zfs1", 8),))
    inv = inv_con(st("zfs1", sparse=False, pool=POOL), catalogo=catalogo_con(pl))

    class Cliente:
        llamadas = 0

        def config_vm_legible(self, nodo, vmid):
            Cliente.llamadas += 1
            return {}

    assert leer_reservas(Cliente(), cfg_clon(ModoClon.ENLAZADO, vmid=100), inv) == ()
    assert Cliente.llamadas == 0


def test_reg_t_2_un_clon_enlazado_con_un_disco_propio_solo_ordena_el_propio():
    conf = {
        "scsi0": "local-zfs:base-9000-disk-0/vm-103-disk-0,size=8G",
        "efidisk0": "local-zfs:vm-103-disk-1,size=1M",
    }
    (r,) = reservas_de_vm(103, "m", "pve1", conf, inv_zfs())
    assert r.ordenes == ("zfs set refreservation=none rpool/data/vm-103-disk-1",)
    assert r.enlazados == ()


@pytest.mark.parametrize("volumen", ["vm-1-disk-", "vm-1-disk", "vm-1-state-", "vm-1-cloudinit-x"])
def test_bajo_3_un_volumen_con_guion_final_o_incompleto_no_pasa_la_lista_blanca(volumen):
    assert volumen_de(f"z:{volumen}") is None


@pytest.mark.parametrize(
    ("volumen", "vmid"),
    [
        ("vm-103-disk-0", 103),
        ("base-9000-disk-1", 9000),
        ("vm-5-cloudinit", 5),
        ("vm-5-state-3", 5),
    ],
)
def test_bajo_3_el_vmid_del_volumen_se_extrae(volumen, vmid):
    assert vmid_de_volumen(volumen) == vmid


def test_bajo_3_un_volumen_de_otra_maquina_va_a_la_explicacion_generica_sin_orden():
    conf = {"scsi0": "local-zfs:vm-999-disk-0,size=8G"}  # la MV es la 103
    (r,) = reservas_de_vm(103, "m", "pve1", conf, inv_zfs())
    assert r.ordenes == () and r.volumenes_invalidos == 1


def test_bajo_3_un_enlazado_cuyo_clon_no_es_de_esta_maquina_tambien_es_invalido():
    conf = {"scsi0": "local-zfs:base-9000-disk-0/vm-999-disk-0,size=8G"}
    (r,) = reservas_de_vm(103, "m", "pve1", conf, inv_zfs())
    assert r.volumenes_invalidos == 1 and r.ordenes == ()


# =====================================================================================================
# 9: id de storage saneado al construir ``Storage``
# =====================================================================================================


def _nodo_storage(id_):
    return {
        "storage": id_, "type": "zfspool", "content": "images", "active": 1, "enabled": 1,
        "shared": 0, "total": 100 * GIB, "avail": 50 * GIB,
    }  # fmt: skip


def _sesion(storages, config):
    t = TransporteFalso()
    rutas_inventario(t)
    for n in ("pve1", "pve2", "pve3"):
        t.en("GET", f"/nodes/{n}/storage", storages)
    t.en("GET", "/storage", config)
    return t, crear_sesion(t)


def test_seg_bajo_3_el_id_de_storage_pierde_controles_bidi_y_marcado():
    sucio = "zfs\x1b[31m‮1<b>&"
    _, ses = _sesion([_nodo_storage(sucio)], [])
    (s,) = descubrir(ses).storages["pve1"]
    assert s.id == "zfs[31m1b"  # ni control, ni bidi, ni <, > ni &
    assert all(c.isprintable() for c in s.id)


def test_seg_bajo_3_el_id_de_storage_tiene_longitud_acotada():
    _, ses = _sesion([_nodo_storage("a" * 1000)], [])
    (s,) = descubrir(ses).storages["pve1"]
    assert len(s.id) == 255


def test_seg_bajo_3_la_config_se_empareja_con_el_mismo_id_saneado():
    sucio = "zfs‮1"
    _, ses = _sesion(
        [_nodo_storage(sucio)], [{"storage": sucio, "type": "zfspool", "pool": POOL, "sparse": 1}]
    )
    (s,) = descubrir(ses).storages["pve1"]
    assert s.id == "zfs1" and s.sparse is True and s.pool == POOL


# =====================================================================================================
# 3 / 4: la config de ``GET /storage`` se guarda, se aplica a los nodos recuperados y se relee
# =====================================================================================================


def test_medio_1_el_inventario_guarda_lo_leido_de_get_storage():
    _, ses = _sesion(
        [_nodo_storage("local-zfs")],
        [{"storage": "local-zfs", "type": "zfspool", "pool": POOL, "sparse": 1}],
    )
    inv = descubrir(ses)
    assert inv.config_storages == {"local-zfs": ConfigStorage(sparse=True, pool=POOL)}


def test_medio_1_un_nodo_recuperado_sin_previos_recupera_sparse_de_la_config_del_inventario():
    """Si el nodo estaba caído al conectar no hay storages previos: manda la config guardada."""
    _, ses = _sesion(
        [_nodo_storage("local-zfs")],
        [{"storage": "local-zfs", "type": "zfspool", "pool": POOL, "sparse": 1}],
    )
    inv = descubrir(ses)
    nuevos = [dataclasses.replace(inv.storages["pve1"][0], sparse=None, pool=None)]
    (res,) = tr.conservar_config(nuevos, (), inv.config_storages)
    assert (res.sparse, res.pool) == (True, POOL)


def test_medio_1_la_config_del_inventario_manda_sobre_lo_previo_y_lo_previo_cubre_el_resto():
    previos = (st("a", sparse=False, pool="x/a"), st("b", sparse=True, pool="x/b"))
    nuevos = [st("a", sparse=None), st("b", sparse=None)]
    res = tr.conservar_config(nuevos, previos, {"a": ConfigStorage(sparse=True, pool="y/a")})
    assert [(s.sparse, s.pool) for s in res] == [(True, "y/a"), (True, "x/b")]


def test_medio_1_sin_previos_ni_config_devuelve_lo_mismo():
    nuevos = [st("a", sparse=None)]
    assert tr.conservar_config(nuevos, (), None) == nuevos


def test_medio_2_releer_config_storages_hace_una_sola_peticion():
    t, ses = _sesion([_nodo_storage("local-zfs")], [{"storage": "local-zfs", "sparse": 1}])
    antes = len(t.llamadas_a("GET", "/storage"))
    config = releer_config_storages(ses)
    assert config is not None and config["local-zfs"].sparse is True
    assert len(t.llamadas_a("GET", "/storage")) == antes + 1


def test_medio_2_si_la_relectura_falla_devuelve_none_y_no_lanza():
    t, ses = _sesion([_nodo_storage("local-zfs")], [])
    t.en("GET", "/storage", ErrorProxLaunch(CodigoError.SERVIDOR_NO_RESPONDE, {"host": "x"}))
    assert releer_config_storages(ses) is None
    t.en("GET", "/storage", RuntimeError("explotó"))
    assert releer_config_storages(ses) is None


def test_medio_2_actualizar_config_cambia_el_inventario_en_el_sitio_y_avisa_del_cambio():
    inv = inv_zfs()
    assert inv.storages["pve1"][0].sparse is False
    cambio = actualizar_config_storages(inv, {"local-zfs": ConfigStorage(sparse=True, pool=POOL)})
    assert cambio is True
    assert inv.storages["pve1"][0].sparse is True and inv.storages_todos["pve1"][0].sparse is True
    assert inv.config_storages == {"local-zfs": ConfigStorage(sparse=True, pool=POOL)}
    # Con lo mismo otra vez no hay cambio.
    assert (
        actualizar_config_storages(inv, {"local-zfs": ConfigStorage(sparse=True, pool=POOL)})
        is False
    )


def test_medio_2_actualizar_config_limpia_el_error_de_lectura_anterior():
    inv = inv_zfs()
    inv.error_config_storages = ErrorProxLaunch(CodigoError.PERMISO_INSUFICIENTE)
    actualizar_config_storages(inv, {"local-zfs": ConfigStorage(sparse=False, pool=POOL)})
    assert inv.error_config_storages is None


# =====================================================================================================
# 2 / 10: el motor lee las reservas de una MV dudosa que resulta creada, y emite antes de leerlas
# =====================================================================================================

RE_CONFIG = r"/qemu/\d+/config$"


def _banco_zfs():
    banco = crear_banco(("pve1",), inv=inv_zfs(st("thin1", "lvmthin")))
    return banco


def _servir_config(banco, observado=None):
    cl = banco.cluster

    def accion(ll):
        vmid = int(re.search(r"/qemu/(\d+)/config", ll.ruta).group(1))
        if observado is not None:
            ultimo = banco.ultimo.get(vmid)
            observado.append((vmid, ultimo.estado if ultimo else None))
        vm = cl.vms.get(vmid)
        if vm is None:
            return NORMAL
        return {**vm["config"], "scsi0": f"local-zfs:vm-{vmid}-disk-0,size=32G"}

    cl.regla("GET", RE_CONFIG, accion)


def _definicion_zfs(cantidad=1):
    return definicion(cantidad, plantilla_vm=plantilla(discos=[Disco("local-zfs", 32)]))


def test_alto_2_una_dudosa_que_resulta_creada_obtiene_sus_reservas():
    banco = _banco_zfs()
    _servir_config(banco)
    # POST incierto y sin poder comprobar: queda CONEXION_PERDIDA, sin reservas.
    banco.cluster.regla("POST", r"/qemu$", envio_incierto())
    bloqueo = banco.cluster.regla("GET", RE_CONFIG, nodo_caido("pve1", 596))
    plan = banco.planificar(_definicion_zfs())
    libro = banco.ejecutar(plan)
    (vmid,) = (e.vmid for e in plan.elementos)
    assert libro.entrada(vmid).estado == EstadoMV.CONEXION_PERDIDA
    assert libro.reservas() == ()
    # La red vuelve y la MV existe con la etiqueta del lote: se resuelve como creada.
    banco.cluster.reglas.remove(bloqueo)
    banco.cluster.agregar_vm(vmid, "pve1", "web-01", tags=f"proxlaunch;lote-{libro.id_lote}")
    banco.motor().comprobar_dudosas(libro, banco.observador, ControlLote())
    assert libro.entrada(vmid).estado in {EstadoMV.OK, EstadoMV.CON_AVISOS}
    assert [o for r in libro.reservas() for o in r.ordenes] == [
        f"zfs set refreservation=none rpool/data/vm-{vmid}-disk-0"
    ]


def test_alto_2_una_dudosa_que_no_existe_no_deja_reservas():
    banco = _banco_zfs()
    _servir_config(banco)
    banco.cluster.regla("POST", r"/qemu$", envio_incierto())
    bloqueo = banco.cluster.regla("GET", RE_CONFIG, nodo_caido("pve1", 596))
    libro = banco.ejecutar(banco.planificar(_definicion_zfs()))
    banco.cluster.reglas.remove(bloqueo)
    banco.motor().comprobar_dudosas(libro, banco.observador, ControlLote())
    assert libro.reservas() == ()


def test_alto_2_el_motor_deja_el_inventario_de_la_ejecucion_en_el_libro():
    banco = _banco_zfs()
    _servir_config(banco)
    libro = banco.ejecutar(banco.planificar(_definicion_zfs()))
    assert isinstance(libro.inventario_reservas, Inventario)


def test_bajo_4_el_estado_de_la_mv_se_emite_antes_de_leer_sus_reservas():
    banco = _banco_zfs()
    observado: list[tuple[int, object]] = []
    _servir_config(banco, observado)
    libro = banco.ejecutar(banco.planificar(_definicion_zfs()))
    assert libro.reservas() != ()
    # La última lectura de la config es la de las reservas: el observador ya tenía la MV creada.
    assert observado and observado[-1][1] == EstadoMV.OK


# =====================================================================================================
# 13 / 14 / 16 / 17 / 18: Proxmox 9.3 en el núcleo
# =====================================================================================================


def test_medio_3_un_rango_next_id_agotado_no_rompe_la_conexion():
    t, ses = _sesion([_nodo_storage("local-zfs")], [])
    t.en(
        "GET",
        "/cluster/nextid",
        ErrorProxLaunch(CodigoError.VMID_RANGO_AGOTADO, {"lower": "100", "upper": "200"}),
    )
    inv = descubrir(ses)
    assert inv.proximo_vmid is None and inv.vmid_sugerido == 100
    (aviso,) = [a for a in ses.avisos if a.codigo == CodigoAviso.VMID_RANGO_AGOTADO]
    assert aviso.params == {"lower": "100", "upper": "200"}


def test_medio_3_el_aviso_de_rango_agotado_no_se_duplica_al_descubrir_otra_vez():
    t, ses = _sesion([_nodo_storage("local-zfs")], [])
    t.en("GET", "/cluster/nextid", ErrorProxLaunch(CodigoError.VMID_RANGO_AGOTADO, {}))
    descubrir(ses)
    descubrir(ses)
    assert sum(a.codigo == CodigoAviso.VMID_RANGO_AGOTADO for a in ses.avisos) == 1


def test_medio_3_otro_error_de_nextid_sigue_propagandose():
    t, ses = _sesion([_nodo_storage("local-zfs")], [])
    t.en("GET", "/cluster/nextid", ErrorProxLaunch(CodigoError.SERVIDOR_NO_RESPONDE, {"host": "x"}))
    with pytest.raises(ErrorProxLaunch):
        descubrir(ses)


def _banco_politica(*, alto=None, usados=(), fijos_fuera=()):
    banco = crear_banco(("pve1",))

    def nextid(ll):
        if not ll.params or "vmid" not in ll.params:
            return NORMAL
        v = int(ll.params["vmid"])
        if alto is not None and v >= alto or v in fijos_fuera:
            raise ErrorProxLaunch(
                CodigoError.VMID_FUERA_DE_POLITICA,
                {"vmid": str(v), "limite": "superior", "upper": str(alto or 0)},
            )
        if v in usados:
            raise ErrorProxLaunch(
                CodigoError.VMID_OCUPADO, {"vmid": str(v), "motivo": "usado_antes"}
            )
        return NORMAL

    banco.cluster.regla("GET", r"^/cluster/nextid$", nextid)
    return banco


def test_medio_4_la_reserva_automatica_fuera_de_politica_es_un_error_de_lote_propio():
    banco = _banco_politica(alto=105)
    with pytest.raises(ErrorProxLaunch) as e:
        banco.planificar(definicion(5, vmid_inicial=102))
    assert e.value.codigo == CodigoError.LOTE_VMIDS_FUERA_DE_POLITICA
    assert e.value.params["n"] == "5" and e.value.params["inicio"] == "102"
    assert e.value.params["upper"] == "105"


def test_medio_4_reservar_vmids_sigue_lanzando_el_error_de_politica_original():
    """La conversión es de la reserva automática del lote, no de ``reservar_vmids``."""
    banco = _banco_politica(alto=105)
    with pytest.raises(ErrorProxLaunch) as e:
        Planificador(banco.sesion, banco.reloj).reservar_vmids(102, 5)
    assert e.value.codigo == CodigoError.VMID_FUERA_DE_POLITICA


def test_bajo_1_un_vmid_fijo_fuera_de_politica_marca_solo_su_fila_sin_hacer_fallar_el_plan():
    banco = _banco_politica(alto=1000, fijos_fuera={150})
    plan = banco.planificar(definicion_filas([fila("a", vmid=150), fila("b"), fila("c")]))
    v03 = [p for p in plan.problemas if p.regla == "V-03"]
    assert [(p.indice, p.params["vmid"], p.params["motivo"]) for p in v03] == [
        (0, "150", "fuera_de_politica")
    ]
    assert plan.bloqueado
    assert [e.vmid for e in plan.elementos] == [150, 100, 101]  # el plan se construyó entero


def test_bajo_1_un_vmid_fijo_usado_antes_conserva_el_motivo_en_su_fila():
    banco = _banco_politica(usados={150})
    plan = banco.planificar(definicion_filas([fila("a", vmid=150), fila("b")]))
    (p,) = [p for p in plan.problemas if p.regla == "V-03"]
    assert p.indice == 0 and p.params["motivo"] == "usado_antes"


def test_bajo_1_un_vmid_fijo_ocupado_normal_no_lleva_motivo():
    banco = crear_banco(("pve1",))
    banco.cluster.ocupados.add(150)
    plan = banco.planificar(definicion_filas([fila("a", vmid=150), fila("b")]))
    (p,) = [p for p in plan.problemas if p.regla == "V-03"]
    assert "motivo" not in p.params


def test_bajo_1_params_v03_de_un_cliente_sin_estado_vmid_solo_distingue_libre_y_ocupado():
    class Antiguo:
        def vmid_libre(self, vmid):
            return vmid != 7

    assert params_v03_de_vmid(Antiguo(), 8) is None
    assert params_v03_de_vmid(Antiguo(), 7) == {}


def test_bajo_1_estado_vmid_del_cliente_real_distingue_los_tres_casos():
    banco = _banco_politica(usados={9})
    banco.cluster.ocupados.add(8)
    cliente = banco.sesion.cliente
    assert cliente.estado_vmid(7) == "libre"
    assert cliente.estado_vmid(8) == "ocupado"
    assert cliente.estado_vmid(9) == "usado_antes"
    assert cliente.vmid_libre(7) is True and cliente.vmid_libre(9) is False


def test_qa_bajo_5_unable_to_record_guest_id_se_reconoce():
    from proxlaunch.nucleo.api.traductor_errores import traducir_http

    cuerpo = (
        '{"data":null,"errors":{"vmid":"unable to record guest ID 9120 as used"},"message":"x"}'
    )
    e = traducir_http(500, "unable to record guest ID 9120 as used", cuerpo)
    assert e.codigo == CodigoError.VMID_NO_REGISTRADO and e.params == {"vmid": "9120"}


@pytest.mark.parametrize(
    "texto",
    [
        "node 'pve;rm' runs Proxmox VE 9.2.30, keeping the guest identity requires 9.2.33 or newer",
        "node 'pve1' runs Proxmox VE 9.2.30‮, keeping the guest identity requires 9.2.33 or newer",
        "node 'pve1' runs Proxmox VE 9.2.30, keeping the guest identity requires <b>9.2.33</b> or newer",
        "node '"
        + "n" * 65
        + "' runs Proxmox VE 9.2.30, keeping the guest identity requires 9.2.33 or newer",
    ],
)
def test_seg_bajo_2_el_texto_del_servidor_con_caracteres_raros_no_se_interpola(texto):
    from proxlaunch.nucleo.api.traductor_errores import traducir_http

    e = traducir_http(400, "Parameter verification failed.", f'{{"errors":{{"vmid":"{texto}"}}}}')
    assert e.codigo != CodigoError.NODO_DESTINO_DESACTUALIZADO


def test_seg_bajo_2_un_nodo_con_nombre_y_versiones_normales_sigue_reconociendose():
    from proxlaunch.nucleo.api.traductor_errores import traducir_http

    texto = "node 'pve-1.lab' runs Proxmox VE 9.2.30, keeping the guest identity requires 9.2.33 or newer"
    e = traducir_http(400, "x", f'{{"errors":{{"vmid":"{texto}"}}}}')
    assert e.codigo == CodigoError.NODO_DESTINO_DESACTUALIZADO
    assert e.params == {"nodo": "pve-1.lab", "version": "9.2.30", "requerida": "9.2.33"}


# =====================================================================================================
# 15: un 401 con API Token a mitad de sesión es una sesión caducada
# =====================================================================================================


def test_medio_5_un_401_con_token_se_marca_token_y_cuenta_como_sesion_caducada():
    from proxlaunch.nucleo.api.traductor_errores import traducir_http

    e = traducir_http(401, "No ticket", "", token=True)
    assert e.codigo == CodigoError.CREDENCIALES_INVALIDAS and e.params == {"token": "1"}
    assert es_sesion_caducada(e)


def test_medio_5_un_401_sin_token_ni_ticket_sigue_siendo_credenciales_invalidas_sin_marca():
    from proxlaunch.nucleo.api.traductor_errores import traducir_http

    e = traducir_http(401, "No ticket", "")
    assert e.params == {} and not es_sesion_caducada(e)


def test_medio_5_un_401_con_ticket_sigue_siendo_sesion_expirada():
    from proxlaunch.nucleo.api.traductor_errores import traducir_http

    e = traducir_http(401, "No ticket", "", sesion_ticket=True)
    assert e.codigo == CodigoError.SESION_EXPIRADA and es_sesion_caducada(e)


def test_medio_5_el_transporte_http_marca_el_401_de_un_api_token(rsps):
    from .apoyo_lote import Http, crear_banco_http

    banco = crear_banco_http(rsps)
    banco.cluster.regla("GET", r"^/nodes$", lambda _ll: Http(401, "No ticket", ""))
    with pytest.raises(ErrorProxLaunch) as e:
        banco.sesion.cliente.nodos()
    assert e.value.codigo == CodigoError.CREDENCIALES_INVALIDAS and e.value.params == {"token": "1"}
    assert es_sesion_caducada(e.value)
