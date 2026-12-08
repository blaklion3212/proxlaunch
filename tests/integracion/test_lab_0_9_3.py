"""Soporte de Proxmox VE 9.3 contra el laboratorio real: comprobaciones ``[LAB]`` de
docs/investigacion/version-9.3.md §6 (LAB-1, LAB-2, LAB-3, LAB-6, LAB-11; LAB-12 no se ejecuta).

Solo con ``PROXLAUNCH_LAB=1`` y solo contra el laboratorio local (127.0.0.1:8006, nodo ``pve-lab``,
PVE 9.3.1). VMIDs 9120-9139 únicamente. Todo lo que se cambia se restaura al terminar, también si
una prueba falla:

- contenido de ``lab-lvmthin`` (se lee antes y se devuelve tal cual);
- la opción ``next-id`` del clúster (se borra si no existía; la ventana con política activa dura
  solo lo que tarda la prueba LAB-6);
- el registro de IDs usados (``/etc/pve/virtual-guest/used-guest-ids``): solo se quitan los IDs
  del rango propio que no estaban al empezar, así no se pisa lo que escriban otras baterías;
- MVs 9120-9139, almacenamientos ``plc-t93-*`` y sus carpetas, usuarios, roles y tokens de prueba.

Los pasos de administrador van por ``lab.ssh`` (root del laboratorio); lo que se prueba (versión,
descubrimiento, creación, lote, traducción de errores, conexión) lo hace el núcleo de ProxLaunch.
La API cruda con token solo se usa para ver la respuesta literal del servidor.

Las pruebas imprimen líneas ``EVIDENCIA[...]`` (visibles con ``-s``) con los textos reales.
"""

# ruff: noqa: E501
# (cadenas largas de EVIDENCIA y de órdenes del laboratorio)
from __future__ import annotations

import contextlib
import json
import re
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest
import requests

from proxlaunch.interfaz.textos import texto_error
from proxlaunch.nucleo.api.traductor_errores import traducir_http
from proxlaunch.nucleo.capacidades import ULTIMA_VERSION_CONOCIDA, capacidades_para
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.lote.filas import definicion_por_filas
from proxlaunch.nucleo.lote.modelos import DefinicionLote, EstadoMV, FilaLote, PatronNombres, Plan
from proxlaunch.nucleo.lote.motor import ControlLote, MotorLote
from proxlaunch.nucleo.lote.planificador import Planificador
from proxlaunch.nucleo.modelos.conexion import CredencialToken, MetodoAuth
from proxlaunch.nucleo.modelos.inventario import Inventario
from proxlaunch.nucleo.modelos.tarea import Desenlace
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM, Disco, Firmware, InterfazRed
from proxlaunch.nucleo.origen.permisos import ROL_PROXLAUNCH
from proxlaunch.nucleo.reloj import RelojReal
from proxlaunch.nucleo.servicios.conexion import CodigoAviso
from proxlaunch.nucleo.servicios.creacion import ServicioCreacion
from proxlaunch.nucleo.servicios.descubrimiento import descubrir
from proxlaunch.nucleo.validacion import validar_vm

from . import apoyo_lab as lab

pytestmark = [
    pytest.mark.integracion,
    pytest.mark.filterwarnings("ignore::urllib3.exceptions.InsecureRequestWarning"),
]

URL = f"https://{lab.HOST}:{lab.PUERTO}/api2/json"
NODO = lab.NODO
LVMTHIN = "lab-lvmthin"
DIR_ESTADO = "plc-t93-vmstate"  # storage dir con solo ``vm-state`` (temporal)
DIR_CT = "plc-t93-ctvol"  # storage dir con solo ``ct-vol`` (temporal)
RUTA_ESTADO = f"/var/lib/{DIR_ESTADO}"
RUTA_CT = f"/var/lib/{DIR_CT}"
VMID_MIN_T, VMID_MAX_T = 9120, 9139
ROL_T = "PlcT093"
USUARIO_T = "plct093@pve"
ARCHIVO_IDS = "/etc/pve/virtual-guest/used-guest-ids"
EXPIRADO = 1700000000  # noviembre de 2023: siempre en el pasado


def evidencia(clave: str, **datos: Any) -> None:
    detalle = " ".join(f"{k}={v!r}" for k, v in datos.items())
    print(f"EVIDENCIA[{clave}] {detalle}")


# --- Apoyo: administración (root del laboratorio) ------------------------------------------------


def _vmid_propio(vmid: int) -> int:
    if not VMID_MIN_T <= vmid <= VMID_MAX_T:
        raise RuntimeError(f"VMID fuera del rango propio 9120-9139: {vmid}")
    return vmid


def vmids_propios() -> list[int]:
    salida = lab.ssh("sudo pvesh get /cluster/resources --type vm --output-format json")
    return [
        int(r["vmid"]) for r in json.loads(salida) if VMID_MIN_T <= int(r["vmid"]) <= VMID_MAX_T
    ]


def limpiar_vms_t() -> None:
    """Destruye solo las MVs 9120-9139 y sus volúmenes sueltos (nunca las demás baterías)."""
    for vmid in vmids_propios():
        lab.ssh(
            f"sudo qm unlock {vmid}; sudo qm set {vmid} --protection 0; "
            f"sudo qm stop {vmid} --skiplock 1; sudo qm destroy {vmid} --purge 1 "
            "--skiplock 1 --destroy-unreferenced-disks 1; true",
            comprobar=False,
            timeout=300,
        )
    lab.ssh(
        f"for vol in $(sudo pvesm list {LVMTHIN} 2>/dev/null | awk 'NR>1 && NF>=5 && "
        f"$NF>={VMID_MIN_T} && $NF<={VMID_MAX_T}{{print $1}}'); do sudo pvesm free $vol; done; true",
        comprobar=False,
        timeout=300,
    )


def contenido_de(storage: str) -> str:
    """``content`` configurado de un storage, tal cual (``pvesh get /storage/<id>``)."""
    datos = json.loads(lab.ssh(f"sudo pvesh get /storage/{storage} --output-format json"))
    return str(datos.get("content", ""))


def next_id_actual() -> str | None:
    datos = json.loads(lab.ssh("sudo pvesh get /cluster/options --output-format json"))
    return datos.get("next-id")


def _expandir(texto: str) -> set[int]:
    ids: set[int] = set()
    for trozo in re.split(r"[\s,]+", texto.strip()):
        if not trozo:
            continue
        a, _, b = trozo.partition("-")
        ids.update(range(int(a), int(b or a) + 1))
    return ids


def _comprimir(ids: set[int]) -> str:
    rangos: list[str] = []
    for v in sorted(ids):
        if rangos and v == int(rangos[-1].rpartition("-")[2]) + 1:
            rangos[-1] = f"{rangos[-1].partition('-')[0]}-{v}"
        else:
            rangos.append(str(v))
    return "\n".join(rangos) + ("\n" if rangos else "")


def ids_usados() -> set[int]:
    return _expandir(lab.ssh(f"sudo cat {ARCHIVO_IDS}", comprobar=False))


def quitar_ids_propios_nuevos(originales: set[int]) -> None:
    """Quita del registro de IDs usados los del rango propio que no estaban al empezar."""
    ahora = ids_usados()
    sobran = {v for v in ahora if VMID_MIN_T <= v <= VMID_MAX_T and v not in originales}
    if not sobran:
        return
    nuevo = _comprimir(ahora - sobran)
    lab.ssh(f"printf '%s' '{nuevo}' | sudo tee {ARCHIVO_IDS} >/dev/null")


def borrar_storages_temporales() -> None:
    for nombre in (DIR_ESTADO, DIR_CT):
        lab.ssh(f"sudo pvesm remove {nombre}", comprobar=False)
    lab.ssh(f"sudo rm -rf {RUTA_ESTADO} {RUTA_CT}", comprobar=False)


# --- Apoyo: API cruda con token, sesión y creación con el núcleo ---------------------------------


@dataclass(frozen=True)
class Cred:
    userid: str
    token_id: str
    secreto: str = field(repr=False)


@contextlib.contextmanager
def usuario_con_token(*, expire: int | None = None) -> Iterator[Cred]:
    """Rol ``PlcT093`` (los 14 privilegios de la app) en ``/`` + token. Se borra al salir."""
    lab.borrar_usuario(USUARIO_T)
    lab.borrar_rol(ROL_T)
    lab.crear_rol(ROL_PROXLAUNCH, ROL_T)
    try:
        lab.crear_usuario(USUARIO_T, lab.nuevo_secreto(), ROL_T, "/")
        extra = f" --expire {expire}" if expire is not None else ""
        salida = lab.ssh(
            f"sudo pveum user token add {USUARIO_T} tk --privsep 0{extra} --output-format json"
        )
        datos = json.loads(salida)
        yield Cred(USUARIO_T, datos["full-tokenid"], datos["value"])
    finally:
        lab.borrar_usuario(USUARIO_T)  # borra también sus tokens y ACL
        lab.borrar_rol(ROL_T)


class Api:
    """Peticiones HTTP directas con un token (solo 127.0.0.1:8006). Devuelve la respuesta cruda."""

    def __init__(self, cred: Cred) -> None:
        lab.comprobar_destino(lab.HOST, lab.PUERTO, lab.NODO)
        self._cab = {"Authorization": f"PVEAPIToken={cred.token_id}={cred.secreto}"}

    def get(self, ruta: str, **params: Any) -> requests.Response:
        return requests.get(
            URL + ruta, headers=self._cab, params=params or None, verify=False, timeout=60
        )

    def datos(self, resp: requests.Response) -> Any:
        assert resp.status_code == 200, f"{resp.status_code} {resp.text[:300]}"
        return resp.json()["data"]


def abrir_sesion(entorno: lab.Entorno, cred: Cred) -> Any:
    p = lab.perfil(MetodoAuth.TOKEN, cred.token_id)
    lab.confiar_en_laboratorio(entorno, p)
    return entorno.servicio.conectar(p, CredencialToken(cred.token_id, cred.secreto))


def crear_con_app(sesion: Any, cfg: ConfiguracionVM, inv: Inventario | None = None) -> Any:
    inv = inv or descubrir(sesion)
    return ServicioCreacion(sesion, RelojReal(), intervalo_s=0.5).crear(
        cfg, inv, lambda _e: None, threading.Event()
    )


def cfg_t(vmid: int, storage: str, gib: int = 1, **extra: Any) -> ConfiguracionVM:
    base: dict[str, Any] = {
        "vmid": _vmid_propio(vmid),
        "nombre": f"plc-t93-{vmid}",
        "nodo": NODO,
        "cores": 1,
        "memoria_mib": 128,
        "discos": [Disco(storage=storage, tamano_gib=gib)],
        "redes": [InterfazRed(bridge="vmbr0")],
    }
    base.update(extra)
    return ConfiguracionVM(**base)


def defn_lote(vmid_inicial: int, cantidad: int, storage: str = LVMTHIN) -> DefinicionLote:
    return DefinicionLote(
        plantilla=cfg_t(vmid_inicial, storage, 1, firmware=Firmware.SEABIOS),
        cantidad=cantidad,
        patron=PatronNombres(prefijo="plc-t93"),
        vmid_inicial=vmid_inicial,
    )


def ejecutar_lote(sesion: Any, plan: Plan, inv: Inventario, maximo_s: float = 600.0) -> Any:
    """Ejecuta el plan con el motor real en un hilo; si el lote se pausa, lo cancela."""
    control = ControlLote()
    resultado: dict[str, Any] = {}
    hilo = threading.Thread(
        target=lambda: resultado.setdefault(
            "libro", MotorLote(sesion, RelojReal()).ejecutar(plan, inv, lambda _e: None, control)
        ),
        daemon=True,
    )
    t0 = time.monotonic()
    hilo.start()
    while hilo.is_alive() and time.monotonic() - t0 < maximo_s:
        hilo.join(0.2)
        if control.motivo_pausa is not None:
            control.cancelar()
    assert not hilo.is_alive(), "el motor no terminó"
    return resultado["libro"]


# --- Fixtures --------------------------------------------------------------------------------------


@pytest.fixture(scope="session", autouse=True)
def _guarda_laboratorio() -> Iterator[None]:
    """Sustituye a la del conftest en este módulo: comprueba el destino pero NO destruye las MVs de
    otras baterías al terminar; la limpieza propia está en ``_estado_inicial``."""
    lab.comprobar_destino(lab.HOST, lab.PUERTO, lab.NODO)
    nombre = lab.ssh("hostname").strip()
    if nombre != lab.NODO:
        pytest.exit(f"el nodo del laboratorio es {nombre!r}, no {lab.NODO!r}: se aborta", 2)
    yield


@dataclass
class Inicial:
    contenido_lvmthin: str
    next_id: str | None
    ids_usados: set[int]


@pytest.fixture(scope="module", autouse=True)
def _estado_inicial() -> Iterator[Inicial]:
    """Guarda el estado que estas pruebas pueden tocar y lo restaura al terminar."""
    limpiar_vms_t()
    borrar_storages_temporales()
    ini = Inicial(contenido_de(LVMTHIN), next_id_actual(), ids_usados())
    evidencia(
        "estado-inicial",
        contenido_lvmthin=ini.contenido_lvmthin,
        next_id=ini.next_id,
        ids_usados=_comprimir(ini.ids_usados).split(),
    )
    assert ini.next_id is None, "el clúster ya tiene next-id: otra batería lo usa; se aborta"
    try:
        yield ini
    finally:
        try:
            limpiar_vms_t()
            borrar_storages_temporales()
        finally:
            lab.ssh(f"sudo pvesm set {LVMTHIN} --content {ini.contenido_lvmthin}", comprobar=False)
            lab.ssh("sudo pvesh set /cluster/options --delete next-id", comprobar=False)
            quitar_ids_propios_nuevos(ini.ids_usados)
            lab.borrar_usuario(USUARIO_T)
            lab.borrar_rol(ROL_T)


@pytest.fixture(scope="module")
def entorno_t(tmp_path_factory: pytest.TempPathFactory) -> lab.Entorno:
    return lab.crear_entorno(tmp_path_factory.mktemp("t093"))


@pytest.fixture(scope="module")
def cred() -> Iterator[Cred]:
    assert len(ROL_PROXLAUNCH) == 14
    with usuario_con_token() as c:
        yield c


@pytest.fixture(scope="module")
def sesion(entorno_t: lab.Entorno, cred: Cred) -> Iterator[Any]:
    s = abrir_sesion(entorno_t, cred)
    yield s
    entorno_t.servicio.cerrar_sesion(s)


@pytest.fixture(scope="module")
def api(cred: Cred) -> Api:
    return Api(cred)


@pytest.fixture
def vmids() -> Iterator[Callable[[int], int]]:
    """Registra VMIDs 9120-9139; se destruyen al terminar la prueba."""
    creados: list[int] = []

    def registrar(vmid: int) -> int:
        creados.append(_vmid_propio(vmid))
        return vmid

    yield registrar
    if creados:
        limpiar_vms_t()


# =====================================================================================================
# LAB-1: versión
# =====================================================================================================


def test_lab1_version_9_3_x_sin_aviso_y_el_selector_la_ofrece(api: Api, sesion: Any) -> None:
    crudo = api.datos(api.get("/version"))
    evidencia("LAB-1-version", respuesta=crudo)
    assert str(crudo["version"]).startswith("9.3")
    assert crudo["release"] == "9.3"
    assert (sesion.version.mayor, sesion.version.menor) == (9, 3)
    assert ULTIMA_VERSION_CONOCIDA == (9, 3)
    assert all(a.codigo != CodigoAviso.VERSION_NO_PROBADA for a in sesion.avisos), sesion.avisos
    assert sesion.capacidades.es_soportada()
    # forzar 9.3 (lo que ofrece el selector) da las mismas capacidades que la versión detectada
    forzada = capacidades_para(sesion.version, (9, 3))
    assert forzada.version == (9, 3)


# =====================================================================================================
# LAB-2: uid / rtime en /cluster/resources sin romper el inventario
# =====================================================================================================


def test_lab2_uid_y_rtime_en_resources_no_rompen_el_inventario_ni_el_lote(
    api: Api, sesion: Any, vmids
) -> None:
    for v in (9132, 9133):
        vmids(v)
    plan = Planificador(sesion, RelojReal()).planificar(
        defn_lote(9132, 2), inv := descubrir(sesion)
    )
    assert not plan.bloqueado, [p for p in plan.problemas]
    libro = ejecutar_lote(sesion, plan, inv)
    estados = {e.elemento.vmid: e.estado for e in libro.instantanea()}
    assert set(estados.values()) <= {EstadoMV.OK, EstadoMV.CON_AVISOS}, estados

    filas = api.datos(api.get("/cluster/resources", type="vm"))
    propias = [f for f in filas if int(f["vmid"]) in (9132, 9133)]
    evidencia(
        "LAB-2-resources-vm",
        filas=[{k: f.get(k) for k in ("vmid", "uid", "rtime")} for f in propias],
    )
    assert len(propias) == 2
    for f in propias:
        # PVE 9.3: ``uid`` de 20 caracteres base32 y ``rtime`` en ms; si falta, la app no debe depender de ello
        if "uid" in f:
            assert re.fullmatch(r"[a-z2-7]{20}", str(f["uid"])), f["uid"]
    nodos = api.datos(api.get("/cluster/resources", type="node"))
    evidencia(
        "LAB-2-resources-node", nodo={k: nodos[0].get(k) for k in ("node", "host-arch", "status")}
    )

    visibles = {v.vmid for v in sesion.cliente.vms_visibles()}
    assert {9132, 9133} <= visibles
    # el inventario se relee entero con los campos nuevos presentes
    inv2 = descubrir(sesion)
    assert inv2.version.texto.startswith("9.3")
    assert NODO in inv2.storages
    arq = inv2.arquitecturas.get(NODO)
    evidencia(
        "LAB-2-arquitectura-app",
        host_arch_en_resources=nodos[0].get("host-arch"),
        arquitectura=str(arq.arquitectura) if arq else None,
        fuente=str(arq.fuente) if arq else None,
    )
    assert arq is not None and str(arq.arquitectura) != "desconocida"


# =====================================================================================================
# LAB-3: storages vm-vol / vm-state
# =====================================================================================================


def test_lab3_un_storage_vm_vol_se_ofrece_como_destino_y_crea_una_mv(
    api: Api, sesion: Any, vmids, _estado_inicial: Inicial
) -> None:
    vmids(9134)
    original = _estado_inicial.contenido_lvmthin
    try:
        lab.ssh(f"sudo pvesm set {LVMTHIN} --content vm-vol")
        configurado = contenido_de(LVMTHIN)
        fila = next(
            f for f in api.datos(api.get(f"/nodes/{NODO}/storage")) if f["storage"] == LVMTHIN
        )
        evidencia(
            "LAB-3-vm-vol",
            configurado=configurado,
            contenido_api=fila["content"],
            activo=fila.get("active"),
        )
        assert "vm-vol" in fila["content"].split(",")

        inv = descubrir(sesion)
        st = next(s for s in inv.storages[NODO] if s.id == LVMTHIN)
        assert "images" in st.contenido and "vm-vol" in st.contenido
        assert st in [s for s in inv.storages[NODO] if "images" in s.contenido]

        cfg = cfg_t(9134, LVMTHIN)
        assert [p for p in validar_vm(cfg, inv, sesion.capacidades) if p.codigo == "V-17"] == []
        resultado = crear_con_app(sesion, cfg, inv)
        evidencia("LAB-3-creacion", resultado=str(resultado)[:200])
        config = json.loads(
            lab.ssh(f"sudo pvesh get /nodes/{NODO}/qemu/9134/config --output-format json")
        )
        evidencia("LAB-3-config", scsi0=config.get("scsi0"), virtio0=config.get("virtio0"))
        discos = [
            str(v) for k, v in config.items() if re.fullmatch(r"(scsi|virtio|sata|ide)\d+", k)
        ]
        assert any(d.startswith(f"{LVMTHIN}:") for d in discos), config
    finally:
        lab.ssh(f"sudo pvesm set {LVMTHIN} --content {original}", comprobar=False)
    assert set(contenido_de(LVMTHIN).split(",")) == set(original.split(","))


@pytest.mark.parametrize(
    ("storage", "ruta", "tipo"),
    [(DIR_ESTADO, RUTA_ESTADO, "vm-state"), (DIR_CT, RUTA_CT, "ct-vol")],
    ids=["vm-state-solo", "ct-vol-solo"],
)
def test_lab3_un_storage_con_solo_vm_state_o_ct_vol_no_se_ofrece(
    api: Api, sesion: Any, storage: str, ruta: str, tipo: str
) -> None:
    try:
        lab.ssh(f"sudo mkdir -p {ruta}")
        lab.ssh(f"sudo pvesm add dir {storage} --path {ruta} --content {tipo}")
        fila = next(
            f for f in api.datos(api.get(f"/nodes/{NODO}/storage")) if f["storage"] == storage
        )
        evidencia("LAB-3-solo-" + tipo, contenido_api=fila["content"], activo=fila.get("active"))
        inv = descubrir(sesion)
        # no se ofrece como destino de discos, pero el inventario completo lo conoce
        assert storage not in {s.id for s in inv.storages[NODO]}
        st = next(s for s in inv.storages_todos[NODO] if s.id == storage)
        assert st.contenido == {tipo}
        assert "images" not in st.contenido
        cfg = cfg_t(9135, storage)
        v17 = [p for p in validar_vm(cfg, inv, sesion.capacidades) if p.codigo == "V-17"]
        assert len(v17) == 1 and v17[0].params["storage"] == storage
    finally:
        lab.ssh(f"sudo pvesm remove {storage}", comprobar=False)
        lab.ssh(f"sudo rm -rf {ruta}", comprobar=False)
    inv_final = descubrir(sesion)
    assert storage not in {s.id for s in inv_final.storages[NODO]}


# =====================================================================================================
# LAB-6: política next-id (enforce + unique)
# =====================================================================================================


def _traducir_resp(resp: requests.Response) -> ErrorProxLaunch:
    """Lo que hace el transporte de la app con una respuesta de error: frase, cuerpo y estado."""
    return traducir_http(resp.status_code, resp.reason or "", resp.text)


def test_lab6_politica_next_id_textos_reales_y_lote_que_aborta(
    api: Api, sesion: Any, vmids, _estado_inicial: Inicial
) -> None:
    for v in (9120, 9121, 9122, 9123, 9124):
        vmids(v)
    # Un VMID que existió y se borró queda en el registro de «usados» (siempre, con o sin política).
    lab.ssh("sudo qm create 9121 --name plc-t93-usado --memory 64 --cores 1")
    lab.ssh("sudo qm destroy 9121 --purge 1")
    assert 9121 in ids_usados()
    try:
        lab.ssh(
            "sudo pvesh set /cluster/options --next-id lower=9120,upper=9125,enforce=1,unique=1"
        )
        evidencia("LAB-6-opciones", next_id=next_id_actual())

        # Por encima del límite superior (el límite es exclusivo: 9125 ya no vale).
        r = api.get("/cluster/nextid", vmid=9130)
        e = _traducir_resp(r)
        evidencia(
            "LAB-6-sobre-el-limite",
            estado=r.status_code,
            razon=r.reason,
            cuerpo=r.text,
            codigo=str(e.codigo),
            params=e.params,
        )
        assert r.status_code == 400
        assert e.codigo == CodigoError.VMID_FUERA_DE_POLITICA, r.text
        assert (
            e.params["limite"] == "superior"
            and e.params["upper"] == "9125"
            and e.params["vmid"] == "9130"
        )
        assert "máximo" in texto_error(e) and "9130" in texto_error(e)

        # Por debajo del límite inferior.
        r = api.get("/cluster/nextid", vmid=9110)
        e = _traducir_resp(r)
        evidencia(
            "LAB-6-bajo-el-limite",
            estado=r.status_code,
            cuerpo=r.text,
            codigo=str(e.codigo),
            params=e.params,
        )
        assert e.codigo == CodigoError.VMID_FUERA_DE_POLITICA, r.text
        assert e.params["limite"] == "inferior" and e.params["lower"] == "9120"

        # El cliente de la app: fuera de política propaga; «usado antes» es «no libre».
        with pytest.raises(ErrorProxLaunch) as exc:
            sesion.cliente.vmid_libre(9130)
        assert exc.value.codigo == CodigoError.VMID_FUERA_DE_POLITICA
        r = api.get("/cluster/nextid", vmid=9121)
        e = _traducir_resp(r)
        evidencia(
            "LAB-6-usado-antes",
            estado=r.status_code,
            cuerpo=r.text,
            codigo=str(e.codigo),
            params=e.params,
            texto=texto_error(e),
        )
        assert e.codigo == CodigoError.VMID_OCUPADO and e.params.get("motivo") == "usado_antes", (
            r.text
        )
        assert sesion.cliente.vmid_libre(9121) is False
        assert sesion.cliente.vmid_libre(9122) is True

        # Reserva con salto: desde 9121 pide 2 → 9122 y 9123 (el 9121 se salta como ocupado).
        libres, saltados = Planificador(sesion, RelojReal()).reservar_vmids(9121, 2)
        evidencia("LAB-6-reserva-con-salto", libres=libres, saltados=saltados)
        assert libres == [9122, 9123] and saltados == [9121]

        # Lote de 5 desde 9122: 9125 queda fuera → la app aborta con el error de política, sin crear nada.
        inv = descubrir(sesion)
        antes = set(vmids_propios())
        with pytest.raises(ErrorProxLaunch) as exc:
            Planificador(sesion, RelojReal()).planificar(defn_lote(9122, 5), inv)
        evidencia(
            "LAB-6-lote-aborta",
            codigo=str(exc.value.codigo),
            params=exc.value.params,
            texto=texto_error(exc.value),
        )
        # El plan lo convierte en un error del lote; la causa (el rechazo del servidor) se conserva.
        assert exc.value.codigo == CodigoError.LOTE_VMIDS_FUERA_DE_POLITICA
        assert exc.value.params == {"n": "5", "inicio": "9122", "upper": "9125"}
        causa = exc.value.__cause__
        assert isinstance(causa, ErrorProxLaunch)
        assert causa.codigo == CodigoError.VMID_FUERA_DE_POLITICA
        assert causa.params["vmid"] in {"9125", "9126"}  # misma tanda: responde el primero
        assert "rango" in texto_error(exc.value)
        assert set(vmids_propios()) == antes, "el plan no debe crear nada"

        # Lote por filas con VMIDs fijos: cada fila explica su motivo (V-03), no se aborta.
        filas = [
            FilaLote("fila-a", cfg_t(9121, LVMTHIN), vmid=9121),  # usado antes
            FilaLote("fila-b", cfg_t(9130, LVMTHIN), vmid=9130),  # fuera del rango
            FilaLote("fila-c", cfg_t(9122, LVMTHIN), vmid=9122),  # libre
        ]
        plan_f = Planificador(sesion, RelojReal()).planificar(
            definicion_por_filas(filas, plantilla_base=cfg_t(9122, LVMTHIN)), inv
        )
        v03 = {p.indice: p.params for p in plan_f.problemas if p.regla == "V-03"}
        evidencia("LAB-6-filas-fijas-v03", v03=v03)
        assert v03[0] == {"vmid": "9121", "motivo": "usado_antes"}
        assert v03[1]["motivo"] == "fuera_de_politica" and v03[1]["upper"] == "9125"
        assert 2 not in v03 and plan_f.bloqueado
        assert set(vmids_propios()) == antes

        # Crear con el servicio, con un VMID fuera de política: la app lo explica y no crea nada.
        resultado = crear_con_app(sesion, cfg_t(9130, LVMTHIN), inv)
        err = resultado.error
        evidencia(
            "LAB-6-crear-fuera",
            desenlace=str(resultado.desenlace),
            codigo=str(err.codigo) if err else None,
            params=err.params if err else None,
            detalle=err.detalle_tecnico if err else None,
            texto=texto_error(err) if err else None,
        )
        assert resultado.desenlace != Desenlace.OK and err is not None
        assert err.codigo == CodigoError.VMID_FUERA_DE_POLITICA
        assert 9130 not in vmids_propios()

        # Rango agotado: 9121 está «usado antes»; se ocupan 9120, 9122, 9123 y 9124.
        for v in (9120, 9122, 9123, 9124):
            lab.ssh(f"sudo qm create {v} --name plc-t93-{v} --memory 64 --cores 1")
        r = api.get("/cluster/nextid")
        e = _traducir_resp(r)
        evidencia(
            "LAB-6-rango-agotado",
            estado=r.status_code,
            razon=r.reason,
            cuerpo=r.text,
            codigo=str(e.codigo),
            params=e.params,
            texto=texto_error(e),
        )
        assert r.status_code != 200, r.text
        assert e.codigo == CodigoError.VMID_RANGO_AGOTADO, r.text
        assert e.params == {"lower": "9120", "upper": "9125"}
        with pytest.raises(ErrorProxLaunch) as exc:
            sesion.cliente.proximo_vmid()
        assert exc.value.codigo == CodigoError.VMID_RANGO_AGOTADO
    finally:
        lab.ssh("sudo pvesh set /cluster/options --delete next-id", comprobar=False)
    assert next_id_actual() is None
    limpiar_vms_t()
    quitar_ids_propios_nuevos(_estado_inicial.ids_usados)
    assert vmids_propios() == []
    assert {v for v in ids_usados() if VMID_MIN_T <= v <= VMID_MAX_T} == {
        v for v in _estado_inicial.ids_usados if VMID_MIN_T <= v <= VMID_MAX_T
    }


# =====================================================================================================
# LAB-11: token caducado
# =====================================================================================================


def test_lab11_token_con_caducidad_pasada_da_401_y_la_app_lo_explica(
    entorno_t: lab.Entorno,
) -> None:
    with usuario_con_token(expire=EXPIRADO) as c:
        r = requests.get(
            URL + "/version",
            headers={"Authorization": f"PVEAPIToken={c.token_id}={c.secreto}"},
            verify=False,
            timeout=30,
        )
        evidencia("LAB-11-api-cruda", estado=r.status_code, razon=r.reason, cuerpo=r.text[:200])
        assert r.status_code == 401
        p = lab.perfil(MetodoAuth.TOKEN, c.token_id)
        lab.confiar_en_laboratorio(entorno_t, p)
        with pytest.raises(ErrorProxLaunch) as exc:
            entorno_t.servicio.conectar(p, CredencialToken(c.token_id, c.secreto))
        assert exc.value.codigo == CodigoError.CREDENCIALES_INVALIDAS
        exc.value.params["token"] = "1"  # lo que añade el diálogo de conexión con un token
        texto = texto_error(exc.value)
        evidencia(
            "LAB-11-texto-app",
            codigo=str(exc.value.codigo),
            detalle=exc.value.detalle_tecnico,
            texto=texto,
        )
        assert "caduc" in texto and "credenciales no son válidas" in texto


# =====================================================================================================
# LAB-12: rotación de la CA del clúster
# =====================================================================================================


@pytest.mark.skip(
    reason="LAB-12 NO PROBADO: ``pvecm ca rotate`` podría dejar el laboratorio inservible "
    "(cambia las CA y los certificados del nodo). La cobertura es unitaria: el texto de huella "
    "cambiada nombra la rotación (tests/interfaz/test_v093_textos.py)."
)
def test_lab12_rotacion_de_ca_no_probada() -> None:
    raise AssertionError("no se ejecuta")


# =====================================================================================================
# Limpieza: el laboratorio queda como estaba
# =====================================================================================================


def test_zz_el_laboratorio_queda_como_estaba(_estado_inicial: Inicial) -> None:
    limpiar_vms_t()
    borrar_storages_temporales()
    quitar_ids_propios_nuevos(_estado_inicial.ids_usados)
    assert vmids_propios() == []
    # pvesm normaliza el orden de los tipos (images,rootdir -> rootdir,images): mismo conjunto
    assert set(contenido_de(LVMTHIN).split(",")) == set(
        _estado_inicial.contenido_lvmthin.split(",")
    )
    assert next_id_actual() is None
    assert ids_usados() >= _estado_inicial.ids_usados
    assert {v for v in ids_usados() if VMID_MIN_T <= v <= VMID_MAX_T} == set()
    nombres = lab.ssh("sudo pvesm status").split()
    assert DIR_ESTADO not in nombres and DIR_CT not in nombres
    usuarios = lab.ssh("sudo pveum user list --output-format json")
    assert USUARIO_T not in usuarios
