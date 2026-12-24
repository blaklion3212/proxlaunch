"""Regresión de la revisión de la 0.10.0 (puntos 2 a 4).

2. Un id de mapeo empieza por alfanumérico: «.», «..» o «-x» se rechazan al leer el servidor, en
   CSV, en lotes guardados y en el resto de entradas, sin romper nada.
3. Cancelar justo cuando la conexión acaba de abrirse: ``ConexionCancelada``, «no quedó archivo»
   y sin consultar el catálogo.
4. Cancelar antes del cierre multiparte es CANCELADA; con el cuerpo completo, SIN_ESPERAR.

La red es un servidor TLS simulado en 127.0.0.1.
"""

from __future__ import annotations

import io
import threading

import pytest
import urllib3.connection

from proxlaunch.nucleo.api.multipart import CuerpoMultipart, ParteArchivo, SubidaCancelada
from proxlaunch.nucleo.api.transporte import ConexionCancelada, cancelable
from proxlaunch.nucleo.archivos.esquema import ErrorArchivo
from proxlaunch.nucleo.csv_importacion.modelos import EstadoFila
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch
from proxlaunch.nucleo.hardware_cluster.modelos import TipoMapeo
from proxlaunch.nucleo.lotes_guardados.formato import leer_lote
from proxlaunch.nucleo.transferencias.modelos import EstadoTransferencia

from .apoyo_lote import mapeo_api
from .test_fase_d_csv import fila, importar, reglas
from .test_fase_d_formato import _pci0, bytes_de, cfg_json, hw, lote_d, mutar, usb
from .test_fase_d_mapeos_lectura import GPU, _leer, _servicio
from .test_v0100_cancelar_subida import (
    MAX_CANCELAR_S,
    MIB,
    Llamada,
    _resultado,
    cancelada,
    certificado,  # noqa: F401  (fixture)
    cuerpo,
    en_fase,
    mundo,  # noqa: F401  (fixture)
    servidor,  # noqa: F401  (fixture)
    transporte,
)

pytestmark = pytest.mark.allow_hosts(["127.0.0.1"])

IDS_MALOS = [".", "..", "-x", ".x", "_x", "-"]


# --- 2. Identificadores de mapeo ------------------------------------------------------------------


@pytest.mark.parametrize("malo", IDS_MALOS)
@pytest.mark.parametrize("tipo", ["pci", "usb"])
def test_la_lectura_del_servidor_descarta_el_id_y_conserva_el_resto(tipo, malo):
    listas = {"pci": [], "usb": []}
    listas[tipo] = [mapeo_api(malo, ("pve1", "/x")), GPU]
    banco, srv = _servicio(**listas)
    leido = _leer(banco, srv)
    assert [m.id for m in leido.mapeos] == ["gpu-a2"]
    assert leido.error_mapeos is None


@pytest.mark.parametrize("malo", IDS_MALOS)
def test_comprobar_mapeos_con_un_id_invalido_no_llega_a_la_api(malo):
    banco, _srv = _servicio()
    with pytest.raises(ValueError):
        banco.sesion.cliente.comprobar_mapeos(TipoMapeo.PCI, "pve1", [malo])


@pytest.mark.parametrize("malo", IDS_MALOS)
@pytest.mark.parametrize("columna", ["mapeo_pci", "mapeo_usb"])
def test_csv_marca_la_fila_con_v_d70_y_las_demas_siguen(columna, malo):
    r = importar([f"nombre;{columna}", f'a-01;"{malo}"', "a-02;gpu-a2", f'a-03;"ok;{malo}"'])
    for n in (2, 4):
        assert (columna, "V-D70") in reglas(fila(r, n))
        assert fila(r, n).estado == EstadoFila.CON_ERROR
    assert set(r.numeros_validos) == {3}


@pytest.mark.parametrize("malo", IDS_MALOS)
def test_lote_guardado_pci_con_id_invalido_se_marca_con_su_ruta(malo):
    with pytest.raises(ErrorArchivo) as e:
        leer_lote(_pci0(mapeo=malo))
    assert [x.ruta for x in e.value.errores] == ["homogeneo.config.hardware_cluster.pci[0].mapeo"]


@pytest.mark.parametrize("malo", IDS_MALOS)
def test_lote_guardado_usb_con_id_invalido_se_marca_con_su_ruta(malo):
    datos = mutar(
        bytes_de(lote_d(hardware_cluster=hw(usb("u")))),
        lambda c: cfg_json(c)["hardware_cluster"]["usb"][0].update(mapeo=malo),
    )
    with pytest.raises(ErrorArchivo) as e:
        leer_lote(datos)
    assert [x.ruta for x in e.value.errores] == ["homogeneo.config.hardware_cluster.usb[0].mapeo"]


# --- 3. Cancelar justo al acabar de conectar ------------------------------------------------------


def _cancelar_al_conectar(monkeypatch, evento: threading.Event, armado: threading.Event) -> list:
    """La conexión real se abre entera y, antes de devolver el control, llega la cancelación."""
    original = urllib3.connection.HTTPSConnection.connect
    conexiones: list = []

    def connect(self):
        original(self)
        if armado.is_set():
            conexiones.append(self)
            evento.set()

    monkeypatch.setattr(urllib3.connection.HTTPSConnection, "connect", connect)
    return conexiones


def _siempre() -> threading.Event:
    e = threading.Event()
    e.set()
    return e


def test_cancelar_recien_conectada_una_subida_no_envia_nada(servidor, monkeypatch):  # noqa: F811
    srv = servidor()
    ev = threading.Event()
    conectadas = _cancelar_al_conectar(monkeypatch, ev, _siempre())
    t = transporte(srv.puerto, srv.huella)
    ll = Llamada(lambda: t.subir("/x", cuerpo(cancelado=ev))).esperar()
    cancelada(ll, "no")
    assert "cuerpo_completo" not in ll.error.params
    assert len(conectadas) == 1 and conectadas[0].sock is None  # se cerró
    assert srv.cerradas.acquire(timeout=10)
    assert srv.bytes_http == 0 and srv.peticiones == []


def test_cancelar_recien_conectada_una_lectura_lanza_conexion_cancelada(servidor, monkeypatch):  # noqa: F811
    srv = servidor()
    ev = threading.Event()
    _cancelar_al_conectar(monkeypatch, ev, _siempre())
    t = transporte(srv.puerto, srv.huella)

    def leer():
        with cancelable(ev):
            return t.peticion("GET", "/x")

    ll = Llamada(leer).esperar()
    assert isinstance(ll.error, ConexionCancelada), repr(ll.error)
    assert srv.cerradas.acquire(timeout=10)
    assert srv.peticiones == []


def test_cancelar_recien_conectada_en_el_servicio_no_consulta_el_catalogo(mundo, monkeypatch):  # noqa: F811
    m = mundo()
    m.api.cerrar = True  # cada petición, una conexión nueva
    armado = threading.Event()

    def armar(nombre, vez):
        if (nombre, vez) == ("contenido", 2):  # última lectura antes de subir
            armado.set()

    m.api.al_responder = armar
    _cancelar_al_conectar(monkeypatch, m.cancelado, armado)
    r = _resultado(m.subir().esperar())
    assert r.estado == EstadoTransferencia.CANCELADA and r.quedo_archivo is False
    assert r.error.params["quedo_archivo"] == "no"
    assert m.api.veces["subida"] == 0 and m.api.veces["contenido"] == 2
    assert not m.srv.peticiones[-1].startswith("POST")


# --- 4. Cuerpo completo o no ----------------------------------------------------------------------


def _multipart(tam: int, cancelado: threading.Event | None = None) -> CuerpoMultipart:
    parte = ParteArchivo("a.iso", tam, io.BytesIO(bytes(tam)))
    return CuerpoMultipart({"content": "iso"}, parte, cancelado=cancelado)


@pytest.mark.parametrize("tam", [0, 1, 3 * MIB])
def test_completo_solo_tras_entregar_tambien_el_cierre(tam):
    c = _multipart(tam)
    assert not c.completo
    total = 0
    for trozo in c:
        assert not c.completo  # el trozo (también el cierre) aún no se ha enviado
        total += len(trozo)
    assert c.completo and c.enviados == tam and total == len(c)
    next(iter(c))  # un reenvío empieza de cero
    assert not c.completo


@pytest.mark.parametrize("tam", [0, 2000])
def test_cancelar_con_el_archivo_entregado_pero_sin_cierre_no_es_completo(tam):
    ev = threading.Event()
    c = _multipart(tam, ev)
    trozos = iter(c)
    next(trozos)  # cabecera
    entregados = 0
    while entregados < tam:  # ``enviados`` va un trozo por detrás de lo entregado
        entregados += len(next(trozos))
    ev.set()
    with pytest.raises(SubidaCancelada):
        list(trozos)
    assert not c.completo


def test_el_transporte_marca_cuerpo_completo_solo_esperando_la_respuesta(servidor):  # noqa: F811
    def manejar(p):
        p.leer_cuerpo()
        p.colgar()

    srv = servidor(manejar)
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella)
    enviado = cuerpo(2000, ev)
    ll = Llamada(lambda: t.subir("/x", enviado, timeout_lectura=30))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    cancelada(ll, "desconocido")
    assert enviado.completo and ll.error.params["cuerpo_completo"] == "1"


def test_el_transporte_no_marca_cuerpo_completo_durante_el_envio(servidor):  # noqa: F811
    srv = servidor(lambda p: p.colgar())
    ev = threading.Event()
    t = transporte(srv.puerto, srv.huella)
    enviado = cuerpo(64 * MIB, ev)
    ll = Llamada(lambda: t.subir("/x", enviado, timeout_lectura=30))
    en_fase(srv)
    assert ll.cancelar(ev) < MAX_CANCELAR_S
    assert isinstance(ll.error, ErrorProxLaunch)
    assert ll.error.codigo == CodigoError.TRANSFERENCIA_CANCELADA
    assert not enviado.completo and "cuerpo_completo" not in ll.error.params


def test_cancelar_antes_del_cierre_multiparte_es_cancelada_y_no_quedo_copia(mundo, monkeypatch):  # noqa: F811
    m = mundo(tam=5000)
    original = CuerpoMultipart.__iter__
    entregado: list[int] = []

    def cancelar_antes_del_cierre(self):
        total = 0
        for i, trozo in enumerate(original(self)):
            yield trozo
            total += len(trozo) if i else 0  # el primero es la cabecera
            if i and total == m.tam:  # el archivo entero ya salió; falta el cierre
                entregado.append(total)
                m.cancelado.set()

    monkeypatch.setattr(CuerpoMultipart, "__iter__", cancelar_antes_del_cierre)
    r = _resultado(m.subir().esperar())
    assert entregado == [m.tam]
    assert r.estado == EstadoTransferencia.CANCELADA, r.estado
    assert r.quedo_archivo is False
    assert m.api.archivos == {}


def test_cancelar_esperando_la_respuesta_es_sin_esperar(mundo):  # noqa: F811
    m = mundo()
    m.api.colgar = {"subida": 1}
    ll = m.subir()
    en_fase(m.srv)
    assert ll.cancelar(m.cancelado) < MAX_CANCELAR_S
    r = _resultado(ll)
    assert r.estado == EstadoTransferencia.SIN_ESPERAR and r.quedo_archivo is None
