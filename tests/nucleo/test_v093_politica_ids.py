"""Política ``next-id`` de Proxmox VE 9.3 y mensajes nuevos (investigación §2.7 y §5).

Cada mensaje literal de Proxmox se traduce al código correcto con sus parámetros; un VMID fuera de
la política del clúster aborta la reserva del lote sin recorrer la ventana; «was used before»
cuenta como ocupado y la búsqueda sigue; el resto de errores de red siguen abortando.
"""

from __future__ import annotations

import json

import pytest

from proxlaunch.nucleo.api.traductor_errores import traducir_exitstatus, traducir_http
from proxlaunch.nucleo.errores import CodigoError as C
from proxlaunch.nucleo.errores import ErrorProxLaunch
from proxlaunch.nucleo.lote.constantes import MAX_CONSULTAS_SIMULTANEAS, MAX_SALTO_VMID
from proxlaunch.nucleo.lote.planificador import Planificador

from .apoyo_lote import Http, crear_banco_http, definicion

# Textos literales de §2.7 (el servidor los entrega en ``errors.vmid`` de un 400).
BAJO = "guest ID {n} is below the lower boundary {lower} of the next-id range"
ALTO = "guest ID {n} is not below the upper boundary {upper} of the next-id range"
USADO = "guest ID {n} was used before"
AGOTADO = "unable to get any free VMID in range [{lower}, {upper}]"
NODO_VIEJO = (
    "node '{nodo}' runs Proxmox VE {version}, keeping the guest identity requires "
    "{requerida} or newer - upgrade the node first"
)


def _cuerpo_vmid(texto: str) -> str:
    """Cuerpo de un 400 de ``GET /cluster/nextid?vmid=``: el texto va en ``errors.vmid``."""
    return json.dumps(
        {"data": None, "errors": {"vmid": texto}, "message": "Parameter verification failed.\n"}
    )


def _http_400(texto: str) -> Http:
    return Http(400, "Parameter verification failed.", _cuerpo_vmid(texto))


def _traducir(texto: str) -> ErrorProxLaunch:
    return traducir_http(400, "Parameter verification failed.", _cuerpo_vmid(texto))


# --- Traducción de cada mensaje -----------------------------------------------------------------


def test_por_debajo_del_limite_inferior_es_fuera_de_politica_no_ocupado():
    e = _traducir(BAJO.format(n=9110, lower=9120))
    assert e.codigo == C.VMID_FUERA_DE_POLITICA
    assert e.params == {"vmid": "9110", "limite": "inferior", "lower": "9120"}


def test_por_encima_del_limite_superior_es_fuera_de_politica():
    e = _traducir(ALTO.format(n=9130, upper=9125))
    assert e.codigo == C.VMID_FUERA_DE_POLITICA
    assert e.params == {"vmid": "9130", "limite": "superior", "upper": "9125"}


def test_usado_antes_es_vmid_ocupado_con_motivo():
    e = _traducir(USADO.format(n=9121))
    assert e.codigo == C.VMID_OCUPADO
    assert e.params == {"vmid": "9121", "motivo": "usado_antes"}


def test_rango_agotado():
    e = _traducir(AGOTADO.format(lower=9120, upper=9125))
    assert e.codigo == C.VMID_RANGO_AGOTADO
    assert e.params == {"lower": "9120", "upper": "9125"}


def test_nodo_destino_desactualizado():
    e = _traducir(NODO_VIEJO.format(nodo="pve2", version="9.2.30", requerida="9.2.33"))
    assert e.codigo == C.NODO_DESTINO_DESACTUALIZADO
    assert e.params == {"nodo": "pve2", "version": "9.2.30", "requerida": "9.2.33"}


@pytest.mark.parametrize(
    ("plantilla", "datos", "codigo", "esperado"),
    [
        pytest.param(
            BAJO,
            {"n": 1, "lower": 100},
            C.VMID_FUERA_DE_POLITICA,
            {"vmid": "1", "lower": "100"},
            id="bajo-1-digito",
        ),
        pytest.param(
            BAJO,
            {"n": 999999999, "lower": 1000000000},
            C.VMID_FUERA_DE_POLITICA,
            {"vmid": "999999999", "lower": "1000000000"},
            id="bajo-9-digitos",
        ),
        pytest.param(
            ALTO,
            {"n": 5000, "upper": 200},
            C.VMID_FUERA_DE_POLITICA,
            {"vmid": "5000", "upper": "200"},
            id="alto",
        ),
        pytest.param(
            USADO,
            {"n": 100},
            C.VMID_OCUPADO,
            {"vmid": "100", "motivo": "usado_antes"},
            id="usado-100",
        ),
        pytest.param(
            AGOTADO,
            {"lower": 100, "upper": 100},
            C.VMID_RANGO_AGOTADO,
            {"lower": "100", "upper": "100"},
            id="agotado-un-solo-id",
        ),
    ],
)
def test_los_numeros_de_cualquier_longitud_se_extraen(plantilla, datos, codigo, esperado):
    e = _traducir(plantilla.format(**datos))
    assert e.codigo == codigo
    assert esperado.items() <= e.params.items()


@pytest.mark.parametrize(
    "transformar",
    [str.upper, str.lower, str.title],
    ids=["mayusculas", "minusculas", "titulo"],
)
@pytest.mark.parametrize(
    ("texto", "codigo"),
    [
        (BAJO.format(n=9110, lower=9120), C.VMID_FUERA_DE_POLITICA),
        (ALTO.format(n=9130, upper=9125), C.VMID_FUERA_DE_POLITICA),
        (USADO.format(n=9121), C.VMID_OCUPADO),
        (AGOTADO.format(lower=9120, upper=9125), C.VMID_RANGO_AGOTADO),
        (
            NODO_VIEJO.format(nodo="pve2", version="9.2.30", requerida="9.2.33"),
            C.NODO_DESTINO_DESACTUALIZADO,
        ),
    ],
    ids=["bajo", "alto", "usado", "agotado", "nodo-viejo"],
)
def test_los_mensajes_se_reconocen_con_variantes_de_mayusculas(texto, codigo, transformar):
    assert _traducir(transformar(texto)).codigo == codigo


def test_el_rango_agotado_tolera_espacios_dentro_de_los_corchetes():
    e = _traducir("unable to get any free VMID in range [ 9120 ,  9125 ]")
    assert e.codigo == C.VMID_RANGO_AGOTADO
    assert e.params == {"lower": "9120", "upper": "9125"}


def test_el_texto_puede_llegar_en_la_frase_de_estado_o_en_el_mensaje():
    e = traducir_http(400, USADO.format(n=7), json.dumps({"data": None}))
    assert e.codigo == C.VMID_OCUPADO and e.params["vmid"] == "7"
    e = traducir_http(500, "", json.dumps({"data": None, "message": BAJO.format(n=7, lower=8)}))
    assert e.codigo == C.VMID_FUERA_DE_POLITICA


@pytest.mark.parametrize(
    ("texto", "codigo"),
    [
        (BAJO.format(n=9110, lower=9120), C.VMID_FUERA_DE_POLITICA),
        (ALTO.format(n=9130, upper=9125), C.VMID_FUERA_DE_POLITICA),
        (USADO.format(n=9121), C.VMID_OCUPADO),
        (
            NODO_VIEJO.format(nodo="pve2", version="9.2.30", requerida="9.2.33"),
            C.NODO_DESTINO_DESACTUALIZADO,
        ),
    ],
)
def test_tambien_se_traducen_en_el_exitstatus_de_una_tarea(texto, codigo):
    """Una creación con VMID fijo puede fallar en la tarea (no solo en la petición)."""
    e = traducir_exitstatus(f"unable to create VM 9121 - {texto}")
    assert e.codigo == codigo


def test_el_detalle_tecnico_conserva_el_texto_original_para_el_diagnostico():
    e = _traducir(BAJO.format(n=9110, lower=9120))
    assert "below the lower boundary 9120" in e.detalle_tecnico


@pytest.mark.parametrize(
    "texto",
    [
        "guest ID 100 is fine",
        "VM 100 already exists",  # el «ocupado» de siempre no cambia
        "guest ID 100 is already in use",
    ],
)
def test_los_textos_antiguos_de_ocupado_siguen_como_antes(texto):
    e = _traducir(texto)
    if "fine" in texto:
        assert e.codigo == C.PARAMETRO_INVALIDO
    else:
        assert e.codigo == C.VMID_OCUPADO
        assert "motivo" not in e.params


# --- vmid_libre y reserva de VMIDs --------------------------------------------------------------


def _banco_con_politica(rsps, *, bajo: int | None = None, alto: int | None = None, usados=()):
    """Clúster que aplica la política ``next-id`` en ``GET /cluster/nextid?vmid=``."""
    banco = crear_banco_http(rsps)

    def _nextid(ll):
        from .apoyo_lote import NORMAL

        if not ll.params or "vmid" not in ll.params:
            return NORMAL
        v = int(ll.params["vmid"])
        if bajo is not None and v < bajo:
            return _http_400(BAJO.format(n=v, lower=bajo))
        if alto is not None and v >= alto:
            return _http_400(ALTO.format(n=v, upper=alto))
        if v in usados:
            return _http_400(USADO.format(n=v))
        return NORMAL

    banco.cluster.regla("GET", r"^/cluster/nextid$", _nextid)
    return banco


def _consultas_nextid(banco) -> list[int]:
    return [int(c.params["vmid"]) for c in banco.cluster.llamadas_a("GET", r"nextid") if c.params]


def test_vmid_libre_deja_pasar_el_error_de_fuera_de_politica(rsps):
    banco = _banco_con_politica(rsps, bajo=9120, alto=9126)
    with pytest.raises(ErrorProxLaunch) as e:
        banco.sesion.cliente.vmid_libre(9110)
    assert e.value.codigo == C.VMID_FUERA_DE_POLITICA
    with pytest.raises(ErrorProxLaunch) as e:
        banco.sesion.cliente.vmid_libre(9130)
    assert e.value.codigo == C.VMID_FUERA_DE_POLITICA


def test_vmid_libre_trata_usado_antes_como_no_libre(rsps):
    banco = _banco_con_politica(rsps, usados={9121})
    assert banco.sesion.cliente.vmid_libre(9121) is False
    assert banco.sesion.cliente.vmid_libre(9122) is True


def test_vmid_libre_sigue_tratando_una_maquina_existente_como_no_libre(rsps):
    banco = crear_banco_http(rsps)
    banco.cluster.ocupados.add(150)
    assert banco.sesion.cliente.vmid_libre(150) is False


def test_reservar_vmids_aborta_al_salir_de_la_politica_sin_escanear_la_ventana(rsps):
    """9 VMIDs no caben en 9120-9125: el 9126 rechaza y NO se recorre la ventana de 1000."""
    banco = _banco_con_politica(rsps, bajo=9120, alto=9126)
    with pytest.raises(ErrorProxLaunch) as e:
        Planificador(banco.sesion, banco.reloj).reservar_vmids(9122, 9)
    assert e.value.codigo == C.VMID_FUERA_DE_POLITICA
    assert e.value.params["limite"] == "superior" and e.value.params["upper"] == "9126"
    consultados = _consultas_nextid(banco)
    # a lo sumo la tanda en vuelo: nunca la ventana entera ni un número tras el límite + una tanda
    assert len(consultados) <= 4 + MAX_CONSULTAS_SIMULTANEAS
    assert len(consultados) < MAX_SALTO_VMID // 10
    assert max(consultados) < 9126 + MAX_CONSULTAS_SIMULTANEAS


def test_reservar_vmids_desde_antes_del_limite_inferior_aborta_a_la_primera_tanda(rsps):
    banco = _banco_con_politica(rsps, bajo=9120)
    with pytest.raises(ErrorProxLaunch) as e:
        Planificador(banco.sesion, banco.reloj).reservar_vmids(9100, 5)
    assert e.value.codigo == C.VMID_FUERA_DE_POLITICA
    assert e.value.params["limite"] == "inferior" and e.value.params["lower"] == "9120"
    assert len(_consultas_nextid(banco)) <= MAX_CONSULTAS_SIMULTANEAS


def test_reservar_vmids_dentro_del_rango_funciona_con_la_politica_activa(rsps):
    banco = _banco_con_politica(rsps, bajo=9120, alto=9130)
    libres, saltados = Planificador(banco.sesion, banco.reloj).reservar_vmids(9122, 3)
    assert (libres, saltados) == ([9122, 9123, 9124], [])


def test_reservar_vmids_cuenta_usado_antes_como_saltado_y_sigue_buscando(rsps):
    banco = _banco_con_politica(rsps, bajo=9120, alto=9140, usados={9122, 9124})
    libres, saltados = Planificador(banco.sesion, banco.reloj).reservar_vmids(9121, 3)
    assert libres == [9121, 9123, 9125]
    assert saltados == [9122, 9124]


def test_reservar_vmids_con_todo_usado_antes_dentro_de_la_ventana_da_insuficientes(rsps):
    """Si todos los candidatos están «usados antes» el resultado es el de siempre (E-L02)."""
    banco = _banco_con_politica(rsps, usados=set(range(0, 100_000)))
    with pytest.raises(ErrorProxLaunch) as e:
        Planificador(banco.sesion, banco.reloj).reservar_vmids(9121, 2)
    assert e.value.codigo == C.LOTE_VMIDS_INSUFICIENTES


def test_comprobar_vmids_da_no_libre_a_usado_antes_y_propaga_el_fuera_de_politica(rsps):
    banco = _banco_con_politica(rsps, bajo=9120, alto=9126, usados={9122})
    banco.cluster.ocupados.add(9123)
    plan = Planificador(banco.sesion, banco.reloj)
    assert plan.comprobar_vmids([9121, 9122, 9123]) == {9121: True, 9122: False, 9123: False}
    with pytest.raises(ErrorProxLaunch) as e:
        plan.comprobar_vmids([9121, 9130])
    assert e.value.codigo == C.VMID_FUERA_DE_POLITICA


def test_lote_por_filas_marca_v_03_por_fila_segun_el_motivo_sin_abortar(rsps):
    """VMIDs fijos: ocupado, usado antes y fuera de política se explican fila a fila (V-03); los
    automáticos se reservan aparte dentro del rango."""
    from .apoyo_mvp3 import definicion_filas, fila

    banco = _banco_con_politica(rsps, bajo=9120, alto=9130, usados={9122})
    banco.cluster.ocupados.add(9123)
    filas = [
        fila("a", vmid=9122),  # usado antes
        fila("b", vmid=9123),  # ocupado
        fila("c", vmid=9110),  # por debajo del rango
        fila("d", vmid=9140),  # por encima del rango
        fila("e", vmid=9124),  # libre
        fila("f"),  # automático
    ]
    plan = banco.planificar(definicion_filas(filas, vmid_inicial=9125))
    v03 = {p.indice: p.params for p in plan.problemas if p.regla == "V-03"}
    assert v03[0] == {"vmid": "9122", "motivo": "usado_antes"}
    assert v03[1] == {"vmid": "9123"}
    assert v03[2]["motivo"] == "fuera_de_politica" and v03[2]["limite"] == "inferior"
    assert v03[3]["motivo"] == "fuera_de_politica" and v03[3]["limite"] == "superior"
    assert 4 not in v03 and 5 not in v03
    assert plan.bloqueado
    assert plan.elementos[5].vmid == 9125


def test_estado_vmid_distingue_libre_ocupado_y_usado_antes(rsps):
    banco = _banco_con_politica(rsps, usados={9122})
    banco.cluster.ocupados.add(9123)
    c = banco.sesion.cliente
    assert [c.estado_vmid(v) for v in (9121, 9122, 9123)] == ["libre", "usado_antes", "ocupado"]


def test_planificar_un_lote_cuya_ventana_sale_de_la_politica_aborta_sin_plan_parcial(rsps):
    """El plan traduce el rechazo a un error del lote (no a «elige uno más bajo»); la causa se
    conserva y no se crea nada."""
    banco = _banco_con_politica(rsps, bajo=9120, alto=9126)
    with pytest.raises(ErrorProxLaunch) as e:
        banco.planificar(definicion(5, vmid_inicial=9122))
    assert e.value.codigo == C.LOTE_VMIDS_FUERA_DE_POLITICA
    assert e.value.params["n"] == "5" and e.value.params["inicio"] == "9122"
    assert e.value.params["upper"] == "9126"
    assert isinstance(e.value.__cause__, ErrorProxLaunch)
    assert e.value.__cause__.codigo == C.VMID_FUERA_DE_POLITICA
    assert banco.cluster.posts == {}  # planificar solo lee: no se creó nada
    assert len(_consultas_nextid(banco)) < MAX_SALTO_VMID // 10  # sin recorrer la ventana


def test_planificar_un_lote_que_cabe_en_la_politica_no_falla(rsps):
    banco = _banco_con_politica(rsps, bajo=9120, alto=9130)
    plan = banco.planificar(definicion(3, vmid_inicial=9122))
    assert [e.vmid for e in plan.elementos] == [9122, 9123, 9124]


def test_un_error_de_red_en_la_reserva_sigue_abortando(rsps):
    """El resto de errores (p. ej. 596) no se confunden con «ocupado»."""
    banco = crear_banco_http(rsps)
    banco.cluster.regla("GET", r"^/cluster/nextid$", lambda _ll: Http(596, "Connection timed out"))
    with pytest.raises(ErrorProxLaunch) as e:
        Planificador(banco.sesion, banco.reloj).reservar_vmids(9121, 2)
    assert e.value.codigo == C.NODO_NO_DISPONIBLE


# --- Clon hacia un nodo desactualizado (identidad de invitado) -----------------------------------


def test_un_clon_con_target_a_un_nodo_antiguo_da_nodo_destino_desactualizado(rsps):
    banco = crear_banco_http(rsps)
    texto = NODO_VIEJO.format(nodo="pve2", version="9.2.30", requerida="9.2.33")
    banco.cluster.regla(
        "POST",
        r"/qemu/\d+/clone$",
        lambda _ll: Http(
            400,
            "Parameter verification failed.",
            json.dumps({"data": None, "errors": {"target": texto}}),
        ),
    )
    with pytest.raises(ErrorProxLaunch) as e:
        banco.sesion.cliente.clonar_vm("pve1", 9000, {"newid": "9121", "target": "pve2"})
    assert e.value.codigo == C.NODO_DESTINO_DESACTUALIZADO
    assert e.value.params["nodo"] == "pve2" and e.value.params["requerida"] == "9.2.33"
    assert banco.cluster.llamadas_a("POST", "clone")[0].datos["target"] == "pve2"
