"""Versión 0.9.1 («discos thin») contra el laboratorio real: los criterios ``[LAB]`` de
docs/requisitos/version-0.9.1.md §5 (L-1 a L-9 y L-11), CA-T1.3.4, CA-T4.1.5 y CA-T6.1.2.

Solo con ``PROXLAUNCH_LAB=1`` y solo contra el laboratorio local (127.0.0.1:8006, nodo ``pve-lab``).
VMIDs 9100-9119 únicamente. Todo lo que se crea se elimina al terminar, también si la prueba falla:
MVs, volúmenes sueltos, imágenes subidas a ``lab-import``, almacenamientos temporales
(``plc-zfs-tmp``, ``plc-dir-*``), el dataset ``labzfs/tmp091``, usuarios, roles y ACL de prueba.
Los almacenamientos del laboratorio (``lab-zfs``, ``lab-zfs-sparse``…) NO se modifican nunca.

El laboratorio es PVE 9.3.1 (los requisitos hablan de 9.2). Los pasos de administrador (crear
almacenamientos temporales, ejecutar las órdenes del informe, medir con ``zfs get``) van por
``lab.ssh`` como root del laboratorio; lo que se prueba (lectura de ``GET /storage``, clasificación,
avisos, creación, motor del lote, órdenes del informe) lo hace el núcleo de ProxLaunch.

Las pruebas imprimen líneas ``EVIDENCIA[...]`` (visibles con ``-s``) con las medidas reales.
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

from proxlaunch.interfaz import informe_lote as il
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.lote.informe import construir_informe
from proxlaunch.nucleo.lote.libro import Libro
from proxlaunch.nucleo.lote.modelos import (
    DefinicionLote,
    EstadoMV,
    MetadatosInforme,
    PatronNombres,
    Plan,
    PoliticaThin,
    Severidad,
)
from proxlaunch.nucleo.lote.motor import ControlLote, MotorLote
from proxlaunch.nucleo.lote.planificador import Planificador
from proxlaunch.nucleo.modelos.catalogo import CatalogoServidor, Contenido, Plantilla
from proxlaunch.nucleo.modelos.conexion import CredencialToken, MetodoAuth
from proxlaunch.nucleo.modelos.inventario import Inventario
from proxlaunch.nucleo.modelos.origen import (
    DetalleClon,
    DetalleImportacion,
    ModoClon,
    RefPlantilla,
    RefVolumen,
    TipoSO,
)
from proxlaunch.nucleo.modelos.tarea import Desenlace
from proxlaunch.nucleo.modelos.vm import (
    ConfiguracionVM,
    Disco,
    Firmware,
    FormatoDisco,
    InterfazRed,
    OrigenSO,
)
from proxlaunch.nucleo.ocupacion.avisos import avisos_sparse
from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm
from proxlaunch.nucleo.ocupacion.lectura import leer_reservas
from proxlaunch.nucleo.ocupacion.modelos import Ocupacion
from proxlaunch.nucleo.origen.permisos import ROL_PROXLAUNCH
from proxlaunch.nucleo.reloj import RelojReal
from proxlaunch.nucleo.servicios.catalogo import ServicioCatalogo
from proxlaunch.nucleo.servicios.creacion import ServicioCreacion
from proxlaunch.nucleo.servicios.descubrimiento import descubrir
from proxlaunch.nucleo.transferencias.modelos import DestinoTransferencia, EstadoTransferencia
from proxlaunch.nucleo.transferencias.servicio import RegistroSesion, ServicioTransferencias

from . import apoyo_lab as lab

pytestmark = [
    pytest.mark.integracion,
    pytest.mark.filterwarnings("ignore::urllib3.exceptions.InsecureRequestWarning"),
]

URL = f"https://{lab.HOST}:{lab.PUERTO}/api2/json"
NODO = lab.NODO
ZFS_GRUESO = "lab-zfs"  # zfspool sin sparse (pool labzfs/grueso)
ZFS_SPARSE = "lab-zfs-sparse"  # zfspool con sparse 1 (pool labzfs/sparse)
LVMTHIN = "lab-lvmthin"
LOCAL = "local"
ALMACEN_IMPORT = "lab-import"
ZFS_TMP = "plc-zfs-tmp"  # temporal: zfspool SIN la clave sparse (ausente), pool labzfs/tmp091
POOL_TMP = "labzfs/tmp091"
DIR_FULL = "plc-dir-full"
DIR_OFF = "plc-dir-off"
DIR_META = "plc-dir-meta"
DIRS_TMP = {DIR_FULL: "full", DIR_OFF: "off", DIR_META: None}  # None = por defecto de Proxmox
CIRROS_LOCAL = lab.DIR_LAB / "discos" / "proxlaunch-lab-cirros.qcow2"
IMG_CIRROS = "proxlaunch-lab-t091-cirros.qcow2"
VMID_MIN_T, VMID_MAX_T = 9100, 9119
ROL_T = "PlcT091"
USUARIO_T = "plct091@pve"
TODOS_LOS_ALMACENES = (LVMTHIN, LOCAL, ZFS_GRUESO, ZFS_SPARSE, ZFS_TMP, *DIRS_TMP)


def evidencia(clave: str, **datos: Any) -> None:
    detalle = " ".join(f"{k}={v!r}" for k, v in datos.items())
    print(f"EVIDENCIA[{clave}] {detalle}")


# --- Apoyo: administración y medidas (root del laboratorio) -----------------------------------


def _vmid_propio(vmid: int) -> int:
    if not VMID_MIN_T <= vmid <= VMID_MAX_T:
        raise RuntimeError(f"VMID fuera del rango propio 9100-9119: {vmid}")
    return vmid


def vmids_propios() -> list[int]:
    """VMIDs presentes en el rango propio 9100-9119 (también plantillas)."""
    salida = lab.ssh("sudo pvesh get /cluster/resources --type vm --output-format json")
    return [
        int(r["vmid"]) for r in json.loads(salida) if VMID_MIN_T <= int(r["vmid"]) <= VMID_MAX_T
    ]


def limpiar_vms_t() -> None:
    """Destruye solo las MVs 9100-9119 y sus volúmenes sueltos (nunca las demás baterías)."""
    # De mayor a menor: los clones (VMID posterior) antes que la plantilla de la que cuelgan.
    for vmid in sorted(vmids_propios(), reverse=True):
        lab.ssh(
            f"sudo qm unlock {vmid}; sudo qm set {vmid} --protection 0; "
            f"sudo qm stop {vmid} --skiplock 1; sudo qm destroy {vmid} --purge 1 "
            "--skiplock 1 --destroy-unreferenced-disks 1; true",
            comprobar=False,
            timeout=300,
        )
    # Volúmenes sueltos del rango propio (p. ej. de una creación a medias o de un clon).
    for almacen in TODOS_LOS_ALMACENES:
        lab.ssh(
            f"for vol in $(sudo pvesm list {almacen} 2>/dev/null | awk 'NR>1 && NF>=5 && "
            f"$NF>={VMID_MIN_T} && $NF<={VMID_MAX_T}{{print $1}}'); do sudo pvesm free $vol; done; true",
            comprobar=False,
            timeout=300,
        )
    lab.ssh(
        "for z in $(sudo zfs list -H -o name -t volume -r labzfs 2>/dev/null | "
        "grep -E '/(vm|base)-91(0[0-9]|1[0-9])-'); do sudo zfs destroy -r $z; done; true",
        comprobar=False,
        timeout=300,
    )


def crear_almacenes_temporales() -> None:
    lab.ssh(f"sudo zfs create {POOL_TMP}")
    lab.ssh(f"sudo pvesm add zfspool {ZFS_TMP} --pool {POOL_TMP} --content images")
    for nombre, prealloc in DIRS_TMP.items():
        extra = f" --preallocation {prealloc}" if prealloc else ""
        lab.ssh(f"sudo mkdir -p /var/lib/{nombre}")
        lab.ssh(f"sudo pvesm add dir {nombre} --path /var/lib/{nombre} --content images{extra}")


def borrar_almacenes_temporales() -> None:
    for nombre in (ZFS_TMP, *DIRS_TMP):
        lab.ssh(f"sudo pvesm remove {nombre}", comprobar=False)
    lab.ssh(f"sudo zfs destroy -r {POOL_TMP}", comprobar=False)
    for nombre in DIRS_TMP:
        lab.ssh(f"sudo rm -rf /var/lib/{nombre}", comprobar=False)


def borrar_imagenes_t() -> None:
    lab.ssh(
        f"for v in $(sudo pvesm list {ALMACEN_IMPORT} | awk 'NR>1 && /t091/{{print $1}}'); "
        "do sudo pvesm free $v; done; sudo rm -f /var/lib/lab-import/import/*t091*; true",
        comprobar=False,
        timeout=300,
    )


def zvols(vmid: int) -> dict[str, dict[str, str]]:
    """``{nombre: {propiedad: valor}}`` de los zvols ``vm-<vmid>-*``/``base-<vmid>-*`` del pool
    ``labzfs`` (``zfs get -p``: bytes; ``refreservation=none`` se ve como ``0``)."""
    salida = lab.ssh(
        "sudo zfs get -H -p -t volume -r -o name,property,value refreservation,volsize,origin labzfs"
    )
    resultado: dict[str, dict[str, str]] = {}
    for linea in salida.splitlines():
        nombre, propiedad, valor = linea.split("\t")
        if re.search(rf"/(vm|base)-{vmid}-", nombre):
            resultado.setdefault(nombre, {})[propiedad] = valor
    return resultado


def reserva(z: dict[str, str]) -> int:
    return int(z["refreservation"])


def tamano(z: dict[str, str]) -> int:
    return int(z["volsize"])


# --- Apoyo: API cruda con token, sesión y creación con el núcleo ------------------------------------


@dataclass(frozen=True)
class Cred:
    userid: str
    token_id: str
    secreto: str = field(repr=False)


@contextlib.contextmanager
def usuario_con(
    privs: tuple[str, ...],
    etiqueta: str,
    *,
    ruta: str = "/",
) -> Iterator[Cred]:
    """Rol propio ``PlcT091<etiqueta>`` en ``ruta`` + token (privsep 0). Se borra al salir."""
    rol = f"PlcT091{etiqueta}"
    userid = f"plct091{etiqueta.lower()}@pve"
    lab.borrar_usuario(userid)
    lab.borrar_rol(rol)
    lab.crear_rol(privs, rol)
    try:
        lab.crear_usuario(userid, lab.nuevo_secreto(), rol, ruta)
        completo = lab.crear_token(userid, "tk", privsep=0)
        token_id, secreto = completo.rsplit("=", 1)
        yield Cred(userid, token_id, secreto)
    finally:
        lab.borrar_usuario(userid)
        lab.borrar_rol(rol)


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

    def config(self, vmid: int) -> dict[str, Any]:
        return self.datos(self.get(f"/nodes/{NODO}/qemu/{vmid}/config"))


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
        "nombre": f"plc-t91-{vmid}",
        "nodo": NODO,
        "cores": 1,
        "memoria_mib": 128,
        "discos": [Disco(storage=storage, tamano_gib=gib)],
        "redes": [InterfazRed(bridge="vmbr0")],
    }
    base.update(extra)
    return ConfiguracionVM(**base)


def subir_cirros(sesion: Any) -> RefVolumen:
    inv = descubrir(sesion)
    servicio = ServicioTransferencias(
        sesion,
        RelojReal(),
        RegistroSesion(),
        intervalo_s=0.5,
        hora_local=lambda: time.strftime("%H:%M:%S"),
    )
    r = servicio.subir(
        CIRROS_LOCAL,
        DestinoTransferencia(NODO, ALMACEN_IMPORT, Contenido.IMPORT, IMG_CIRROS),
        inv,
        al_progresar=lambda _p: None,
        cancelado=threading.Event(),
        acepta_aviso_raiz=True,
    )
    assert r.estado == EstadoTransferencia.TERMINADA, r
    return RefVolumen(IMG_CIRROS, r.volid)


def con_plantillas(sesion: Any, inv: Inventario, *vmids: int) -> Inventario:
    """Inventario con las plantillas ``vmids`` en el catálogo (lo que leería la ventana)."""
    cat = ServicioCatalogo(sesion, RelojReal())
    plantillas = []
    for v in vmids:
        det = cat.detalle_plantilla(NODO, v)
        assert det is not None and det.es_plantilla
        nombre = lab.pvesh_json("get", f"/nodes/{NODO}/qemu/{v}/config")["name"]
        plantillas.append(Plantilla(v, nombre, NODO, None, None, det))
    previo = inv.catalogo
    inv.catalogo = CatalogoServidor(
        permisos=previo.permisos if previo else None,
        listados=(),
        plantillas=tuple(plantillas),
        formatos={},
    )
    return inv


def cfg_clon_t(
    vmid: int,
    plantilla_vmid: int,
    nombre_plantilla: str,
    modo: ModoClon,
    destino: str | None = None,
) -> ConfiguracionVM:
    det = DetalleClon(
        plantilla=RefPlantilla(nombre_plantilla, plantilla_vmid, NODO),
        modo=modo,
        storage_destino=destino,
        modo_efectivo=modo,
    )
    return cfg_t(vmid, ZFS_GRUESO, origen=OrigenSO.CLONAR_PLANTILLA, detalle_origen=det)


# --- Fixtures ------------------------------------------------------------------------------------


@pytest.fixture(scope="session", autouse=True)
def _guarda_laboratorio() -> Iterator[None]:
    """Sustituye a la del conftest en este módulo: comprueba el destino pero NO destruye las MVs de
    otras baterías al terminar; la limpieza propia está en ``_limpieza_t``."""
    lab.comprobar_destino(lab.HOST, lab.PUERTO, lab.NODO)
    nombre = lab.ssh("hostname").strip()
    if nombre != lab.NODO:
        pytest.exit(f"el nodo del laboratorio es {nombre!r}, no {lab.NODO!r}: se aborta", 2)
    yield


@pytest.fixture(scope="module", autouse=True)
def _limpieza_t() -> Iterator[None]:
    """Limpieza total de lo propio al empezar y al terminar, y almacenamientos temporales."""
    limpiar_vms_t()
    borrar_imagenes_t()
    borrar_almacenes_temporales()
    crear_almacenes_temporales()
    try:
        yield
    finally:
        try:
            limpiar_vms_t()
            borrar_imagenes_t()
        finally:
            borrar_almacenes_temporales()
            for etiqueta in ("Completo", "Solo", "SinNada"):
                lab.borrar_rol(f"PlcT091{etiqueta}")
                lab.borrar_usuario(f"plct091{etiqueta.lower()}@pve")


@pytest.fixture(scope="module")
def entorno_t(tmp_path_factory: pytest.TempPathFactory) -> lab.Entorno:
    return lab.crear_entorno(tmp_path_factory.mktemp("t091"))


@pytest.fixture(scope="module")
def cred() -> Iterator[Cred]:
    """El rol ProxLaunchCreador real (14 privilegios) en ``/``: el que usa la aplicación."""
    assert len(ROL_PROXLAUNCH) == 14
    with usuario_con(ROL_PROXLAUNCH, "Completo") as c:
        yield c


@pytest.fixture(scope="module")
def sesion(entorno_t: lab.Entorno, cred: Cred) -> Iterator[Any]:
    s = abrir_sesion(entorno_t, cred)
    yield s
    entorno_t.servicio.cerrar_sesion(s)


@pytest.fixture(scope="module")
def api(cred: Cred) -> Api:
    return Api(cred)


@pytest.fixture(scope="module")
def cirros(sesion: Any) -> Iterator[RefVolumen]:
    ref = subir_cirros(sesion)
    yield ref
    borrar_imagenes_t()


@pytest.fixture
def vmids() -> Iterator[Callable[[int], int]]:
    """Registra VMIDs 9100-9119; se destruyen al terminar la prueba."""
    creados: list[int] = []

    def registrar(vmid: int) -> int:
        creados.append(_vmid_propio(vmid))
        return vmid

    yield registrar
    if creados:
        limpiar_vms_t()


# =====================================================================================================
# L-1 / L-2 / CA-T1.3.4 / CA-T6.1.2: GET /storage con el rol real
# =====================================================================================================


def test_l1_l2_get_storage_con_el_rol_real_trae_sparse_y_pool(api: Api, sesion: Any) -> None:
    crudo = {e["storage"]: e for e in api.datos(api.get("/storage"))}
    evidencia(
        "L1-get-storage-rol-14",
        almacenes=sorted(crudo),
        zfs_grueso=crudo[ZFS_GRUESO],
        zfs_sparse=crudo[ZFS_SPARSE],
        zfs_tmp=crudo[ZFS_TMP],
        local=crudo[LOCAL],
        lvmthin=crudo[LVMTHIN],
    )
    # L-1: con el rol de 14 privilegios (sin Datastore.Audit) la lista trae sparse y pool.
    assert crudo[ZFS_GRUESO]["pool"] == "labzfs/grueso"
    assert crudo[ZFS_SPARSE]["pool"] == "labzfs/sparse"
    assert str(crudo[ZFS_SPARSE]["sparse"]) in ("1", "True")
    # L-2: la forma real del campo es un entero 0/1 y el pool con subnivel conserva la barra.
    assert crudo[ZFS_GRUESO]["sparse"] in (0, "0", False)
    assert isinstance(crudo[ZFS_SPARSE]["sparse"], int)
    # lo que la app interpreta
    cfg = sesion.cliente.config_storages()
    assert cfg[ZFS_GRUESO].sparse is False and cfg[ZFS_GRUESO].pool == "labzfs/grueso"
    assert cfg[ZFS_SPARSE].sparse is True and cfg[ZFS_SPARSE].pool == "labzfs/sparse"


def test_l2_sparse_ausente_en_un_zfspool_sin_la_clave_se_lee_como_falso(
    api: Api, sesion: Any
) -> None:
    crudo = {e["storage"]: e for e in api.datos(api.get("/storage"))}
    ausente = "sparse" not in crudo[ZFS_TMP]
    evidencia("L2-sparse-ausente", clave_presente=not ausente, entrada=crudo[ZFS_TMP])
    cfg = sesion.cliente.config_storages()
    assert cfg[ZFS_TMP].sparse is False  # S-T2: ausente (lectura correcta) = 0
    assert cfg[ZFS_TMP].pool == POOL_TMP
    assert ausente, (
        "pvesm add escribió sparse explícitamente: S-T2 se confirma con el valor, no con la ausencia"
    )


def test_l1_dir_sin_preallocation_explicito_la_app_asume_el_valor_por_defecto(
    api: Api, sesion: Any
) -> None:
    crudo = {e["storage"]: e for e in api.datos(api.get("/storage"))}
    evidencia(
        "L1-preallocation-crudo",
        local=crudo[LOCAL].get("preallocation"),
        full=crudo[DIR_FULL].get("preallocation"),
        off=crudo[DIR_OFF].get("preallocation"),
        meta=crudo[DIR_META].get("preallocation"),
    )
    assert crudo[DIR_FULL]["preallocation"] == "full" and crudo[DIR_OFF]["preallocation"] == "off"
    cfg = sesion.cliente.config_storages()
    assert cfg[DIR_FULL].preallocation == "full" and cfg[DIR_OFF].preallocation == "off"
    assert cfg[DIR_META].preallocation == "metadata" and cfg[LOCAL].preallocation == "metadata"
    assert cfg[LVMTHIN].sparse is None and cfg[LVMTHIN].preallocation is None


def test_ca_t1_3_4_get_storage_unitario_exige_datastore_allocate_y_no_se_usa(
    api: Api,
) -> None:
    r = api.get(f"/storage/{ZFS_GRUESO}")
    evidencia("S-T1-get-storage-id", estado=r.status_code, cuerpo=r.text[:160])
    assert r.status_code == 403 and "Datastore.Allocate" in r.text  # S-T1: más que el rol


def test_inventario_de_la_app_lleva_sparse_y_pool_en_el_nodo(sesion: Any) -> None:
    inv = descubrir(sesion)
    por_id = {s.id: s for s in inv.storages[NODO]}
    evidencia(
        "inventario-sparse",
        **{i: (por_id[i].sparse, por_id[i].pool) for i in (ZFS_GRUESO, ZFS_SPARSE, ZFS_TMP)},
    )
    assert inv.error_config_storages is None
    assert (por_id[ZFS_GRUESO].sparse, por_id[ZFS_GRUESO].es_thin) == (False, False)
    assert (por_id[ZFS_SPARSE].sparse, por_id[ZFS_SPARSE].es_thin) == (True, True)
    assert por_id[LVMTHIN].es_thin is True and por_id[LOCAL].es_thin is False


def test_ca_t1_3_2_y_t6_1_2_sin_permisos_sobre_el_almacen_la_app_sigue_funcionando(
    entorno_t: lab.Entorno,
) -> None:
    """Un usuario con AllocateSpace solo en ``/storage/lab-zfs``: ``GET /storage`` y el listado del
    nodo traen solo ese almacén (el filtro es el mismo), así que ningún ZFS visible queda «sin leer»;
    y sin ningún permiso de almacén la lista está vacía y el descubrimiento no rompe."""
    with usuario_con(
        ("Datastore.AllocateSpace", "Sys.Audit", "VM.Audit"), "Solo", ruta=f"/storage/{ZFS_GRUESO}"
    ) as c:
        s = abrir_sesion(entorno_t, c)
        try:
            inv = descubrir(s)
            visibles = sorted(x.id for x in inv.storages.get(NODO, ()))
            evidencia(
                "CA-T1.3.2-visibles",
                visibles=visibles,
                sparse=[(x.id, x.sparse) for x in inv.storages.get(NODO, ())],
                error=str(inv.error_config_storages),
            )
            assert visibles == [ZFS_GRUESO]
            assert inv.storages[NODO][0].sparse is False
        finally:
            entorno_t.servicio.cerrar_sesion(s)
    with usuario_con(("VM.Audit", "Sys.Audit"), "SinNada") as c:
        s = abrir_sesion(entorno_t, c)
        try:
            inv = descubrir(s)
            evidencia("CA-T6.1.2-sin-almacenes", almacenes=len(inv.storages.get(NODO, ())))
            assert inv.storages.get(NODO, ()) == ()
        finally:
            entorno_t.servicio.cerrar_sesion(s)


def test_ca_t1_3_1_si_get_storage_da_403_la_conexion_sigue_y_sparse_es_none(
    entorno_t: lab.Entorno, sesion: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """403 REAL: el servidor no deniega ``GET /storage`` al rol, así que se inyecta el 403 que
    daría el transporte real (traducido por el cliente) y se comprueba el descubrimiento real."""

    def deniega(self: Any) -> Any:
        raise ErrorProxLaunch(
            CodigoError.PERMISO_INSUFICIENTE, {"privilegio": "Datastore.Audit", "ruta": "/storage"}
        )

    monkeypatch.setattr(type(sesion.cliente), "config_storages", deniega)
    inv = descubrir(sesion)
    assert inv.error_config_storages is not None
    assert all(s.sparse is None for s in inv.storages[NODO])
    assert len(inv.storages[NODO]) >= 5


# =====================================================================================================
# L-3 / L-8: disco nuevo, EFI, TPM y cloud-init en cada ZFS
# =====================================================================================================


def crear_uefi_cloudinit(
    sesion: Any, vmid: int, storage: str
) -> tuple[ConfiguracionVM, Inventario]:
    """MV vacía con UEFI (la app solo crea ``tpmstate0`` con ISO o importación: ver más abajo) y,
    por el administrador, una unidad cloud-init (la app la crea solo en clones de plantillas)."""
    inv = descubrir(sesion)
    cfg = cfg_t(vmid, storage, 2, firmware=Firmware.OVMF)
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS), res
    lab.ssh(f"sudo qm set {vmid} --ide2 {storage}:cloudinit", timeout=120)  # la app no lo crea
    return cfg, inv


@pytest.mark.parametrize(
    ("storage", "reserva_esperada"),
    [(ZFS_GRUESO, True), (ZFS_SPARSE, False), (ZFS_TMP, True)],
    ids=["sin-sparse", "con-sparse", "sparse-ausente"],
)
def test_l3_l8_disco_efi_y_cloudinit_reservan_o_no_segun_sparse(
    sesion: Any, api: Api, vmids, storage: str, reserva_esperada: bool
) -> None:
    vmid = vmids({ZFS_GRUESO: 9100, ZFS_SPARSE: 9101, ZFS_TMP: 9102}[storage])
    cfg, inv = crear_uefi_cloudinit(sesion, vmid, storage)
    conf = api.config(vmid)
    claves = {k: v for k, v in conf.items() if k in ("scsi0", "efidisk0", "tpmstate0", "ide2")}
    assert "tpmstate0" not in claves  # disco vacío: sin TPM (solo ISO/importación)
    z = zvols(vmid)
    evidencia(
        f"L3-{storage}",
        config=claves,
        zvols={n.split("/")[-1]: (reserva(p), tamano(p)) for n, p in z.items()},
    )
    # L-8: forma de la config real (RF-T4.2): <storage>:vm-<id>-disk-<n> y vm-<id>-cloudinit
    assert re.fullmatch(rf"{storage}:vm-{vmid}-disk-\d+,.*", claves["scsi0"])
    assert re.fullmatch(rf"{storage}:vm-{vmid}-disk-\d+,.*", claves["efidisk0"])
    assert re.fullmatch(rf"{storage}:vm-{vmid}-cloudinit,media=cdrom.*", claves["ide2"])
    assert len(z) == 3  # scsi0, efidisk0 y la unidad cloud-init
    # L-3: con sparse 0 todo zvol reserva AL MENOS su tamaño (refreservation = volsize + sobrecarga
    # de ZFS: no es igual al byte, CL-T3); con sparse 1 ninguno reserva nada
    for nombre, props in z.items():
        if reserva_esperada:
            assert reserva(props) >= tamano(props) > 0, nombre
        else:
            assert reserva(props) == 0, nombre
    # la clasificación de la app coincide con lo medido (para los discos que la app crea)
    previstos = ocupacion_vm(cfg, inv)
    assert [d.clave for d in previstos] == ["scsi0", "efidisk0"]
    esperado = Ocupacion.RESERVA_TOTAL if reserva_esperada else Ocupacion.THIN
    assert {d.ocupacion for d in previstos} == {esperado}
    # el aviso V-T01 solo en los de sparse falso
    avisos = avisos_sparse([(NODO, previstos)], inv)
    assert bool(avisos) is reserva_esperada
    if avisos:
        assert avisos[0].codigo == "V-T01" and avisos[0].discos == 2
        assert avisos[0].orden == f"pvesm set {storage} --sparse 1"


# =====================================================================================================
# L-4: importación (import-from) a cada ZFS, con TPM
# =====================================================================================================


def cfg_importar_t(vmid: int, storage: str, ref: RefVolumen, gib: int = 2) -> ConfiguracionVM:
    return cfg_t(
        vmid,
        storage,
        gib,
        firmware=Firmware.OVMF,
        tpm=True,
        origen=OrigenSO.IMPORTAR_DISCO,
        tipo_so=TipoSO.LINUX,
        detalle_origen=DetalleImportacion(imagen=ref, ampliar_a_gib=gib),
    )


@pytest.mark.parametrize(
    ("storage", "reserva_esperada"),
    [(ZFS_GRUESO, True), (ZFS_SPARSE, False)],
    ids=["sin-sparse", "con-sparse"],
)
def test_l4_import_from_a_zfs_hereda_el_comportamiento_del_almacen_y_tpm_va_al_efi(
    sesion: Any, api: Api, cirros: RefVolumen, vmids, storage: str, reserva_esperada: bool
) -> None:
    vmid = vmids(9103 if storage == ZFS_GRUESO else 9104)
    inv = descubrir(sesion)
    cfg = cfg_importar_t(vmid, storage, cirros)
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS), res
    conf = api.config(vmid)
    claves = {k: v for k, v in conf.items() if k in ("scsi0", "efidisk0", "tpmstate0")}
    z = zvols(vmid)
    evidencia(
        f"L4-{storage}",
        config=claves,
        zvols={n.split("/")[-1]: (reserva(p), tamano(p)) for n, p in z.items()},
    )
    assert set(claves) == {"scsi0", "efidisk0", "tpmstate0"}
    assert len(z) == 3
    for nombre, props in z.items():
        if reserva_esperada:
            assert reserva(props) >= tamano(props) > 0, nombre
        else:
            assert reserva(props) == 0, nombre
    previstos = ocupacion_vm(cfg, inv)
    assert [d.clave for d in previstos] == ["importado[0]", "efidisk0", "tpmstate0"]
    esperado = Ocupacion.RESERVA_TOTAL if reserva_esperada else Ocupacion.THIN
    assert {d.ocupacion for d in previstos} == {esperado}
    assert previstos[0].tamano_gib == 2
    # RF-T4.2: las órdenes salen de la config real y cubren TODOS los zvols de la MV
    reservas = leer_reservas(sesion.cliente, cfg, inv)
    if reserva_esperada:
        objetivos = {o.split()[-1].split("/", 1)[1] for r in reservas for o in r.ordenes}
        assert objetivos == {n.split("labzfs/")[1] for n in z}
    else:
        assert reservas == ()


# =====================================================================================================
# L-5 / L-6: clon completo y enlazado
# =====================================================================================================


def crear_plantilla(vmid: int, storage: str, nombre: str) -> None:
    lab.ssh(
        f"sudo qm create {_vmid_propio(vmid)} --name {nombre} --memory 128 --cores 1 "
        f"--scsi0 {storage}:1 --net0 virtio,bridge=vmbr0 && sudo qm template {vmid}",
        timeout=180,
    )


def clonar_con_app(
    sesion: Any,
    vmid: int,
    plantilla: int,
    nombre: str,
    modo: ModoClon,
    destino: str | None = None,
) -> tuple[ConfiguracionVM, Inventario]:
    inv = con_plantillas(sesion, descubrir(sesion), plantilla)
    cfg = cfg_clon_t(vmid, plantilla, nombre, modo, destino)
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS), res
    return cfg, inv


def medir(vmid: int) -> dict[str, tuple[int, int, str]]:
    return {
        n.split("/")[-1]: (reserva(p), tamano(p), p.get("origin", "-"))
        for n, p in zvols(vmid).items()
    }


@pytest.mark.parametrize(
    ("destino", "reserva_esperada"),
    [(ZFS_GRUESO, True), (ZFS_SPARSE, False)],
    ids=["a-zfs-sin-sparse", "a-zfs-con-sparse"],
)
def test_l5_clon_completo_desde_lvmthin_a_zfs_sigue_al_almacen_destino(
    sesion: Any, vmids, destino: str, reserva_esperada: bool
) -> None:
    vmids(9105)
    crear_plantilla(9105, LVMTHIN, "plc-t91-pl-lvm")
    vmid = vmids(9106)
    cfg, inv = clonar_con_app(sesion, vmid, 9105, "plc-t91-pl-lvm", ModoClon.COMPLETO, destino)
    medidas = medir(vmid)
    evidencia(f"L5-completo-a-{destino}", zvols=medidas)
    assert medidas, "el clon completo debería crear al menos un zvol en el destino"
    for nombre, (res, tam, _origen) in medidas.items():
        assert (res >= tam > 0) if reserva_esperada else res == 0, nombre
    previstos = ocupacion_vm(cfg, inv)
    esperado = Ocupacion.RESERVA_TOTAL if reserva_esperada else Ocupacion.THIN
    assert [(d.storage, d.ocupacion, d.enlazado) for d in previstos] == [(destino, esperado, False)]
    assert bool(avisos_sparse([(NODO, previstos)], inv)) is reserva_esperada


def test_l5_clon_completo_a_un_almacen_distinto_del_de_la_plantilla_usa_el_del_destino(
    sesion: Any, vmids
) -> None:
    """Plantilla en ``lab-zfs`` (reserva), copia completa a ``lab-zfs-sparse``: la ocupación sigue
    al destino (CA-T3.2.4), no al origen; y al revés."""
    vmids(9108)
    crear_plantilla(9108, ZFS_GRUESO, "plc-t91-pl-zfs")
    plantilla_reserva = medir(9108)
    evidencia("L5-plantilla-en-zfs-grueso", zvols=plantilla_reserva)
    a_sparse = vmids(9110)
    cfg, inv = clonar_con_app(
        sesion, a_sparse, 9108, "plc-t91-pl-zfs", ModoClon.COMPLETO, ZFS_SPARSE
    )
    medidas = medir(a_sparse)
    evidencia("L5-completo-zfs-grueso-a-zfs-sparse", zvols=medidas)
    assert medidas and all(res == 0 for res, _t, _o in medidas.values())
    assert [(d.storage, d.ocupacion) for d in ocupacion_vm(cfg, inv)] == [
        (ZFS_SPARSE, Ocupacion.THIN)
    ]
    mismo = vmids(9111)
    cfg2, inv2 = clonar_con_app(sesion, mismo, 9108, "plc-t91-pl-zfs", ModoClon.COMPLETO, None)
    medidas2 = medir(mismo)
    evidencia("L5-completo-zfs-grueso-al-mismo", zvols=medidas2)
    assert medidas2 and all(res >= t > 0 for res, t, _o in medidas2.values())
    assert [(d.storage, d.ocupacion) for d in ocupacion_vm(cfg2, inv2)] == [
        (ZFS_GRUESO, Ocupacion.RESERVA_TOTAL)
    ]


def test_l6_clon_enlazado_en_zfs_reserva_o_no_y_la_orden_de_refreservation_funciona(
    sesion: Any, vmids
) -> None:
    vmids(9108)
    crear_plantilla(9108, ZFS_GRUESO, "plc-t91-pl-zfs")
    vmid = vmids(9109)
    cfg, inv = clonar_con_app(sesion, vmid, 9108, "plc-t91-pl-zfs", ModoClon.ENLAZADO)
    conf = lab.pvesh_json("get", f"/nodes/{NODO}/qemu/{vmid}/config")
    medidas = medir(vmid)
    evidencia("L6-enlazado-en-zfs-grueso", scsi0=conf.get("scsi0"), zvols=medidas)
    assert re.fullmatch(rf"{ZFS_GRUESO}:base-9108-disk-\d+/vm-{vmid}-disk-\d+(,.*)?", conf["scsi0"])
    ((nombre, (res, tam, origen)),) = medidas.items()
    assert origen != "-" and "base-9108" in origen  # es un clon de ZFS de la base
    assert res == 0 < tam  # L-6: el clon enlazado NO hereda la reserva de la base (CL-T6)
    previstos = ocupacion_vm(cfg, inv)
    assert [(d.enlazado, d.storage) for d in previstos] == [(True, ZFS_GRUESO)]
    assert avisos_sparse([(NODO, previstos)], inv) == []  # enlazado puro: sin V-T01 (CA-T2.5.4)
    # REG-T-2: como no reserva, el informe no lo lista (ni bloque, ni orden, ni pvesm set)
    assert leer_reservas(sesion.cliente, cfg, inv) == ()
    evidencia("L6-reserva-del-clon-enlazado", refreservation=res, volsize=tam)


def test_l6_informe_de_un_clon_enlazado_puro_no_anuncia_discos_que_reservan(
    sesion: Any, vmids
) -> None:
    vmids(9108)
    crear_plantilla(9108, ZFS_GRUESO, "plc-t91-pl-zfs")
    vmid = vmids(9109)
    cfg, inv = clonar_con_app(sesion, vmid, 9108, "plc-t91-pl-zfs", ModoClon.ENLAZADO)
    reservas = leer_reservas(sesion.cliente, cfg, inv)
    evidencia("REG-T-2-reservas-del-enlazado", reservas=reservas)
    assert reservas == ()


# =====================================================================================================
# CA-T4.1.5 / L-7: la aplicación de extremo a extremo (motor de lote) y las órdenes del informe
# =====================================================================================================

META = MetadatosInforme("lab", "9.3.1", False, None, "2026-12-07T10:00:00+00:00")


def defn_lote(vmid_inicial: int, storage: str, cantidad: int = 2, gib: int = 1) -> DefinicionLote:
    plantilla = cfg_t(vmid_inicial, storage, gib, firmware=Firmware.OVMF)
    return DefinicionLote(
        plantilla=plantilla,
        cantidad=cantidad,
        patron=PatronNombres(prefijo="plc-t91"),
        vmid_inicial=vmid_inicial,
    )


def ejecutar_lote(sesion: Any, plan: Plan, inv: Inventario, maximo_s: float = 600.0) -> Libro:
    """Ejecuta el plan con el motor real en un hilo; si el lote se pausa, lo cancela."""
    control = ControlLote()
    resultado: dict[str, Libro] = {}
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


def planificar_lote(sesion: Any, defn: DefinicionLote) -> tuple[Plan, Inventario]:
    inv = descubrir(sesion)
    return Planificador(sesion, RelojReal()).planificar(defn, inv), inv


def reglas_de(plan: Plan, regla: str) -> list[Any]:
    return [p for p in plan.problemas if p.regla == regla]


def ejecutar_orden_del_informe(orden: str) -> None:
    """Como lo haría el administrador: la orden tal cual, como root en el nodo del laboratorio."""
    assert re.fullmatch(r"(zfs set refreservation=none|pvesm set) [A-Za-z0-9_./ -]+", orden), orden
    lab.ssh(f"sudo {orden}")


def test_ca_t4_1_5_lote_en_zfs_sin_sparse_v_t01_informe_y_ordenes_dejan_todo_en_none(
    sesion: Any, vmids
) -> None:
    for v in (9112, 9113):
        vmids(v)
    plan, inv = planificar_lote(sesion, defn_lote(9112, ZFS_TMP))
    (v_t01,) = reglas_de(plan, "V-T01")
    evidencia("CA-T2.5.1-real", params=v_t01.params, bloqueado=plan.bloqueado)
    assert v_t01.severidad == Severidad.AVISO_CONFIRMABLE
    assert v_t01.params["storage"] == ZFS_TMP and v_t01.params["discos"] == "4"  # 2 × (disco + EFI)
    assert v_t01.params["orden"] == f"pvesm set {ZFS_TMP} --sparse 1"
    assert plan.requiere_confirmacion_sparse and not plan.bloqueado
    assert [p for p in plan.problemas if p.regla in ("V-L09", "V-L10")] == []

    libro = ejecutar_lote(sesion, plan, inv)
    estados = {e.elemento.vmid: e.estado for e in libro.instantanea()}
    assert set(estados.values()) <= {EstadoMV.OK, EstadoMV.CON_AVISOS}, estados
    reservas = libro.reservas()
    ordenes = [o for r in reservas for o in r.ordenes]
    evidencia("CA-T4.1.1-real", ordenes=ordenes)
    assert len(ordenes) == 4 and not any(r.error_config or r.volumenes_sin_pool for r in reservas)
    assert all(
        re.fullmatch(rf"zfs set refreservation=none {POOL_TMP}/vm-911[23]-disk-\d", o)
        for o in ordenes
    )

    # antes de las órdenes: todos los zvols reservan
    zv = {n: p for v in (9112, 9113) for n, p in zvols(v).items()}
    assert len(zv) == 4 and all(reserva(p) >= tamano(p) > 0 for p in zv.values())

    # informe: las órdenes van en el texto y NO en el CSV
    informe = construir_informe(plan, libro, META, reloj=RelojReal())
    texto = il.texto_informe(informe)
    for o in ordenes:
        assert o in texto
    assert f"pvesm set {ZFS_TMP} --sparse 1" in texto
    plano_csv = "\n".join(",".join(str(c) for c in f) for f in il.filas_informe_csv(informe))
    assert "zfs set" not in plano_csv and "pvesm" not in plano_csv

    # CA-T4.1.5: ejecutadas a mano, cada disco listado queda en none y no queda ningún zvol sin cubrir
    for o in ordenes:
        ejecutar_orden_del_informe(o)
    despues = {n: p for v in (9112, 9113) for n, p in zvols(v).items()}
    evidencia("CA-T4.1.5-despues", zvols={n.split("/")[-1]: reserva(p) for n, p in despues.items()})
    assert set(despues) == set(zv)
    assert all(reserva(p) == 0 for p in despues.values())
    cubiertos = {o.split()[-1] for o in ordenes}
    assert cubiertos == set(despues), "algún zvol de la MV no está cubierto por las órdenes"


def test_l7_pvesm_set_sparse_hace_que_las_creaciones_siguientes_sean_thin(
    sesion: Any, vmids
) -> None:
    """La orden del aviso (``pvesm set <id> --sparse 1``) sobre el almacenamiento TEMPORAL: la app la
    recoge al releer el inventario (RF-T1.2), el plan ya no avisa y el disco nuevo no reserva."""
    vmids(9114)
    inv0 = descubrir(sesion)
    assert next(s for s in inv0.storages[NODO] if s.id == ZFS_TMP).sparse is False
    ejecutar_orden_del_informe(f"pvesm set {ZFS_TMP} --sparse 1")
    plan, inv = planificar_lote(sesion, defn_lote(9114, ZFS_TMP, cantidad=1))
    assert next(s for s in inv.storages[NODO] if s.id == ZFS_TMP).sparse is True
    assert reglas_de(plan, "V-T01") == [] and not plan.requiere_confirmacion_sparse
    libro = ejecutar_lote(sesion, plan, inv)
    assert libro.reservas() == ()
    z = zvols(9114)
    assert len(z) == 2 and all(reserva(p) == 0 for p in z.values())
    lab.ssh(f"sudo pvesm set {ZFS_TMP} --sparse 0")  # deja el temporal como estaba


def test_ca_t4_1_2_lote_en_zfs_con_sparse_sin_aviso_ni_ordenes(sesion: Any, vmids) -> None:
    for v in (9112, 9113):
        vmids(v)
    plan, inv = planificar_lote(sesion, defn_lote(9112, ZFS_SPARSE))
    assert reglas_de(plan, "V-T01") == [] and reglas_de(plan, "V-T02") == []
    assert not plan.requiere_confirmacion_sparse
    libro = ejecutar_lote(sesion, plan, inv)
    assert libro.reservas() == ()
    informe = construir_informe(plan, libro, META, reloj=RelojReal())
    texto = il.texto_informe(informe)
    assert "Discos que reservan todo su tamaño" not in texto and "refreservation" not in texto
    z = {n: p for v in (9112, 9113) for n, p in zvols(v).items()}
    assert len(z) == 4 and all(reserva(p) == 0 for p in z.values())


def test_ca_t4_7_1_creacion_individual_las_ordenes_salen_de_la_config_real(
    sesion: Any, vmids
) -> None:
    vmid = vmids(9116)
    inv = descubrir(sesion)
    cfg = cfg_t(vmid, ZFS_GRUESO, 1, firmware=Firmware.OVMF)
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS)
    (r,) = leer_reservas(sesion.cliente, cfg, inv)
    evidencia("CA-T4.7.1-individual", ordenes=r.ordenes, remoto=r.remoto)
    assert r.storage == ZFS_GRUESO and r.remoto is None and len(r.ordenes) == 2
    antes = zvols(vmid)
    assert all(reserva(p) >= tamano(p) > 0 for p in antes.values())
    for o in r.ordenes:
        ejecutar_orden_del_informe(o)
    assert {o.split()[-1] for o in r.ordenes} == set(antes)
    assert all(reserva(p) == 0 for p in zvols(vmid).values())


def test_ca_t6_4_1_la_aplicacion_no_lee_la_config_de_mvs_ajenas_al_libro(
    sesion: Any, vmids
) -> None:
    """Una MV preexistente en el mismo ZFS sin sparse no se toca ni se lista en el informe."""
    ajena = vmids(9117)
    lab.ssh(f"sudo qm create {ajena} --name plc-t91-ajena --memory 128 --scsi0 {ZFS_GRUESO}:1")
    antes = zvols(ajena)
    vmids(9112)
    plan, inv = planificar_lote(sesion, defn_lote(9112, ZFS_GRUESO, cantidad=1))
    libro = ejecutar_lote(sesion, plan, inv)
    assert {r.vmid for r in libro.reservas()} == {9112}
    assert zvols(ajena) == antes and all(reserva(p) > 0 for p in antes.values())  # intacta


# =====================================================================================================
# Espacio con datos reales: V-L09 (grueso) y V-L10 (thin)
# =====================================================================================================


def test_ca_t2_4_1_y_t2_4_2_espacio_real_zfs_sin_sparse_bloquea_y_con_sparse_confirma(
    sesion: Any,
) -> None:
    inv = descubrir(sesion)
    libre_g = next(s for s in inv.storages[NODO] if s.id == ZFS_GRUESO).libre_gib
    libre_s = next(s for s in inv.storages[NODO] if s.id == ZFS_SPARSE).libre_gib
    evidencia("espacio-real", libre_zfs_grueso=libre_g, libre_zfs_sparse=libre_s)
    pedido = int(max(libre_g, libre_s)) + 5  # no cabe, pero ≤ 3× lo libre
    assert pedido <= 3 * min(libre_g, libre_s)
    plan_g, _ = planificar_lote(sesion, defn_lote(9112, ZFS_GRUESO, cantidad=1, gib=pedido))
    plan_s, _ = planificar_lote(sesion, defn_lote(9112, ZFS_SPARSE, cantidad=1, gib=pedido))
    assert [p.severidad for p in reglas_de(plan_g, "V-L09")] == [Severidad.ERROR]
    assert reglas_de(plan_g, "V-L10") == [] and plan_g.bloqueado
    assert reglas_de(plan_s, "V-L09") == []
    assert [p.severidad for p in reglas_de(plan_s, "V-L10")] == [Severidad.AVISO_CONFIRMABLE]
    assert reglas_de(plan_s, "V-T01") == [] and not plan_s.bloqueado
    assert PoliticaThin  # la política por defecto es la del lote de la app


def test_ca_t2_4_6_validacion_individual_real_zfs_sin_sparse_da_v14_error(sesion: Any) -> None:
    from proxlaunch.nucleo.validacion import Severidad as SevM1
    from proxlaunch.nucleo.validacion import validar_vm

    inv = descubrir(sesion)
    libre = next(s for s in inv.storages[NODO] if s.id == ZFS_GRUESO).libre_gib
    cfg = cfg_t(9119, ZFS_GRUESO, int(libre) + 5)
    problemas = validar_vm(cfg, inv, sesion.capacidades)
    codigos = {(p.codigo, p.severidad) for p in problemas}
    assert ("V-14", SevM1.ERROR) in codigos
    assert not any(p.codigo == "V-14.thin" for p in problemas)
    cfg_s = cfg_t(9119, ZFS_SPARSE, int(libre) + 5)
    assert any(p.codigo == "V-14.thin" for p in validar_vm(cfg_s, inv, sesion.capacidades))


# =====================================================================================================
# L-9: directorios con qcow2 y raw según preallocation (creación e importación)
# =====================================================================================================


def asignado(ruta_glob: str) -> tuple[int, int]:
    """``(tamaño aparente, bytes realmente asignados)`` del archivo que casa con ``ruta_glob``."""
    salida = lab.ssh(f"sudo stat -c '%s %b %B' {ruta_glob}").split()
    aparente, bloques, tam_bloque = (int(x) for x in salida[:3])
    return aparente, bloques * tam_bloque


def archivo_de(almacen: str, vmid: int, clave: str, ext: str) -> str:
    n = {"scsi0": 0, "scsi1": 1}[clave]
    return f"/var/lib/{almacen}/images/{vmid}/vm-{vmid}-disk-{n}.{ext}"


@pytest.mark.parametrize(
    ("almacen", "prealloc"),
    [(DIR_FULL, "full"), (DIR_OFF, "off"), (DIR_META, "metadata")],
    ids=["full", "off", "metadata-por-defecto"],
)
def test_l9_dir_con_qcow2_y_raw_la_clasificacion_coincide_con_lo_asignado(
    sesion: Any, vmids, almacen: str, prealloc: str
) -> None:
    vmid = vmids({DIR_FULL: 9117, DIR_OFF: 9118, DIR_META: 9119}[almacen])
    inv = descubrir(sesion)
    cfg = cfg_t(vmid, almacen, 1)
    cfg.discos = [
        Disco(almacen, 1, formato=FormatoDisco.QCOW2),
        Disco(almacen, 1, formato=FormatoDisco.RAW),
    ]
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS), res
    q_ap, q_as = asignado(archivo_de(almacen, vmid, "scsi0", "qcow2"))
    r_ap, r_as = asignado(archivo_de(almacen, vmid, "scsi1", "raw"))
    previsto = {d.clave: d.ocupacion for d in ocupacion_vm(cfg, inv)}
    evidencia(
        f"L9-{prealloc}",
        qcow2_aparente=q_ap,
        qcow2_asignado=q_as,
        raw_aparente=r_ap,
        raw_asignado=r_as,
        previsto={k: str(v) for k, v in previsto.items()},
    )
    gib, mib = 1024**3, 1024**2
    if prealloc == "full":
        assert q_as >= 0.95 * gib and r_as >= 0.95 * gib
        assert set(previsto.values()) == {Ocupacion.RESERVA_TOTAL}
    else:
        assert q_as < 64 * mib  # qcow2: archivo disperso (solo metadatos)
        assert r_as < 64 * mib  # raw: archivo disperso en este sistema de archivos
        assert previsto == {"scsi0": Ocupacion.THIN, "scsi1": Ocupacion.DEPENDE}
    assert q_ap < 2 * gib and r_ap == gib  # el raw ocupa el tamaño aparente completo


@pytest.mark.parametrize(
    ("almacen", "prealloc"), [(DIR_FULL, "full"), (DIR_OFF, "off")], ids=["full", "off"]
)
def test_l9_importar_a_dir_en_raw_evidencia_si_queda_disperso_o_se_expande(
    sesion: Any, api: Api, cirros: RefVolumen, vmids, almacen: str, prealloc: str
) -> None:
    vmid = vmids(9117 if prealloc == "full" else 9118)
    inv = descubrir(sesion)
    cfg = cfg_importar_t(vmid, almacen, cirros, gib=1)
    cfg.discos = [Disco(almacen, 1, formato=FormatoDisco.RAW)]
    cfg.firmware, cfg.tpm = Firmware.SEABIOS, False
    # sin ``ampliar_a_gib``: el disco queda con el tamaño virtual de la imagen (CirrOS, 112 MiB)
    cfg.detalle_origen = DetalleImportacion(imagen=cirros, tamano_virtual_bytes=117440512)
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS), res
    ap, asig = asignado(archivo_de(almacen, vmid, "scsi0", "raw"))
    (disco,) = ocupacion_vm(cfg, inv)
    assert ap == 117440512 and disco.tamano_gib == pytest.approx(0.109375)
    evidencia(
        f"L9-importar-raw-{prealloc}",
        aparente=ap,
        asignado=asig,
        previsto=str(disco.ocupacion),
        scsi0=api.config(vmid)["scsi0"],
        desenlace=str(res.desenlace),
        avisos=res.avisos,
    )
    if prealloc == "full":
        assert asig >= 0.95 * ap and disco.ocupacion == Ocupacion.RESERVA_TOTAL
    else:
        # la imagen real ocupa ~20 MiB: el raw importado queda disperso; la app dice «depende»
        assert asig < 0.5 * ap and disco.ocupacion == Ocupacion.DEPENDE


# =====================================================================================================
# L-11: lvmthin
# =====================================================================================================


def test_l11_lvmthin_el_volumen_nuevo_es_thin_y_la_app_lo_clasifica_thin(
    sesion: Any, vmids
) -> None:
    vmid = vmids(9119)
    inv = descubrir(sesion)
    cfg = cfg_t(vmid, LVMTHIN, 1)
    res = crear_con_app(sesion, cfg, inv)
    assert res.desenlace in (Desenlace.OK, Desenlace.CON_AVISOS)
    lv = lab.ssh(
        f"sudo lvs --noheadings --units b --nosuffix -o lv_name,pool_lv,lv_size,data_percent "
        f"labvg/vm-{vmid}-disk-0"
    ).split()
    evidencia("L11-lvs", lv=lv)
    assert lv[1] == "lab"  # pertenece al pool thin «lab»
    assert int(lv[2]) == 1024**3 and float(lv[3]) < 5  # tamaño virtual 1 GiB, casi nada asignado
    (d,) = ocupacion_vm(cfg, inv)
    assert d.ocupacion == Ocupacion.THIN
    assert avisos_sparse([(NODO, [d])], inv) == []


# =====================================================================================================
# El cuerpo de creación no cambia (RF-T1.4) y el rol sigue siendo el de 14 (RF-T6.1)
# =====================================================================================================


def test_ca_t1_4_1_t6_1_1_la_creacion_real_no_envia_nada_de_sparse_ni_pool(sesion: Any) -> None:
    from proxlaunch.nucleo.constructor_peticion import construir_parametros

    inv = descubrir(sesion)
    cfg = cfg_t(9119, ZFS_GRUESO, 1, firmware=Firmware.OVMF)
    inv2 = descubrir(sesion)
    for s in inv2.storages[NODO]:  # con y sin la lectura de GET /storage el cuerpo es el mismo
        object.__setattr__(s, "sparse", None)
        object.__setattr__(s, "pool", None)
    assert construir_parametros(cfg, inv, (9, 3)) == construir_parametros(cfg, inv2, (9, 3))
    assert not any(
        "sparse" in v or "refreservation" in v
        for v in construir_parametros(cfg, inv, (9, 3)).values()
    )
    assert len(ROL_PROXLAUNCH) == 14 and "Datastore.Audit" not in ROL_PROXLAUNCH


# =====================================================================================================
# Limpieza: el laboratorio queda como estaba
# =====================================================================================================


def test_zz_el_laboratorio_queda_limpio_de_mvs_y_volumenes_propios() -> None:
    limpiar_vms_t()
    assert vmids_propios() == []
    restos = lab.ssh(
        "sudo zfs list -H -o name -t volume -r labzfs 2>/dev/null | grep -E '/(vm|base)-91[01][0-9]-' || true",
        comprobar=False,
    ).strip()
    assert restos == ""
