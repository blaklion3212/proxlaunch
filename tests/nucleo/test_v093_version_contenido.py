"""Soporte de Proxmox VE 9.3 (0.9.1): versión conocida y tipos de contenido ``vm-vol``/``vm-state``.

Derivadas de docs/investigacion/version-9.3.md (§2.2, §5, §6 LAB-1 y LAB-3), no del código:

- 9.3 y 9.3.1 se conectan sin aviso «versión no probada»; 9.4 sí avisa (y conecta).
- El selector de versión forzada incluye 9.3 y la última conocida es 9.3.
- Desde 9.3 un storage puede publicar ``vm-vol`` en vez de ``images`` (``images = vm-vol +
  vm-state``): ``vm-vol`` admite discos de MV; ``vm-state`` o ``ct-vol`` solos, no.
- Un storage ``vm-vol`` aparece como destino en la elección de nodo, el valor por defecto, la
  validación de la MV, el reparto de lotes y el descubrimiento.
"""

from __future__ import annotations

from typing import Any

import pytest

from proxlaunch.nucleo.api.transporte import crear_transporte_http
from proxlaunch.nucleo.capacidades import (
    ULTIMA_VERSION_CONOCIDA,
    VERSIONES_CONOCIDAS,
    capacidades_para,
    interpretar_version,
)
from proxlaunch.nucleo.lote.modelos import Destino
from proxlaunch.nucleo.lote.reparto import nodos_elegibles
from proxlaunch.nucleo.modelos import Bridge, Inventario, Nodo, Storage, Topologia, Version
from proxlaunch.nucleo.modelos.conexion import CredencialToken
from proxlaunch.nucleo.persistencia.huellas import RepositorioHuellas
from proxlaunch.nucleo.persistencia.secretos import AlmacenSecretos
from proxlaunch.nucleo.seleccion_nodo import elegir_nodo
from proxlaunch.nucleo.servicios.conexion import CodigoAviso, ServicioConexion
from proxlaunch.nucleo.servicios.descubrimiento import descubrir_nodo_completo
from proxlaunch.nucleo.validacion import validar_vm
from proxlaunch.nucleo.valores_defecto import storage_disco_por_defecto, storage_por_defecto

from .apoyo_api import (
    HUELLA_A,
    TOKEN_ID,
    TOKEN_SECRETO,
    TransporteFalso,
    crear_sesion,
    perfil_basico,
)
from .apoyo_lote import plantilla

A = "10.0.0.1"
TOKEN = CredencialToken(TOKEN_ID, TOKEN_SECRETO)
GIB = 1024**3


# --- Apoyo --------------------------------------------------------------------------------


class _Llavero:
    def __init__(self) -> None:
        self.almacen: dict[tuple[str, str], str] = {}

    def set_password(self, servicio: str, clave: str, valor: str) -> None:
        self.almacen[(servicio, clave)] = valor

    def get_password(self, servicio: str, clave: str) -> str | None:
        return self.almacen.get((servicio, clave))

    def delete_password(self, servicio: str, clave: str) -> None:
        self.almacen.pop((servicio, clave), None)


@pytest.fixture
def servicio(tmp_path, reloj):
    huellas = RepositorioHuellas(tmp_path / "huellas.json")
    huellas.guardar(A, 8006, HUELLA_A)
    return ServicioConexion(
        crear_transporte_http, huellas, AlmacenSecretos(backend=_Llavero()), reloj
    )


def _conectar(servicio: ServicioConexion, texto: str):
    t = TransporteFalso().en("GET", "/version", {"version": texto})
    servicio._fabrica = lambda perfil, huellas: t
    return servicio.conectar(perfil_basico(), TOKEN)


def _fila_storage(nombre: str, contenido: str, tipo: str = "lvmthin") -> dict[str, Any]:
    """Una fila de ``GET /nodes/{n}/storage`` como la entrega el servidor."""
    return {
        "storage": nombre,
        "type": tipo,
        "content": contenido,
        "active": 1,
        "enabled": 1,
        "shared": 0,
        "total": 100 * GIB,
        "avail": 80 * GIB,
        "used": 20 * GIB,
    }


def _storages_de_api(*filas: dict[str, Any]) -> list[Storage]:
    """Storages tal como los lee el cliente real a partir de la respuesta de la API."""
    t = TransporteFalso().en("GET", "/nodes/pve1/storage", list(filas))
    return list(crear_sesion(t).cliente.storages("pve1"))


def _inventario_con(storages: list[Storage]) -> Inventario:
    return Inventario(
        version=Version("9.3.1", 9, 3, 1),
        topologia=Topologia(True, "lab", (Nodo("pve1", True, 8192, 8),)),
        proximo_vmid=100,
        storages={"pve1": tuple(storages)},
        bridges={"pve1": (Bridge("vmbr0", "bridge", False),)},
        errores_por_nodo={},
    )


# --- Versión 9.3 ---------------------------------------------------------------------------


def test_la_ultima_version_conocida_es_9_3_y_esta_en_la_lista_de_conocidas():
    assert ULTIMA_VERSION_CONOCIDA == (9, 3)
    assert VERSIONES_CONOCIDAS[-1] == (9, 3)
    assert (9, 2) in VERSIONES_CONOCIDAS  # 9.2 sigue siendo conocida


@pytest.mark.parametrize("texto", ["9.3", "9.3.1", "9.3.0", "9.3-1"])
def test_una_version_9_3_conecta_sin_aviso_de_version_no_probada(servicio, texto):
    sesion = _conectar(servicio, texto)
    assert sesion.capacidades.es_soportada()
    assert [a for a in sesion.avisos if a.codigo == CodigoAviso.VERSION_NO_PROBADA] == []


@pytest.mark.parametrize("texto", ["9.4", "9.4.2", "10.0"])
def test_una_version_posterior_a_9_3_conecta_pero_avisa(servicio, texto):
    sesion = _conectar(servicio, texto)
    assert sesion.capacidades.es_soportada()
    avisos = [a for a in sesion.avisos if a.codigo == CodigoAviso.VERSION_NO_PROBADA]
    assert len(avisos) == 1
    assert avisos[0].params["version"] == texto


def test_9_3_1_se_interpreta_como_9_3_con_parche_1():
    version, advertencia = interpretar_version("9.3.1")
    assert (version.mayor, version.menor, version.parche) == (9, 3, 1)
    assert advertencia is False


def test_las_funciones_de_9_2_siguen_disponibles_en_9_3():
    """Ningún comportamiento se condiciona a (9, 3): lo de 9.2 sigue activo en 9.3 (§0)."""
    c92 = capacidades_para(Version("9.2", 9, 2, 0), None)
    c93 = capacidades_para(Version("9.3.1", 9, 3, 1), None)
    from proxlaunch.nucleo.capacidades import Funcion

    for f in Funcion:
        assert c93.tiene(f) or not c92.tiene(f), f


def test_una_version_forzada_9_3_se_conserva(servicio):
    t = TransporteFalso().en("GET", "/version", {"version": "9.2.1"})
    servicio._fabrica = lambda perfil, huellas: t
    sesion = servicio.conectar(perfil_basico(), TOKEN, version_forzada=(9, 3))
    assert sesion.capacidades.version == (9, 3)


# --- Normalización de contenido --------------------------------------------------------------


@pytest.mark.parametrize(
    ("contenido", "admite_images"),
    [
        pytest.param("vm-vol", True, id="vm-vol-solo"),
        pytest.param("vm-vol,rootdir", True, id="vm-vol-con-rootdir"),
        pytest.param("vm-vol,vm-state", True, id="vm-vol-con-vm-state"),
        pytest.param("vm-vol,vm-state,ct-vol", True, id="vm-vol-con-todo"),
        pytest.param("iso, vm-vol", True, id="vm-vol-con-espacios"),
        pytest.param("images", True, id="images-clasico"),
        pytest.param("images,vm-vol", True, id="images-ya-presente-y-vm-vol"),
        pytest.param("vm-state", False, id="vm-state-solo"),
        pytest.param("ct-vol", False, id="ct-vol-solo"),
        pytest.param("vm-state,ct-vol", False, id="vm-state-y-ct-vol"),
        pytest.param("iso,backup", False, id="sin-discos"),
        pytest.param("", False, id="vacio"),
    ],
)
def test_normalizacion_del_contenido_de_un_storage(contenido, admite_images):
    (st,) = _storages_de_api(_fila_storage("s1", contenido))
    assert ("images" in st.contenido) is admite_images


def test_vm_vol_anade_images_y_conserva_el_resto_de_tipos():
    (st,) = _storages_de_api(_fila_storage("s1", "vm-vol,rootdir,iso"))
    assert st.contenido == {"vm-vol", "images", "rootdir", "iso"}


def test_images_ya_presente_no_duplica_ni_altera_el_contenido():
    (st,) = _storages_de_api(_fila_storage("s1", "images,rootdir"))
    assert st.contenido == {"images", "rootdir"}


def test_vm_state_o_ct_vol_solos_no_se_convierten_en_images():
    a, b = _storages_de_api(_fila_storage("a", "vm-state"), _fila_storage("b", "ct-vol"))
    assert a.contenido == {"vm-state"}
    assert b.contenido == {"ct-vol"}


def test_vm_vol_con_mayusculas_de_servidor_no_se_inventa_ningun_tipo():
    """Solo ``vm-vol`` exacto implica ``images``; un texto raro no se interpreta."""
    (st,) = _storages_de_api(_fila_storage("s1", "VM-VOL,vm_vol,vmvol"))
    assert "images" not in st.contenido


# --- Un storage vm-vol es destino en todos los flujos ------------------------------------------


@pytest.fixture
def storages_93():
    return _storages_de_api(
        _fila_storage("vol-93", "vm-vol"),
        _fila_storage("solo-estado", "vm-state", tipo="dir"),
        _fila_storage("solo-ct", "ct-vol", tipo="dir"),
    )


def test_el_valor_por_defecto_puede_ser_un_storage_vm_vol(storages_93):
    assert storage_por_defecto(storages_93) == "vol-93"
    assert storage_disco_por_defecto(storages_93, "vol-93") == "vol-93"
    # un recordado que solo admite vm-state no vale
    assert storage_disco_por_defecto(storages_93, "solo-estado") == "vol-93"


def test_los_storages_sin_vm_vol_ni_images_nunca_son_el_valor_por_defecto():
    solo = _storages_de_api(_fila_storage("a", "vm-state"), _fila_storage("b", "ct-vol"))
    assert storage_por_defecto(solo) is None


def test_la_eleccion_automatica_de_nodo_cuenta_el_storage_vm_vol(storages_93):
    nodo, _ = elegir_nodo(_inventario_con(storages_93), 10)
    assert nodo == "pve1"


def test_la_eleccion_automatica_de_nodo_no_cuenta_vm_state_solo():
    from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch

    inv = _inventario_con(_storages_de_api(_fila_storage("e", "vm-state", tipo="dir")))
    with pytest.raises(ErrorProxLaunch) as exc:
        elegir_nodo(inv, 10)
    assert exc.value.codigo == CodigoError.SIN_ESPACIO


def test_la_validacion_acepta_un_disco_en_un_storage_vm_vol(storages_93, hacer_cfg, caps):
    from proxlaunch.nucleo.modelos import Disco

    inv = _inventario_con(storages_93)
    problemas = validar_vm(hacer_cfg(discos=[Disco("vol-93", 8)]), inv, caps)
    assert [p for p in problemas if p.codigo == "V-17"] == []


@pytest.mark.parametrize("malo", ["solo-estado", "solo-ct"])
def test_la_validacion_rechaza_un_disco_en_vm_state_o_ct_vol_solos(
    storages_93, hacer_cfg, caps, malo
):
    from proxlaunch.nucleo.modelos import Disco

    inv = _inventario_con(storages_93)
    problemas = validar_vm(hacer_cfg(discos=[Disco(malo, 8)]), inv, caps)
    v17 = [p for p in problemas if p.codigo == "V-17"]
    assert len(v17) == 1 and v17[0].params["storage"] == malo


def test_el_reparto_del_lote_considera_elegible_el_nodo_con_storage_vm_vol(storages_93):
    from dataclasses import replace

    from proxlaunch.nucleo.modelos import Disco

    inv = _inventario_con(storages_93)
    base = plantilla()
    bueno = replace(base, nodo="pve1", discos=[Disco("vol-93", 8)])
    malo = replace(base, nodo="pve1", discos=[Disco("solo-estado", 8)])
    elegibles, motivos = nodos_elegibles(bueno, inv, Destino())
    assert elegibles == ["pve1"] and motivos == {}
    elegibles, motivos = nodos_elegibles(malo, inv, Destino())
    assert elegibles == [] and motivos["pve1"][0].params["motivo"] == "storage"


def test_el_descubrimiento_incluye_vm_vol_entre_los_storages_con_images():
    t = TransporteFalso().en(
        "GET",
        "/nodes/pve1/storage",
        [
            _fila_storage("vol-93", "vm-vol"),
            _fila_storage("estado", "vm-state", tipo="dir"),
            _fila_storage("clasico", "images,rootdir"),
        ],
    )
    t.en("GET", "/nodes/pve1/network", [{"iface": "vmbr0", "type": "bridge"}])
    con_images, todos, _ = descubrir_nodo_completo(crear_sesion(t), "pve1")
    assert {s.id for s in con_images} == {"vol-93", "clasico"}
    assert {s.id for s in todos} == {"vol-93", "estado", "clasico"}
