"""Cancelar una subida surte efecto pronto en cada fase (QA-M4-09, 0.10.0).

Comportamiento pedido: cancelar tarda menos de ~1 s al conectar (TCP y saludo TLS), al enviar y
al esperar la respuesta; al conectar «no quedó archivo» sin mirar el catálogo; con el cuerpo ya
enviado es «dejar de esperar»; tras cancelar, el catálogo se mira con un tope de 2 s. Sin
cancelar, las respuestas llegan enteras, los plazos siguen venciendo y la huella se comprueba.

Todo contra servidores TLS simulados en 127.0.0.1 (puertos efímeros). Cada llamada va en un hilo
con un tope, para que ninguna prueba pueda colgarse.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import threading
import time
from collections import Counter
from pathlib import Path

import pytest

from proxlaunch.nucleo.api.multipart import CuerpoMultipart, ParteArchivo, SubidaCancelada
from proxlaunch.nucleo.api.transporte import TransporteHttp, cancelable
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.modelos.catalogo import Contenido
from proxlaunch.nucleo.reloj import RelojReal
from proxlaunch.nucleo.transferencias.modelos import DestinoTransferencia, EstadoTransferencia
from proxlaunch.nucleo.transferencias.servicio import RegistroSesion, ServicioTransferencias
from proxlaunch.nucleo.transferencias.url import validar_url

from .apoyo_api import crear_sesion
from .apoyo_mvp4 import inv_origen

pytestmark = pytest.mark.allow_hosts(["127.0.0.1"])

LOCAL = "127.0.0.1"
MIB = 1024**2
# «Menos de ~1 s», con holgura para una máquina cargada.
MAX_CANCELAR_S = 1.4
UPID = "UPID:pve1:0003A1B2:00F4C1D3:6535AB12:imgcopy::ana@pve!lab:"
solo_linux = pytest.mark.skipif(
    sys.platform != "linux", reason="el TCP colgado se simula llenando la cola de Linux"
)


# --- Servidor TLS simulado ------------------------------------------------------------------------


@pytest.fixture(scope="module")
def certificado(tmp_path_factory) -> tuple[Path, Path, str]:
    # En equipos sin openssl (p. ej. Windows) se puede pasar un certificado de prueba ya generado:
    # PROXLAUNCH_CERT_PRUEBA=<carpeta con c.pem y k.pem>.
    externo = os.environ.get("PROXLAUNCH_CERT_PRUEBA")
    if externo:
        crt, clave = Path(externo) / "c.pem", Path(externo) / "k.pem"
        der = ssl.PEM_cert_to_DER_cert(crt.read_text())
        return crt, clave, hashlib.sha256(der).hexdigest()
    if shutil.which("openssl") is None:
        pytest.skip("se necesita openssl (o PROXLAUNCH_CERT_PRUEBA) para el certificado de prueba")
    d = tmp_path_factory.mktemp("cert")
    crt, clave = d / "c.pem", d / "k.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
         "-subj", "/CN=prueba", "-keyout", str(clave), "-out", str(crt)],
        check=True, capture_output=True, timeout=60,
    )  # fmt: skip
    der = ssl.PEM_cert_to_DER_cert(crt.read_text())
    return crt, clave, hashlib.sha256(der).hexdigest()


class Peticion:
    """Una petición recibida: el manejador decide cómo (o si) contestar."""

    def __init__(self, servidor, conexion, metodo, ruta, largo, resto):
        self.srv, self.t, self.metodo, self.ruta = servidor, conexion, metodo, ruta
        self.largo, self.cuerpo = largo, resto

    def leer_cuerpo(self) -> bytes:
        while len(self.cuerpo) < self.largo:
            trozo = self.t.recv(65536)
            if not trozo:
                raise OSError("cliente cerrado")
            self.cuerpo += trozo
        return self.cuerpo

    def colgar(self) -> None:
        """No contesta nunca (hasta que la prueba termina)."""
        self.srv.llego.set()
        self.srv.fin.wait(60)
        raise OSError("fin de la prueba")

    def responder(self, datos, *, cerrar: bool = False) -> None:
        cuerpo = json.dumps({"data": datos}).encode()
        extra = "Connection: close\r\n" if cerrar else ""
        cab = f"HTTP/1.1 200 OK\r\nContent-Length: {len(cuerpo)}\r\n{extra}\r\n"
        self.t.sendall(cab.encode() + cuerpo)
        if cerrar:
            raise OSError("cerrada a propósito")


class Servidor:
    """Acepta conexiones TLS en 127.0.0.1 y pasa cada petición a ``manejador``."""

    def __init__(self, certificado, manejador=None):
        crt, clave, self.huella = certificado
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(crt, clave)
        self.manejador = manejador or (lambda p: p.responder("ok"))
        self.colgar_tls = False  # las conexiones nuevas no contestan al saludo
        self.retraso_tls = 0.0
        self.conexiones = 0
        self.bytes_http = 0  # bytes de aplicación recibidos (tras el saludo TLS)
        self.peticiones: list[str] = []
        self.llego = threading.Event()
        self.fin = threading.Event()
        self.cerradas = threading.Semaphore(0)  # una por conexión atendida y terminada
        self._sockets: list[socket.socket] = []
        self.escucha = socket.socket()
        self.escucha.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        self.escucha.bind((LOCAL, 0))
        self.escucha.listen(16)
        self.puerto = self.escucha.getsockname()[1]
        threading.Thread(target=self._aceptar, daemon=True).start()

    def _aceptar(self):
        self.escucha.settimeout(0.1)
        while not self.fin.is_set():
            try:
                c, _ = self.escucha.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            c.settimeout(30)
            self._sockets.append(c)
            self.conexiones += 1
            threading.Thread(target=self._atender, args=(c, self.colgar_tls), daemon=True).start()

    def _atender(self, c, colgar_tls):
        try:
            if colgar_tls:
                self.llego.set()
                self.fin.wait(60)
                return
            self.fin.wait(self.retraso_tls)
            t = self.ctx.wrap_socket(c, server_side=True)
            self._sockets.append(t)
            pendiente = b""
            while not self.fin.is_set():
                while b"\r\n\r\n" not in pendiente:
                    trozo = t.recv(65536)
                    if not trozo:
                        return
                    self.bytes_http += len(trozo)
                    pendiente += trozo
                cabecera, _, resto = pendiente.partition(b"\r\n\r\n")
                lineas = cabecera.decode("latin-1").split("\r\n")
                metodo, ruta, _ = lineas[0].split(" ", 2)
                largo = next(
                    (int(x.split(":", 1)[1]) for x in lineas[1:]
                     if x.lower().startswith("content-length:")), 0
                )  # fmt: skip
                self.peticiones.append(f"{metodo} {ruta}")
                p = Peticion(self, t, metodo, ruta, largo, resto[:largo])
                self.manejador(p)
                pendiente = resto[largo:]
        except (OSError, ValueError):
            pass
        finally:
            self.cerradas.release()

    def cerrar(self):
        self.fin.set()
        for s in [self.escucha, *self._sockets]:
            with contextlib.suppress(OSError):
                s.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(OSError):
                s.close()


@pytest.fixture
def servidor(certificado):
    creados: list[Servidor] = []

    def _crear(manejador=None) -> Servidor:
        creados.append(Servidor(certificado, manejador))
        return creados[-1]

    yield _crear
    for s in creados:
        s.cerrar()


@pytest.fixture
def tcp_colgado():
    """Puerto cuya cola de aceptación está llena: el ``connect`` no recibe respuesta."""
    abiertos: list[socket.socket] = []
    s = socket.socket()
    s.bind((LOCAL, 0))
    s.listen(0)
    abiertos.append(s)
    puerto = s.getsockname()[1]
    for _ in range(4):
        c = socket.socket()
        c.setblocking(False)
        c.connect_ex((LOCAL, puerto))
        abiertos.append(c)
    time.sleep(0.2)
    yield puerto
    for x in abiertos:
        x.close()


# --- Ayudas ---------------------------------------------------------------------------------------


def transporte(puerto, huella, **kw) -> TransporteHttp:
    return TransporteHttp([LOCAL], puerto, huellas={LOCAL: huella}, **kw)


def cuerpo(tam: int = 100, cancelado: threading.Event | None = None) -> CuerpoMultipart:
    parte = ParteArchivo("a.iso", tam, io.BytesIO(bytes(tam)))
    return CuerpoMultipart({"content": "iso"}, parte, cancelado=cancelado)


class Llamada:
    """Ejecuta ``funcion`` en un hilo; guarda el resultado o la excepción y la hora de fin."""

    def __init__(self, funcion):
        self.resultado = None
        self.error: BaseException | None = None
        self.fin = 0.0
        self.inicio = time.monotonic()
        self._hilo = threading.Thread(target=self._correr, args=(funcion,), daemon=True)
        self._hilo.start()

    def _correr(self, funcion):
        try:
            self.resultado = funcion()
        except BaseException as e:  # se examina en la prueba
            self.error = e
        finally:
            self.fin = time.monotonic()

    def esperar(self, limite: float = 15.0) -> Llamada:
        self._hilo.join(limite)
        assert not self._hilo.is_alive(), f"la llamada sigue colgada tras {limite} s"
        return self

    def cancelar(self, cancelado: threading.Event, *, limite: float = 15.0) -> float:
        """Cancela y devuelve cuántos segundos tardó en terminar (queda impreso)."""
        assert self.error is None and not self.fin, f"terminó antes de cancelar: {self.error!r}"
        marca = time.monotonic()
        cancelado.set()
        self.esperar(limite)
        tardo = self.fin - marca
        print(f"cancelado -> terminado en {tardo:.2f} s")
        return tardo


def en_fase(srv: Servidor) -> None:
    """Espera a que el servidor llegue a la fase colgada y deja que el cliente se asiente."""
    assert srv.llego.wait(10), f"el servidor no llegó a la fase esperada: {srv.peticiones}"
    time.sleep(0.4)


def cancelada(llamada: Llamada, quedo: str) -> None:
    e = llamada.error
    assert isinstance(e, ErrorProxLaunch), repr(e)
    assert e.codigo == CodigoError.TRANSFERENCIA_CANCELADA
    assert e.params["quedo_archivo"] == quedo


def hilos_de_conexion() -> int:
    return sum(h.name == "proxlaunch-conexion" for h in threading.enumerate())


def esperar_que(condicion, limite: float = 6.0) -> bool:
    tope = time.monotonic() + limite
    while not condicion() and time.monotonic() < tope:
        time.sleep(0.05)
    return condicion()


# --- Transporte: cancelar en cada fase ------------------------------------------------------------


@solo_linux
def test_cancelar_mientras_se_abre_el_tcp(tcp_colgado, certificado):
    ev = threading.Event()
    t = transporte(tcp_colgado, certificado[2], timeout_conexion=3)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev)))
    time.sleep(0.5)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    cancelada(ll, "no")
    # El intento abandonado acaba solo, con el plazo de conexión de siempre.
    assert esperar_que(lambda: hilos_de_conexion() == 0)


def test_cancelar_durante_el_saludo_tls_no_envia_nada_http(servidor):
    srv = servidor()
    srv.colgar_tls = True
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella, timeout_conexion=5)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev)))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    cancelada(ll, "no")
    assert srv.peticiones == [] and srv.conexiones == 1
    assert esperar_que(lambda: hilos_de_conexion() == 0)


def test_cancelar_mientras_se_resuelve_el_nombre_la_conexion_abandonada_no_envia_nada(
    servidor, monkeypatch
):
    srv = servidor()
    soltar, dentro = threading.Event(), threading.Event()
    real = socket.getaddrinfo

    def lento(*args, **kwargs):
        dentro.set()
        soltar.wait(20)
        return real(*args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", lento)
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev)))
    try:
        assert dentro.wait(10)
        time.sleep(0.3)
        assert ll.cancelar(ev) < MAX_CANCELAR_S
        cancelada(ll, "no")
    finally:
        soltar.set()
    # La conexión termina después: se cierra sin haber enviado ni un byte de HTTP.
    assert srv.cerradas.acquire(timeout=10)
    assert srv.conexiones == 1 and srv.bytes_http == 0 and srv.peticiones == []


def test_con_la_cancelacion_ya_activa_no_llega_a_conectar(servidor):
    srv = servidor()
    ev = threading.Event()
    ev.set()
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev))).esperar()
    cancelada(ll, "no")
    assert srv.bytes_http == 0


def test_cancelar_durante_el_envio(servidor):
    srv = servidor(lambda p: p.colgar())  # lee las cabeceras y deja de leer
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(64 * MIB, ev), timeout_lectura=30))
    en_fase(srv)
    time.sleep(0.6)  # los búferes ya están llenos
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    cancelada(ll, "desconocido")


def test_cancelar_esperando_la_respuesta_con_el_cuerpo_entero_enviado(servidor):
    def manejar(p):
        p.leer_cuerpo()
        p.colgar()

    srv = servidor(manejar)
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(2000, ev), timeout_lectura=30))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    cancelada(ll, "desconocido")


@pytest.mark.parametrize("cierre", ["", "Connection: close\r\n"])
def test_cancelar_con_la_respuesta_a_medias(servidor, cierre):
    def manejar(p):
        p.leer_cuerpo()
        p.t.sendall(f"HTTP/1.1 200 OK\r\nContent-Length: 5000\r\n{cierre}\r\n".encode())
        p.t.sendall(b'{"data": "a')
        p.colgar()

    srv = servidor(manejar)
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev), timeout_lectura=30))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    cancelada(ll, "desconocido")


# --- cancelable(): lecturas -----------------------------------------------------------------------


def _get(t, ruta="/x", cancelado=None, plazo_s=None):
    with cancelable(cancelado, plazo_s=plazo_s):
        return t.peticion("GET", ruta)


def test_una_lectura_en_espera_se_cancela_y_la_siguiente_funciona(servidor):
    def manejar(p):
        if p.ruta.endswith("/colgada"):
            p.colgar()
        p.responder("fresca")

    srv = servidor(manejar)
    t = transporte(srv.puerto, srv.huella)
    ev = threading.Event()
    ll = Llamada(lambda: _get(t, "/colgada", ev))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    assert isinstance(ll.error, SubidaCancelada), repr(ll.error)
    assert Llamada(lambda: t.peticion("GET", "/otra")).esperar().resultado == "fresca"


def test_cancelar_al_conectar_una_lectura_no_prueba_el_siguiente_servidor(servidor):
    srv = servidor()
    srv.colgar_tls = True
    t = TransporteHttp(
        [LOCAL, "localhost"], srv.puerto, huellas={LOCAL: srv.huella, "localhost": srv.huella}
    )
    ev = threading.Event()
    ll = Llamada(lambda: _get(t, cancelado=ev))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    assert isinstance(ll.error, SubidaCancelada), repr(ll.error)
    assert srv.conexiones == 1


def test_el_plazo_del_bloque_corta_la_espera(servidor):
    srv = servidor(lambda p: p.colgar())
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: _get(t, plazo_s=1.0)).esperar()
    assert isinstance(ll.error, SubidaCancelada), repr(ll.error)
    assert 0.9 <= ll.fin - ll.inicio < 2.2


def test_cancelar_un_hilo_no_afecta_a_las_peticiones_de_otro(servidor):
    def manejar(p):
        time.sleep(0.8)
        p.responder("ok")

    srv = servidor(manejar)
    t = transporte(srv.puerto, srv.huella)
    ev = threading.Event()
    propia = Llamada(lambda: _get(t, cancelado=ev))
    ajena = Llamada(lambda: t.peticion("GET", "/x"))
    time.sleep(0.4)
    assert propia.cancelar(ev) < MAX_CANCELAR_S
    assert ajena.esperar().resultado == "ok"


# --- Sin cancelar: las respuestas llegan enteras --------------------------------------------------


LARGO = "0123456789" * 200_000  # 2 MB


def _enviar_respuesta(p, forma: str) -> None:
    p.leer_cuerpo()
    crudo = json.dumps({"data": LARGO}).encode()
    trozos = [crudo[i : i + 500_000] for i in range(0, len(crudo), 500_000)]
    cabecera = "HTTP/1.1 200 OK\r\n"
    if forma == "trozos":
        cabecera += "Transfer-Encoding: chunked\r\n"
        trozos = [b"%x\r\n%s\r\n" % (len(x), x) for x in trozos] + [b"0\r\n\r\n"]
    elif forma != "hasta_cerrar":
        cabecera += f"Content-Length: {len(crudo)}\r\n"
    if forma in ("close", "hasta_cerrar"):
        cabecera += "Connection: close\r\n"
    p.t.sendall((cabecera + "\r\n").encode())
    for x in trozos:
        time.sleep(0.25)  # más que un paso de espera
        p.t.sendall(x)
    if forma in ("close", "hasta_cerrar"):
        with contextlib.suppress(OSError):
            p.t.unwrap()  # cierre TLS limpio
        raise OSError("cerrada a propósito")


@pytest.mark.parametrize("forma", ["largo", "close", "trozos", "hasta_cerrar"])
@pytest.mark.parametrize("via", ["subida", "lectura"])
def test_la_respuesta_llega_entera_sin_cancelar(servidor, forma, via):
    srv = servidor(lambda p: _enviar_respuesta(p, forma))
    t = transporte(srv.puerto, srv.huella)
    ev = threading.Event()
    if via == "subida":
        ll = Llamada(lambda: t.subir("/x", cuerpo(3 * MIB, ev), timeout_lectura=10))
    else:
        ll = Llamada(lambda: _get(t, cancelado=ev))
    ll.esperar()
    assert ll.error is None, repr(ll.error)
    assert ll.resultado == LARGO


def test_la_conexion_se_reutiliza_y_sigue_bien_dentro_y_fuera_del_bloque(servidor):
    def eco(p):
        p.leer_cuerpo()
        p.responder(p.ruta)

    srv = servidor(eco)
    t = transporte(srv.puerto, srv.huella)

    def secuencia():
        r = [_get(t, "/a"), _get(t, "/b"), t.peticion("GET", "/c")]
        r.append(t.subir("/d", cuerpo(), timeout_lectura=5))
        r.append(t.peticion("GET", "/e"))
        return r

    ll = Llamada(secuencia).esperar()
    assert ll.error is None, repr(ll.error)
    assert [x.rsplit("/", 1)[1] for x in ll.resultado] == list("abcde")
    assert srv.conexiones == 1


def test_una_lectura_sobre_conexion_reutilizada_tambien_se_cancela(servidor):
    def manejar(p):
        if p.ruta.endswith("/colgada"):
            p.colgar()
        p.responder("ok")

    srv = servidor(manejar)
    t = transporte(srv.puerto, srv.huella)
    ev = threading.Event()

    def secuencia():
        t.peticion("GET", "/a")
        return _get(t, "/colgada", ev)

    ll = Llamada(secuencia)
    en_fase(srv)
    assert srv.conexiones == 1
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    assert isinstance(ll.error, SubidaCancelada), repr(ll.error)


# --- Sin cancelar: los plazos siguen venciendo ----------------------------------------------------


def _sin_respuesta(ll: Llamada, minimo: float, maximo: float) -> ErrorProxLaunch:
    ll.esperar()
    assert isinstance(ll.error, ErrorProxLaunch), repr(ll.error)
    assert ll.error.codigo == CodigoError.SERVIDOR_NO_RESPONDE
    tardo = ll.fin - ll.inicio
    print(f"plazo vencido en {tardo:.2f} s")
    assert minimo <= tardo < maximo
    return ll.error


@solo_linux
def test_vence_el_plazo_de_conexion_tcp(tcp_colgado, certificado):
    t = transporte(tcp_colgado, certificado[2], timeout_conexion=1)
    ev = threading.Event()
    _sin_respuesta(Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev))), 0.9, 3.0)


def test_vence_el_plazo_del_saludo_tls(servidor):
    srv = servidor()
    srv.colgar_tls = True
    t = transporte(srv.puerto, srv.huella, timeout_conexion=1)
    ev = threading.Event()
    _sin_respuesta(Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev))), 0.9, 3.0)


def test_vence_el_plazo_sin_avance_en_el_envio(servidor):
    srv = servidor(lambda p: p.colgar())
    t = transporte(srv.puerto, srv.huella)
    ev = threading.Event()
    ll = Llamada(lambda: t.subir("/x", cuerpo(64 * MIB, ev), timeout_lectura=1.5))
    assert _sin_respuesta(ll, 1.4, 8.0).params["incierto"] == "1"


def test_vence_el_plazo_de_la_respuesta_de_la_subida(servidor):
    def manejar(p):
        p.leer_cuerpo()
        p.colgar()

    srv = servidor(manejar)
    t = transporte(srv.puerto, srv.huella)
    ev = threading.Event()
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev), timeout_lectura=1.5))
    assert _sin_respuesta(ll, 1.4, 3.5).params["incierto"] == "1"


def test_vence_el_plazo_de_una_lectura_dentro_del_bloque(servidor):
    srv = servidor(lambda p: p.colgar())
    t = transporte(srv.puerto, srv.huella, timeout_lectura=1)
    _sin_respuesta(Llamada(lambda: _get(t, cancelado=threading.Event())), 0.9, 3.0)


def test_el_plazo_de_respuesta_es_de_inactividad_no_total(servidor):
    def manejar(p):
        p.leer_cuerpo()
        crudo = b'{"data": "goteo"}'
        p.t.sendall(f"HTTP/1.1 200 OK\r\nContent-Length: {len(crudo)}\r\n\r\n".encode())
        for i in range(0, len(crudo), 3):
            time.sleep(0.4)
            p.t.sendall(crudo[i : i + 3])

    srv = servidor(manejar)
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(), timeout_lectura=1.0)).esperar()
    assert ll.error is None, repr(ll.error)
    assert ll.resultado == "goteo" and ll.fin - ll.inicio > 2.0


# --- Huella (TOFU) intacta ------------------------------------------------------------------------


@pytest.mark.parametrize("via", ["subida", "lectura"])
def test_con_otra_huella_no_se_envia_nada_tambien_por_la_via_cancelable(servidor, via):
    srv = servidor()
    t = transporte(srv.puerto, "ab" * 32)
    ev = threading.Event()
    if via == "subida":
        ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev)))
    else:
        ll = Llamada(lambda: _get(t, cancelado=ev))
    ll.esperar()
    assert isinstance(ll.error, ErrorProxLaunch), repr(ll.error)
    assert ll.error.codigo == CodigoError.HUELLA_CAMBIADA
    assert srv.cerradas.acquire(timeout=5)
    assert srv.bytes_http == 0


def test_sin_huella_confiada_no_se_conecta(servidor):
    srv = servidor()
    t = TransporteHttp([LOCAL], srv.puerto)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=threading.Event()))).esperar()
    assert ll.error.codigo == CodigoError.HUELLA_NO_CONFIADA
    assert srv.conexiones == 0


# --- Servicio de transferencias sobre el transporte real ------------------------------------------


class Api:
    """API de Proxmox mínima. ``colgar`` = {nombre: n}: no contesta desde la n-ésima vez."""

    def __init__(self):
        self.colgar: dict[str, int] = {}
        self.veces: Counter[str] = Counter()
        self.archivos: dict[str, int] = {}
        self.tamano = 0  # el que tendrá el archivo al terminar
        self.cerrar = False
        self.no_leer_subida = False
        self.al_responder = None

    def __call__(self, p: Peticion) -> None:
        ruta = p.ruta.split("?")[0].removeprefix("/api2/json")
        if ruta.endswith("/content"):
            nombre = "contenido"
        elif ruta.endswith("/storage"):
            nombre = "storages"
        elif ruta.endswith("/upload"):
            nombre = "subida"
        elif ruta.endswith("/download-url"):
            nombre = "descarga"
        elif "/tasks/" in ruta:
            nombre = "tarea"
        elif ruta.endswith("/query-url-metadata"):
            nombre = "metadatos"
        else:
            nombre = "nodo"
        self.veces[nombre] += 1
        if nombre == "subida" and self.no_leer_subida:
            p.colgar()
        p.leer_cuerpo()
        if nombre in self.colgar and self.veces[nombre] >= self.colgar[nombre]:
            p.colgar()
        datos: object
        if nombre == "contenido":
            datos = [
                {"volid": f"local:iso/{n}", "size": t, "ctime": 1} for n, t in self.archivos.items()
            ]
        elif nombre == "storages":
            datos = [{"storage": "local", "type": "dir", "content": "iso", "active": 1,
                      "shared": 0, "total": 2**40, "avail": 2**39}]  # fmt: skip
        elif nombre == "nodo":
            datos = {"rootfs": {"avail": 2**39}}
        elif nombre == "metadatos":
            datos = {"filename": "alpine.iso", "size": 1000, "mimetype": "x/y"}
        elif nombre == "tarea":
            datos = {"status": "stopped", "exitstatus": "OK"}
        else:
            self.archivos["alpine.iso"] = self.tamano
            datos = UPID
        if self.al_responder:
            self.al_responder(nombre, self.veces[nombre])
        p.responder(datos, cerrar=self.cerrar)


DESTINO = DestinoTransferencia("pve1", "local", Contenido.ISO, "alpine.iso")


class Mundo:
    def __init__(self, crear_servidor, tmp_path, tam=5000):
        self.api = Api()
        self.srv = crear_servidor(self.api)
        self.tam = self.api.tamano = tam
        self.archivo = tmp_path / "alpine.iso"
        with self.archivo.open("wb") as f:
            f.truncate(tam)
        t = transporte(self.srv.puerto, self.srv.huella)
        self.servicio = ServicioTransferencias(
            crear_sesion(t, reloj=RelojReal()),
            RelojReal(),
            RegistroSesion(),
            intervalo_s=0.1,
            hora_local=lambda: "10:00",
        )
        self.cancelado = threading.Event()

    def subir(self) -> Llamada:
        return Llamada(
            lambda: self.servicio.subir(
                self.archivo,
                DESTINO,
                inv_origen(),
                al_progresar=lambda _p: None,
                cancelado=self.cancelado,
                acepta_aviso_raiz=False,
            )
        )

    def descargar(self) -> Llamada:
        url = validar_url("https://ejemplo.invalid/alpine.iso", permitir_http=False)[0]
        return Llamada(
            lambda: self.servicio.descargar(
                url,
                DESTINO,
                inv_origen(),
                checksum=None,
                verificar_certificados=True,
                al_progresar=lambda _p: None,
                dejar_de_esperar=self.cancelado,
            )
        )


@pytest.fixture
def mundo(servidor, tmp_path):
    return lambda **kw: Mundo(servidor, tmp_path, **kw)


def _resultado(ll: Llamada):
    assert ll.error is None, repr(ll.error)
    return ll.resultado


def test_sin_cancelar_la_subida_termina_y_se_verifica(mundo):
    m = mundo()
    r = _resultado(m.subir().esperar())
    assert r.estado == EstadoTransferencia.TERMINADA, r.error
    assert m.api.veces["subida"] == 1


@pytest.mark.parametrize(
    "fase,n", [("contenido", 1), ("storages", 1), ("nodo", 1), ("contenido", 2)]
)
def test_cancelar_en_las_lecturas_previas_no_deja_archivo(mundo, fase, n):
    m = mundo()
    m.api.colgar = {fase: n}
    ll = m.subir()
    en_fase(m.srv)
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.CANCELADA
    assert r.quedo_archivo is False and m.api.veces["subida"] == 0
    assert m.api.veces[fase] == n  # no se vuelve a consultar


def test_cancelar_al_conectar_para_subir_no_consulta_el_catalogo(mundo):
    m = mundo()
    m.api.cerrar = True  # cada petición, una conexión nueva

    def colgar_la_siguiente(nombre, vez):
        if (nombre, vez) == ("contenido", 2):  # última lectura antes de subir
            m.srv.colgar_tls = True

    m.api.al_responder = colgar_la_siguiente
    ll = m.subir()
    en_fase(m.srv)
    peticiones, conexiones = len(m.srv.peticiones), m.srv.conexiones
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.CANCELADA and r.quedo_archivo is False
    assert r.error.params["quedo_archivo"] == "no"
    assert (len(m.srv.peticiones), m.srv.conexiones) == (peticiones, conexiones)


@pytest.mark.parametrize("en_catalogo", [False, True])
def test_cancelar_durante_el_envio_mira_el_catalogo(mundo, en_catalogo):
    m = mundo(tam=64 * MIB)
    m.api.no_leer_subida = True

    def aparecer(nombre, vez):
        if en_catalogo and (nombre, vez) == ("contenido", 2):
            m.api.archivos["alpine.iso"] = 1  # lo verá la consulta posterior a cancelar

    m.api.al_responder = aparecer
    ll = m.subir()
    en_fase(m.srv)
    time.sleep(0.6)
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.CANCELADA
    assert r.quedo_archivo is en_catalogo


def test_tras_cancelar_un_catalogo_mudo_se_deja_a_los_2_s_como_desconocido(mundo):
    m = mundo(tam=64 * MIB)
    m.api.no_leer_subida = True
    m.api.colgar = {"contenido": 3}  # la consulta posterior a cancelar
    ll = m.subir()
    en_fase(m.srv)
    time.sleep(0.6)
    tardo = ll.cancelar(m.cancelado)
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.CANCELADA and r.quedo_archivo is None
    assert r.error.params["quedo_archivo"] == "desconocido"
    assert 1.8 <= tardo < 3.5


@pytest.mark.parametrize("fase,n", [("subida", 1), ("tarea", 1), ("contenido", 3)])
def test_con_el_cuerpo_enviado_cancelar_es_dejar_de_esperar(mundo, fase, n):
    """Respuesta de la subida, sondeo de la tarea y verificación final."""
    m = mundo()
    m.api.colgar = {fase: n}
    ll = m.subir()
    en_fase(m.srv)
    antes = len(m.srv.peticiones)
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.SIN_ESPERAR, r.error
    assert r.quedo_archivo is None
    assert len(m.srv.peticiones) == antes  # no se afirma ni se consulta nada más


@pytest.mark.parametrize("fase,n", [("metadatos", 1), ("contenido", 1), ("contenido", 2)])
def test_descarga_cancelada_antes_de_pedirla_no_la_pide(mundo, fase, n):
    m = mundo(tam=1000)
    m.api.colgar = {fase: n}
    ll = m.descargar()
    en_fase(m.srv)
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.CANCELADA and r.quedo_archivo is False
    assert m.api.veces["descarga"] == 0


@pytest.mark.parametrize("fase,n", [("tarea", 1), ("contenido", 3)])
def test_descarga_en_curso_se_deja_de_esperar_pronto(mundo, fase, n):
    m = mundo(tam=1000)
    m.api.colgar = {fase: n}
    ll = m.descargar()
    en_fase(m.srv)
    assert m.api.veces["descarga"] == 1
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    assert _resultado(ll).estado == EstadoTransferencia.SIN_ESPERAR
