"""Comprobaciones pendientes del grupo 1 de la 0.10.0 contra el laboratorio real (PVE 9.3.1).

Solo con ``PROXLAUNCH_LAB=1`` y solo contra el laboratorio local (127.0.0.1:8006, ``pve-lab``).
VMIDs 9080-9089 y nombres ``g1-``/``g1`` únicamente; cada prueba borra lo que crea, también si
falla. No se aplica SDN, no se tocan ``/cluster/options`` ni certificados ni servicios.

LAB-11 (token caducado) ya lo cubre ``test_lab_0_9_3.py`` y no se repite aquí.

Las líneas ``EVIDENCIA[...]`` (visibles con ``-s``) recogen lo observado en el servidor.
"""

# ruff: noqa: E501
# (cadenas largas de EVIDENCIA y de órdenes del laboratorio)
from __future__ import annotations

import contextlib
import json
import re
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import requests

from proxlaunch.interfaz.textos import texto_error
from proxlaunch.interfaz.textos_c import texto_sin_vnets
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
from proxlaunch.nucleo.api.autenticacion import DesafioTFA, TipoTFA
from proxlaunch.nucleo.api.traductor_errores import traducir_http
from proxlaunch.nucleo.capacidades import capacidades_para
from proxlaunch.nucleo.cloudinit.disponibilidad import OpcionB, estado_permisos_cloudinit
from proxlaunch.nucleo.firewall.modelos import RE_GRUPO
from proxlaunch.nucleo.hardware_cluster.modelos import TipoMapeo
from proxlaunch.nucleo.modelos.catalogo import Contenido
from proxlaunch.nucleo.modelos.conexion import CredencialContrasena, CredencialToken, MetodoAuth
from proxlaunch.nucleo.modelos.origen import DetalleIso, RefVolumen, TipoSO
from proxlaunch.nucleo.modelos.tarea import Desenlace
from proxlaunch.nucleo.modelos.vm import (
    ConfiguracionVM,
    Disco,
    Firmware,
    InterfazRed,
    OrigenSO,
)
from proxlaunch.nucleo.origen.capacidades_origen import Disponibilidad
from proxlaunch.nucleo.origen.permisos import ROL_PROXLAUNCH, estado_cpu_personalizada, estado_mapeo
from proxlaunch.nucleo.reloj import RelojReal
from proxlaunch.nucleo.servicios.conexion import leer_permisos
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
LVMTHIN = "lab-lvmthin"
VMID_MIN_T, VMID_MAX_T = 9080, 9089
ZONA = "labzona"
VNET_PENDIENTE = "g1pend"  # los identificadores de VNet no admiten guion (máx. 8)


def evidencia(clave: str, **datos: Any) -> None:
    detalle = " ".join(f"{k}={v!r}" for k, v in datos.items())
    print(f"EVIDENCIA[{clave}] {detalle}")


def root(comando: str, *, comprobar: bool = True, timeout: float = 120) -> str:
    return lab.ssh(comando, comprobar=comprobar, timeout=timeout)


def root_json(comando: str) -> Any:
    return json.loads(root(f"{comando} --output-format json"))


def _vmid(vmid: int) -> int:
    if not VMID_MIN_T <= vmid <= VMID_MAX_T:
        raise RuntimeError(f"VMID fuera del rango propio 9080-9089: {vmid}")
    return vmid


def destruir(vmid: int) -> None:
    lab.destruir_vm(_vmid(vmid))


# --- Fixtures y apoyo ------------------------------------------------------------------------


@pytest.fixture(scope="session", autouse=True)
def _guarda_laboratorio() -> Iterator[None]:
    """Sustituye a la del conftest en este módulo: comprueba el destino pero NO destruye las MVs
    9000-9099 al terminar (hay otra batería trabajando en 9090-9099)."""
    lab.comprobar_destino(lab.HOST, lab.PUERTO, lab.NODO)
    nombre = root("hostname").strip()
    if nombre != lab.NODO:
        pytest.exit(f"el nodo del laboratorio es {nombre!r}, no {lab.NODO!r}: se aborta", 2)
    yield


@dataclass(frozen=True)
class Cred:
    userid: str
    contrasena: str = field(repr=False)
    token_id: str = ""
    secreto: str = field(default="", repr=False)


@contextlib.contextmanager
def usuario(
    etiqueta: str,
    privs: tuple[str, ...] = ROL_PROXLAUNCH,
    *,
    privsep: int = 0,
    raiz: bool = True,
) -> Iterator[Cred]:
    """Usuario ``g1-<etiqueta>@pve`` con rol propio en ``/`` y un token. Se borra al salir.

    Con ``privsep=1`` el token recibe además el mismo rol en ``/`` (sin él no tendría nada)."""
    userid, rol = f"g1-{etiqueta}@pve", f"g1-rol-{etiqueta}"
    lab.borrar_usuario(userid)
    lab.borrar_rol(rol)
    try:
        lab.crear_rol(privs, rol)
        contrasena = lab.nuevo_secreto()
        root(f"sudo pveum user add {userid} --password '{contrasena}'")
        if raiz:
            root(f"sudo pveum acl modify / --users {userid} --roles {rol} --propagate 1")
        completo = lab.crear_token(userid, "tk", privsep=privsep)
        token_id, secreto = completo.rsplit("=", 1)
        if privsep and raiz:
            root(f"sudo pveum acl modify / --tokens '{token_id}' --roles {rol} --propagate 1")
        yield Cred(userid, contrasena, token_id, secreto)
    finally:
        lab.borrar_usuario(userid)  # borra también sus tokens y ACL
        lab.borrar_rol(rol)


@contextlib.contextmanager
def sesion_de(entorno: lab.Entorno, cred: Cred, *, token: bool = True) -> Iterator[Any]:
    if token:
        p = lab.perfil(MetodoAuth.TOKEN, cred.token_id)
        credencial: Any = CredencialToken(cred.token_id, cred.secreto)
    else:
        nombre = cred.userid.split("@")[0]
        p = lab.perfil(MetodoAuth.CONTRASENA, nombre)
        credencial = CredencialContrasena(nombre, "pve", cred.contrasena)
    lab.confiar_en_laboratorio(entorno, p)
    sesion = entorno.servicio.conectar(p, credencial)
    try:
        yield sesion
    finally:
        entorno.servicio.cerrar_sesion(sesion)


def _servicio_transferencias(sesion: Any) -> ServicioTransferencias:
    return ServicioTransferencias(
        sesion,
        RelojReal(),
        RegistroSesion(),
        intervalo_s=0.5,
        hora_local=lambda: time.strftime("%H:%M:%S"),
    )


def pedir(cred: Cred, metodo: str, ruta: str, **datos: Any) -> requests.Response:
    """Petición cruda con el token (solo para ver la respuesta literal del servidor)."""
    lab.comprobar_destino(lab.HOST, lab.PUERTO, lab.NODO)
    cabeceras = {"Authorization": f"PVEAPIToken={cred.token_id}={cred.secreto}"}
    return requests.request(
        metodo, URL + ruta, headers=cabeceras, data=datos or None, verify=False, timeout=60
    )


# =============================================================================================
# 1. Doble factor por el flujo de la app
# =============================================================================================


def test_g1_1_totp_y_clave_de_recuperacion_abren_sesion(entorno: lab.Entorno) -> None:
    userid = "g1-tfa@pve"
    lab.borrar_usuario(userid)
    try:
        contrasena = lab.nuevo_secreto()
        root(f"sudo pveum user add {userid} --password '{contrasena}'")
        secreto = lab.nuevo_secreto_totp()
        lab.configurar_totp(userid, secreto)
        claves = lab.configurar_recuperacion(userid)
        p = lab.perfil(MetodoAuth.CONTRASENA, "g1-tfa")
        lab.confiar_en_laboratorio(entorno, p)
        credencial = CredencialContrasena("g1-tfa", "pve", contrasena)
        for tipo in (TipoTFA.TOTP, TipoTFA.RECUPERACION):
            desafio = entorno.servicio.conectar(p, credencial)
            assert isinstance(desafio, DesafioTFA)
            assert desafio.totp and desafio.recuperacion
            codigo = lab.totp(secreto) if tipo == TipoTFA.TOTP else claves[0]
            sesion = entorno.servicio.completar_tfa(desafio, codigo, tipo)
            try:
                assert sesion.usuario_efectivo == userid
                assert sesion.cliente.proximo_vmid() >= 100
                evidencia("G1-1", tipo=str(tipo), usuario=sesion.usuario_efectivo)
            finally:
                entorno.servicio.cerrar_sesion(sesion)
    finally:
        lab.borrar_usuario(userid)


# =============================================================================================
# 2. UEFI (OVMF) + TPM con pve-qemu-kvm 11.1.3
# =============================================================================================


def _estado_qemu(vmid: int) -> str:
    return root(f"echo 'info status' | sudo timeout 30 qm monitor {_vmid(vmid)}").strip()


def _arrancar_y_leer_serie(vmid: int, segundos: int = 20) -> str:
    """``qm start`` y lectura inmediata del puerto serie durante ``segundos``."""
    sock = f"/var/run/qemu-server/{_vmid(vmid)}.serial0"
    return root(
        f"sudo timeout 90 qm start {vmid} >/dev/null && "
        f"{{ sudo timeout {segundos} socat -u UNIX-CONNECT:{sock} - 2>/dev/null | "
        "tr -c '[:print:]\\n' ' ' | head -c 20000; true; }",
        timeout=segundos + 120,
    )


@pytest.mark.parametrize(
    "tipo_so", [TipoSO.LINUX, TipoSO.WINDOWS_11], ids=["sin-claves", "secure-boot"]
)
def test_g1_2_uefi_y_tpm_creada_con_la_app_arranca(entorno: lab.Entorno, tipo_so: TipoSO) -> None:
    """TPM solo lo envía la app con origen ISO o importación, así que se crea desde un ISO (Alpine).
    Con ``windows_11`` el efidisk lleva las claves precargadas (firmware con Secure Boot)."""
    vmid = 9080
    iso = "g1-alpine.iso"
    paquete = root("dpkg-query -W -f '${Version}' pve-qemu-kvm").strip()
    destruir(vmid)
    with usuario("uefi", (*ROL_PROXLAUNCH, "VM.PowerMgmt")) as cred:
        try:
            with sesion_de(entorno, cred) as s:
                subida = _servicio_transferencias(s).subir(
                    lab.DIR_LAB / "discos" / "proxlaunch-lab-alpine.iso",
                    DestinoTransferencia(NODO, "local", Contenido.ISO, iso),
                    descubrir(s),
                    al_progresar=lambda _p: None,
                    cancelado=threading.Event(),
                    acepta_aviso_raiz=True,
                )
                assert subida.estado == EstadoTransferencia.TERMINADA, subida
                cfg = ConfiguracionVM(
                    vmid=vmid,
                    nombre="g1-uefi-tpm",
                    nodo=NODO,
                    firmware=Firmware.OVMF,
                    tpm=True,
                    cores=1,
                    memoria_mib=1024,
                    discos=[Disco(storage=LVMTHIN, tamano_gib=1)],
                    redes=[InterfazRed(bridge="vmbr0")],
                    origen=OrigenSO.ISO,
                    tipo_so=tipo_so,
                    detalle_origen=DetalleIso(iso=RefVolumen(iso, subida.volid), sin_drivers=True),
                    encender=True,
                )
                r = ServicioCreacion(s, RelojReal(), intervalo_s=0.5).crear(
                    cfg, descubrir(s), lambda _e: None, threading.Event()
                )
            assert r.desenlace == Desenlace.OK, r
            conf = root_json(f"sudo pvesh get /nodes/{NODO}/qemu/{vmid}/config")
            assert conf["bios"] == "ovmf" and "efidisk0" in conf, conf
            assert "version=v2.0" in conf.get("tpmstate0", ""), conf
            time.sleep(30)
            estado = _estado_qemu(vmid)
            evidencia(
                "G1-2-arranque-app",
                qemu=paquete,
                machine=conf.get("machine"),
                efidisk0=conf["efidisk0"],
                info_status_30s=estado,
            )
            assert "status: running" in estado
            # Para ver avanzar el firmware: puerto serie (cambio solo de esta MV de prueba).
            root(f"sudo timeout 60 qm stop {vmid}")
            root(f"sudo qm set {vmid} --serial0 socket")
            for intento in range(1, 4):
                salida = _arrancar_y_leer_serie(vmid)
                estado = _estado_qemu(vmid)
                lineas = [
                    t.strip()[:160] for t in re.split(r"\s{2,}|\x1b", salida) if "BdsDxe" in t
                ]
                evidencia(
                    "G1-2-serie",
                    so=tipo_so.value,
                    intento=intento,
                    info_status=estado,
                    caracteres=len(salida),
                    lineas=lineas[:4],
                )
                assert "status: running" in estado
                # Sin claves el firmware carga y arranca el ISO; con Secure Boot lo rechaza (Alpine no
                # está firmado). En los dos casos el firmware ha avanzado, no está colgado.
                esperado = "BdsDxe: starting" if tipo_so == TipoSO.LINUX else "Access Denied"
                assert esperado in salida, salida[-800:]
                root(f"sudo timeout 60 qm stop {vmid}")
        finally:
            destruir(vmid)
            root("sudo rm -f /var/lib/vz/template/iso/g1-alpine.iso", comprobar=False)


# =============================================================================================
# 3. SDN: VNet pendiente de aplicar
# =============================================================================================


def _vnets_con_pendientes() -> dict[str, str | None]:
    datos = root_json("sudo pvesh get /cluster/sdn/vnets --pending 1")
    return {v["vnet"]: v.get("state") for v in datos}


def _borrar_vnet_pendiente() -> None:
    root(f"sudo pvesh delete /cluster/sdn/vnets/{VNET_PENDIENTE}", comprobar=False)
    # Si otra batería aplicó la SDN mientras existía, queda «deleted»: se aplica para deshacerlo.
    if VNET_PENDIENTE in _vnets_con_pendientes():
        root("sudo pvesh set /cluster/sdn", comprobar=False)


def test_g1_3_vnet_sin_aplicar_que_ve_la_app(entorno: lab.Entorno) -> None:
    sin_sdn = tuple(p for p in ROL_PROXLAUNCH if p != "SDN.Use")
    ruta_vnet = f"/sdn/zones/{ZONA}/{VNET_PENDIENTE}"
    _borrar_vnet_pendiente()
    try:
        root(f"sudo pvesh create /cluster/sdn/vnets --vnet {VNET_PENDIENTE} --zone {ZONA}")
        assert _vnets_con_pendientes()[VNET_PENDIENTE] == "new"
        # A) usuario con SDN.Use solo sobre la VNet pendiente.
        with usuario("sdna", sin_sdn) as cred, _rol_sdn() as rol:
            root(f"sudo pveum acl modify {ruta_vnet} --users {cred.userid} --roles {rol}")
            root(f"sudo pveum acl modify {ruta_vnet} --tokens '{cred.token_id}' --roles {rol}")
            with sesion_de(entorno, cred) as s:
                inv = descubrir(s)
                vnets = [v.nombre for v in inv.redes_sdn.get(NODO, ())]
                texto = texto_sin_vnets(True)
                evidencia("G1-3-con-permiso", vnets=vnets, errores=list(inv.errores_sdn))
                assert vnets == []
                assert "aplique la configuración de SDN" in texto
        # B) usuario sin SDN.Use sobre ella: 403 del servidor y su texto en la app.
        with usuario("sdnb", sin_sdn) as cred:
            resp = pedir(
                cred,
                "POST",
                f"/nodes/{NODO}/qemu",
                vmid=_vmid(9084),
                name="g1-sdn",
                memory=128,
                net0=f"virtio,bridge={VNET_PENDIENTE}",
            )
            assert resp.status_code == 403, resp.text
            error = traducir_http(resp.status_code, resp.reason or "", resp.text)
            texto = texto_error(error)
            evidencia(
                "G1-3-sin-permiso",
                razon=resp.reason,
                codigo=str(error.codigo),
                params=error.params,
                texto=texto,
            )
            assert "SDN.Use" in texto and ruta_vnet in texto
    finally:
        destruir(9084)
        _borrar_vnet_pendiente()
    assert VNET_PENDIENTE not in _vnets_con_pendientes()


@contextlib.contextmanager
def _rol_sdn() -> Iterator[str]:
    rol = "g1-rol-solo-sdn"
    lab.borrar_rol(rol)
    try:
        lab.crear_rol(("SDN.Use",), rol)
        yield rol
    finally:
        lab.borrar_rol(rol)


# =============================================================================================
# 4. LAB-9 (cloud-init) y LAB-10 (grupo de 18 caracteres)
# =============================================================================================


def test_g1_4_lab9_solo_vm_config_network_no_aplica_cloudinit(entorno: lab.Entorno) -> None:
    vmid = 9082
    snippets, carpeta = "g1-snip", "/var/lib/g1-snip"
    assert "VM.Config.Network" in ROL_PROXLAUNCH
    assert "VM.Config.Cloudinit" not in ROL_PROXLAUNCH
    ruta = f"/nodes/{NODO}/qemu/{vmid}/config"
    destruir(vmid)
    try:
        root(
            f"sudo qm create {vmid} --name g1-ci --memory 128 --cores 1 "
            f"--ide2 {LVMTHIN}:cloudinit --net0 virtio,bridge=vmbr0"
        )
        root(
            f"sudo pvesm add dir {snippets} --path {carpeta} --content snippets && "
            f"sudo mkdir -p {carpeta}/snippets && "
            f"echo '#cloud-config' | sudo tee {carpeta}/snippets/g1.yaml >/dev/null"
        )
        cicustom = f"user={snippets}:snippets/g1.yaml"
        with usuario("ci") as cred:
            with sesion_de(entorno, cred) as s:
                caps = capacidades_para(s.version, None)
                permisos = leer_permisos(s)
                ci = estado_permisos_cloudinit(permisos, caps)
                dns = estado_permisos_cloudinit(
                    permisos, caps, OpcionB.DNS_DOMINIO, solo_red_basta=True
                )
            assert ci.disponibilidad == Disponibilidad.NO
            assert ci.params["privilegio"] == "VM.Config.Cloudinit"
            assert dns.disponibilidad == Disponibilidad.SI
            usuario_ci = pedir(cred, "PUT", ruta, ciuser="g1")
            nameserver = pedir(cred, "PUT", ruta, nameserver="10.0.2.3")
            evidencia(
                "G1-4-LAB9-solo-red",
                ciuser=(usuario_ci.status_code, usuario_ci.reason),
                nameserver=nameserver.status_code,
            )
            assert usuario_ci.status_code == 403 and "VM.Config.Cloudinit" in (
                usuario_ci.reason + usuario_ci.text
            )
            assert nameserver.status_code == 200, nameserver.text
        with usuario("ci2", (*ROL_PROXLAUNCH, "VM.Config.Cloudinit")) as cred:
            with sesion_de(entorno, cred) as s:
                ci = estado_permisos_cloudinit(leer_permisos(s), capacidades_para(s.version, None))
                assert ci.disponibilidad == Disponibilidad.SI
            resp = pedir(cred, "PUT", ruta, ciuser="g1", cicustom=cicustom)
            evidencia("G1-4-LAB9-con-cloudinit", cicustom=resp.status_code, razon=resp.reason)
            assert resp.status_code == 200, resp.text
            assert root_json(f"sudo pvesh get {ruta}")["cicustom"] == cicustom
    finally:
        destruir(vmid)
        root(f"sudo pvesm remove {snippets}", comprobar=False)
        root(f"sudo rm -rf {carpeta}", comprobar=False)


def test_g1_4_lab10_grupo_de_seguridad_de_18_caracteres(entorno: lab.Entorno) -> None:
    vmid = 9083
    g18, g19 = "g1-abcdefghijklmno", "g1-abcdefghijklmnop"
    assert (len(g18), len(g19)) == (18, 19)
    assert RE_GRUPO.fullmatch(g18) and not RE_GRUPO.fullmatch(g19)
    destruir(vmid)
    try:
        root(f"sudo qm create {vmid} --name g1-fw --memory 128 --net0 virtio,bridge=vmbr0")
        root(f"sudo pvesh create /cluster/firewall/groups --group {g18}")
        alta19 = root(
            f"sudo pvesh create /cluster/firewall/groups --group {g19} 2>&1; echo rc=$?",
            comprobar=False,
        )
        with usuario("fw") as cred, sesion_de(entorno, cred) as s:
            nombres = [g.nombre for g in s.cliente.grupos_firewall()]
            assert g18 in nombres and g19 not in nombres
            s.cliente.crear_regla_firewall_vm(
                NODO, vmid, {"type": "group", "action": g18, "enable": "1"}
            )
            ref19 = pedir(
                cred,
                "POST",
                f"/nodes/{NODO}/qemu/{vmid}/firewall/rules",
                type="group",
                action=g19,
            )
        reglas = root_json(f"sudo pvesh get /nodes/{NODO}/qemu/{vmid}/firewall/rules")
        evidencia(
            "G1-4-LAB10",
            alta_grupo_19=alta19.strip()[-200:],
            regla_19=(ref19.status_code, ref19.reason, ref19.text[:160]),
            reglas=[(x["type"], x["action"]) for x in reglas],
        )
        assert ("group", g18) in [(x["type"], x["action"]) for x in reglas]
    finally:
        destruir(vmid)
        root(f"sudo rm -f /etc/pve/firewall/{vmid}.fw", comprobar=False)
        for g in (g18, g19):
            root(f"sudo pvesh delete /cluster/firewall/groups/{g}", comprobar=False)


# =============================================================================================
# 5. Órdenes para el administrador (0.10.0), ejecutadas tal cual
# =============================================================================================


@pytest.fixture
def mapeos_g1() -> Iterator[None]:
    """Mapeos PCI y USB y modelo de CPU propios; se borran al terminar."""

    def borrar() -> None:
        for orden in (
            "sudo pvesh delete /cluster/mapping/pci/g1-pci",
            "sudo pvesh delete /cluster/mapping/usb/g1-usb",
            "sudo pvesh delete /cluster/qemu/custom-cpu-models/custom-g1-cpu",
        ):
            root(orden, comprobar=False)

    habia_fichero = root(
        "sudo test -f /etc/pve/virtual-guest/cpu-models.conf && echo si || echo no"
    ).strip()
    borrar()
    try:
        root(
            f"sudo pvesh create /cluster/mapping/pci --id g1-pci --map node={NODO},path=0000:00:1f.0,id=8086:2918,subsystem-id=1af4:1100"
        )
        root(f"sudo pvesh create /cluster/mapping/usb --id g1-usb --map node={NODO},id=0627:0001")
        root(
            "sudo pvesh create /cluster/qemu/custom-cpu-models --cputype g1-cpu --reported-model kvm64"
        )
        yield
    finally:
        borrar()
        if habia_fichero == "no":  # el laboratorio queda como estaba
            root(
                "sudo sh -c 'f=/etc/pve/virtual-guest/cpu-models.conf; "
                '[ -f $f ] && ! grep -q "[^[:space:]]" $f && rm -f $f; true\'',
                comprobar=False,
            )


def _ve_permisos(sesion: Any) -> dict[str, bool | None]:
    permisos = leer_permisos(sesion)
    caps = capacidades_para(sesion.version, None)
    return {
        "pci": estado_mapeo(permisos, TipoMapeo.PCI, "g1-pci"),
        "usb": estado_mapeo(permisos, TipoMapeo.USB, "g1-usb"),
        "cpu": estado_cpu_personalizada(permisos, caps, "custom-g1-cpu"),
    }


def _revocar(cred: Cred) -> None:
    for ruta in (
        "/mapping/pci",
        "/mapping/usb",
        "/mapping/cpu",
        "/mapping/pci/g1-pci",
        "/mapping/usb/g1-usb",
        "/mapping/cpu/g1-cpu",
    ):
        for opcion, quien in (("--users", cred.userid), ("--tokens", cred.token_id)):
            root(
                f"sudo pveum acl delete {ruta} {opcion} '{quien}' --roles PVEMappingUser",
                comprobar=False,
            )


@pytest.mark.parametrize("con_token", [False, True], ids=["usuario", "token-privsep"])
def test_g1_5_las_ordenes_de_la_app_conceden_el_uso(
    entorno: lab.Entorno, mapeos_g1: None, con_token: bool
) -> None:
    etiqueta = "mtk" if con_token else "mus"
    with (
        usuario(etiqueta, privsep=1 if con_token else 0) as cred,
        sesion_de(entorno, cred, token=con_token) as s,
    ):
        # El identificador que la interfaz pasa a las órdenes.
        quien = cred.token_id if con_token else cred.userid
        assert s.usuario_efectivo == quien
        nada = {"pci": False, "usb": False, "cpu": False}
        casos: list[tuple[str, tuple[str, ...], str, set[str]]] = [
            (
                "mapeo-pci",
                orden_admin_mapeo(TipoMapeo.PCI, "g1-pci", quien),
                texto_admin_mapeo(TipoMapeo.PCI, "g1-pci", quien),
                {"pci"},
            ),
            (
                "mapeo-usb",
                orden_admin_mapeo(TipoMapeo.USB, "g1-usb", quien),
                texto_admin_mapeo(TipoMapeo.USB, "g1-usb", quien),
                {"usb"},
            ),
            (
                "cpu",
                orden_admin_cpu("custom-g1-cpu", quien, por_mapeo=True),
                texto_admin_cpu("custom-g1-cpu", quien, por_mapeo=True),
                {"cpu"},
            ),
            (
                "mapeos-todos",
                orden_admin_mapeos_todos(quien),
                texto_admin_mapeos_todos(quien),
                {"pci", "usb"},
            ),
            ("cpus-todas", orden_admin_cpus_todas(quien), texto_admin_cpus_todas(quien), {"cpu"}),
        ]
        for nombre, ordenes, texto, concede in casos:
            _revocar(cred)
            assert _ve_permisos(s) == nada, nombre
            assert ordenes and ("--tokens" in " ".join(ordenes)) == con_token
            # Lo que se lee en pantalla contiene las órdenes tal cual (al menos la primera).
            assert ordenes[0] in texto, texto
            de_usuario = [o for o in ordenes if "--users" in o]
            for orden in de_usuario:
                root(f"sudo {orden}")
            if con_token:
                # Separación de privilegios: con solo la orden del usuario no basta.
                assert _ve_permisos(s) == nada, nombre
                for orden in ordenes:
                    if "--tokens" in orden:
                        root(f"sudo {orden}")
            visto = _ve_permisos(s)
            evidencia("G1-5", caso=nombre, quien=quien, ordenes=ordenes, app_ve=visto)
            assert {k for k, v in visto.items() if v} == concede
            if "pci" in concede:
                assert "g1-pci" in [m.id for m in s.cliente.mapeos(TipoMapeo.PCI)]
            if "usb" in concede:
                assert "g1-usb" in [m.id for m in s.cliente.mapeos(TipoMapeo.USB)]
            if "cpu" in concede:
                assert "custom-g1-cpu" in [m.nombre for m in s.cliente.modelos_cpu(NODO)]
        _revocar(cred)


# =============================================================================================
# 6. Cancelar una subida grande de ISO
# =============================================================================================

TAM_GRANDE = 1024**3
ISO_GRANDE = "g1-grande.iso"


def _temporales() -> set[str]:
    return set(root("sudo ls -A /var/tmp | grep '^pveupload-' || true").split())


def _restos_iso() -> str:
    return root(f"sudo ls -l /var/lib/vz/template/iso/ | grep '{ISO_GRANDE}' || true").strip()


@pytest.mark.parametrize("fraccion", [0.1, 0.7])
def test_g1_6_cancelar_subida_grande_corta_en_menos_de_1_s(
    entorno: lab.Entorno, tmp_path: Path, fraccion: float
) -> None:
    ruta = tmp_path / ISO_GRANDE
    with ruta.open("wb") as f:
        f.truncate(TAM_GRANDE)  # fichero disperso: no ocupa memoria ni disco en el anfitrión
    cancelado = threading.Event()
    marcas: dict[str, float] = {}

    def vigilar(p: Any) -> None:
        if (
            p.estado == EstadoTransferencia.TRANSFIRIENDO
            and p.hechos_bytes >= TAM_GRANDE * fraccion
            and not cancelado.is_set()
        ):
            marcas["pedida"] = time.monotonic()
            marcas["bytes"] = p.hechos_bytes
            cancelado.set()

    # Salvaguarda: si la subida se quedara colgada, se cancela a los 5 minutos.
    reloj = threading.Timer(300, cancelado.set)
    reloj.daemon = True
    assert _restos_iso() == ""
    antes = _temporales()
    with usuario(f"up{int(fraccion * 10)}") as cred, sesion_de(entorno, cred) as s:
        servicio = _servicio_transferencias(s)
        try:
            reloj.start()
            r = servicio.subir(
                ruta,
                DestinoTransferencia(NODO, "local", Contenido.ISO, ISO_GRANDE),
                descubrir(s),
                al_progresar=vigilar,
                cancelado=cancelado,
                acepta_aviso_raiz=True,
            )
            fin = time.monotonic()
            time.sleep(5)
            restos, temporales = _restos_iso(), _temporales() - antes
            evidencia(
                "G1-6",
                fraccion=fraccion,
                enviados_al_cancelar=marcas.get("bytes"),
                corte_s=round(fin - marcas.get("pedida", fin), 3),
                estado=str(r.estado),
                quedo_archivo=r.quedo_archivo,
                restos=restos,
                temporales=sorted(temporales),
            )
            assert "pedida" in marcas, r
            assert r.estado == EstadoTransferencia.CANCELADA, r
            assert fin - marcas["pedida"] < 1
            assert restos == ""
            assert not temporales
            assert r.quedo_archivo in (False, None)
        finally:
            reloj.cancel()
            root(f"sudo rm -f /var/lib/vz/template/iso/{ISO_GRANDE}", comprobar=False)
