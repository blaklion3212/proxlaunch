# ruff: noqa: E501
"""Órdenes de ``refreservation`` tras crear un lote (0.9.1): RF-T4.1, RF-T4.2, RF-T4.8, RF-T6.3, RF-T6.4.

Derivadas de docs/requisitos/version-0.9.1.md. El motor, el libro y el informe son los reales; el
servidor es el ``Cluster`` simulado, con una regla que sirve la config «real» de la MV creada
(``GET …/qemu/{vmid}/config``). Las MVs fallidas o deshechas no deben aparecer (CA-T4.1.3/4.1.4).
"""

from __future__ import annotations

import dataclasses
import re

import pytest

from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.lote.informe import informe_desde_entradas
from proxlaunch.nucleo.lote.modelos import (
    EntradaLibro,
    EstadoMV,
    EstadoRollback,
    MetadatosInforme,
    ResultadoRollback,
)
from proxlaunch.nucleo.modelos import Disco, Firmware
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM

from .apoyo_lote import NORMAL, crear_banco, definicion, plantilla
from .apoyo_v091 import inv_con, st

META = MetadatosInforme("lab", "9.2.1", False, None, "2026-12-07T10:00:00+00:00")
RE_CONFIG = r"/qemu/\d+/config$"


def banco_zfs(*, sparse: bool | None, pool: str | None = "rpool/data", extra=()):
    inv = inv_con(st("zfs1", sparse=sparse, pool=pool), st("thin1", "lvmthin"), *extra)
    banco = crear_banco(("pve1",), inv=inv)
    return banco


def servir_config(banco, discos_de, *, fallar_vmids=()):
    """Regla: la config de una MV creada incluye los discos que da ``discos_de(vmid)``."""
    cl = banco.cluster

    def accion(ll):
        vmid = int(re.search(r"/qemu/(\d+)/config", ll.ruta).group(1))
        if vmid in fallar_vmids:
            raise ErrorProxLaunch(CodigoError.DESCONOCIDO, {}, "500")
        vm = cl.vms.get(vmid)
        if vm is None:
            return NORMAL
        return {**vm["config"], **discos_de(vmid)}

    cl.regla("GET", RE_CONFIG, accion)


def discos_zfs(vmid):
    return {
        "scsi0": f"zfs1:vm-{vmid}-disk-0,size=32G",
        "efidisk0": f"zfs1:vm-{vmid}-disk-1,efitype=4m,size=1M",
    }


def definicion_efi(cantidad=2, storage_id="zfs1"):
    pl = plantilla(discos=[Disco(storage_id, 32)], firmware=Firmware.OVMF)
    return definicion(cantidad, plantilla_vm=pl)


def ejecutar(banco, d):
    plan = banco.planificar(d)
    assert not plan.bloqueado
    libro = banco.ejecutar(plan)
    return plan, libro


def ordenes(libro):
    return [o for r in libro.reservas() for o in r.ordenes]


def test_ca_t4_1_1_dos_mvs_con_un_disco_y_efi_cuatro_ordenes_con_la_forma_exacta():
    banco = banco_zfs(sparse=False)
    servir_config(banco, discos_zfs)
    plan, libro = ejecutar(banco, definicion_efi(2))
    v1, v2 = (e.vmid for e in plan.elementos)
    assert ordenes(libro) == [
        f"zfs set refreservation=none rpool/data/vm-{v1}-disk-0",
        f"zfs set refreservation=none rpool/data/vm-{v1}-disk-1",
        f"zfs set refreservation=none rpool/data/vm-{v2}-disk-0",
        f"zfs set refreservation=none rpool/data/vm-{v2}-disk-1",
    ]
    assert set(banco.estados(libro)) == {"ok"}


def test_ca_t4_1_1_el_nombre_del_volumen_sale_de_la_config_real_no_de_una_prediccion():
    banco = banco_zfs(sparse=False)
    servir_config(banco, lambda v: {"scsi0": f"zfs1:vm-{v}-disk-7,size=32G"})  # numeración rara
    plan, libro = ejecutar(banco, definicion_efi(1))
    (v,) = (e.vmid for e in plan.elementos)
    assert ordenes(libro) == [f"zfs set refreservation=none rpool/data/vm-{v}-disk-7"]


def test_ca_t4_1_2_lote_en_lvmthin_no_produce_reservas():
    banco = banco_zfs(sparse=False)
    servir_config(banco, lambda v: {"scsi0": f"thin1:vm-{v}-disk-0,size=32G"})
    _, libro = ejecutar(banco, definicion_efi(2, "thin1"))
    assert libro.reservas() == ()


def test_ca_t4_1_2_lote_en_zfs_con_sparse_no_produce_reservas_ni_lee_la_config_de_mas():
    banco = banco_zfs(sparse=True)
    servir_config(banco, discos_zfs)
    plan, libro = ejecutar(banco, definicion_efi(2))
    assert libro.reservas() == ()
    # RF-T4.2/R-T10: sin ZFS afectado no hay lecturas extra de la config de las MVs creadas
    banco2 = banco_zfs(sparse=False)
    servir_config(banco2, discos_zfs)
    ejecutar(banco2, definicion_efi(2))
    lecturas = lambda b: len(b.cluster.llamadas_a("GET", RE_CONFIG))  # noqa: E731
    assert lecturas(banco2) > lecturas(banco)


def test_ca_t4_8_estado_en_el_momento_de_crear_manda_sparse_leido_antes_de_crear():
    """El inventario con el que se ejecuta (leído justo antes) decide; no el plan previo."""
    banco = banco_zfs(sparse=False)
    servir_config(banco, discos_zfs)
    plan = banco.planificar(definicion_efi(1))
    banco.inv = inv_con(st("zfs1", sparse=True, pool="rpool/data"))  # el admin lo corrigió
    libro = banco.ejecutar(plan)
    assert libro.reservas() == ()


def test_ca_t4_1_3_una_mv_fallida_no_aparece_en_el_bloque():
    banco = banco_zfs(sparse=False)
    servir_config(banco, discos_zfs)
    plan = banco.planificar(definicion_efi(3))
    malo = plan.elementos[1].vmid
    banco.cluster.exitstatus[malo] = "ERROR: storage 'zfs1' no space"
    libro = banco.ejecutar(plan)
    vmids = {r.vmid for r in libro.reservas()}
    assert malo not in vmids
    assert vmids == {plan.elementos[0].vmid, plan.elementos[2].vmid}
    assert banco.estados(libro)[1] == "error"


def test_ca_t4_1_4_lote_parcial_solo_lista_las_creadas():
    banco = banco_zfs(sparse=False)
    servir_config(banco, discos_zfs)
    plan = banco.planificar(definicion_efi(3))
    banco.cluster.exitstatus[plan.elementos[0].vmid] = "ERROR: x"
    banco.cluster.exitstatus[plan.elementos[1].vmid] = "ERROR: x"
    libro = banco.ejecutar(plan)
    assert {r.vmid for r in libro.reservas()} == {plan.elementos[2].vmid}


@pytest.mark.parametrize("codigo", [CodigoError.PERMISO_INSUFICIENTE, CodigoError.DESCONOCIDO])
def test_cl_t7_config_ilegible_tras_crear_no_rompe_el_lote_y_da_error_config(codigo):
    banco = banco_zfs(sparse=False)
    plan = banco.planificar(definicion_efi(1))
    (v,) = (e.vmid for e in plan.elementos)
    cl = banco.cluster

    def accion(ll):
        vmid = int(re.search(r"/qemu/(\d+)/config", ll.ruta).group(1))
        if vmid in cl.vms:  # la MV ya fue creada: la lectura para las órdenes falla
            raise ErrorProxLaunch(codigo, {"privilegio": "VM.Audit", "ruta": "/"}, "x")
        return NORMAL

    cl.regla("GET", RE_CONFIG, accion)
    libro = banco.ejecutar(plan)
    assert banco.estados(libro)[0] in ("ok", "con_avisos")  # la MV sigue creada (no falla)
    (r,) = libro.reservas()
    assert r.error_config and not r.ordenes and not r.volumenes_sin_pool and r.vmid == v


def test_ca_t6_3_1_el_motor_solo_anade_lecturas_de_config_nunca_escrituras_extra():
    banco_a = banco_zfs(sparse=True)
    servir_config(banco_a, discos_zfs)
    ejecutar(banco_a, definicion_efi(2))
    banco_b = banco_zfs(sparse=False)
    servir_config(banco_b, discos_zfs)
    ejecutar(banco_b, definicion_efi(2))
    assert banco_b.cluster.metodos["POST"] == banco_a.cluster.metodos["POST"]
    assert banco_b.cluster.metodos["PUT"] == banco_a.cluster.metodos["PUT"]
    assert banco_b.cluster.metodos["DELETE"] == banco_a.cluster.metodos["DELETE"] == 0
    rutas_nuevas = {c.ruta for c in banco_b.cluster.llamadas} - {
        c.ruta for c in banco_a.cluster.llamadas
    }
    assert all(re.search(RE_CONFIG, r) or "tasks" in r for r in rutas_nuevas)
    assert not any("shell" in c.ruta or "termproxy" in c.ruta for c in banco_b.cluster.llamadas)


def test_ca_t6_4_1_solo_se_lee_la_config_de_las_mvs_creadas_en_la_ejecucion():
    banco = banco_zfs(sparse=False)
    servir_config(banco, discos_zfs)
    banco.cluster.agregar_vm(
        500, extra={"scsi0": "zfs1:vm-500-disk-0,size=8G"}
    )  # preexistente, ajena al lote
    plan, libro = ejecutar(banco, definicion_efi(2))
    assert 500 not in {r.vmid for r in libro.reservas()}
    vmids_plan = {e.vmid for e in plan.elementos}
    assert {r.vmid for r in libro.reservas()} <= vmids_plan
    assert 500 not in vmids_plan


# --- Informe: vigentes = creadas y no deshechas --------------------------------------------------


def _informe(plan, estados, reservas, rollback=()):
    entradas = [
        EntradaLibro(e, estado, post_intentado=True)
        for e, estado in zip(plan.elementos, estados, strict=False)
    ]
    return informe_desde_entradas(plan, entradas, META, rollback, 100.0, (), (), reservas)


def _reserva(vmid, storage="zfs1"):
    return ReservaVM(
        vmid, f"m{vmid}", "pve1", storage, (f"zfs set refreservation=none p/vm-{vmid}-disk-0",)
    )


@pytest.fixture
def plan3():
    banco = banco_zfs(sparse=False)
    return banco.planificar(definicion_efi(3))


def test_ca_t4_1_3_el_informe_descarta_reservas_de_mvs_con_error(plan3):
    rs = [_reserva(e.vmid) for e in plan3.elementos]
    inf = _informe(plan3, [EstadoMV.OK, EstadoMV.ERROR, EstadoMV.CON_AVISOS], rs)
    assert [r.vmid for r in inf.reservas] == [plan3.elementos[0].vmid, plan3.elementos[2].vmid]


@pytest.mark.parametrize(
    "estado",
    [EstadoMV.ERROR, EstadoMV.NO_ENVIADA, EstadoMV.PENDIENTE, EstadoMV.CONEXION_PERDIDA],
)
def test_ca_t4_1_3_estados_no_creados_nunca_listan_reservas(plan3, estado):
    inf = _informe(plan3, [estado] * 3, [_reserva(e.vmid) for e in plan3.elementos])
    assert inf.reservas == ()


@pytest.mark.parametrize("estado", [EstadoMV.OK, EstadoMV.CON_AVISOS, EstadoMV.PARCIAL])
def test_ca_t4_1_4_estados_creados_si_listan_reservas(plan3, estado):
    inf = _informe(plan3, [estado] * 3, [_reserva(e.vmid) for e in plan3.elementos])
    assert len(inf.reservas) == 3


@pytest.mark.parametrize("res", [EstadoRollback.ELIMINADA, EstadoRollback.YA_NO_EXISTIA])
def test_ca_t4_1_3_las_mvs_deshechas_no_aparecen(plan3, res):
    v = plan3.elementos[0].vmid
    rb = [ResultadoRollback(v, "pve1", "x", res)]
    inf = _informe(plan3, [EstadoMV.OK] * 3, [_reserva(e.vmid) for e in plan3.elementos], rb)
    assert v not in {r.vmid for r in inf.reservas}
    assert len(inf.reservas) == 2


@pytest.mark.parametrize(
    "res", [EstadoRollback.FALLO, EstadoRollback.OMITIDA, EstadoRollback.INCIERTA]
)
def test_ca_t4_1_3_un_deshacer_que_no_borro_no_oculta_la_mv_que_sigue_existiendo(plan3, res):
    v = plan3.elementos[0].vmid
    rb = [ResultadoRollback(v, "pve1", "x", res)]
    inf = _informe(plan3, [EstadoMV.OK] * 3, [_reserva(e.vmid) for e in plan3.elementos], rb)
    assert v in {r.vmid for r in inf.reservas}


def test_ca_t6_4_1_reservas_de_un_vmid_ajeno_al_libro_no_entran_en_el_informe(plan3):
    inf = _informe(plan3, [EstadoMV.OK] * 3, [_reserva(77777)])
    assert inf.reservas == ()


def test_informe_sin_reservas_tiene_tupla_vacia_por_defecto(plan3):
    inf = _informe(plan3, [EstadoMV.OK] * 3, [])
    assert inf.reservas == () and dataclasses.is_dataclass(inf)
