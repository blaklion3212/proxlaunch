"""Ventana principal: barra superior, formulario, resumen y progreso (RF-19 a RF-24)."""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import logging
import re
import secrets
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QCoreApplication, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from proxlaunch import __version__
from proxlaunch.interfaz.archivos_ui import (
    TipoArchivo,
    descargar_plantilla,
    elegir_para_abrir,
    elegir_para_guardar,
)
from proxlaunch.interfaz.archivos_ui import nombre_sugerido as nombre_archivo_sugerido
from proxlaunch.interfaz.ayuda import texto_pedir_al_administrador
from proxlaunch.interfaz.controlador_origen import ControladorOrigen
from proxlaunch.interfaz.desplazable import AreaInterna, crear_area_desplazable, limitar_a_pantalla
from proxlaunch.interfaz.dialogos.acerca_de import DialogoAcercaDe
from proxlaunch.interfaz.dialogos.conexion import DialogoConexion
from proxlaunch.interfaz.dialogos.confirmar import confirmar
from proxlaunch.interfaz.dialogos.confirmar_deshacer import (
    DialogoConfirmarDeshacerForzado,
    EleccionDeshacer,
)
from proxlaunch.interfaz.dialogos.deshacer import DialogoDeshacer
from proxlaunch.interfaz.dialogos.guardar_lote import AccionGuardarLote, DialogoGuardarLote
from proxlaunch.interfaz.dialogos.guardar_perfil import DialogoGuardarPerfil
from proxlaunch.interfaz.dialogos.guia_token import DialogoGuiaToken
from proxlaunch.interfaz.dialogos.importar_csv import DialogoImportarCsv
from proxlaunch.interfaz.dialogos.importar_libvirt import DialogoImportarLibvirt
from proxlaunch.interfaz.dialogos.informe import DialogoInforme
from proxlaunch.interfaz.dialogos.inventario_lotes import DialogoInventarioLotes
from proxlaunch.interfaz.dialogos.lote_no_encaja import PanelLoteNoEncaja
from proxlaunch.interfaz.dialogos.pausa_lote import AccionPausa, DialogoPausaLote
from proxlaunch.interfaz.dialogos.perfiles_maquina import DialogoPerfilesMaquina
from proxlaunch.interfaz.dialogos.plantilla_imagen import DialogoPlantillaImagen
from proxlaunch.interfaz.dialogos.transferencias_sesion import DialogoTransferenciasSesion
from proxlaunch.interfaz.informe_lote import (
    guardar_informe_parcial,
    nombre_archivo_csv_sugerido,
    tomar_aviso_informe_parcial,
)
from proxlaunch.interfaz.modelos_tabla import texto_aviso_entrada
from proxlaunch.interfaz.tema import GestorTema, ModoTema
from proxlaunch.interfaz.textos import (
    alias_columnas_csv,
    privilegio_faltante_critico,
    texto_aviso,
    texto_aviso_archivo,
    texto_aviso_pista,
    texto_comprobando_antes_de_deshacer,
    texto_desenlace,
    texto_error,
    texto_existe_sin_confirmar,
    texto_fallo,
    texto_inspeccion_fallida,
    texto_motivo_nodo,
    texto_problema,
    texto_problema_lote,
    textos_perfiles_fabrica,
)
from proxlaunch.interfaz.textos_b import (
    texto_confirmar_cerrar_con_espera_ip,
    texto_espera_ip_en_uno,
    texto_ip_en_uno,
)
from proxlaunch.interfaz.textos_d import texto_version_forzada_descartada
from proxlaunch.interfaz.textos_inventario import (
    texto_lote_en_deshacer_inventario,
    texto_sin_conexion_inventario,
    texto_sin_version_inventario,
)
from proxlaunch.interfaz.textos_t import ClaveSparse, clave_sparse, texto_aviso_reservas_lote
from proxlaunch.interfaz.trabajadores import (
    Lanzador,
    PuenteLote,
    PuenteRollback,
    armar_reintento,
    cancelar_espera_en_fondo,
    comprobar_dudosas_lote,
    comprobar_existencia,
    comprobar_vmid,
    conservar_config,
    continuar_lote,
    crear_espera_ip,
    descubrir_y_comprobar_permisos,
    deshacer_lotes,
    detectar_arquitectura,
    ejecutar_lote,
    escribir_informe_csv,
    guardar_ips,
    guardar_lote_guardado,
    hay_contrasena_pendiente,
    inspeccionar_lotes,
    leer_grupos_firewall,
    leer_lote_guardado,
    leer_reglas_grupo,
    leer_reservas_de_vm,
    leer_xml_libvirt,
    olvidar_secretos_de_filas,
    olvidar_secretos_de_plan,
    planificar_lote,
    reanudar_seguimiento,
    recargar_nodo,
    reintentar_ajustes_lote,
    reintentar_nodos,
    replanificar_lote,
    secretos_de_filas,
    secretos_de_plan,
    simular_lote,
    simular_reintento,
    storages_previos,
)
from proxlaunch.interfaz.vistas.barra_superior import BarraSuperior, cargar_svg, nombre_logotipo
from proxlaunch.interfaz.vistas.bloque_lote import BloqueLote
from proxlaunch.interfaz.vistas.campos import mensaje, poner_mensaje
from proxlaunch.interfaz.vistas.detalles_tecnicos import texto_detalles
from proxlaunch.interfaz.vistas.formulario_vm import FormularioVM
from proxlaunch.interfaz.vistas.lote_filas import PanelLoteFilas, texto_titulo_filas
from proxlaunch.interfaz.vistas.progreso import PanelProgreso
from proxlaunch.interfaz.vistas.progreso_lote import FaseLote, ProgresoLote, texto_barra
from proxlaunch.interfaz.vistas.resumen import ResumenVM, nombre_campo
from proxlaunch.interfaz.vistas.resumen_lote import ResumenLote
from proxlaunch.interfaz.vistas.selector_perfil import PanelAvisos, SelectorPerfil
from proxlaunch.nucleo.agente.espera import EsperaIp
from proxlaunch.nucleo.arquitectura.deteccion import forzar
from proxlaunch.nucleo.arquitectura.modelos import (
    Arquitectura,
    ArquitecturaNodo,
)
from proxlaunch.nucleo.capacidades import Capacidades, Funcion
from proxlaunch.nucleo.cloudinit.disponibilidad import disponibilidad_fase_b
from proxlaunch.nucleo.csv_importacion.interpretacion import filas_lote, interpretar
from proxlaunch.nucleo.csv_importacion.modelos import ResultadoImportacion, TablaCsv
from proxlaunch.nucleo.errores import CodigoError, ErrorProxLaunch, es_sesion_caducada
from proxlaunch.nucleo.firewall.modelos import LecturaGrupos, ReglaFirewall
from proxlaunch.nucleo.hardware_cluster.modelos import InfoHardwareCluster
from proxlaunch.nucleo.libvirt.correspondencias import proponer
from proxlaunch.nucleo.libvirt.modelos import DominioLibvirt
from proxlaunch.nucleo.lote.ajustes import tiene_ajustes_pendientes
from proxlaunch.nucleo.lote.constantes import (
    ACTUALIZACIONES_POR_S,
    ETIQUETA_APP,
    PLAN_MAX_EDAD_S,
    PREFIJO_ETIQUETA_LOTE,
    UMBRAL_CONFIRMACION_DOBLE,
    UMBRAL_PAUSA_ERRORES,
)
from proxlaunch.nucleo.lote.filas import (
    definicion_para_reintento,
    definicion_por_filas,
    reemplazar_fila,
    sin_filas,
    usa_nombre_de_plantilla,
)
from proxlaunch.nucleo.lote.informe import construir_informe, informe_desde_entradas
from proxlaunch.nucleo.lote.libro import Libro
from proxlaunch.nucleo.lote.modelos import (
    ESTADOS_CREADA,
    ESTADOS_DUDOSOS,
    ESTADOS_EN_CURSO,
    REGLAS_SPARSE,
    Algoritmo,
    CandidatoRollback,
    DefinicionLote,
    Destino,
    ElementoPlan,
    EntradaLibro,
    EstadoMV,
    EstadoRollback,
    InformeLote,
    MetadatosInforme,
    ModoDestino,
    MotivoPausa,
    MotivoReparto,
    PatronNombres,
    Plan,
    ResultadoRollback,
    ResultadoSimulacion,
)
from proxlaunch.nucleo.lote.motor import ControlLote
from proxlaunch.nucleo.lote.reconciliacion import AVISO_CREADA_TRAS_COMPROBAR
from proxlaunch.nucleo.lote.rollback import InspeccionRollback, ServicioRollback
from proxlaunch.nucleo.lotes_guardados.formato import lote_a_dict
from proxlaunch.nucleo.lotes_guardados.modelos import LoteGuardado
from proxlaunch.nucleo.lotes_guardados.revalidacion import (
    Desajuste,
    TipoDesajuste,
    desajustes,
    sustituir,
)
from proxlaunch.nucleo.modelos.catalogo import Contenido, DetallePlantilla
from proxlaunch.nucleo.modelos.inventario import TIPOS_ZFS, ConfigStorage, Inventario
from proxlaunch.nucleo.modelos.origen import DetalleClon
from proxlaunch.nucleo.modelos.tarea import Desenlace, Etapa, ResultadoCreacion
from proxlaunch.nucleo.modelos.vm import ConfiguracionVM, OrigenSO
from proxlaunch.nucleo.ocupacion.clasificacion import ocupacion_vm
from proxlaunch.nucleo.ocupacion.modelos import DiscoOcupacion
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM
from proxlaunch.nucleo.opciones.disponibilidad import disponibilidad_opciones
from proxlaunch.nucleo.opciones.disponibilidad_c import disponibilidad_fase_c
from proxlaunch.nucleo.opciones.disponibilidad_d import disponibilidad_fase_d
from proxlaunch.nucleo.opciones.modelos import (
    ContextoNotas,
    EstadoOpcion,
    EstadoPools,
    OpcionA,
    OpcionC,
    PoolsServidor,
)
from proxlaunch.nucleo.opciones.notas import usuario_para_notas
from proxlaunch.nucleo.opciones.preparacion import preparar_elemento
from proxlaunch.nucleo.origen.storages import candidatos_servidor
from proxlaunch.nucleo.perfiles_maquina.almacen import AlmacenPerfilesMaquina
from proxlaunch.nucleo.perfiles_maquina.aplicar import (
    aplicar_perfil,
    config_desde_configuracion,
    hardware_igual,
)
from proxlaunch.nucleo.perfiles_maquina.compatibilidad import evaluar_compatibilidad
from proxlaunch.nucleo.perfiles_maquina.fabrica import perfiles_fabrica
from proxlaunch.nucleo.perfiles_maquina.modelos import ID_PREDETERMINADO, PerfilMaquina
from proxlaunch.nucleo.persistencia.huellas import RepositorioHuellas
from proxlaunch.nucleo.persistencia.perfiles import RepositorioPerfiles
from proxlaunch.nucleo.persistencia.preferencias import (
    Modo,
    Preferencias,
    RepositorioPreferencias,
    Tema,
)
from proxlaunch.nucleo.persistencia.rutas import crear_carpeta_privada
from proxlaunch.nucleo.persistencia.secretos import AlmacenSecretos
from proxlaunch.nucleo.reloj import Reloj, RelojCalendario, RelojCalendarioSistema
from proxlaunch.nucleo.secreto import Secreto
from proxlaunch.nucleo.servicios.conexion import CodigoAviso, ServicioConexion, Sesion
from proxlaunch.nucleo.servicios.creacion import ServicioCreacion
from proxlaunch.nucleo.servicios.descubrimiento import (
    actualizar_config_storages,
    releer_config_storages,
)
from proxlaunch.nucleo.validacion import Severidad, validar_vm

_log = logging.getLogger("proxlaunch.interfaz.ventana")


@dataclass
class Dependencias:
    """Servicios del núcleo que usa la interfaz (se inyectan para poder probar sin red)."""

    servicio_conexion: ServicioConexion
    perfiles: RepositorioPerfiles
    huellas: RepositorioHuellas
    secretos: AlmacenSecretos
    preferencias: RepositorioPreferencias
    reloj: Reloj
    gestor_tema: GestorTema
    # Carpeta de los informes parciales (``Rutas.informes``); obligatoria para que ningún
    # camino de escritura salga de ``Rutas``.
    directorio_informes: Path
    # Carpeta sugerida para guardar lotes (``Rutas.lotes``); obligatoria, como la de informes.
    directorio_lotes: Path
    # Permite ajustar el intervalo de sondeo (por defecto el del núcleo).
    fabrica_creacion: Callable[[Sesion], ServicioCreacion] | None = None
    # Perfiles de máquina (MVP 3). Si no se inyecta, la ventana crea el almacén junto al archivo
    # de perfiles de conexión y lo carga. Uno inyectado debe venir ya cargado (``cargar()``).
    perfiles_maquina: AlmacenPerfilesMaquina | None = None
    # Versión que se escribe en los archivos propios (``app_version``).
    version_app: str = __version__
    # Fecha de las notas de origen (fase A); por defecto la hora local del sistema.
    reloj_calendario: RelojCalendario | None = None


# Estados que permiten reintentar la máquina en un lote nuevo: nunca se creó (RF-L21).
_ESTADOS_REINTENTABLES = frozenset(
    {EstadoMV.NO_ENVIADA, EstadoMV.NO_CREADA_SEGURA, EstadoMV.ERROR, EstadoMV.PENDIENTE}
)
_ETAPA_POR_ESTADO = {
    EstadoMV.VALIDANDO: Etapa.VALIDANDO,
    EstadoMV.ENVIANDO: Etapa.ENVIANDO,
    EstadoMV.CREANDO: Etapa.CREANDO,
    EstadoMV.AJUSTANDO: Etapa.AJUSTANDO,
    EstadoMV.COMPROBANDO: Etapa.COMPROBANDO,
}
_DESENLACE_POR_ESTADO = {
    EstadoMV.OK: Desenlace.OK,
    EstadoMV.CON_AVISOS: Desenlace.CON_AVISOS,
    EstadoMV.ERROR: Desenlace.ERROR,
    EstadoMV.PARCIAL: Desenlace.PARCIAL,
    EstadoMV.TIEMPO_AGOTADO: Desenlace.TIEMPO_AGOTADO,
    EstadoMV.CONEXION_PERDIDA: Desenlace.CONEXION_PERDIDA,
    EstadoMV.EXISTE_SIN_CONFIRMAR_PROPIEDAD: Desenlace.CONEXION_PERDIDA,
    EstadoMV.NO_ENVIADA: Desenlace.CANCELADO,
    EstadoMV.NO_CREADA_SEGURA: Desenlace.CANCELADO,
}


@dataclass
class _Lote:
    """Lote en pantalla: su plan, su control y lo necesario para deshacer o informar."""

    plan: Plan
    inv: Inventario
    sesion: Sesion
    perfil_id: str | None
    control: ControlLote
    puente: PuenteLote
    modo_uno: bool
    libro: Libro | None = None
    terminado: bool = False
    cancelando: bool = False
    pausa_mostrada: bool = False
    dialogo_pausa: DialogoPausaLote | None = None
    continuacion: AccionPausa | None = None
    esperando_reconexion: bool = False
    deshaciendo: bool = False
    inspeccionando: bool = False  # Deshacer: comprobando encendidas y protegidas (solo GET)
    control_rollback: ControlLote | None = None
    puente_rollback: PuenteRollback | None = None
    resultados_rollback: list[ResultadoRollback] = field(default_factory=list)
    cerrado: bool = False
    # Fase B (B3): una ``EsperaIp`` por ejecución del motor, cada una en su propio hilo, y cuántas
    # siguen vivas. Deshacer y «Dejar de esperar la IP» las cancelan.
    esperas: list[EsperaIp] = field(default_factory=list)
    esperas_vivas: int = 0


@dataclass
class _OrigenLote:
    """De dónde salió el lote que hay en pantalla (importación CSV o archivo de lote).

    ``tipo``: ``"csv"`` o ``"guardado"``. ``nombre`` es el nombre del archivo (CSV) o del lote
    (guardado), nunca una ruta. Del CSV se conservan la tabla y el resultado para «Revisar
    filas…» sin releer el archivo y el total de filas del archivo («N de N+M», CA-C07.2).
    """

    tipo: str
    nombre: str
    tabla: TablaCsv | None = None
    resultado: ResultadoImportacion | None = None
    total_filas: int = 0


# Huella de «hay cambios sin guardar» para un lote importado de CSV que nunca se guardó.
_SIN_GUARDAR: dict[str, object] = {}


def _avisos_a_confirmar(plan: Plan) -> dict[tuple[str, str], tuple[float, ...]]:
    """Avisos que el usuario confirma con casilla: V-T01/V-T02 por storage (discos y GiB) y los
    V-L10 confirmables (bytes pedidos). La clave es ``(regla, storage)``."""
    avisos: dict[tuple[str, str], tuple[float, ...]] = {}
    for p in plan.problemas:
        storage = p.params.get("storage", "")
        try:
            if p.regla in REGLAS_SPARSE:
                avisos[(p.regla, storage)] = (
                    float(p.params.get("discos", "0")),
                    float(p.params.get("gib", "0")),
                )
            elif p.regla == "V-L10" and p.severidad == Severidad.AVISO_CONFIRMABLE:
                avisos[(p.regla, f"{p.params.get('ambito', '')}/{storage}")] = (
                    float(p.params.get("pedido_bytes", "0")),
                )
        except ValueError:
            avisos[(p.regla, storage)] = (float("inf"),)  # dato ilegible: se trata como distinto
    return avisos


def _confirmacion_nueva(antes: Plan, despues: Plan) -> tuple[bool, bool]:
    """``(sparse, thin)``: ¿el plan nuevo trae avisos de confirmación que el anterior no tenía, o
    con más discos o más GiB? La casilla que marcó el usuario no vale para ellos."""
    previos = _avisos_a_confirmar(antes)
    sparse = thin = False
    for clave, valor in _avisos_a_confirmar(despues).items():
        anterior = previos.get(clave)
        if anterior is not None and not any(n > a for n, a in zip(valor, anterior, strict=True)):
            continue
        if clave[0] in REGLAS_SPARSE:
            sparse = True
        else:
            thin = True
    return sparse, thin


def diferencia_planes(antes: Plan, despues: Plan) -> str:
    """Texto breve de lo que cambió entre dos planes; vacío si son equivalentes (CA-L10.6)."""
    cambios: list[str] = []
    if despues.bloqueado and not antes.bloqueado:
        cambios.append(
            QCoreApplication.translate(
                "VentanaPrincipal", "ahora hay errores que impiden crear el lote"
            )
        )
    nuevo_sparse, nuevo_thin = _confirmacion_nueva(antes, despues)
    if nuevo_sparse:
        cambios.append(
            QCoreApplication.translate(
                "VentanaPrincipal",
                "ahora hay discos en ZFS sin sparse que debes confirmar",
            )
        )
    if nuevo_thin:
        cambios.append(
            QCoreApplication.translate(
                "VentanaPrincipal", "ahora hay un exceso de espacio que debes confirmar"
            )
        )
    previos = {e.indice: e for e in antes.elementos}
    for e in despues.elementos:
        a = previos.get(e.indice)
        if a is None:
            continue
        if a.vmid != e.vmid:
            cambios.append(
                QCoreApplication.translate(
                    "VentanaPrincipal", "el número {a} ya no está libre (ahora se usa el {b})"
                ).format(a=a.vmid, b=e.vmid)
            )
        elif a.nodo != e.nodo:
            cambios.append(
                QCoreApplication.translate("VentanaPrincipal", "«{n}» pasa de {a} a {b}").format(
                    n=e.nombre, a=a.nodo, b=e.nodo
                )
            )
    if len(cambios) > 3:
        resto = len(cambios) - 3
        cambios = [
            *cambios[:3],
            QCoreApplication.translate("VentanaPrincipal", "y %n cambios más", None, resto),
        ]
    return "; ".join(cambios)


def _ip_fija_de(cfg: ConfiguracionVM) -> str | None:
    """IP fija (CIDR) de la primera tarjeta si cloud-init la fijó; sirve para explicar un
    «la IP no coincide» (B3)."""
    ci = cfg.cloudinit
    tarjeta = ci.tarjeta(0) if ci is not None else None
    return tarjeta.ip if tarjeta is not None and tarjeta.ip else None


def _ocupacion_de(cfg: ConfiguracionVM, inv: Inventario) -> tuple[DiscoOcupacion, ...]:
    """Etiquetas de ocupación de los discos de ``cfg``; si los datos aún no valen (formulario a
    medias) no hay etiquetas: lo que esté mal ya lo marca la validación."""
    try:
        return ocupacion_vm(cfg, inv)
    except (AttributeError, TypeError, ValueError, KeyError, ErrorProxLaunch):
        return ()


class VentanaPrincipal(QMainWindow):
    """Orquesta conexión, descubrimiento, validación en vivo y creación de la MV."""

    def __init__(self, deps: Dependencias, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("ProxLaunch"))
        self.resize(QSize(1240, 820))
        self.setMinimumSize(QSize(1000, 640))
        self._deps = deps
        self._prefs: Preferencias = deps.preferencias.cargar()
        self._lanzador = Lanzador(self)
        self.origen = ControladorOrigen(self._lanzador, deps.perfiles, deps.reloj, self)
        self._sesion: Sesion | None = None
        self._inv: Inventario | None = None
        self._perfil_id: str | None = None
        self._formulario_listo = False
        self._creando = False
        self._cfg_creacion: ConfiguracionVM | None = None
        self._ultimo_resultado: ResultadoCreacion | None = None
        self._bloqueo_permiso: str | None = None
        self._dialogo_conexion: DialogoConexion | None = None
        self._descubriendo = False
        self._upid_recibido: str | None = None
        self._errores_sesion: list[str] = []
        self._avisos_extra: list[str] = []
        # Lotes (MVP 2).
        self._lote: _Lote | None = None
        self._lotes_previos: list[_Lote] = []  # lotes anteriores de la sesión (CA-L21.4)
        self._planificando = False
        self._gen_plan = 0  # cada cancelación lo sube y descarta lo que aún llegue (CA-L11.10)
        self._iniciando_lote = False
        self._plan_mostrado: Plan | None = None
        self._reintento: tuple[ElementoPlan, ...] | None = None
        self._nodo_reintento: str | None = None
        self._fin_uno_inicial = False
        self._sin_etiquetas_forzado = False
        self._aviso_informe_parcial: str | None = None
        self._tomar_aviso_informe_parcial()
        # Perfiles de máquina y lotes guardados (MVP 3).
        self._almacen_perfiles = self._preparar_almacen_perfiles()
        self._cfg_ultima_aplicada: ConfiguracionVM | None = None  # base de «(modificado)»
        self._aplicando = False  # se está volcando un perfil o un lote en el formulario
        self._origen_lote: _OrigenLote | None = None
        self._ruta_lote: Path | None = None  # archivo desde el que se abrió o donde se guardó
        self._huella_guardada: dict[str, object] | None = None  # None = nada que proteger
        self._hay_problemas = False
        # Fase A: última disponibilidad aplicada al formulario y código de lote de la MV individual
        # que se está preparando (el mismo en la validación en vivo y al crear).
        self._opciones_aplicadas: tuple[dict[OpcionA, EstadoOpcion], PoolsServidor] | None = None
        self._id_lote_previo: str | None = None
        self._cierre_confirmado = False
        self._guardando_para_cerrar = False  # escritura asíncrona de «Guardar y cerrar» en curso
        # Fase B: asistente «Crear plantilla desde imagen cloud» abierto y línea de IP de una sola
        # máquina (para sustituirla cuando llega el resultado de la espera).
        self._dialogo_b2: DialogoPlantillaImagen | None = None
        self._linea_ip_uno = ""
        # Fase C (C1): diálogo «Lotes en el servidor» y códigos de lote que está borrando (DT-C16).
        self._dialogo_inventario: DialogoInventarioLotes | None = None
        self._codigos_en_deshacer_inventario: set[str] = set()
        # Fase D: asistente «Importar desde libvirt» abierto, generación de sus lecturas (un
        # resultado de otra sesión o de otro archivo se descarta) y la versión forzada anterior a
        # la mínima que se descartó al cargar las preferencias (V-D03, se avisa una sola vez).
        self._dialogo_libvirt: DialogoImportarLibvirt | None = None
        self._gen_libvirt = 0
        self._version_descartada: str | None = getattr(
            deps.preferencias, "version_forzada_descartada", None
        )

        self._construir()
        self._crear_menus()
        self._timer_validar = QTimer(self)
        self._timer_validar.setSingleShot(True)
        self._timer_validar.setInterval(0)
        self._timer_validar.timeout.connect(self._revalidar)
        self.formulario.cambiado.connect(self._timer_validar.start)
        self.formulario.cambiado.connect(self._al_cambiar_formulario)
        self.selector_perfil.perfil_elegido.connect(self._al_elegir_perfil)
        self.selector_perfil.guardar_solicitado.connect(self._guardar_perfil)
        self.selector_perfil.actualizar_solicitado.connect(self._actualizar_perfil)
        self.selector_perfil.administrar_solicitado.connect(self._administrar_perfiles)
        self.panel_filas.resumen_solicitado.connect(self._ver_resumen_lote)
        self.panel_filas.revisar_solicitado.connect(self._revisar_filas)
        self.panel_filas.guardar_solicitado.connect(lambda: self._guardar_lote())
        self.panel_filas.salir_solicitado.connect(self._salir_de_por_filas)
        self.panel_filas.quitar_solicitado.connect(self._quitar_filas)
        self.panel_no_encaja.sustitucion_pedida.connect(self._sustituir_desajuste)
        self.resumen_lote.quitar_excedentes_solicitado.connect(self._quitar_filas_que_no_caben)
        self.resumen_lote.asignar_automatico_solicitado.connect(self._asignar_automaticamente)
        self.formulario.nodo_elegido.connect(self._al_elegir_nodo)
        # Fase C (RF-C3.2, RF-C3.11): las lecturas de grupos y reglas se hacen en trabajadores.
        self.formulario.pide_grupos_firewall.connect(self._al_pedir_grupos_firewall)
        self.formulario.pide_reglas_grupo.connect(self._al_pedir_reglas_grupo)
        self.formulario.vmid_confirmado.connect(self._al_confirmar_vmid)
        # Fase D: el formulario pide modelos de CPU y mapeos (RNF-D4) y el usuario puede fijar la
        # arquitectura de un servidor; las lecturas van en trabajadores (RNF-D6).
        self.formulario.pide_cpus.connect(self._al_pedir_cpus)
        self.formulario.pide_mapeos.connect(self._al_pedir_mapeos)
        self.formulario.arquitectura_forzada.connect(self._al_forzar_arquitectura)
        self.formulario.selector_origen.pedir_libvirt.connect(self._abrir_importar_libvirt)
        self.resumen.crear_solicitado.connect(self._crear)
        self.bloque_lote.cambiado.connect(self._timer_validar.start)
        self.bloque_lote.cambiado.connect(self._al_editar_plantilla)
        self.formulario.cambiado.connect(self._al_editar_plantilla)
        self.bloque_lote.destino_cambiado.connect(self._al_cambiar_destino_lote)
        self.resumen_lote.simular_solicitado.connect(self._simular)
        self.resumen_lote.crear_solicitado.connect(self._crear_lote_solicitado)
        self.resumen_lote.reducir_solicitado.connect(self._reducir)
        self.resumen_lote.volver_solicitado.connect(self._volver_del_resumen)
        self.resumen_lote.cancelar_solicitado.connect(self._cancelar_preparacion)
        self.resumen_lote.informe_simulacion_solicitado.connect(self._informe_simulacion)
        self.resumen_lote.nodo_reintento_cambiado.connect(self._al_cambiar_nodo_reintento)
        self.progreso_lote.cancelar_solicitado.connect(self._cancelar_lote)
        self.progreso_lote.dejar_de_esperar_solicitado.connect(self._dejar_de_esperar)
        self.progreso_lote.comprobar_dudosas_solicitado.connect(self._comprobar_dudosas)
        self.progreso_lote.comprobar_una_solicitado.connect(
            lambda vmid: self._comprobar_dudosas(frozenset({vmid}))
        )
        self.progreso_lote.deshacer_solicitado.connect(self._deshacer)
        self.progreso_lote.reintentar_ajustes_solicitado.connect(self._reintentar_ajustes)
        self.progreso_lote.reintentar_solicitado.connect(lambda: self._reintentar_pendientes())
        self.progreso_lote.informe_solicitado.connect(self._mostrar_informe)
        self.progreso_lote.decidir_pausa_solicitado.connect(self._decidir_pausa)
        self.progreso_lote.dejar_de_esperar_ip_solicitado.connect(self._dejar_de_esperar_ip)
        self.progreso.dejar_de_esperar_ip_solicitado.connect(self._dejar_de_esperar_ip)
        self.progreso_lote.exportar_ips_solicitado.connect(self._exportar_ips)
        self.progreso_lote.volver_solicitado.connect(self._volver_de_lote)
        self.progreso.deshacer_solicitado.connect(self._deshacer)
        self._timer_lote = QTimer(self)
        self._timer_lote.setInterval(max(1, 1000 // ACTUALIZACIONES_POR_S))
        self._timer_lote.timeout.connect(self._tick_lote)
        self.progreso.crear_otra.connect(self._crear_otra)
        self.progreso.crear_sin_etiquetas.connect(self._preparar_sin_etiquetas)
        self.progreso.reintentar_ajustes_solicitado.connect(self._reintentar_ajustes_uno)
        self.progreso.seguir_esperando.connect(lambda: self._reanudar(una_vez=False))
        self.progreso.comprobar_ahora.connect(lambda: self._reanudar(una_vez=True))
        self.progreso.volver.connect(self._volver_al_formulario)
        deps.gestor_tema.tema_cambiado.connect(self._al_cambiar_tema)
        self._enlazar_origen()
        self.bloque_lote.establecer_modo(self._prefs.modo == Modo.AVANZADO)
        self.formulario.establecer_modo(self._prefs.modo == Modo.AVANZADO)
        self.origen.establecer_modo(self._prefs.modo == Modo.AVANZADO)
        self.selector_perfil.establecer_modo(self._prefs.modo == Modo.AVANZADO)
        self.selector_perfil.establecer_perfiles(self._almacen_perfiles.todos(), None)
        self._actualizar_acciones()
        self._al_cambiar_tema(deps.gestor_tema.tema_actual)
        self.statusBar().showMessage(self.tr("Sin conexión"))
        # Tamaño y mínimo pedidos, acotados al área útil de la pantalla donde se abre.
        self.ajuste_pantalla = limitar_a_pantalla(
            self, self._paginas, tamano_deseado=QSize(1240, 820)
        )

    # --- Construcción -----------------------------------------------------------------

    def _construir(self) -> None:
        central = QWidget()
        capa = QVBoxLayout(central)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(0)
        self.barra = BarraSuperior()
        capa.addWidget(self.barra)
        self._paginas = QStackedWidget()
        # Las páginas van en un área desplazable: si la pantalla es pequeña se desplazan con
        # barras y la barra superior queda fija. El centralWidget sigue siendo ``central``.
        capa.addWidget(crear_area_desplazable(self._paginas), 1)
        self.setCentralWidget(central)

        # Página 0: bienvenida.
        bienvenida = QWidget()
        cb = QVBoxLayout(bienvenida)
        cb.addStretch(1)
        self._logo_bienvenida = QLabel()
        self._logo_bienvenida.setAlignment(Qt.AlignmentFlag.AlignCenter)
        titulo = QLabel(self.tr("Conecta con tu servidor Proxmox para empezar"))
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fuente = titulo.font()
        fuente.setPointSize(fuente.pointSize() + 4)
        titulo.setFont(fuente)
        self.boton_conectar = QPushButton(self.tr("Conectar..."))
        self.boton_conectar.setProperty("primario", True)
        self.boton_conectar.clicked.connect(lambda: self.abrir_conexion())
        cb.addWidget(self._logo_bienvenida)
        cb.addWidget(titulo)
        cb.addWidget(self.boton_conectar, 0, Qt.AlignmentFlag.AlignCenter)
        cb.addStretch(2)
        self._paginas.addWidget(bienvenida)

        # Página 1: trabajo.
        trabajo = QWidget()
        ct = QVBoxLayout(trabajo)
        ct.setContentsMargins(10, 8, 10, 8)
        self._zona_avisos = QVBoxLayout()
        ct.addLayout(self._zona_avisos)
        fila = QHBoxLayout()
        self.boton_actualizar = QPushButton(self.tr("Actualizar"))
        self.boton_actualizar.clicked.connect(lambda: self._descubrir())
        self._estado_descubrimiento = QLabel()
        self._estado_descubrimiento.setProperty("secundario", True)
        self.boton_reintentar = QPushButton(self.tr("Reintentar"))
        self.boton_reintentar.clicked.connect(self._reintentar_nodos)
        self.boton_reintentar.hide()
        fila.addWidget(self.boton_actualizar)
        fila.addWidget(self._estado_descubrimiento, 1)
        fila.addWidget(self.boton_reintentar)
        ct.addLayout(fila)
        self._nodos_fallidos = mensaje(aviso=True)
        ct.addWidget(self._nodos_fallidos)

        self.formulario = FormularioVM()
        self.bloque_lote = BloqueLote()
        self.selector_perfil = SelectorPerfil()
        self.panel_filas = PanelLoteFilas()
        self.panel_filas.hide()
        self.panel_no_encaja = PanelLoteNoEncaja()
        self.panel_avisos_archivo = PanelAvisos(self.tr("Avisos del archivo"))
        izquierda = QWidget()
        ci = QVBoxLayout(izquierda)
        ci.setContentsMargins(0, 0, 0, 0)
        ci.addWidget(self.selector_perfil)
        ci.addWidget(self.panel_avisos_archivo)
        ci.addWidget(self.panel_no_encaja)
        ci.addWidget(self.bloque_lote)
        ci.addWidget(self.formulario)
        ci.addWidget(self.panel_filas, 1)
        zona = AreaInterna()
        zona.setWidgetResizable(True)
        zona.setFrameShape(QFrame.Shape.NoFrame)
        zona.setWidget(izquierda)
        derecha = QWidget()
        cd = QVBoxLayout(derecha)
        cd.setContentsMargins(0, 0, 0, 0)
        self.resumen = ResumenVM()
        self.progreso = PanelProgreso()
        cd.addWidget(self.resumen)
        cd.addWidget(self.progreso)
        cd.addStretch(1)
        zona_derecha = AreaInterna()
        zona_derecha.setWidgetResizable(True)
        zona_derecha.setFrameShape(QFrame.Shape.NoFrame)
        zona_derecha.setWidget(derecha)
        self.resumen_lote = ResumenLote()
        self.progreso_lote = ProgresoLote()
        self._pila_derecha = QStackedWidget()
        self._pila_derecha.addWidget(zona_derecha)  # 0: resumen y progreso de una máquina
        for pagina in (self.resumen_lote, self.progreso_lote):  # 1 y 2: lotes
            area = AreaInterna()
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.Shape.NoFrame)
            area.setWidget(pagina)
            self._pila_derecha.addWidget(area)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.addWidget(zona)
        divisor.addWidget(self._pila_derecha)
        divisor.setStretchFactor(0, 3)
        divisor.setStretchFactor(1, 2)
        ct.addWidget(divisor, 1)
        self._paginas.addWidget(trabajo)

    def _crear_menus(self) -> None:
        barra = self.menuBar()
        m_archivo = barra.addMenu(self.tr("&Archivo"))
        a_conectar = QAction(self.tr("Conectar..."), self)
        a_conectar.setShortcut(QKeySequence("Ctrl+K"))
        a_conectar.triggered.connect(lambda: self.abrir_conexion())
        a_cerrar = QAction(self.tr("Cerrar sesión"), self)
        a_cerrar.triggered.connect(self._cerrar_sesion)
        a_salir = QAction(self.tr("Salir"), self)
        a_salir.setShortcut(QKeySequence.StandardKey.Quit)
        a_salir.triggered.connect(self.close)
        self._accion_ultimo_lote = QAction(self.tr("Ver el último lote"), self)
        self._accion_ultimo_lote.setEnabled(False)
        self._accion_ultimo_lote.triggered.connect(self._ver_ultimo_lote)
        self._accion_archivos_subidos = QAction(self.tr("Archivos subidos en esta sesión…"), self)
        self._accion_archivos_subidos.triggered.connect(self._ver_archivos_subidos)
        self._accion_inventario = QAction(self.tr("Lotes en el servidor…"), self)
        self._accion_inventario.triggered.connect(self._abrir_inventario)
        self._accion_inventario.setEnabled(False)
        self._accion_plantilla_imagen = QAction(
            self.tr("Crear plantilla desde imagen cloud…"), self
        )
        self._accion_plantilla_imagen.triggered.connect(self._abrir_plantilla_imagen)
        self._accion_plantilla_imagen.setEnabled(False)
        self._accion_importar_libvirt = QAction(self.tr("Importar desde libvirt…"), self)
        self._accion_importar_libvirt.triggered.connect(self._abrir_importar_libvirt)
        self._accion_importar_libvirt.setEnabled(False)
        m_archivo.addActions(
            [
                a_conectar,
                a_cerrar,
                self._accion_ultimo_lote,
                self._accion_archivos_subidos,
                self._accion_inventario,
                self._accion_plantilla_imagen,
                self._accion_importar_libvirt,
            ]
        )
        m_archivo.addSeparator()
        m_archivo.addAction(a_salir)

        m_lote = barra.addMenu(self.tr("&Lote"))
        self._accion_abrir_lote = QAction(self.tr("Abrir lote…"), self)
        self._accion_abrir_lote.setShortcut(QKeySequence("Ctrl+O"))
        self._accion_abrir_lote.triggered.connect(self._abrir_lote)
        self._accion_guardar_lote = QAction(self.tr("Guardar lote…"), self)
        self._accion_guardar_lote.setShortcut(QKeySequence("Ctrl+S"))
        self._accion_guardar_lote.triggered.connect(lambda: self._guardar_lote())
        self._accion_guardar_lote_como = QAction(self.tr("Guardar lote como…"), self)
        self._accion_guardar_lote_como.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self._accion_guardar_lote_como.triggered.connect(lambda: self._guardar_lote(como=True))
        self._accion_importar_csv = QAction(self.tr("Importar desde CSV…"), self)
        self._accion_importar_csv.triggered.connect(self._importar_csv)
        self._accion_plantilla_csv = QAction(self.tr("Descargar plantilla CSV…"), self)
        self._accion_plantilla_csv.triggered.connect(self._descargar_plantilla_csv)
        self._accion_informe_csv = QAction(self.tr("Guardar el informe del lote como CSV…"), self)
        self._accion_informe_csv.triggered.connect(self._guardar_informe_csv)
        m_lote.addActions([self._accion_abrir_lote, self._accion_guardar_lote])
        m_lote.addAction(self._accion_guardar_lote_como)
        m_lote.addSeparator()
        m_lote.addActions([self._accion_importar_csv, self._accion_plantilla_csv])
        m_lote.addSeparator()
        m_lote.addAction(self._accion_informe_csv)

        m_perfiles = barra.addMenu(self.tr("&Perfiles"))
        self._accion_guardar_perfil = QAction(self.tr("Guardar como perfil de máquina…"), self)
        self._accion_guardar_perfil.triggered.connect(self._guardar_perfil)
        self._accion_administrar_perfiles = QAction(self.tr("Administrar perfiles…"), self)
        self._accion_administrar_perfiles.triggered.connect(self._administrar_perfiles)
        self._accion_administrar_perfiles.setVisible(self._prefs.modo == Modo.AVANZADO)
        m_perfiles.addActions([self._accion_guardar_perfil, self._accion_administrar_perfiles])

        m_ver = barra.addMenu(self.tr("&Ajustes"))
        self._accion_recordados = QAction(self.tr("Almacenamientos recordados…"), self)
        self._accion_recordados.triggered.connect(lambda: self.origen.revisar_recordados(self))
        m_ver.addAction(self._accion_recordados)
        m_tema = m_ver.addMenu(self.tr("Tema"))
        self._grupo_tema = QActionGroup(self)
        self._acciones_tema: dict[ModoTema, QAction] = {}
        for modo, texto in (
            (ModoTema.AUTOMATICO, self.tr("Automático")),
            (ModoTema.OSCURO, self.tr("Oscuro")),
            (ModoTema.CLARO, self.tr("Claro")),
        ):
            accion = QAction(texto, self, checkable=True)
            accion.setChecked(self._deps.gestor_tema.modo == modo)
            accion.triggered.connect(lambda _c=False, m=modo: self.establecer_tema(m))
            self._grupo_tema.addAction(accion)
            m_tema.addAction(accion)
            self._acciones_tema[modo] = accion
        m_modo = m_ver.addMenu(self.tr("Modo"))
        self._grupo_modo = QActionGroup(self)
        self._acciones_modo: dict[Modo, QAction] = {}
        for modo_i, texto in (
            (Modo.BASICO, self.tr("Básico")),
            (Modo.AVANZADO, self.tr("Avanzado")),
        ):
            accion = QAction(texto, self, checkable=True)
            accion.setChecked(self._prefs.modo == modo_i)
            accion.triggered.connect(lambda _c=False, m=modo_i: self.establecer_modo(m))
            self._grupo_modo.addAction(accion)
            m_modo.addAction(accion)
            self._acciones_modo[modo_i] = accion

        m_ayuda = barra.addMenu(self.tr("A&yuda"))
        a_guia = QAction(self.tr("¿Cómo creo un API Token?"), self)
        a_guia.triggered.connect(
            lambda: self._mostrar_y_borrar(
                DialogoGuiaToken(
                    self,
                    caps=self._caps_sesion(),
                    almacen_snippets=self.formulario.almacen_snippets(),
                )
            )
        )
        a_acerca = QAction(self.tr("Acerca de ProxLaunch"), self)
        a_acerca.triggered.connect(
            lambda: self._mostrar_y_borrar(
                DialogoAcercaDe(self._deps.gestor_tema.tema_actual, self)
            )
        )
        self._accion_capacidades = QAction(self.tr("Qué puedo hacer en este servidor…"), self)
        self._accion_capacidades.triggered.connect(
            self.formulario.selector_origen.abrir_capacidades
        )
        m_ayuda.addActions([self._accion_capacidades, a_guia, a_acerca])

    @staticmethod
    def _mostrar_y_borrar(dialogo: QDialog) -> None:
        dialogo.exec()
        dialogo.deleteLater()

    # --- Ajustes persistentes ---------------------------------------------------------

    def establecer_tema(self, modo: ModoTema) -> None:
        """Cambia el tema y lo guarda (RF-22)."""
        self._deps.gestor_tema.establecer_modo(modo)
        self._prefs.tema = Tema(modo.value)
        self._guardar_preferencias()
        self._acciones_tema[modo].setChecked(True)

    def establecer_modo(self, modo: Modo) -> None:
        """Cambia entre básico y avanzado sin perder lo escrito (RF-24) y lo guarda."""
        self._prefs.modo = modo
        self._guardar_preferencias()
        self._acciones_modo[modo].setChecked(True)
        self.formulario.establecer_modo(modo == Modo.AVANZADO)
        self.origen.establecer_modo(modo == Modo.AVANZADO)
        self.bloque_lote.establecer_modo(modo == Modo.AVANZADO)
        self.selector_perfil.establecer_modo(modo == Modo.AVANZADO)
        self._accion_administrar_perfiles.setVisible(modo == Modo.AVANZADO)
        self._actualizar_barra()
        self._timer_validar.start()

    def _guardar_preferencias(self) -> None:
        try:
            self._deps.preferencias.guardar(self._prefs)
        except OSError:
            _log.exception("No se pudieron guardar las preferencias")

    def _al_cambiar_tema(self, tema: str) -> None:
        pixmap = cargar_svg(nombre_logotipo(tema), QSize(240, 148), self.devicePixelRatioF())
        self._logo_bienvenida.setPixmap(pixmap)
        self.barra.actualizar_logo(tema)
        self.progreso_lote.establecer_tema(tema)
        self.origen.establecer_tema(tema)

    def _enlazar_origen(self) -> None:
        """Conecta el selector del formulario con el controlador del origen del SO."""
        self.origen.enlazar(self.formulario.selector_origen, self.formulario.nodo_efectivo)
        self.origen.catalogo_cargado.connect(lambda _c: self._timer_validar.start())
        self.origen.fallo.connect(lambda e: self._manejar_fallo(e, durante="al leer el catálogo"))
        self.origen.mensaje.connect(self.statusBar().showMessage)
        self.origen.storage_mv_elegido.connect(self.formulario.usar_storage_mv)
        self.origen.hardware_leido.connect(self._al_leer_hardware)
        self.origen.transferencia_terminada.connect(lambda _r: self._timer_validar.start())

    @property
    def avanzado(self) -> bool:
        return self._prefs.modo == Modo.AVANZADO

    # --- Conexión ---------------------------------------------------------------------

    def abrir_conexion(self, motivo: str | None = None) -> None:
        """Abre el diálogo de conexión (sin perder el formulario, CA-03.3).

        Si el usuario la pide con un lote con cambios sin guardar, antes se le pregunta (RF-G08).
        """
        if motivo is None and self._sesion is not None and self._hay_cambios_sin_guardar():
            self._confirmar_cambios(lambda: self._abrir_conexion(None))
            return
        self._abrir_conexion(motivo)

    def _abrir_conexion(self, motivo: str | None) -> None:
        if self._dialogo_conexion is not None or self._creando or self._lote_bloquea_conexion():
            return
        dialogo = DialogoConexion(
            self._deps.servicio_conexion,
            self._deps.perfiles,
            self._deps.huellas,
            self._deps.secretos,
            self._lanzador,
            candidatos_storage=self._candidatos_storage(),
            avanzado=self.avanzado,
            version_forzada=self._prefs.version_forzada,
            perfil_id=self._perfil_id,
            motivo=motivo,
            aviso_version=(
                None
                if self._version_descartada is None
                else texto_version_forzada_descartada(self._version_descartada)
            ),
            parent=self,
        )
        self._dialogo_conexion = dialogo
        self._version_descartada = None  # V-D03: se muestra una sola vez por arranque
        dialogo.accepted.connect(lambda: self._al_conectar(dialogo))
        dialogo.finished.connect(lambda _r: self._dialogo_cerrado(dialogo))
        dialogo.open()

    def _candidatos_storage(self) -> dict[Contenido, tuple[str, ...]]:
        """Almacenamientos del servidor conectado, para elegir cuál recordar (RF-O05)."""
        inv = self._inv
        if inv is None:
            return {}
        return {c: candidatos_servidor(inv, c) for c in Contenido}

    def _dialogo_cerrado(self, dialogo: DialogoConexion) -> None:
        self._dialogo_conexion = None
        dialogo.deleteLater()
        lote = self._lote
        if lote is not None and lote.esperando_reconexion and not lote.cerrado:
            # Se cerró el diálogo sin reconectar: el lote queda detenido con sus pendientes.
            lote.esperando_reconexion = False
            self._finalizar_lote()

    def _al_conectar(self, dialogo: DialogoConexion) -> None:
        sesion = dialogo.sesion
        perfil = dialogo.perfil_conectado
        if sesion is None or perfil is None:
            return
        cambio_perfil = perfil.id != self._perfil_id
        self._version_descartada = None  # V-D03 ya se mostró en el diálogo: una sola vez
        self._cerrar_dialogo_libvirt()  # una sesión nueva: lo leído del XML es de la anterior
        self._sesion = sesion
        self._perfil_id = perfil.id
        self.origen.establecer_sesion(sesion, None if cambio_perfil else self._inv)
        # RF-B5.2: lo que se pide al administrador depende de la versión conectada.
        self.formulario.selector_origen.establecer_texto_administrador(
            texto_pedir_al_administrador(sesion.capacidades, self.formulario.almacen_snippets())
        )
        self._restaurar_etiquetado()
        if dialogo.version_forzada != self._prefs.version_forzada:
            self._prefs.version_forzada = dialogo.version_forzada
            self._guardar_preferencias()
        self._avisos_extra = []
        if dialogo.uso_clave_recuperacion:
            self._avisos_extra.append(
                self.tr("Esa clave de recuperación ya no se puede volver a usar")
            )
        self._errores_sesion = []
        self._actualizar_barra()
        primero = perfil.hosts[0] if perfil.hosts else ""
        if sesion.host_activo and sesion.host_activo != primero:
            texto = self.tr("Conectado a {b} ({a} no respondió)").format(
                a=primero, b=sesion.host_activo
            )
        else:
            texto = self.tr("Conectado")
        self.statusBar().showMessage(texto)
        self._paginas.setCurrentIndex(1)
        lote = self._lote
        continuar = lote is not None and lote.esperando_reconexion and not cambio_perfil
        if cambio_perfil:
            self._cerrar_inventario_por_cambio_de_servidor()  # CA-C1.14.1
        if cambio_perfil and lote is not None:
            self._cerrar_lote_por_cambio_de_perfil(lote)
        if cambio_perfil:
            # Un lote cargado o importado se conserva en el formulario con el servidor nuevo;
            # su resumen y sus desajustes se recalculan con el inventario nuevo (CA-G04.8).
            if self._origen_lote is None:
                self._formulario_listo = False
            self.panel_no_encaja.establecer_desajustes(())
            self._al_editar_plantilla()
            self._inv = None
            # Un resultado pendiente de otro servidor ya no se puede retomar.
            self._ultimo_resultado = None
            self._cfg_creacion = None
            self._upid_recibido = None
            self.progreso.reiniciar()
            self._bloquear_edicion(False)
            self.resumen.liberar()
        if continuar and lote is not None:
            self._continuar_lote(lote, sesion=sesion, comprobar=True)
            return
        self._descubrir()

    def _caps_sesion(self) -> Capacidades | None:
        return self._sesion.capacidades if self._sesion is not None else None

    def _actualizar_barra(self) -> None:
        sesion = self._sesion
        if sesion is None:
            self.barra.limpiar()
            return
        perfil = sesion.perfil
        self.barra.establecer_conexion(
            perfil.nombre,
            sesion.version.texto,
            sesion.capacidades.forzada,
            perfil.ignorar_ssl,
            sesion.usuario_efectivo,
        )
        if self._inv is not None:
            self.barra.establecer_topologia(self._inv.topologia, self._topologia_degradada())

    def _topologia_degradada(self) -> bool:
        return self._sesion is not None and any(
            a.codigo == CodigoAviso.TOPOLOGIA_DEGRADADA for a in self._sesion.avisos
        )

    def _cerrar_sesion(self) -> None:
        if self._creando or self._lote_en_curso or self.origen.transferencia_activa:
            return
        # Un lote importado o editado no se pierde sin preguntar (RF-G08).
        self._confirmar_cambios(self._cerrar_sesion_confirmada)

    def _cerrar_sesion_confirmada(self) -> None:
        if self._creando or self._lote_en_curso:
            return  # pudo cambiar mientras se guardaba el lote
        # Al desconectar se descartan los lotes de la sesión: ni espera de IP ni contraseñas.
        for lt in (*self._lotes_previos, *([self._lote] if self._lote is not None else [])):
            self._cancelar_esperas(lt)
            self._olvidar_secretos(lt)
        self._olvidar_filas_en_pantalla()  # QA-M4: las de un lote importado o «por filas»
        self._cerrar_inventario_por_cambio_de_servidor()
        self._cerrar_dialogo_libvirt()
        sesion = self._sesion
        if sesion is not None:
            try:
                self._deps.servicio_conexion.cerrar_sesion(sesion)
            except ErrorProxLaunch:
                _log.warning("No se pudo cerrar la sesión limpiamente")
        self._sesion = None
        self.origen.establecer_sesion(None, None)
        self._restaurar_etiquetado()
        self._inv = None
        if self._origen_lote is None:
            # Un lote cargado o importado se conserva: al reconectar no se reinicia el
            # formulario (igual que al cambiar de servidor).
            self._formulario_listo = False
        self._perfil_id = None
        self._ultimo_resultado = None
        self.barra.limpiar()
        self._paginas.setCurrentIndex(0)
        self.statusBar().showMessage(self.tr("Sin conexión"))
        self._actualizar_acciones()

    def _manejar_fallo(self, error: ErrorProxLaunch, *, durante: str = "") -> None:
        """Gestiona el error de una operación de red; reabre la conexión si expiró."""
        if es_sesion_caducada(error):
            self.abrir_conexion(texto_error(error))
            return
        self._errores_sesion = [texto_error(error)]
        self._pintar_avisos()
        self.statusBar().showMessage(texto_error(error))
        _log.warning("Fallo %s: %s", durante, error.codigo)

    # --- Avisos -----------------------------------------------------------------------

    def _pintar_avisos(self) -> None:
        while self._zona_avisos.count():
            item = self._zona_avisos.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        textos_aviso = list(self._avisos_extra) + self._avisos_archivos()
        if self._aviso_informe_parcial:
            textos_aviso.append(self._aviso_informe_parcial)
        if self._sesion is not None:
            textos_aviso.extend(texto_aviso(a) for a in self._sesion.avisos)
        for texto in dict.fromkeys(textos_aviso):
            self._zona_avisos.addWidget(self._etiqueta_aviso(texto, error=False))
        for texto in self._errores_sesion:
            self._zona_avisos.addWidget(self._etiqueta_aviso(texto, error=True))

    def _avisos_archivos(self) -> list[str]:
        """Avisa si algún archivo de datos estaba dañado o no se pudo leer (RNF-15)."""
        avisos: list[str] = []
        huellas = self._deps.huellas
        if huellas.error_lectura:
            avisos.append(self.tr("No se pudo leer el archivo de huellas (permisos)"))
        elif huellas.hubo_corrupcion:
            avisos.append(
                self.tr(
                    "Se dañó el archivo de huellas; se recuperaron {n} servidores. Los demás "
                    "tendrás que confirmarlos de nuevo comparando la huella con tu "
                    "administrador."
                ).format(n=len(huellas.huellas_recuperadas))
            )
        perfiles = self._deps.perfiles
        if perfiles.error_lectura:
            avisos.append(self.tr("No se pudo leer el archivo de perfiles (permisos)"))
        elif perfiles.hubo_corrupcion:
            avisos.append(
                self.tr(
                    "El archivo de perfiles estaba dañado: se guardó una copia y se empezó uno "
                    "nuevo."
                )
            )
        if self._deps.preferencias.error_lectura:
            avisos.append(self.tr("No se pudo leer el archivo de preferencias (permisos)"))
        avisos.extend(self._avisos_perfiles_maquina())
        return avisos

    @staticmethod
    def _etiqueta_aviso(texto: str, *, error: bool) -> QLabel:
        lbl = QLabel(texto)
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.PlainText)
        lbl.setProperty("error" if error else "aviso", True)
        return lbl

    # --- Descubrimiento ---------------------------------------------------------------

    def _descubrir(self) -> None:
        sesion = self._sesion
        if sesion is None or self._descubriendo or self._creando or self._lote_en_curso:
            return
        self._descubriendo = True
        self._refrescar_botones_red()
        self._estado_descubrimiento.setText(self.tr("Buscando nodos, almacenamientos y redes..."))
        self._errores_sesion = []
        self._lanzador.lanzar(
            descubrir_y_comprobar_permisos,
            sesion,
            al_terminar=self._al_descubierto,
            al_fallar=self._fallo_descubrimiento,
        )

    def _fallo_descubrimiento(self, error: ErrorProxLaunch) -> None:
        self._descubriendo = False
        self._refrescar_botones_red()
        self._estado_descubrimiento.setText(self.tr("No se pudo leer el servidor."))
        self._manejar_fallo(error, durante="en el descubrimiento")

    def _al_descubierto(self, resultado: tuple[Inventario, list[str] | None]) -> None:
        inv, _faltantes = resultado
        self._descubriendo = False
        self._refrescar_botones_red()
        self._inv = self.origen.adoptar(inv)
        self.formulario.establecer_storage_recordado(self.origen.recordado(Contenido.IMAGENES))
        if self._sesion is not None:
            # B3: la guía de permisos nombra el almacén de snippets del inventario recién leído.
            self.formulario.selector_origen.establecer_texto_administrador(
                texto_pedir_al_administrador(
                    self._sesion.capacidades, self.formulario.almacen_snippets()
                )
            )
        self._estado_descubrimiento.setText(
            self.tr("{n} nodo(s) encontrados.").format(n=len(inv.topologia.nodos))
        )
        self._actualizar_barra()
        self._bloqueo_permiso = None
        if self._sesion is not None and any(
            privilegio_faltante_critico(a) for a in self._sesion.avisos
        ):
            self._bloqueo_permiso = self.tr(
                "Con este usuario no podrás crear máquinas: falta el permiso VM.Allocate"
            )
        self._mostrar_nodos_fallidos()
        reiniciar = not self._formulario_listo
        if reiniciar:
            self._reiniciar_lote()
        self.bloque_lote.establecer_inventario(inv)
        self.formulario.establecer_inventario(inv, reiniciar=reiniciar)
        if self._sesion is not None:
            # Antes de fijar la huella del formulario recién abierto: lo que el servidor no permite
            # vuelve a su valor por defecto y no cuenta como «cambio sin guardar».
            self._actualizar_disponibilidad_opciones(self._sesion, inv)
        self._formulario_listo = True
        if reiniciar:
            self._fijar_perfil_inicial(inv)
        self._pintar_avisos()
        self._timer_validar.start()

    def _reiniciar_lote(self) -> None:
        """Deja el lote como recién abierto: sin archivo de origen y con el bloque por defecto.

        Va siempre que se reinicia el formulario, para que un lote armado a mano o cargado de
        antes no sobreviva (ni se sobrescriba luego con el hardware por defecto).
        """
        self._olvidar_filas_en_pantalla()  # QA-M4
        self._ruta_lote = None
        self._origen_lote = None
        self._huella_guardada = None
        self.bloque_lote.reiniciar()  # cantidad 1, sin prefijo, automático, sin nodos ausentes
        self._mostrar_modo_filas(False)
        self.panel_no_encaja.establecer_desajustes(())
        self.panel_avisos_archivo.mostrar([])
        self.resumen_lote.establecer_total_filas_archivo(None)

    def _mostrar_nodos_fallidos(self) -> None:
        inv = self._inv
        fallidos = sorted(inv.errores_por_nodo) if inv is not None else []
        if fallidos:
            poner_mensaje(
                self._nodos_fallidos,
                self.tr("No se pudo leer el nodo {nodos}: aparece como «Sin conexión».").format(
                    nodos=", ".join(fallidos)
                ),
                aviso=True,
            )
        else:
            poner_mensaje(self._nodos_fallidos, None)
        self.boton_reintentar.setVisible(bool(fallidos))

    def _reintentar_nodos(self) -> None:
        sesion, inv = self._sesion, self._inv
        if (
            sesion is None
            or inv is None
            or not inv.errores_por_nodo
            or self._creando
            or self._lote_en_curso
        ):
            return
        self.boton_reintentar.setEnabled(False)
        self._lanzador.lanzar(
            reintentar_nodos,
            sesion,
            sorted(inv.errores_por_nodo),
            al_terminar=lambda r: self._tras_reintento(sesion, r),
            al_fallar=lambda e: self._manejar_fallo(e, durante="al reintentar nodos"),
        )

    def _tras_reintento(self, sesion: Sesion, resultado: Any) -> None:
        if sesion is not self._sesion:
            return  # otra sesión: lo leído ya no vale
        recuperados, _fallidos = resultado
        inv = self._inv
        self._refrescar_botones_red()
        if inv is None:
            return
        previos = storages_previos(inv)  # la relectura no trae sparse ni pool: se conservan
        for nodo, (storages, bridges, *resto) in recuperados.items():
            inv.storages[nodo] = tuple(conservar_config(storages, previos, inv.config_storages))
            inv.bridges[nodo] = tuple(bridges)
            if resto:  # ``storages_todos`` sale de la misma respuesta (origen del SO)
                inv.storages_todos[nodo] = tuple(
                    conservar_config(resto[0], previos, inv.config_storages)
                )
            if len(resto) > 1:  # fase C: VNets de SDN del nodo (lectura tolerante)
                redes = resto[1]
                inv.redes_sdn[nodo] = redes.vnets
                if redes.error is not None:
                    inv.errores_sdn[nodo] = redes.error
                else:
                    inv.errores_sdn.pop(nodo, None)
            if len(resto) > 2 and resto[2] is not None:  # fase D: arquitectura recién detectada
                inv.arquitecturas[nodo] = resto[2]
            inv.errores_por_nodo.pop(nodo, None)
        if recuperados:
            nodos = tuple(
                dataclasses.replace(n, en_linea=True) if n.nombre in recuperados else n
                for n in inv.topologia.nodos
            )
            inv.topologia = dataclasses.replace(inv.topologia, nodos=nodos)
            self.formulario.establecer_inventario(inv)
            self.bloque_lote.establecer_inventario(inv)
        self._mostrar_nodos_fallidos()
        self._timer_validar.start()

    def _al_elegir_nodo(self, nodo: str) -> None:
        """CA-11.7: al cambiar de nodo se recargan sus storages y bridges."""
        sesion = self._sesion
        if sesion is None:
            return
        # La arquitectura se lee de nuevo solo si no se conoce (≤ 1 lectura por nodo, RNF-D4).
        info = self._inv.arquitecturas.get(nodo) if self._inv is not None else None
        conocida = info is not None and info.arquitectura != Arquitectura.DESCONOCIDA
        argumentos: tuple[Any, ...] = (sesion, nodo, False) if conocida else (sesion, nodo)
        self._lanzador.lanzar(
            recargar_nodo,
            *argumentos,
            al_terminar=lambda r: self._tras_recargar_nodo(sesion, r),
            al_fallar=lambda e: self._manejar_fallo(e, durante="al cambiar de nodo"),
        )

    def _tras_recargar_nodo(self, sesion: Sesion, r: tuple[Any, ...]) -> None:
        if sesion is not self._sesion:
            return  # otra sesión: el nodo leído ya no corresponde al inventario actual
        previos = storages_previos(self._inv)  # la relectura no trae sparse ni pool: se conservan
        if self._inv is not None and len(r) > 3:
            self._inv.storages_todos[r[0]] = tuple(
                conservar_config(r[3], previos, self._inv.config_storages)
            )
        # Fase C: «Recargar nodo» trae también las VNets (RedesNodo) del nodo.
        self.formulario.actualizar_recursos_nodo(
            r[0],
            conservar_config(r[1], previos, self._inv.config_storages if self._inv else None),
            r[2],
            r[4] if len(r) > 4 else None,
        )
        # Fase D: la lectura trajo la arquitectura del nodo (solo si no se conocía).
        if self._inv is not None and len(r) > 5 and r[5] is not None:
            self._inv.arquitecturas[r[0]] = r[5]
            self.formulario.establecer_arquitecturas(self._inv)

    def _al_confirmar_vmid(self, vmid: int) -> None:
        """V-03: comprueba en segundo plano que el VMID escrito está libre (CA-13.2)."""
        sesion = self._sesion
        if sesion is None:
            return
        self._lanzador.lanzar(
            comprobar_vmid,
            sesion,
            vmid,
            al_terminar=self._tras_comprobar_vmid,
            al_fallar=lambda e: self._manejar_fallo(e, durante="al comprobar el VMID"),
        )

    def _tras_comprobar_vmid(self, resultado: tuple[Any, ...]) -> None:
        """``(vmid, siguiente, extra)``; el 3.er elemento (el motivo, 9.3) puede faltar."""
        vmid, siguiente, *resto = resultado
        extra: dict[str, str] | None = resto[0] if resto else ({} if siguiente else None)
        if extra is None:
            self.formulario.limpiar_vmid_ocupado()
        else:
            self.formulario.marcar_vmid_ocupado(vmid, siguiente, extra)

    # --- Validación en vivo -----------------------------------------------------------

    def _revalidar(self) -> None:
        self._actualizar_acciones()
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None:
            return
        self._actualizar_disponibilidad_opciones(sesion, inv)
        self._actualizar_disponibilidad_c(sesion, inv)
        self._actualizar_disponibilidad_d(sesion, inv)
        self._sincronizar_fase_d()
        if self.bloque_lote.es_por_filas:
            self._revalidar_por_filas()
            return
        en_lote = self.bloque_lote.es_lote
        if en_lote != self.formulario.modo_lote:
            self.formulario.establecer_lote(en_lote)
            self.resumen.establecer_modo_lote(en_lote)
        cfg = self.formulario.configuracion()
        self.formulario.establecer_nodos_destino(self._nodos_destino_lote(cfg))
        self.origen.sincronizar(cfg)
        cfg, problemas_origen = self.origen.resolver(cfg)
        self._actualizar_info_cloudinit(cfg, sesion, inv)
        problemas_lote = self.bloque_lote.problemas(cfg)
        self.bloque_lote.aplicar_problemas(problemas_lote)
        if en_lote:
            # El nombre y el VMID de cada máquina los fija el plan: aquí solo se muestran de
            # ejemplo y no se validan (V-L02..V-L07 ya los cubren).
            nombres = self.bloque_lote.nombres_previstos()
            cfg.nombre = nombres[0] if nombres else ""
            cfg.vmid = self.bloque_lote.definicion(cfg).vmid_inicial or inv.vmid_sugerido
        # Fase A: se valida con las etiquetas fijas y la descripción final, como al crear.
        cfg_validar = self._cfg_preparada(cfg, sesion, inv, self._id_lote_de_uno())
        problemas = (
            validar_vm(cfg_validar, inv, sesion.capacidades) + self.formulario.problemas_extra()
        )
        vistos = {(p.codigo, p.campo) for p in problemas}
        problemas += [p for p in problemas_origen if (p.codigo, p.campo) not in vistos]
        if en_lote:
            problemas = [p for p in problemas if p.campo not in ("nombre", "vmid")]
        self._hay_problemas = any(p.severidad == Severidad.ERROR for p in problemas) or any(
            p.severidad.value == "error" for p in problemas_lote
        )
        self._actualizar_compatibilidad(cfg, en_lote=en_lote)
        desajuste_nodo = False
        if self._origen_lote is not None:
            self._actualizar_desajustes()
            # Un nodo elegido que el servidor no tiene bloquea igual que storage y bridge
            # (CA-G04.3) hasta quitarlo de la lista o pasar a Automático.
            desajuste_nodo = any(
                d.tipo == TipoDesajuste.NODO for d in desajustes(self._definicion_actual(), inv)
            )
            if desajuste_nodo:
                self._hay_problemas = True
        self.formulario.aplicar_problemas(problemas)
        motivo = (
            texto_motivo_nodo(self.formulario.motivo_nodo)
            if self.formulario.es_automatico and self.formulario.motivo_nodo and not en_lote
            else ""
        )
        nodo = next((n for n in inv.topologia.nodos if n.nombre == cfg.nodo), None)
        bloqueo = None if en_lote else self._bloqueo_permiso
        errores_lote = [p for p in problemas_lote if p.severidad.value == "error"]
        if errores_lote:
            bloqueo = texto_problema_lote(errores_lote[0])
        elif desajuste_nodo:
            bloqueo = self.tr(
                "Este servidor no tiene uno de los nodos del lote. Quítalo de la lista o pasa a "
                "Automático para continuar."
            )
        self.resumen.actualizar(
            cfg,
            self.formulario.etiquetas_discos(),
            problemas,
            avanzado=self.avanzado,
            motivo_nodo=motivo,
            bloqueo=bloqueo,
            ocupado=self._creando or self._lote_en_curso or self._planificando,
            nodo=nodo,
            cambios_asistente=self.formulario.selector_origen.cambios_asistente,
            permisos=inv.catalogo.permisos if inv.catalogo is not None else None,
            arquitectura=self.formulario.arquitectura_actual,
            cambios_arquitectura=self.formulario.cambios_arquitectura,
            ocupacion=_ocupacion_de(cfg_validar, inv),
        )

    # --- Creación ---------------------------------------------------------------------

    def _crear(self) -> None:
        sesion, inv = self._sesion, self._inv
        # CA-19.6: la bandera se pone antes de lanzar nada; un segundo clic no hace nada.
        if self._creando or self._lote_en_curso or sesion is None or inv is None:
            return
        if self.bloque_lote.es_lote:
            self.resumen.liberar()
            self._ver_resumen_lote()
            self._timer_validar.start()
            return
        bloqueantes = self._errores_fase_a(sesion, inv)
        if bloqueantes:
            # Las reglas V-A ya bloquean el botón; esto cubre un cambio entre la validación en
            # vivo y el clic: no se envía nada y se muestra el motivo.
            self.resumen.liberar()
            self.statusBar().showMessage(bloqueantes[0])
            self._timer_validar.start()
            return
        self._creando = True  # antes de cualquier lectura: un segundo clic no hace nada
        # RF-T4.8: el administrador pudo activar sparse sin que haya que reconectar.
        self._releer_sparse_y(self._crear_tras_releer)

    def _crear_tras_releer(self, _cambio: bool) -> None:
        """Segunda mitad de «Crear»: vuelve a validar V-T01/V-T02 con lo que se enviaría (sin
        depender del temporizador) y, si lo que reserva ya no es lo que confirmó el usuario,
        no crea nada y vuelve a pedir la casilla."""
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None:
            self._creando = False
            self.resumen.liberar()
            return
        cfg, _ = self.origen.resolver(self.formulario.configuracion())
        if self._clave_sparse_de(cfg, sesion, inv) != self.resumen.clave_sparse:
            self._creando = False
            self.resumen.liberar()
            self.statusBar().showMessage(
                self.tr(
                    "Los discos que reservan espacio cambiaron: revisa el resumen y vuelve a "
                    "pulsar Crear."
                )
            )
            self._timer_validar.start()
            return
        self._upid_recibido = None
        self._cfg_creacion = cfg
        self._bloquear_edicion(True)
        self.progreso.iniciar()
        self._refrescar_botones_red()
        # CA-L18.13: una máquina también pasa por el motor, para etiquetarla y poder deshacerla.
        plan = self._plan_de_uno(cfg, sesion)
        self._iniciar_lote(plan, inv, modo_uno=True)
        self._timer_validar.start()

    def _clave_sparse_de(
        self, cfg: ConfiguracionVM, sesion: Sesion, inv: Inventario
    ) -> ClaveSparse:
        """V-T01/V-T02 de ``cfg`` tal como se enviaría, validada ahora mismo."""
        preparada = self._cfg_preparada(cfg, sesion, inv, self._id_lote_de_uno())
        return clave_sparse(validar_vm(preparada, inv, sesion.capacidades))

    def _releer_sparse_y(self, continuar: Callable[[bool], None]) -> None:
        """Relee ``GET /storage`` (una petición, en segundo plano) y sigue con ``continuar``.

        ``cambio`` es ``True`` si cambió ``sparse`` (o ``pool``…) de algún storage: así un ``pvesm
        set … --sparse 1`` hecho por el administrador se nota sin reconectar (RF-T4.8). Si la
        lectura falla se conserva lo anterior y se sigue. Sin ningún storage ZFS en el inventario
        no se hace la petición: ``continuar(False)`` se llama en el acto.
        """
        sesion, inv = self._sesion, self._inv
        hay_zfs = inv is not None and any(
            st.tipo in TIPOS_ZFS
            for lista in (*inv.storages.values(), *inv.storages_todos.values())
            for st in lista
        )
        if sesion is None or not hay_zfs:
            continuar(False)  # sin ZFS en el clúster no hay nada que pueda cambiar: sin petición
            return
        self._lanzador.lanzar(
            releer_config_storages,
            sesion,
            al_terminar=lambda config: self._tras_releer_sparse(sesion, config, continuar),
            al_fallar=lambda _e: continuar(False),
        )

    def _tras_releer_sparse(
        self,
        sesion: Sesion,
        config: dict[str, ConfigStorage] | None,
        continuar: Callable[[bool], None],
    ) -> None:
        inv = self._inv
        cambio = False
        if config is not None and inv is not None and sesion is self._sesion:
            cambio = actualizar_config_storages(inv, config)
            if cambio:
                self.formulario.establecer_inventario(inv)
                self.bloque_lote.establecer_inventario(inv)
        continuar(cambio)

    def _plan_de_uno(self, cfg: ConfiguracionVM, sesion: Sesion) -> Plan:
        """Plan de una sola máquina con el nombre, VMID y nodo que escribió el usuario."""
        etiquetar = self.bloque_lote.chk_etiquetar.isChecked()
        id_lote = self._id_lote_de_uno()
        self._id_lote_previo = None  # la próxima máquina tendrá un código nuevo
        cfg_final = self._cfg_preparada(cfg, sesion, self._inv, id_lote)
        definicion = DefinicionLote(
            plantilla=cfg,
            cantidad=1,
            patron=PatronNombres(prefijo=cfg.nombre),
            destino=Destino(ModoDestino.UN_NODO, (cfg.nodo,)),
            vmid_inicial=cfg.vmid,
            etiquetar=etiquetar,
        )
        return Plan(
            id_lote=id_lote,
            definicion=definicion,
            elementos=(ElementoPlan(0, cfg.nombre, cfg.vmid, cfg.nodo, cfg_final),),
            vmids_saltados=(),
            reparto={cfg.nodo: (1, MotivoReparto.ELEGIDO_POR_USUARIO.value)},
            uso={},
            problemas=(),
            capacidad_maxima=None,
            generado_en=self._deps.reloj.ahora(),
            version_validacion=sesion.capacidades.version,
            catalogo=self._inv.catalogo
            if cfg.origen != OrigenSO.DISCO_VACIO and self._inv
            else None,
        )

    # --- Opciones de la fase A: disponibilidad, notas y validación ---

    def _actualizar_disponibilidad_opciones(self, sesion: Sesion, inv: Inventario) -> None:
        """Habilita o deshabilita las opciones del formulario según permisos, versión y pools.

        Se vuelve a calcular en cada validación (es puro y barato) y solo se toca el formulario
        si algo cambió: al conectar, cambiar de servidor, forzar la versión o releer los pools.
        """
        catalogo = inv.catalogo
        permisos = catalogo.permisos if catalogo is not None else None
        pools = catalogo.pools if catalogo is not None else PoolsServidor(EstadoPools.NO_LEIDO)
        estados = disponibilidad_opciones(permisos, sesion.capacidades, pools)
        if self._opciones_aplicadas == (estados, pools):
            return
        self._opciones_aplicadas = (estados, pools)
        self.formulario.establecer_disponibilidad(estados, pools)

    def _actualizar_disponibilidad_c(self, sesion: Sesion, inv: Inventario) -> None:
        """Fase C: habilita o no la red del clon, el firewall y las VNets (RF-C0.3, RF-C0.4).

        Es puro y barato y el formulario ignora lo que no cambió: va en cada revalidación.
        """
        catalogo = inv.catalogo
        permisos = catalogo.permisos if catalogo is not None else None
        caps = sesion.capacidades
        self.formulario.establecer_disponibilidad_c(disponibilidad_fase_c(permisos, caps), caps)

    def _actualizar_disponibilidad_d(self, sesion: Sesion, inv: Inventario) -> None:
        """Fase D: habilita o no el hardware del clúster y la CPU personalizada según permisos y
        versión (RF-D0.3). Es puro y barato y el formulario ignora lo que no cambió."""
        catalogo = inv.catalogo
        permisos = catalogo.permisos if catalogo is not None else None
        self.formulario.establecer_disponibilidad_d(
            disponibilidad_fase_d(sesion.capacidades, permisos, inv)
        )
        # Con token lleva ``!nombre`` (nunca el secreto): la orden del token lo necesita.
        self.formulario.establecer_usuario_conexion(sesion.usuario_efectivo)

    def _sincronizar_fase_d(self) -> None:
        """Lo que une el formulario con sus tablas: en ARM64 no existen SATA/IDE ni E1000 y, con
        el formulario rellenado desde libvirt, cada disco adicional lleva su imagen (D1, D2)."""
        arq = self.formulario.arquitectura_actual
        self.formulario.tabla_discos.establecer_arquitectura(arq)
        self.formulario.tabla_redes.establecer_arquitectura(arq)
        self.formulario.selector_origen.establecer_discos(self.formulario.etiquetas_discos())

    def _nodos_destino_lote(self, cfg: ConfiguracionVM) -> tuple[str, ...]:
        """Nodos elegidos del lote: con varios, la tabla de redes ofrece solo las comunes (C2.3).

        Con destino automático o un solo nodo no hay restricción: se usa el nodo de referencia.
        """
        if not self.bloque_lote.es_lote or self.bloque_lote.es_por_filas or self._inv is None:
            return ()
        destino = self.bloque_lote.definicion(cfg).destino
        if destino.modo != ModoDestino.NODOS_ELEGIDOS:
            return ()
        # Un nodo que el servidor no tiene ya lo avisa el desajuste de nodos (CA-G04.3): no
        # entra en la intersección, para no vaciar la tabla de redes ni perder la elegida.
        existentes = {n.nombre for n in self._inv.topologia.nodos}
        return tuple(n for n in destino.nodos if n in existentes)

    def _id_lote_de_uno(self) -> str:
        """Código de lote de la máquina individual en preparación (estable hasta crearla)."""
        if self._id_lote_previo is None:
            self._id_lote_previo = secrets.token_hex(4)
        return self._id_lote_previo

    def _nombre_perfil_notas(self) -> str | None:
        """Nombre del perfil de máquina elegido (para las notas); ``None`` si es «Personalizado»."""
        id_perfil = self.selector_perfil.perfil_actual_id
        if id_perfil is None:
            return None
        try:
            return self._almacen_perfiles.obtener(id_perfil).nombre or None
        except ErrorProxLaunch:
            return None

    def _contexto_notas(self, sesion: Sesion) -> ContextoNotas:
        """Contexto de las notas de origen: versión de la app, fecha, perfil y usuario.

        ``id_lote`` queda en ``None``: lo completa el plan (lote) o se omite (máquina individual).
        El usuario solo se escribe en las máquinas que lo piden.
        """
        calendario = self._deps.reloj_calendario or RelojCalendarioSistema()
        return ContextoNotas(
            version_app=self._deps.version_app,
            fecha=calendario.ahora(),
            id_lote=None,
            perfil=self._nombre_perfil_notas(),
            usuario=usuario_para_notas(sesion.usuario_efectivo) or None,
        )

    @staticmethod
    def _detalle_plantilla_de(
        cfg: ConfiguracionVM, inv: Inventario | None
    ) -> DetallePlantilla | None:
        """Detalle (descripción) de la plantilla de un clon según el catálogo; ``None`` si no se
        conoce."""
        det = cfg.detalle_origen
        if inv is None or inv.catalogo is None or not isinstance(det, DetalleClon):
            return None
        ref = det.plantilla
        for p in inv.catalogo.plantillas or ():
            if (ref.vmid is not None and p.vmid == ref.vmid) or (
                ref.vmid is None and p.nombre == ref.nombre
            ):
                return p.detalle
        return None

    def _cfg_preparada(
        self, cfg: ConfiguracionVM, sesion: Sesion, inv: Inventario | None, id_lote: str
    ) -> ConfiguracionVM:
        """Copia de ``cfg`` como se enviará: con las etiquetas fijas (``proxlaunch`` y el código
        del lote) y la descripción final (notas de origen y texto libre)."""
        etiquetar = self.bloque_lote.chk_etiquetar.isChecked()
        propias = (ETIQUETA_APP, f"{PREFIJO_ETIQUETA_LOTE}{id_lote}") if etiquetar else ()
        cfg_final = dataclasses.replace(cfg, etiquetas=tuple(cfg.etiquetas) + propias)
        contexto = self._contexto_notas(sesion)
        if not cfg_final.notas_usuario:
            contexto = dataclasses.replace(contexto, usuario=None)
        return preparar_elemento(
            cfg_final,
            contexto,
            self._detalle_plantilla_de(cfg_final, inv),
            sesion.capacidades.version,
        )

    def _errores_fase_a(self, sesion: Sesion, inv: Inventario) -> list[str]:
        """Errores V-A de la máquina individual con lo que se enviaría (textos para el usuario)."""
        cfg, _ = self.origen.resolver(self.formulario.configuracion())
        preparada = self._cfg_preparada(cfg, sesion, inv, self._id_lote_de_uno())
        return [
            texto_problema(p)
            for p in validar_vm(preparada, inv, sesion.capacidades)
            if p.severidad == Severidad.ERROR and p.codigo.startswith("V-A")
        ]

    def _nuevo_servicio_creacion(self, sesion: Sesion) -> ServicioCreacion:
        """Servicio ligado a la sesión ACTUAL (la anterior pudo expirar o cambiar)."""
        fabrica = self._deps.fabrica_creacion
        return fabrica(sesion) if fabrica else ServicioCreacion(sesion, self._deps.reloj)

    def _refrescar_botones_red(self) -> None:
        """«Actualizar» y «Reintentar» no se usan mientras se crea o se descubre."""
        libre = not self._creando and not self._descubriendo and not self._lote_en_curso
        self.boton_actualizar.setEnabled(libre)
        self.boton_reintentar.setEnabled(libre)

    def _al_upid(self, upid: str) -> None:
        """Muestra el UPID en cuanto Proxmox acepta la petición."""
        self._upid_recibido = upid
        self.progreso.establecer_upid(upid)
        cfg = self._cfg_creacion
        if cfg is not None:
            self.progreso.detalles.establecer(f"UPID: {upid}\nVMID: {cfg.vmid}\nNodo: {cfg.nodo}")

    def _al_etapa(self, etapa: Etapa) -> None:
        self.progreso.establecer_etapa(etapa)

    def _fallo_creacion(self, error: ErrorProxLaunch) -> None:
        """Error inesperado fuera del flujo normal del servicio.

        Si la petición pudo haber salido, no se sabe el estado real: se trata como conexión
        perdida (con el UPID ya mostrado, si lo hay) y no se desbloquea el formulario.
        """
        cfg = self._cfg_creacion
        if cfg is None:
            self._creando = False
            return
        self._al_terminar_creacion(
            ResultadoCreacion(
                Desenlace.CONEXION_PERDIDA, cfg.vmid, cfg.nodo, self._upid_recibido, error
            )
        )

    def _al_terminar_creacion(self, resultado: ResultadoCreacion, aviso: str = "") -> None:
        cfg = self._cfg_creacion
        self._creando = False
        self._restaurar_etiquetado()  # el desmarcado forzado vale para una sola creación
        self._refrescar_botones_red()
        self._ultimo_resultado = resultado
        self._sincronizar_libro_uno(resultado)
        nombre = cfg.nombre if cfg else ""
        texto = texto_desenlace(resultado, nombre)
        d = resultado.desenlace
        if resultado.error is not None and d == Desenlace.CON_AVISOS:
            texto += "\n" + texto_error(resultado.error)
        elif (
            resultado.error is not None
            and d == Desenlace.CONEXION_PERDIDA
            and (
                resultado.error.codigo
                in (CodigoError.LOTE_ENVIO_INCIERTO, CodigoError.LOTE_EXISTENCIA_INDETERMINADA)
                or (
                    resultado.error.codigo == CodigoError.SERVIDOR_NO_RESPONDE
                    and resultado.error.params.get("incierto") == "1"
                )
            )
        ):
            texto = texto_error(resultado.error)
        if aviso:
            texto += "\n" + aviso  # CA-L15.2: se creó, pero Proxmox tardó en responder
        if d in (Desenlace.OK, Desenlace.CON_AVISOS):
            # El motor no emite LISTO: al terminar bien se marcan todas las etapas como hechas.
            self.progreso.establecer_etapa(Etapa.LISTO)
        self.progreso.mostrar_resultado(texto, d, resultado.upid)
        self.progreso.detalles.establecer(
            texto_detalles(resultado.error, resultado),
            desplegar=d == Desenlace.CON_AVISOS and bool(resultado.log_tarea),
        )
        error = resultado.error
        lote_uno = self._lote
        if (
            error is not None
            and error.codigo == CodigoError.ETIQUETA_RECHAZADA
            and d == Desenlace.ERROR
            and lote_uno is not None
            and lote_uno.modo_uno
            and lote_uno.plan.definicion.etiquetar
        ):
            # Un solo equipo: la tarea falló de forma definitiva, así que se puede ofrecer otra vez.
            texto += "\n" + self.tr(
                "El servidor no permite poner etiquetas a las máquinas. Puedes crearla sin "
                "etiquetas; después, «Deshacer» solo podrá eliminarla si el nombre coincide."
            )
            self.progreso.mostrar_resultado(texto, d, resultado.upid)
            self.progreso.ofrecer_sin_etiquetas(True)
        self.statusBar().showMessage(texto.splitlines()[0] if texto else "")
        if d in (Desenlace.OK, Desenlace.CON_AVISOS, Desenlace.TIEMPO_AGOTADO):
            pass  # el formulario sigue bloqueado hasta «Crear otra» o «Volver»
        elif d == Desenlace.CONEXION_PERDIDA:
            pass
        else:
            self._desbloquear()
        if error is not None:
            if error.codigo == CodigoError.VMID_OCUPADO and cfg is not None:
                self.formulario.marcar_vmid_ocupado(
                    cfg.vmid,
                    error.params.get("siguiente"),
                    {k: v for k, v in error.params.items() if k == "motivo"},
                )
            elif error.codigo == CodigoError.NODO_NO_DISPONIBLE:
                self._descubrir()  # CA-13.7: se ofrece volver a elegir con datos frescos
            elif es_sesion_caducada(error):
                self.abrir_conexion(texto_error(error))
        self._timer_validar.start()

    def _desbloquear(self) -> None:
        self._bloquear_edicion(False)
        self.resumen.liberar()

    def _restaurar_etiquetado(self) -> None:
        """Devuelve la casilla a «marcada» si solo estaba desmarcada por el rechazo (un uso)."""
        if self._sin_etiquetas_forzado:
            self._sin_etiquetas_forzado = False
            self.bloque_lote.chk_etiquetar.setChecked(True)

    def _preparar_sin_etiquetas(self) -> None:
        """Vuelve al formulario con «Etiquetar las máquinas» desmarcada y datos frescos.

        La creación pasa por el flujo normal (validación, VMID reconsultado y «Crear»).
        """
        if self._creando:
            return
        self._sin_etiquetas_forzado = True
        self.bloque_lote.chk_etiquetar.setChecked(False)
        self.progreso.reiniciar()
        self._desbloquear()
        self._descubrir()  # refresca VMID libre y permisos antes de volver a crear
        self.statusBar().showMessage(
            self.tr("Etiquetas desactivadas. Pulsa «Crear» para crear la máquina sin ellas.")
        )
        self._timer_validar.start()

    def _volver_al_formulario(self) -> None:
        if self._creando:
            return
        res = self._ultimo_resultado
        if res is not None and res.desenlace in (
            Desenlace.CONEXION_PERDIDA,
            Desenlace.TIEMPO_AGOTADO,
        ):
            # Aún no se sabe si la máquina se creó: volver y repetir podría duplicarla.
            boton = QMessageBox.question(
                self,
                self.tr("Todavía no sabemos si se creó"),
                self.tr(
                    "No hemos podido confirmar si la máquina se creó. Si vuelves al formulario "
                    "y la creas otra vez, podrías duplicarla. ¿Volver de todos modos?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if boton != QMessageBox.StandardButton.Yes:
                return
        self._restaurar_etiquetado()
        self._descartar_lote_uno()
        self.progreso.reiniciar()
        self._desbloquear()
        self._timer_validar.start()

    def _descartar_lote_uno(self) -> None:
        """Se sale del resultado de una sola máquina: se deja de esperar su IP y se olvida su
        contraseña (§9.1). La máquina creada no se toca."""
        lote = self._lote
        if lote is not None and lote.modo_uno:
            self._cancelar_esperas(lote)
            self._olvidar_secretos(lote)
        self._linea_ip_uno = ""

    def _crear_otra(self) -> None:
        if self._creando:
            return
        self._descartar_lote_uno()
        self.progreso.reiniciar()
        self._desbloquear()
        self._restaurar_etiquetado()
        self.formulario.preparar_otra()
        self._descubrir()  # refresca VMID y espacio libre
        self._timer_validar.start()

    def _reanudar(self, *, una_vez: bool) -> None:
        sesion, cfg, res = self._sesion, self._cfg_creacion, self._ultimo_resultado
        if self._creando or sesion is None or cfg is None or res is None:
            return
        # Siempre con la sesión actual: la de la creación pudo expirar o cambiar.
        servicio = self._nuevo_servicio_creacion(sesion)
        self._creando = True
        self._refrescar_botones_red()
        if not res.upid:
            # Envío incierto: se comprueba si la máquina existe, sin volver a enviar nada.
            self.progreso.mostrar_progreso_mensaje(self.tr("Comprobando si la máquina existe..."))
            lote = self._lote
            id_lote = lote.plan.id_lote if lote is not None else ""
            etiquetar = lote.plan.definicion.etiquetar if lote is not None else False
            self._lanzador.lanzar(
                comprobar_existencia,
                servicio,
                cfg,
                sesion.cliente,
                id_lote,
                etiquetar,
                al_terminar=self._tras_existencia,
                al_fallar=self._fallo_reanudar,
            )
            return
        self.progreso.mostrar_progreso_mensaje(
            self.tr("Comprobando la tarea...")
            if una_vez
            else self.tr("Esperando a que termine la tarea...")
        )
        self._lanzador.lanzar(
            reanudar_seguimiento,
            servicio,
            cfg,
            res.upid,
            una_vez,
            self._inv,
            con_contexto=True,
            al_etapa=self._al_etapa,
            al_terminar=self._al_terminar_creacion,
            al_fallar=self._fallo_reanudar,
        )

    def _tras_existencia(self, estado: EstadoMV | None) -> None:
        """Resultado de comprobar si una creación de envío incierto llegó a crearse.

        ``estado``: ``None`` si no se pudo saber; ``NO_CREADA_SEGURA`` si no existe; ``OK`` si
        existe y es de este lote; ``EXISTE_SIN_CONFIRMAR_PROPIEDAD`` si existe pero no se puede
        demostrar que es suya (CA-L15.5).
        """
        cfg, res = self._cfg_creacion, self._ultimo_resultado
        self._creando = False
        self._refrescar_botones_red()
        if cfg is None:
            return
        if estado == EstadoMV.EXISTE_SIN_CONFIRMAR_PROPIEDAD:
            entrada = self._resolver_uno_sin_confirmar(cfg)
            if entrada is not None:
                self._mostrar_existe_sin_confirmar(entrada)
            else:
                self._creando = False
                self.progreso.mostrar_resultado(
                    texto_existe_sin_confirmar(), Desenlace.CONEXION_PERDIDA, None
                )
                self.progreso.boton_comprobar.setVisible(False)
            self._timer_validar.start()
            return
        existe = None if estado is None else estado != EstadoMV.NO_CREADA_SEGURA
        if existe is True:
            texto = self.tr("La máquina sí se creó. Verifica en Proxmox que quedó como esperabas.")
            self._ultimo_resultado = ResultadoCreacion(Desenlace.OK, cfg.vmid, cfg.nodo, None, None)
            self.progreso.establecer_etapa(Etapa.LISTO)  # como al terminar la creación
            self.progreso.mostrar_resultado(texto, Desenlace.OK, None)
            # M3: rescatada por «Comprobar»; el aviso consta en el libro y en el informe.
            self._sincronizar_libro_uno(
                self._ultimo_resultado, avisos=(AVISO_CREADA_TRAS_COMPROBAR,)
            )
        elif existe is False:
            texto = self.tr("No se creó; puedes intentarlo de nuevo.")
            self._ultimo_resultado = ResultadoCreacion(
                Desenlace.CANCELADO, cfg.vmid, cfg.nodo, None, None
            )
            self.progreso.mostrar_resultado(texto, Desenlace.CANCELADO, None)
            self._sincronizar_libro_uno(self._ultimo_resultado)
            self._desbloquear()
        else:
            texto = self.tr(
                "No se pudo comprobar si la máquina existe. Revisa la conexión e inténtalo "
                "de nuevo antes de volver a crearla."
            )
            self.progreso.mostrar_resultado(texto, Desenlace.CONEXION_PERDIDA, None)
            if res is not None:
                self._ultimo_resultado = res
        self.statusBar().showMessage(texto)
        self._timer_validar.start()

    def _fallo_reanudar(self, error: ErrorProxLaunch) -> None:
        cfg, res = self._cfg_creacion, self._ultimo_resultado
        if cfg is None:
            self._creando = False
            return
        self._al_terminar_creacion(
            ResultadoCreacion(
                Desenlace.CONEXION_PERDIDA,
                cfg.vmid,
                cfg.nodo,
                res.upid if res else self._upid_recibido,
                error,
            )
        )

    # --- Lotes (MVP 2) ----------------------------------------------------------------

    @property
    def _lote_en_curso(self) -> bool:
        """Hay un lote ejecutándose, pausado o deshaciéndose (V-L17)."""
        lote = self._lote
        return lote is not None and not lote.cerrado and (not lote.terminado or lote.deshaciendo)

    def _lote_bloquea_conexion(self) -> bool:
        """Con un lote en marcha solo se puede reconectar si está pausado o esperándolo."""
        lote = self._lote
        if lote is None or not self._lote_en_curso:
            return False
        return not (lote.esperando_reconexion or lote.control.motivo_pausa is not None)

    def _version_forzada(self, sesion: Sesion) -> tuple[int, int] | None:
        caps = sesion.capacidades
        return caps.version if caps.forzada else None

    def _tomar_aviso_informe_parcial(self) -> None:
        ruta = tomar_aviso_informe_parcial(self._deps.directorio_informes)
        if ruta is not None:
            self._aviso_informe_parcial = self.tr(
                "El último lote se cerró sin terminar. Informe: {ruta}"
            ).format(ruta=str(ruta))

    def _al_editar_plantilla(self) -> None:
        """CA-L04.3: editar la plantilla o el lote invalida el resumen ya generado."""
        if (
            self._pila_derecha.currentIndex() == 1
            and not self._planificando
            and not self._iniciando_lote
        ):
            self.resumen_lote.mostrar_vacio()
            self._plan_mostrado = None
            self._pila_derecha.setCurrentIndex(0)

    def _al_cambiar_destino_lote(self) -> None:
        if self.bloque_lote.modo_destino == ModoDestino.UN_NODO and self.bloque_lote.nodo_elegido:
            self.formulario.usar_nodo_manual(self.bloque_lote.nodo_elegido)
        else:
            self.formulario.usar_nodo_automatico()
        self.formulario.establecer_nodos_destino(
            self._nodos_destino_lote(self.formulario.configuracion())
        )

    # --- Fase C: lecturas del firewall (solo GET, en trabajadores) ---

    def _al_pedir_grupos_firewall(self) -> None:
        sesion = self._sesion
        if sesion is None:
            return
        self._lanzador.lanzar(
            leer_grupos_firewall,
            sesion,
            al_terminar=lambda r: self._grupos_firewall_leidos(sesion, r),
            al_fallar=lambda e: self._grupos_firewall_leidos(sesion, LecturaGrupos(None, e)),
        )

    def _grupos_firewall_leidos(self, sesion: Sesion, lectura: LecturaGrupos) -> None:
        if sesion is not self._sesion:
            return  # llegó tras cambiar de servidor: no se muestra (QA-C-B4)
        self.formulario.establecer_grupos_firewall(lectura)

    def _al_pedir_reglas_grupo(self, grupo: str) -> None:
        sesion = self._sesion
        if sesion is None:
            return
        self._lanzador.lanzar(
            leer_reglas_grupo,
            sesion,
            grupo,
            al_terminar=lambda r: self._reglas_grupo_leidas(sesion, r[0], r[1], r[2]),
            al_fallar=lambda e: self._reglas_grupo_leidas(sesion, grupo, None, e),
        )

    def _reglas_grupo_leidas(
        self,
        sesion: Sesion,
        grupo: str,
        reglas: tuple[ReglaFirewall, ...] | None,
        error: ErrorProxLaunch | None,
    ) -> None:
        if sesion is not self._sesion:
            return  # llegó tras cambiar de servidor: no se muestra (QA-C-B4)
        self.formulario.establecer_reglas_grupo(grupo, reglas, error)

    # --- Resumen y simulación ---

    def _ver_resumen_lote(self) -> None:
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None or self._planificando or self._lote_en_curso:
            return
        if self.origen.transferencia_activa:
            return  # V-O27: el resumen no se genera con una transferencia en curso
        definicion = self.bloque_lote.definicion(self.formulario.configuracion())
        self._reintento = None
        self._nodo_reintento = None
        self._planificar(definicion, simulando=False)

    def _planificar(self, definicion: DefinicionLote, *, simulando: bool) -> None:
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None or self._planificando:
            return
        self._planificando = True
        self.resumen_lote.establecer_reintento(self._reintento is not None)
        self.resumen_lote.mostrar_planificando()
        self._pila_derecha.setCurrentIndex(1)
        gen = self._gen_plan
        # RF-T4.8: se relee ``GET /storage`` justo antes, para notar un ``sparse`` cambiado fuera.
        self._releer_sparse_y(
            lambda _cambio: self._lanzar_planificacion(definicion, simulando, gen)
        )

    def _lanzar_planificacion(self, definicion: DefinicionLote, simulando: bool, gen: int) -> None:
        if gen != self._gen_plan:
            return  # se canceló la preparación mientras se releía el almacenamiento
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None:
            self._planificando = False
            return
        vf = self._version_forzada(sesion)
        reloj = self._deps.reloj
        contexto = self._contexto_notas(sesion)
        if simulando and self._reintento is not None:
            # B6: con un reintento pendiente se simula el plan del reintento, no un lote nuevo.
            self._lanzador.lanzar(
                simular_reintento,
                sesion,
                reloj,
                self._reintento,
                definicion,
                vf,
                self._nodo_reintento,
                al_terminar=self._si_vigente(gen, self._al_reintento_simulado),
                al_fallar=self._si_vigente(gen, self._fallo_planificacion),
            )
        elif simulando:
            self._lanzador.lanzar(
                simular_lote,
                sesion,
                reloj,
                definicion,
                inv,
                vf,
                contexto,
                al_terminar=self._si_vigente(gen, self._al_simulado),
                al_fallar=self._si_vigente(gen, self._fallo_planificacion),
            )
        elif self._reintento is not None:
            self._lanzador.lanzar(
                armar_reintento,
                sesion,
                reloj,
                self._reintento,
                definicion,
                vf,
                self._nodo_reintento,
                al_terminar=self._si_vigente(gen, self._al_reintento_armado),
                al_fallar=self._si_vigente(gen, self._fallo_planificacion),
            )
        else:
            self._lanzador.lanzar(
                planificar_lote,
                sesion,
                reloj,
                definicion,
                inv,
                vf,
                contexto,
                al_terminar=self._si_vigente(gen, self._al_planificado),
                al_fallar=self._si_vigente(gen, self._fallo_planificacion),
            )

    def _fallo_planificacion(self, error: ErrorProxLaunch) -> None:
        self._planificando = False
        self._iniciando_lote = False
        self.resumen_lote.mostrar_error(error)
        if es_sesion_caducada(error):
            self.abrir_conexion(texto_error(error))
        self._timer_validar.start()

    def _al_planificado(self, plan: Plan) -> None:
        self._planificando = False
        self._plan_mostrado = plan
        self.resumen_lote.mostrar_plan(
            plan, bloqueo_crear=self._bloqueo_permiso, inventario=self._inv
        )
        self._timer_validar.start()

    def _al_reintento_armado(self, resultado: tuple[Inventario, Plan]) -> None:
        inv, plan = resultado
        self._inv = self.origen.adoptar(inv)
        self._al_planificado(plan)
        self.resumen_lote.mostrar_selector_nodo(
            [n.nombre for n in inv.topologia.nodos if n.en_linea], self._nodo_reintento
        )

    def _al_reintento_simulado(self, resultado: tuple[Inventario, ResultadoSimulacion]) -> None:
        inv, simulacion = resultado
        self._inv = self.origen.adoptar(inv)
        self._al_simulado(simulacion)
        self.resumen_lote.mostrar_selector_nodo(
            [n.nombre for n in inv.topologia.nodos if n.en_linea], self._nodo_reintento
        )

    def _al_cambiar_nodo_reintento(self, nodo: object) -> None:
        """CA-L21.1: otro nodo para todo el reintento; se revalida antes de confirmar."""
        plan = self.resumen_lote.plan
        if plan is None or self._reintento is None or self._planificando:
            return
        self._nodo_reintento = nodo if isinstance(nodo, str) else None
        self._planificar(plan.definicion, simulando=False)

    def _al_simulado(self, resultado: ResultadoSimulacion) -> None:
        self._planificando = False
        self._plan_mostrado = resultado.plan
        self.resumen_lote.mostrar_plan(
            resultado.plan,
            bloqueo_crear=self._bloqueo_permiso,
            simulacion=resultado,
            inventario=self._inv,
        )
        self._timer_validar.start()

    def _simular(self) -> None:
        plan = self.resumen_lote.plan
        if plan is None or self._planificando or self._lote_en_curso:
            return
        self._planificar(plan.definicion, simulando=True)

    def _reducir(self, n: int) -> None:
        """«Reducir a N»: baja la cantidad y vuelve a generar el resumen (CA-L07.7)."""
        self.bloque_lote.establecer_cantidad(n)
        if n > 1:
            self._ver_resumen_lote()
        else:
            self._volver_del_resumen()

    def _si_vigente(self, gen: int, destino: Callable[[Any], None]) -> Callable[[Any], None]:
        """Envuelve un resultado de segundo plano: si se canceló la preparación, se descarta."""

        def _entregar(valor: Any) -> None:
            if gen == self._gen_plan:
                destino(valor)

        return _entregar

    def _cancelar_preparacion(self) -> None:
        """CA-L11.10: cancela la preparación del plan o la simulación; no queda nada creado."""
        self._gen_plan += 1
        self._planificando = False
        self._iniciando_lote = False
        self.resumen_lote.mostrar_vacio()
        self._plan_mostrado = None
        self._pila_derecha.setCurrentIndex(0)
        self._timer_validar.start()

    def _volver_del_resumen(self) -> None:
        if self._iniciando_lote or self._planificando:
            self._cancelar_preparacion()
            return
        self.resumen_lote.mostrar_vacio()
        self._plan_mostrado = None
        self._pila_derecha.setCurrentIndex(0)

    # --- Confirmación e inicio ---

    def _crear_lote_solicitado(self) -> None:
        plan = self.resumen_lote.plan
        sesion = self._sesion
        # CA-L10.7: la bandera se activa antes de lanzar nada.
        if plan is None or sesion is None or self._iniciando_lote or self._lote_en_curso:
            return
        self._iniciando_lote = True
        edad = self._deps.reloj.ahora() - plan.generado_en
        if plan.es_simulacion or edad > PLAN_MAX_EDAD_S:
            self._replanificar(plan)
        else:
            # RF-T4.8: si cambió ``sparse`` desde que se hizo el plan, se vuelve a planificar.
            self._releer_sparse_y(
                lambda cambio: (
                    self._replanificar(plan) if cambio else self._confirmar_e_iniciar(plan)
                )
            )

    def _replanificar(self, plan: Plan) -> None:
        sesion = self._sesion
        if sesion is None:
            self._iniciando_lote = False
            return
        self.resumen_lote.mostrar_planificando()
        vf = self._version_forzada(sesion)
        gen = self._gen_plan
        if self._reintento is not None:
            self._lanzador.lanzar(
                armar_reintento,
                sesion,
                self._deps.reloj,
                self._reintento,
                plan.definicion,
                vf,
                self._nodo_reintento,
                al_terminar=self._si_vigente(gen, lambda r: self._tras_replanificar(plan, r)),
                al_fallar=self._si_vigente(gen, self._fallo_planificacion),
            )
            return
        self._lanzador.lanzar(
            replanificar_lote,
            sesion,
            self._deps.reloj,
            plan.definicion,
            vf,
            self._contexto_notas(sesion),
            al_terminar=self._si_vigente(gen, lambda r: self._tras_replanificar(plan, r)),
            al_fallar=self._si_vigente(gen, self._fallo_planificacion),
        )

    def _tras_replanificar(self, anterior: Plan, resultado: tuple[Inventario, Plan]) -> None:
        inv, nuevo = resultado
        self._inv = self.origen.adoptar(inv)
        diferencia = diferencia_planes(anterior, nuevo)
        if nuevo.bloqueado or diferencia:
            # CA-L10.6: no se envía nada hasta que el usuario revise el plan nuevo.
            self._iniciando_lote = False
            self._plan_mostrado = nuevo
            self.resumen_lote.mostrar_plan(
                nuevo,
                bloqueo_crear=self._bloqueo_permiso,
                diferencia=diferencia or None,
                inventario=self._inv,
            )
            return
        self._confirmar_e_iniciar(nuevo)

    def _confirmar_e_iniciar(self, plan: Plan) -> None:
        inv = self._inv
        n = len(plan.elementos)
        if inv is None or n == 0:
            self._iniciando_lote = False
            self.resumen_lote.liberar()
            return
        if n > UMBRAL_CONFIRMACION_DOBLE:
            acepta = confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Confirmar el envío"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "Se enviarán %n máquinas a Proxmox. ¿Continuar?",
                    None,
                    n,
                ),
                QCoreApplication.translate("VentanaPrincipal", "Crear las máquinas"),
                QCoreApplication.translate("VentanaPrincipal", "Cancelar"),
            )
            if not acepta:
                self._iniciando_lote = False
                self.resumen_lote.liberar()
                return
        self._iniciando_lote = False
        self._iniciar_lote(plan, inv, modo_uno=False)

    def _iniciar_lote(self, plan: Plan, inv: Inventario, *, modo_uno: bool) -> None:
        sesion = self._sesion
        if sesion is None:
            return
        control = ControlLote()
        puente = PuenteLote(plan.elementos, self)
        puente.sucio.connect(self._despertar_timer)
        anterior = self._lote
        if anterior is not None and anterior.libro is not None and not anterior.cerrado:
            # El lote anterior (p. ej. el que se reintenta) conserva su libro y su rollback.
            self._lotes_previos.append(anterior)
        if anterior is not None and anterior.plan is not plan:
            # Empezar otro lote deja de esperar la IP del anterior (ya no se ve) y descarta su
            # contraseña (§9.1)... salvo la que el reintento comparta: reutiliza las mismas
            # máquinas y su secreto.
            self._cancelar_esperas(anterior)
            comparte = {id(x) for x in secretos_de_plan(plan)}
            for sec in secretos_de_plan(anterior.plan):
                if id(sec) not in comparte:
                    sec.olvidar()
        # M4: el libro se crea aquí, antes de ejecutar, para que exista aunque el motor falle
        # y «Deshacer» y «Comprobar» sigan disponibles sobre lo ya creado.
        libro = Libro(plan)
        lote = _Lote(plan, inv, sesion, self._perfil_id, control, puente, modo_uno, libro=libro)
        self._lote = lote
        self._accion_ultimo_lote.setEnabled(False)
        self._bloquear_edicion(True)
        if not modo_uno:
            self.progreso_lote.iniciar(plan)
            self._pila_derecha.setCurrentIndex(2)
        self._refrescar_botones_red()
        adaptada = self._fabrica_adaptada()
        # B3: la espera de IP va en su propio hilo y se lanza antes que el motor.
        espera = self._crear_espera(lote, libro, solo_pendientes=False)
        self._arrancar_espera(lote, espera)
        # Sin espera de IP la llamada es exactamente la de 0.6.0.
        extra_espera: dict[str, Any] = {} if espera is None else {"espera_ip": espera}
        self._lanzador.lanzar(
            ejecutar_lote,
            sesion,
            self._deps.reloj,
            plan,
            inv,
            puente.observar,
            control,
            adaptada,
            libro,
            al_terminar=lambda r: self._al_lote_terminado(lote, r),
            al_fallar=lambda e: self._fallo_lote(lote, e),
            **extra_espera,
        )
        self._timer_lote.start()
        # La contraseña escrita ya vive en el plan: el formulario la suelta (sin olvidarla, la
        # usa el lote) y borra sus campos.
        self.formulario.ceder_secreto()
        self.formulario.limpiar_secretos()

    def _reintentar_ajustes(self) -> None:
        """«Reintentar ajustes» de los clones PARCIAL: solo reenvía los PUT pendientes."""
        lote = self._lote
        vmids = self.progreso_lote.vmids_con_ajustes_pendientes()
        if lote is None or lote.libro is None or lote.cerrado or self._lote_en_curso or not vmids:
            return
        lote.terminado = False
        lote.control = ControlLote()
        lote.cancelando = False
        lote.pausa_mostrada = False
        self.progreso_lote.mostrar_aviso(None)
        self.progreso_lote.establecer_fase(FaseLote.EJECUTANDO)
        # QA-M6: una espera nueva para las máquinas que el reintento enciende con éxito.
        espera = self._crear_espera(lote, lote.libro, solo_pendientes=False, solo_vmids=vmids)
        self._arrancar_espera(lote, espera)
        self._lanzador.lanzar(
            reintentar_ajustes_lote,
            lote.sesion,
            self._deps.reloj,
            lote.libro,
            vmids,
            lote.inv,
            lote.puente.observar,
            lote.control,
            self._fabrica_adaptada(),
            espera,
            al_terminar=lambda libro: self._al_lote_terminado(lote, libro),
            al_fallar=lambda e: self._fallo_lote(lote, e),
        )
        self._timer_lote.start()

    def _fabrica_adaptada(self) -> Callable[[Sesion, Reloj], ServicioCreacion] | None:
        """Fábrica de creación inyectada, con la firma que espera el motor (igual en todo)."""
        fabrica = self._deps.fabrica_creacion
        return (lambda s, _r: fabrica(s)) if fabrica else None

    # --- Seguimiento ---

    def _despertar_timer(self) -> None:
        if not self._timer_lote.isActive():
            self._timer_lote.start()

    def _tick_lote(self) -> None:
        """Lee las instantáneas y las pinta como mucho ACTUALIZACIONES_POR_S veces por segundo."""
        lote = self._lote
        if lote is None:
            self._timer_lote.stop()
            return
        snap = lote.puente.tomar_si_sucio()
        if snap is not None and not lote.cerrado:
            if lote.modo_uno:
                self._refrescar_uno(snap[0])
                self._actualizar_ip_uno(lote)
            else:
                self.progreso_lote.actualizar(snap)
                self._actualizar_espera_ui(lote)
        if lote.puente_rollback is not None:
            res = lote.puente_rollback.tomar_si_sucio()
            if res is not None:
                self.progreso_lote.actualizar_rollback(res)
        if not lote.terminado and not lote.modo_uno:
            self._revisar_pausa(lote)
        if lote.terminado and not lote.deshaciendo and lote.esperas_vivas == 0:
            self._timer_lote.stop()

    def _refrescar_uno(self, e: EntradaLibro) -> None:
        etapa = _ETAPA_POR_ESTADO.get(e.estado)
        if etapa is not None:
            self.progreso.establecer_etapa(etapa)
        if e.upid and e.upid != self._upid_recibido:
            self._al_upid(e.upid)

    def _revisar_pausa(self, lote: _Lote) -> None:
        motivo = lote.control.motivo_pausa
        if motivo is None:
            lote.pausa_mostrada = False
            if self.progreso_lote.fase == FaseLote.PAUSADO:
                self.progreso_lote.establecer_fase(FaseLote.EJECUTANDO)
            return
        if lote.pausa_mostrada or lote.cancelando or lote.control.cancelado.is_set():
            return
        # Sin máquinas por enviar no hay nada que decidir: el lote ya está terminando.
        if not any(e.estado == EstadoMV.PENDIENTE for e in lote.puente.instantanea()):
            return
        lote.pausa_mostrada = True
        self.progreso_lote.establecer_fase(FaseLote.PAUSADO)
        self._mostrar_pausa(lote, motivo)

    def _mostrar_pausa(self, lote: _Lote, motivo: MotivoPausa) -> None:
        sin_confirmar = sum(1 for e in lote.puente.instantanea() if e.estado in ESTADOS_DUDOSOS)
        dialogo = DialogoPausaLote(
            motivo,
            lote.control.error_pausa,
            repetidos=UMBRAL_PAUSA_ERRORES,
            sin_confirmar=sin_confirmar,
            parent=self,
        )
        lote.dialogo_pausa = dialogo
        dialogo.finished.connect(lambda _r: self._tras_pausa(lote, dialogo))
        dialogo.open()

    def _decidir_pausa(self) -> None:
        lote = self._lote
        if lote is None or lote.terminado or lote.dialogo_pausa is not None:
            return
        motivo = lote.control.motivo_pausa
        if motivo is not None:
            self._mostrar_pausa(lote, motivo)

    def _cerrar_dialogo_pausa(self, lote: _Lote) -> None:
        dialogo = lote.dialogo_pausa
        lote.dialogo_pausa = None
        if dialogo is not None:
            dialogo.reject()

    def _tras_pausa(self, lote: _Lote, dialogo: DialogoPausaLote) -> None:
        if lote.dialogo_pausa is dialogo:
            lote.dialogo_pausa = None
        dialogo.deleteLater()
        accion = dialogo.accion
        if accion is None or lote.terminado or lote.cerrado:
            return  # sin decisión: sigue en pausa y «Decidir qué hacer…» la retoma
        if accion == AccionPausa.CONTINUAR:
            lote.control.reanudar(ignorar_causa=True)
        elif accion == AccionPausa.REINTENTAR:
            lote.control.reanudar(ignorar_causa=False)
        elif accion == AccionPausa.DETENER:
            self._cancelar_ya(lote)
            return
        elif accion == AccionPausa.SIN_ETIQUETAS:
            if not confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Seguir sin etiquetas"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "Se detendrá este lote y se armará uno nuevo con las máquinas que faltan, sin "
                    "etiquetas. Después, «Deshacer» solo podrá eliminar las máquinas que "
                    "ProxLaunch confirme que creó él mismo. Antes de crear nada verás el resumen.",
                ),
                QCoreApplication.translate("VentanaPrincipal", "Preparar el lote sin etiquetas"),
                QCoreApplication.translate("VentanaPrincipal", "Cancelar"),
            ):
                lote.pausa_mostrada = False
                return
            lote.continuacion = AccionPausa.SIN_ETIQUETAS
            self._cancelar_ya(lote, mantener_continuacion=True)
            return
        elif accion in (AccionPausa.RECONECTAR, AccionPausa.COMPROBAR_Y_CONTINUAR):
            lote.continuacion = accion
            self.progreso_lote.mostrar_aviso(
                self.tr("Esperando a que terminen las tareas en curso para continuar…")
            )
            lote.control.suspender()
            return
        lote.pausa_mostrada = False
        self.progreso_lote.establecer_fase(FaseLote.EJECUTANDO)

    def _cancelar_lote(self) -> None:
        lote = self._lote
        if lote is None:
            return
        if lote.deshaciendo and lote.control_rollback is not None:
            lote.control_rollback.cancelar()
            return
        if lote.terminado or lote.cancelando:
            return
        # Se consulta el puente directamente: no depende del refresco de la tabla (100 ms).
        if any(e.post_intentado for e in lote.puente.instantanea()) and not confirmar(
            self,
            QCoreApplication.translate("VentanaPrincipal", "Cancelar el lote"),
            QCoreApplication.translate(
                "VentanaPrincipal",
                "Las máquinas que ya se enviaron seguirán creándose en Proxmox y se "
                "esperará su resultado. Las demás no se enviarán.",
            ),
            QCoreApplication.translate("VentanaPrincipal", "Cancelar el lote"),
            QCoreApplication.translate("VentanaPrincipal", "Seguir creando"),
        ):
            return
        self._cancelar_ya(lote)

    def _cancelar_ya(self, lote: _Lote, *, mantener_continuacion: bool = False) -> None:
        lote.cancelando = True
        if not mantener_continuacion:
            lote.continuacion = None
        self._cerrar_dialogo_pausa(lote)
        lote.control.cancelar()
        # Si lo único en vuelo son envíos sin UPID (esperando la comprobación de existencia,
        # +5 s y +15 s), no hay tarea que seguir esperando: se corta esa espera. La máquina
        # queda dudosa y nunca se reenvía. Con tareas ya enviadas se sigue esperando su
        # resultado (CA-L16.2) hasta «Dejar de esperar».
        en_vuelo = [
            e
            for e in lote.puente.instantanea()
            if e.estado in ESTADOS_EN_CURSO and e.post_intentado
        ]
        if en_vuelo and all(e.upid is None for e in en_vuelo):
            lote.control.dejar_de_esperar()
        self.progreso_lote.establecer_fase(FaseLote.CANCELANDO)

    def _dejar_de_esperar(self) -> None:
        lote = self._lote
        if lote is not None and not lote.terminado:
            lote.control.dejar_de_esperar()

    # --- Fin del lote ---

    def _vigente(self, lote: _Lote) -> bool:
        """El resultado de un hilo solo vale si su lote sigue siendo el actual y no se cerró."""
        return lote is self._lote and not lote.cerrado

    def _fallo_lote(self, lote: _Lote, error: ErrorProxLaunch) -> None:
        """El motor falló fuera de lo previsto: la interfaz no se queda «ocupada» (RNF-L11)."""
        self._sin_mas_objetivos(lote)  # QA-B2: las esperas no se quedan aguardando más máquinas
        if not self._vigente(lote):
            return
        if lote.modo_uno:
            self._fin_uno(lote, None, error)
            return
        self._cerrar_dialogo_pausa(lote)
        self.progreso_lote.mostrar_error(
            self.tr("El lote terminó de forma inesperada: {m}").format(m=texto_error(error))
        )
        self._finalizar_lote()

    def _al_lote_terminado(self, lote: _Lote, libro: Libro) -> None:
        self._sin_mas_objetivos(lote)  # QA-B2
        if not self._vigente(lote):
            return
        lote.libro = libro
        self._cerrar_dialogo_pausa(lote)
        if lote.modo_uno:
            self._fin_uno(lote, libro, None)
            self._olvidar_si_no_se_necesita(lote)
            return
        cont, lote.continuacion = lote.continuacion, None
        self._tick_lote_final(lote)
        if cont == AccionPausa.COMPROBAR_Y_CONTINUAR:
            self._continuar_lote(lote, sesion=lote.sesion, comprobar=True)
        elif cont == AccionPausa.RECONECTAR:
            lote.esperando_reconexion = True
            self.progreso_lote.mostrar_aviso(
                self.tr("Reconecta para continuar con las máquinas que faltan.")
            )
            self.abrir_conexion(self.tr("Reconecta para continuar con el lote."))
            if self._dialogo_conexion is None:  # no se pudo abrir: el lote queda detenido
                lote.esperando_reconexion = False
                self._finalizar_lote()
        else:
            self._finalizar_lote()
            if cont == AccionPausa.SIN_ETIQUETAS:
                self._reintentar_pendientes(etiquetar=False)
            else:
                self._olvidar_si_no_se_necesita(lote)

    def _tick_lote_final(self, lote: _Lote) -> None:
        if lote.libro is not None:
            self.progreso_lote.actualizar(lote.libro.instantanea())

    def _continuar_lote(self, lote: _Lote, *, sesion: Sesion, comprobar: bool) -> None:
        """Comprueba las dudosas y envía solo las pendientes, con control y sesión nuevos."""
        libro = lote.libro
        if libro is None:
            return
        lote.esperando_reconexion = False
        lote.sesion = sesion
        lote.control = ControlLote()
        lote.cancelando = False
        lote.pausa_mostrada = False
        self.progreso_lote.mostrar_aviso(None)
        self.progreso_lote.establecer_fase(FaseLote.EJECUTANDO)
        # Una espera de IP nueva para las máquinas que aún faltan por enviar (una por ejecución).
        espera = self._crear_espera(lote, libro, solo_pendientes=True)
        self._arrancar_espera(lote, espera)
        extra_espera: dict[str, Any] = {} if espera is None else {"espera_ip": espera}
        self._lanzador.lanzar(
            continuar_lote,
            sesion,
            self._deps.reloj,
            libro,
            lote.inv,
            lote.puente.observar,
            lote.control,
            comprobar,
            al_terminar=lambda r: self._al_lote_terminado(lote, r),
            al_fallar=lambda e: self._fallo_lote(lote, e),
            **extra_espera,
        )
        self._timer_lote.start()

    def _finalizar_lote(self) -> None:
        lote = self._lote
        if lote is None:
            return
        lote.terminado = True
        lote.deshaciendo = False
        entradas = lote.libro.instantanea() if lote.libro else lote.puente.instantanea()
        self.progreso_lote.actualizar(entradas)
        dudosas = sum(1 for e in entradas if e.estado in ESTADOS_DUDOSOS)
        reintentables = sum(1 for e in entradas if e.estado in _ESTADOS_REINTENTABLES)
        elegibles = 0
        for lt in self._lotes_deshacibles() or ([lote] if lote.libro is not None else []):
            assert lt.libro is not None
            candidatos = ServicioRollback(lt.sesion, self._deps.reloj).elegibles(
                lt.libro,
                etiquetado=lt.plan.definicion.etiquetar,
                excluir_vmids=self._vmids_eliminados(lt),
            )
            elegibles += sum(1 for c in candidatos if c.elegible)
        self.progreso_lote.establecer_fase(
            FaseLote.TERMINADO,
            dudosas=dudosas,
            elegibles=elegibles,
            reintentables=reintentables,
            con_ajustes=len(self.progreso_lote.vmids_con_ajustes_pendientes()),
        )
        self.statusBar().showMessage(texto_barra(entradas))
        reservan = len({r.vmid for r in lote.libro.reservas()}) if lote.libro is not None else 0
        if reservan:  # 0.9.1: las órdenes ZFS están en el informe, no en este panel
            self.progreso_lote.mostrar_aviso(texto_aviso_reservas_lote(reservan))
        self._accion_ultimo_lote.setEnabled(True)
        self._actualizar_espera_ui(lote)
        self._refrescar_botones_red()
        self._timer_validar.start()

    @staticmethod
    def _vmids_eliminados(lote: _Lote) -> frozenset[int]:
        """VMIDs que un «Deshacer» anterior ya eliminó (o ya no existían): no se ofrecen más."""
        return frozenset(
            r.vmid
            for r in lote.resultados_rollback
            if r.estado in (EstadoRollback.ELIMINADA, EstadoRollback.YA_NO_EXISTIA)
        )

    def _fin_uno(self, lote: _Lote, libro: Libro | None, error: ErrorProxLaunch | None) -> None:
        """Una sola máquina: el resultado del motor se muestra con el panel del MVP 1."""
        lote.terminado = True
        self._accion_ultimo_lote.setEnabled(lote.libro is not None)
        cfg = self._cfg_creacion
        if libro is None or cfg is None:
            self._fallo_creacion(error or ErrorProxLaunch(CodigoError.DESCONOCIDO))
            return
        e = libro.instantanea()[0]
        error_uno = e.error
        if error_uno is not None and error_uno.codigo in (
            CodigoError.LOTE_ENVIO_INCIERTO,
            CodigoError.LOTE_EXISTENCIA_INDETERMINADA,
        ):
            error_uno = ErrorProxLaunch(
                error_uno.codigo,
                {**error_uno.params, "nombre": cfg.nombre},
                error_uno.detalle_tecnico,
            )
        if e.estado == EstadoMV.NO_CREADA_SEGURA:
            # Se comprobó tres veces y no existe: mismo texto y estilo neutro que «Comprobar».
            self._fin_uno_inicial = True
            try:
                self._tras_existencia(EstadoMV.NO_CREADA_SEGURA)
            finally:
                self._fin_uno_inicial = False
            return
        if e.estado == EstadoMV.EXISTE_SIN_CONFIRMAR_PROPIEDAD:
            self._mostrar_existe_sin_confirmar(e)
            return
        self._fin_uno_inicial = True
        self._linea_ip_uno = ""
        try:
            self._terminar_uno(e, error_uno)
        finally:
            self._fin_uno_inicial = False
        self._actualizar_ip_uno(lote)

    def _terminar_uno(self, e: EntradaLibro, error_uno: ErrorProxLaunch | None) -> None:
        self._al_terminar_creacion(
            ResultadoCreacion(
                _DESENLACE_POR_ESTADO.get(e.estado, Desenlace.CONEXION_PERDIDA),
                e.elemento.vmid,
                e.elemento.nodo,
                e.upid,
                error_uno,
                list(e.log_tarea),
            ),
            " ".join(t for t in (texto_aviso_entrada(a) for a in e.avisos) if t),
        )
        # Clon PARCIAL con ajustes pendientes (E-O24): se puede reintentar sin crear otra máquina.
        self.progreso.ofrecer_reintentar_ajustes(tiene_ajustes_pendientes(e))
        # 0.9.1: órdenes ZFS de la máquina creada (solo si quedó con discos que reservan espacio).
        lote = self._lote
        if lote is not None and lote.libro is not None and e.estado in ESTADOS_CREADA:
            vmid = e.elemento.vmid
            self.progreso.mostrar_reservas(
                tuple(r for r in lote.libro.reservas() if r.vmid == vmid)
            )

    def _reintentar_ajustes_uno(self) -> None:
        """«Reintentar ajustes» de una sola máquina: mismo camino que el lote, solo los PUT."""
        lote = self._lote
        if lote is None or lote.libro is None or lote.cerrado or not lote.modo_uno or self._creando:
            return
        vmids = tuple(
            e.elemento.vmid for e in lote.libro.instantanea() if tiene_ajustes_pendientes(e)
        )
        if not vmids:
            return
        lote.terminado = False
        lote.control = ControlLote()
        lote.cancelando = False
        self._creando = True
        self._bloquear_edicion(True)
        self._refrescar_botones_red()
        self.progreso.mostrar_progreso_mensaje(self.tr("Reintentando los ajustes pendientes..."))
        espera = self._crear_espera(lote, lote.libro, solo_pendientes=False, solo_vmids=vmids)
        self._arrancar_espera(lote, espera)
        self._lanzador.lanzar(
            reintentar_ajustes_lote,
            lote.sesion,
            self._deps.reloj,
            lote.libro,
            vmids,
            lote.inv,
            lote.puente.observar,
            lote.control,
            self._fabrica_adaptada(),
            espera,
            al_terminar=lambda libro: self._al_lote_terminado(lote, libro),
            al_fallar=lambda e: self._fallo_lote(lote, e),
        )
        self._timer_lote.start()

    def _sincronizar_libro_uno(
        self, resultado: ResultadoCreacion, *, avisos: tuple[str, ...] = ()
    ) -> None:
        """Tras «Comprobar» con una máquina, el libro refleja el resultado (Deshacer, informe)."""
        lote = self._lote
        if self._fin_uno_inicial or lote is None or not lote.modo_uno or lote.libro is None:
            return
        if resultado.desenlace == Desenlace.CANCELADO:
            # B5: cancelado con UPID es dudosa (la tarea pudo seguir); sin UPID no se envió.
            estado = EstadoMV.CONEXION_PERDIDA if resultado.upid else EstadoMV.NO_CREADA_SEGURA
        else:
            estado = EstadoMV(resultado.desenlace.value)
        try:
            era_dudosa = lote.libro.entrada(resultado.vmid).estado in ESTADOS_DUDOSOS
            nueva = lote.libro.resolver(
                resultado.vmid,
                estado,
                t_fin=self._deps.reloj.ahora(),
                upid=resultado.upid,
                error=resultado.error,
                log=resultado.log_tarea,
                avisos=avisos,
            )
        except (AssertionError, KeyError):
            _log.warning("No se pudo actualizar el libro tras comprobar", exc_info=True)
            return
        lote.puente.observar(nueva)
        if era_dudosa and nueva.estado in ESTADOS_CREADA:
            self._leer_reservas_tras_comprobar(lote, nueva)
        # «Deshacer…» solo se ofrece si la máquina es elegible (p. ej. una rescatada sin
        # etiquetas no lo es: no hay forma de demostrar que es nuestra).
        candidatos = ServicioRollback(lote.sesion, self._deps.reloj).elegibles(
            lote.libro,
            etiquetado=lote.plan.definicion.etiquetar,
            excluir_vmids=self._vmids_eliminados(lote),
        )
        if not any(c.elegible for c in candidatos):
            self.progreso.boton_deshacer.setVisible(False)

    def _leer_reservas_tras_comprobar(self, lote: _Lote, entrada: EntradaLibro) -> None:
        """Una máquina dudosa que resulta creada también puede reservar espacio en ZFS: se lee su
        config en segundo plano (solo GET) y se muestran sus órdenes en el panel (0.9.1)."""
        el = entrada.elemento
        self._lanzador.lanzar(
            leer_reservas_de_vm,
            lote.sesion,
            el.cfg,
            lote.inv,
            el.nodo,
            al_terminar=lambda r: self._tras_leer_reservas_uno(lote, el.vmid, r),
            al_fallar=lambda e: _log.warning("Sin reservas ZFS tras comprobar: %s", e),
        )

    def _tras_leer_reservas_uno(
        self, lote: _Lote, vmid: int, reservas: tuple[ReservaVM, ...]
    ) -> None:
        if lote.libro is None or lote is not self._lote:
            return
        if reservas:
            lote.libro.registrar_reservas(vmid, reservas)
        self.progreso.mostrar_reservas(tuple(r for r in lote.libro.reservas() if r.vmid == vmid))

    def _resolver_uno_sin_confirmar(self, cfg: ConfiguracionVM) -> EntradaLibro | None:
        """Tras «Comprobar» halla una máquina sin etiqueta del lote: el libro la marca así."""
        lote = self._lote
        if lote is None or not lote.modo_uno or lote.libro is None:
            return None
        try:
            nueva = lote.libro.resolver(
                cfg.vmid,
                EstadoMV.EXISTE_SIN_CONFIRMAR_PROPIEDAD,
                t_fin=self._deps.reloj.ahora(),
            )
        except (AssertionError, KeyError):
            _log.warning("No se pudo actualizar el libro tras comprobar", exc_info=True)
            return None
        lote.puente.observar(nueva)
        return nueva

    def _mostrar_existe_sin_confirmar(self, e: EntradaLibro) -> None:
        """La máquina existe, pero no se puede asegurar que la creó este lote (CA-L15.5)."""
        self._creando = False
        self._refrescar_botones_red()
        texto = texto_existe_sin_confirmar()
        self._ultimo_resultado = ResultadoCreacion(
            Desenlace.CONEXION_PERDIDA, e.elemento.vmid, e.elemento.nodo, e.upid, None
        )
        self.progreso.mostrar_resultado(texto, Desenlace.CONEXION_PERDIDA, e.upid)
        # No se ofrece «Comprobar» (diría que sí se creó) ni crear otra con ese número.
        self.progreso.boton_comprobar.setVisible(False)
        self.statusBar().showMessage(texto)
        self._timer_validar.start()

    # --- Acciones sobre un lote terminado ---

    def _comprobar_dudosas(self, vmids: frozenset[int] | None = None) -> None:
        lote = self._lote
        if lote is None or lote.libro is None or not lote.terminado or lote.deshaciendo:
            return
        sesion = self._sesion
        if sesion is None or lote.cerrado or lote.perfil_id != self._perfil_id:
            return  # nunca se comprueba un lote contra otro servidor
        lote.terminado = False
        control = ControlLote()
        lote.control = control
        self._accion_ultimo_lote.setEnabled(False)
        self.progreso_lote.establecer_fase(FaseLote.COMPROBANDO)
        self._timer_lote.start()
        self._lanzador.lanzar(
            comprobar_dudosas_lote,
            sesion,
            self._deps.reloj,
            lote.libro,
            lote.puente.observar,
            control,
            None,
            vmids,
            al_terminar=lambda _l: self._tras_comprobar(lote),
            al_fallar=lambda e: self._fallo_lote(lote, e),
        )

    def _tras_comprobar(self, lote: _Lote) -> None:
        if self._vigente(lote):
            self._finalizar_lote()

    def _lotes_deshacibles(self) -> list[_Lote]:
        """Lotes de la sesión que se pueden deshacer: los anteriores y el actual, mismo servidor."""
        todos = [*self._lotes_previos, *([self._lote] if self._lote is not None else [])]
        return [
            lt
            for lt in todos
            if lt.libro is not None and not lt.cerrado and lt.perfil_id == self._perfil_id
        ]

    def _deshacer(self) -> None:
        lote = self._lote
        if lote is None or lote.libro is None or self._sesion is None:
            return
        if lote.deshaciendo or lote.inspeccionando:
            return
        if lote.perfil_id != self._perfil_id:
            return  # otro servidor: ya no se puede deshacer (CA-L18.14)
        servicio = ServicioRollback(self._sesion, self._deps.reloj)
        candidatos: list[CandidatoRollback] = []
        duenos: dict[int, _Lote] = {}  # id del candidato -> lote al que pertenece
        # RF-C1.10: un lote que «Lotes en el servidor» está borrando no se deshace por aquí.
        bloqueados = self._codigos_en_deshacer_inventario
        if any(lt.plan.id_lote in bloqueados for lt in self._lotes_deshacibles()):
            self.statusBar().showMessage(texto_lote_en_deshacer_inventario())
        for lt in self._lotes_deshacibles():
            if lt.plan.id_lote in bloqueados:
                continue
            assert lt.libro is not None
            for c in servicio.elegibles(
                lt.libro,
                etiquetado=lt.plan.definicion.etiquetar,
                excluir_vmids=self._vmids_eliminados(lt),
            ):
                candidatos.append(c)
                duenos[id(c)] = lt
        if not candidatos and bloqueados:
            return
        hay_espera = any(lt.esperas_vivas > 0 for lt in self._lotes_deshacibles())
        dialogo = DialogoDeshacer(candidatos, self, hay_espera_ip=hay_espera)
        dialogo.finished.connect(lambda r: self._tras_dialogo_deshacer(lote, dialogo, r, duenos))
        dialogo.open()

    def _tras_dialogo_deshacer(
        self, lote: _Lote, dialogo: DialogoDeshacer, r: int, duenos: dict[int, _Lote]
    ) -> None:
        elegidos = dialogo.elegidos() if r == QDialog.DialogCode.Accepted else []
        dialogo.deleteLater()
        sesion = self._sesion
        if not elegidos or sesion is None or lote.deshaciendo or lote.inspeccionando:
            return
        # A2: mientras el diálogo estaba abierto pudo cambiar el perfil o cerrarse el lote.
        # Nunca se deshace un lote contra un servidor distinto del suyo.
        if not self._vigente(lote) or lote.perfil_id != self._perfil_id:
            return
        elegidos = [
            c
            for c in elegidos
            if (dueno := duenos.get(id(c), lote)) is not None
            and not dueno.cerrado
            and dueno.perfil_id == self._perfil_id
        ]
        if not elegidos:
            return
        # Cada lote se deshace con su propio id y su propia política de etiquetas.
        grupos: list[tuple[list[CandidatoRollback], str, bool]] = []
        dueno_de_vmid: dict[int, _Lote] = {}
        for lt in {id(x): x for x in (duenos.get(id(c), lote) for c in elegidos)}.values():
            propios = [c for c in elegidos if duenos.get(id(c), lote) is lt]
            grupos.append((propios, lt.plan.id_lote, lt.plan.definicion.etiquetar))
            for c in propios:
                dueno_de_vmid[c.entrada.elemento.vmid] = lt
        # Fase A (RF-A6.4): antes de borrar se inspeccionan (solo lectura, en un trabajador) las
        # máquinas propias encendidas o protegidas; si las hay, se pide confirmación expresa.
        lote.inspeccionando = True
        self.statusBar().showMessage(texto_comprobando_antes_de_deshacer())
        inv = self._inv
        permisos = inv.catalogo.permisos if inv is not None and inv.catalogo is not None else None
        self._lanzador.lanzar(
            inspeccionar_lotes,
            sesion,
            self._deps.reloj,
            grupos,
            permisos,
            al_terminar=lambda insp: self._tras_inspeccion_deshacer(
                lote, elegidos, grupos, dueno_de_vmid, insp
            ),
            al_fallar=lambda e: self._fallo_inspeccion_deshacer(lote, e),
        )

    def _fallo_inspeccion_deshacer(self, lote: _Lote, error: ErrorProxLaunch) -> None:
        lote.inspeccionando = False
        if not self._vigente(lote):
            return
        self.statusBar().clearMessage()
        QMessageBox.warning(
            self,
            self.tr("Deshacer"),
            texto_inspeccion_fallida() + "\n" + texto_error(error),
        )

    def _tras_inspeccion_deshacer(
        self,
        lote: _Lote,
        elegidos: list[CandidatoRollback],
        grupos: list[tuple[list[CandidatoRollback], str, bool]],
        dueno_de_vmid: dict[int, _Lote],
        inspeccion: InspeccionRollback,
    ) -> None:
        lote.inspeccionando = False
        if not self._vigente(lote) or lote.perfil_id != self._perfil_id:
            return
        self.statusBar().clearMessage()
        if not inspeccion.hay_algo_que_avisar:
            # CA-A6.4.1: nada que forzar, sin diálogo extra (flujo de 0.5.1).
            self._ejecutar_deshacer(lote, elegidos, grupos, dueno_de_vmid)
            return
        dialogo = DialogoConfirmarDeshacerForzado(inspeccion, self)
        dialogo.finished.connect(
            lambda _r: self._tras_confirmar_forzado(
                lote, dialogo, elegidos, grupos, dueno_de_vmid, inspeccion
            )
        )
        dialogo.open()

    def _tras_confirmar_forzado(
        self,
        lote: _Lote,
        dialogo: DialogoConfirmarDeshacerForzado,
        elegidos: list[CandidatoRollback],
        grupos: list[tuple[list[CandidatoRollback], str, bool]],
        dueno_de_vmid: dict[int, _Lote],
        inspeccion: InspeccionRollback,
    ) -> None:
        eleccion = dialogo.eleccion
        dialogo.deleteLater()
        if eleccion == EleccionDeshacer.CANCELAR:
            return  # CA-A1.5.2: sin confirmar no se escribe nada
        if not self._vigente(lote) or lote.perfil_id != self._perfil_id or lote.deshaciendo:
            return
        # SEG-A-01: solo se fuerzan exactamente las máquinas que el usuario vio en el diálogo.
        if eleccion == EleccionDeshacer.FORZAR:
            self._ejecutar_deshacer(
                lote,
                elegidos,
                grupos,
                dueno_de_vmid,
                forzar_apagado=frozenset(inspeccion.encendidas),
                forzar_desproteccion=frozenset(inspeccion.protegidas),
            )
        else:
            self._ejecutar_deshacer(lote, elegidos, grupos, dueno_de_vmid)

    def _ejecutar_deshacer(
        self,
        lote: _Lote,
        elegidos: list[CandidatoRollback],
        grupos: list[tuple[list[CandidatoRollback], str, bool]],
        dueno_de_vmid: dict[int, _Lote],
        *,
        forzar_apagado: frozenset[int] = frozenset(),
        forzar_desproteccion: frozenset[int] = frozenset(),
    ) -> None:
        sesion = self._sesion
        if sesion is None:
            return
        # B3 (RF-B3.5, DT-B14): ANTES del primer ``DELETE`` se deja de sondear la IP de las
        # máquinas elegidas. ``cancelar`` bloquea hasta que termina la petición en vuelo: lo hace
        # el trabajador de Deshacer, en su hilo y antes de borrar (nunca el hilo de la interfaz).
        elegidos_vmids = frozenset(c.entrada.elemento.vmid for c in elegidos)
        esperas_a_cancelar = [
            (espera, elegidos_vmids)
            for lt in {id(x): x for x in (lote, *dueno_de_vmid.values())}.values()
            for espera in lt.esperas
        ]
        lote.deshaciendo = True
        self._accion_ultimo_lote.setEnabled(False)
        lote.control_rollback = ControlLote()
        lote.puente_rollback = PuenteRollback(self)
        if lote.modo_uno:
            # La vista de una máquina no tiene tabla de borrado: se usa la del lote.
            assert lote.libro is not None
            self.progreso_lote.iniciar(lote.plan)
            self.progreso_lote.actualizar(lote.libro.instantanea())
            self._pila_derecha.setCurrentIndex(2)
        self.progreso_lote.iniciar_rollback(
            (c.entrada.elemento.nombre, c.entrada.elemento.vmid, c.entrada.elemento.nodo)
            for c in elegidos
        )
        self.progreso_lote.establecer_fase(FaseLote.DESHACIENDO)
        self.statusBar().showMessage(self.tr("Eliminando las máquinas elegidas…"))
        inv = self._inv
        permisos = inv.catalogo.permisos if inv is not None and inv.catalogo is not None else None
        self._lanzador.lanzar(
            deshacer_lotes,
            sesion,
            self._deps.reloj,
            grupos,
            lote.puente_rollback.observar,
            lote.control_rollback,
            forzar_apagado,
            forzar_desproteccion,
            permisos,
            esperas_a_cancelar=esperas_a_cancelar,
            al_terminar=lambda r2: self._tras_deshacer(lote, r2, dueno_de_vmid),
            al_fallar=lambda e: self._fallo_deshacer(lote, e),
        )
        self._timer_lote.start()

    def _tras_deshacer(
        self,
        lote: _Lote,
        resultados: list[ResultadoRollback],
        duenos: dict[int, _Lote] | None = None,
    ) -> None:
        for lt in {id(x): x for x in [lote, *(duenos or {}).values()]}.values():
            propios = [r for r in resultados if (duenos or {}).get(r.vmid, lote) is lt]
            lt.resultados_rollback = [
                *(r for r in lt.resultados_rollback if r.vmid not in {x.vmid for x in propios}),
                *propios,
            ]
        if not self._vigente(lote):
            return  # el lote se cerró (cambio de perfil o cierre): solo quedan los datos
        self.progreso_lote.actualizar_rollback(resultados)
        error = lote.control_rollback.error_pausa if lote.control_rollback else None
        if error is not None:
            self.progreso_lote.mostrar_error(texto_error(error))
        lote.deshaciendo = False
        lote.puente_rollback = None
        self._finalizar_lote()
        self._descubrir()  # CA-L18.12: refresca VMIDs y espacio libre

    def _fallo_deshacer(self, lote: _Lote, error: ErrorProxLaunch) -> None:
        if not self._vigente(lote):
            return
        self.progreso_lote.mostrar_error(texto_error(error))
        lote.deshaciendo = False
        lote.puente_rollback = None
        self._finalizar_lote()

    def _reintentar_pendientes(self, *, etiquetar: bool | None = None) -> None:
        """RF-L21: arma un lote nuevo con lo que no se creó y lo pasa por el resumen."""
        lote = self._lote
        if lote is None or self._sesion is None or self._planificando:
            return
        entradas = lote.libro.instantanea() if lote.libro else lote.puente.instantanea()
        elementos = tuple(e.elemento for e in entradas if e.estado in _ESTADOS_REINTENTABLES)
        if not elementos:
            return
        # Homogéneo: igual que en el MVP 2. Por filas: una fila por máquina con su propia
        # configuración, nombre, VMID y nodo (CA-C08.10).
        definicion = dataclasses.replace(
            definicion_para_reintento(lote.plan.definicion, elementos),
            etiquetar=lote.plan.definicion.etiquetar if etiquetar is None else etiquetar,
        )
        self._reintento = elementos
        self._nodo_reintento = None
        self._planificar(definicion, simulando=False)

    def _metadatos_informe(self, sesion: Sesion, inv: Inventario) -> MetadatosInforme:
        """Contexto del informe: nunca host, IP ni usuario (CA-L19.3)."""
        topologia = inv.topologia
        return MetadatosInforme(
            nombre_perfil=sesion.perfil.nombre,
            version_proxmox=sesion.version.texto,
            es_cluster=topologia.es_cluster,
            nombre_cluster=topologia.nombre_cluster,
            fecha_hora_local=datetime.now().astimezone().isoformat(timespec="seconds"),
        )

    @staticmethod
    def _valores_a_ocultar(sesion: Sesion) -> list[str]:
        """Host(s) y usuario del perfil: se quitan literalmente de todo texto del informe."""
        perfil = sesion.perfil
        valores = [*perfil.hosts, sesion.host_activo, perfil.usuario, sesion.usuario_efectivo]
        return [v for v in valores if v]

    def _informe_actual(self) -> InformeLote | None:
        lote = self._lote
        if lote is None:
            return None
        metadatos = self._metadatos_informe(lote.sesion, lote.inv)
        rollback = tuple(lote.resultados_rollback)
        ocultar = self._valores_a_ocultar(lote.sesion)
        if lote.libro is not None:
            return construir_informe(
                lote.plan,
                lote.libro,
                metadatos,
                rollback=rollback,
                reloj=self._deps.reloj,
                ocultar=ocultar,
                transferencias=self.origen.registro.lista(),
            )
        return informe_desde_entradas(
            lote.plan,
            lote.puente.instantanea(),
            metadatos,
            rollback,
            self._deps.reloj.ahora(),
            ocultar,
            self.origen.registro.lista(),
        )

    def _informe_de_simulacion(self) -> InformeLote | None:
        """CA-L11.8: la simulación sale como informe RF-L19 con la misma función de generación."""
        plan, sesion, inv = self.resumen_lote.plan, self._sesion, self._inv
        if plan is None or sesion is None or inv is None or not plan.es_simulacion:
            return None
        return informe_desde_entradas(
            plan,
            tuple(EntradaLibro(e) for e in plan.elementos),
            self._metadatos_informe(sesion, inv),
            (),
            self._deps.reloj.ahora(),
            self._valores_a_ocultar(sesion),
            self.origen.registro.lista(),
        )

    def _informe_simulacion(self) -> None:
        informe = self._informe_de_simulacion()
        if informe is None:
            return
        dialogo = DialogoInforme(informe, self._deps.directorio_informes, self)
        dialogo.finished.connect(lambda _r: dialogo.deleteLater())
        dialogo.open()

    def _mostrar_informe(self) -> None:
        informe = self._informe_actual()
        if informe is None:
            return
        dialogo = DialogoInforme(informe, self._deps.directorio_informes, self)
        dialogo.finished.connect(lambda _r: dialogo.deleteLater())
        dialogo.open()

    def _volver_de_lote(self) -> None:
        lote = self._lote
        if (
            lote is not None
            and any(e.estado in ESTADOS_DUDOSOS for e in self.progreso_lote.entradas)
            and not confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Hay máquinas sin confirmar"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "No sabemos si algunas máquinas se crearon. Si vuelves y repites el lote, "
                    "podrías duplicarlas. ¿Volver de todos modos?",
                ),
                QCoreApplication.translate("VentanaPrincipal", "Volver de todos modos"),
                QCoreApplication.translate("VentanaPrincipal", "Quedarme aquí"),
            )
        ):
            return
        self._pila_derecha.setCurrentIndex(0)
        if lote is not None:
            # Se cierra el resultado: se deja de esperar la IP. La contraseña solo se olvida si el
            # lote ya no se puede reintentar (QA-M5); si no, sigue hasta que se cierre de verdad.
            self._cancelar_esperas(lote)
            self._olvidar_si_no_se_necesita(lote)
        if lote is not None and lote.modo_uno:
            self.progreso.reiniciar()
        self._desbloquear()
        self.resumen_lote.mostrar_vacio()
        self._plan_mostrado = None
        self._timer_validar.start()

    def _ver_ultimo_lote(self) -> None:
        lote = self._lote
        if lote is None or lote.libro is None or lote.cerrado or self._lote_en_curso:
            return  # A2: con un lote, rollback o comprobación en curso no se reinicia la vista
        self.progreso_lote.iniciar(lote.plan)
        self._pila_derecha.setCurrentIndex(2)
        self._bloquear_edicion(True)
        self._finalizar_lote()

    def _cerrar_lote_por_cambio_de_perfil(self, lote: _Lote) -> None:
        """CA-L17.4: con otro servidor el lote anterior queda cerrado y sin acciones."""
        lote.cerrado = True
        self._cancelar_esperas(lote)
        self._olvidar_secretos(lote)
        for previo in self._lotes_previos:
            previo.cerrado = True
            self._cancelar_esperas(previo)
            self._olvidar_secretos(previo)
        self._lotes_previos.clear()
        lote.control.dejar_de_esperar()
        if lote.control_rollback is not None:
            lote.control_rollback.cancelar()
        self._cerrar_dialogo_pausa(lote)
        self._lote = None
        self._timer_lote.stop()
        self._accion_ultimo_lote.setEnabled(False)
        self.progreso_lote.iniciar(lote.plan)
        self.resumen_lote.mostrar_vacio()
        self._pila_derecha.setCurrentIndex(0)

    def _guardar_informe_parcial(self, lote: _Lote) -> None:
        informe = self._informe_actual()
        if informe is not None:
            ruta = guardar_informe_parcial(informe, self._deps.directorio_informes)
            if ruta is not None:
                _log.info("Informe parcial guardado en %s", ruta)

    # --- MVP 3: perfiles de máquina, lotes guardados e importación CSV ----------------------

    def _preparar_almacen_perfiles(self) -> AlmacenPerfilesMaquina:
        """Almacén de perfiles de máquina: el inyectado o el de la carpeta de configuración."""
        if self._deps.perfiles_maquina is not None:
            return self._deps.perfiles_maquina
        ruta = Path(self._deps.perfiles.ruta).with_name("perfiles_maquina.json")
        almacen = AlmacenPerfilesMaquina(
            ruta, fabrica=perfiles_fabrica(textos_perfiles_fabrica()), app_version=__version__
        )
        almacen.cargar()  # inexistente = vacío; ilegible = solo fábrica y aviso (CA-P12.2/3)
        return almacen

    def _avisos_perfiles_maquina(self) -> list[str]:
        """Avisos del archivo de perfiles de máquina (ilegible, dañado, de versión futura)."""
        estado = self._almacen_perfiles.estado
        avisos: list[str] = []
        if estado.error_lectura:
            avisos.append(
                self.tr(
                    "No se pudo leer el archivo de perfiles de máquina (permisos): solo verás los "
                    "perfiles de fábrica."
                )
            )
        elif estado.hubo_corrupcion:
            avisos.append(
                self.tr(
                    "El archivo de perfiles de máquina estaba dañado: se guardó una copia y se "
                    "empezó uno nuevo."
                )
            )
        if estado.solo_lectura:
            avisos.append(texto_error(ErrorProxLaunch(CodigoError.PERFILES_SOLO_LECTURA)))
        if estado.descartados:
            avisos.append(
                self.tr(
                    "Se omitieron %n perfiles dañados del archivo de perfiles.",
                    None,
                    len(estado.descartados),
                )
            )
        return avisos

    def _bloquear_edicion(self, bloqueado: bool) -> None:
        """Bloquea o libera todo lo que edita el lote (formulario, bloque, perfil y filas)."""
        self.formulario.bloquear(bloqueado)
        self.bloque_lote.bloquear(bloqueado)
        self.selector_perfil.bloquear(bloqueado)
        self.panel_filas.bloquear(bloqueado)
        self.panel_no_encaja.setEnabled(not bloqueado)
        self._actualizar_acciones()

    def _actualizar_acciones(self) -> None:
        """Habilita las acciones de archivo y de perfil según la conexión y el trabajo en curso."""
        listo = self._formulario_listo and self._sesion is not None and self._inv is not None
        libre = not self._lote_en_curso and not self._creando
        sin_plan = not self._planificando and not self._iniciando_lote
        self._accion_abrir_lote.setEnabled(listo and libre and sin_plan)
        self._accion_guardar_lote.setEnabled(listo)  # también con un lote en marcha (CA-G02.4)
        self._accion_guardar_lote_como.setEnabled(listo)
        self._accion_importar_csv.setEnabled(libre and sin_plan)
        self._accion_plantilla_csv.setEnabled(True)
        self._accion_informe_csv.setEnabled(self._lote is not None and not self._lote.modo_uno)
        self._accion_guardar_perfil.setEnabled(
            listo and libre and not self.bloque_lote.es_por_filas
        )
        self._accion_administrar_perfiles.setEnabled(libre)
        self.origen.establecer_ocupado(not libre or not sin_plan)
        self._accion_capacidades.setEnabled(listo)
        self._actualizar_accion_plantilla_imagen(listo and libre and sin_plan)
        self._actualizar_accion_importar_libvirt(listo and libre and sin_plan)
        self._actualizar_accion_inventario()
        self._accion_recordados.setEnabled(
            listo and self.origen.hay_recordado_no_disponible(self.formulario.nodo_efectivo())
        )

    def _ver_archivos_subidos(self) -> None:
        """«Archivos subidos en esta sesión»: copiar o guardar la lista (RF-O25)."""
        self._mostrar_y_borrar(
            DialogoTransferenciasSesion(self.origen.registro, self, lanzador=self._lanzador)
        )

    # --- Fase C (C1): «Lotes en el servidor» ---

    def _actualizar_accion_inventario(self) -> None:
        """Habilitada con conexión y una versión que lo permita (RF-C1.1); si no, dice por qué."""
        sesion = self._sesion
        motivo = ""
        if sesion is None or self._inv is None:
            motivo = texto_sin_conexion_inventario()
        elif not sesion.capacidades.tiene(Funcion.INVENTARIO_LOTES):
            mayor, menor = sesion.capacidades.requisito(Funcion.INVENTARIO_LOTES)
            motivo = texto_sin_version_inventario(f"{mayor}.{menor}")
        self._accion_inventario.setEnabled(not motivo)
        self._accion_inventario.setStatusTip(motivo)
        self._accion_inventario.setToolTip(motivo)

    def _codigos_de_lotes_de_sesion(self) -> frozenset[str]:
        """Códigos de los lotes abiertos en esta sesión y servidor (V-C07, RF-C1.10)."""
        return frozenset(lt.plan.id_lote for lt in self._lotes_deshacibles())

    def _abrir_inventario(self) -> None:
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None or not self._accion_inventario.isEnabled():
            return
        existente = self._dialogo_inventario
        if existente is not None:
            existente.raise_()
            existente.activateWindow()
            return
        catalogo = inv.catalogo
        permisos = catalogo.permisos if catalogo is not None else None
        estados = disponibilidad_fase_c(permisos, sesion.capacidades)
        dialogo = DialogoInventarioLotes(
            sesion=sesion,
            reloj=self._deps.reloj,
            lanzador=self._lanzador,
            permisos=permisos,
            lotes_de_sesion=self._codigos_de_lotes_de_sesion,
            estado_ip=estados.get(OpcionC.IP_INVENTARIO),
            parent=self,
        )
        self._dialogo_inventario = dialogo
        dialogo.deshacer_empezado.connect(self._codigos_en_deshacer_inventario.add)
        dialogo.deshacer_terminado.connect(
            lambda codigo: self._al_terminar_deshacer_inventario(codigo, sesion)
        )
        dialogo.sesion_expirada.connect(
            lambda e: self._manejar_fallo(e, durante="en el inventario")
        )
        dialogo.finished.connect(lambda _r: self._cerrar_dialogo_inventario(dialogo))
        dialogo.show()
        dialogo.iniciar()

    def _al_terminar_deshacer_inventario(self, codigo: str, sesion: Sesion | None = None) -> None:
        """Terminó (o falló) el borrado del inventario: «Lote > Deshacer» vuelve a poder usarlo."""
        self._codigos_en_deshacer_inventario.discard(codigo)
        # Un lote de la sesión pudo perder máquinas: se refrescan VMIDs y espacio libre.
        if sesion is not None and sesion is not self._sesion:
            return  # el servidor cambió desde que empezó el borrado: no se relee el nuevo (QA-C-B5)
        if self._sesion is not None and not self._lote_en_curso and not self._creando:
            self._descubrir()

    def _cerrar_dialogo_inventario(self, dialogo: DialogoInventarioLotes) -> None:
        if self._dialogo_inventario is dialogo:
            self._dialogo_inventario = None
        if dialogo.hay_trabajo:
            # Un borrado sigue en vuelo (cierre forzado): el diálogo se destruye cuando termine.
            dialogo.deshacer_terminado.connect(lambda _c: dialogo.deleteLater())
        else:
            dialogo.deleteLater()

    def _cerrar_inventario_por_cambio_de_servidor(self) -> None:
        """Otro perfil o sesión cerrada: el inventario anterior no sigue (CA-C1.14.1)."""
        dialogo = self._dialogo_inventario
        if dialogo is not None:
            dialogo.cerrar_por_cambio_de_servidor()

    # --- Fase B: cloud-init de la plantilla elegida ---

    def _actualizar_info_cloudinit(
        self, cfg: ConfiguracionVM, sesion: Sesion, inv: Inventario
    ) -> None:
        """Dice al formulario qué trae la plantilla elegida (unidad cloud-init, tarjetas, valores
        heredados) y qué opciones de la fase B se pueden usar (versión, privilegios, snippets).

        Es puro y barato: se llama en cada revalidación; la sección ignora lo que no cambió.
        """
        catalogo = inv.catalogo
        permisos = catalogo.permisos if catalogo is not None else None
        info = self.origen.info_cloudinit(cfg)
        disponibilidad = disponibilidad_fase_b(
            permisos, sesion.capacidades, info, self.formulario.hay_storage_snippets()
        )
        self.formulario.establecer_info_cloudinit(info, disponibilidad)

    # --- Fase B: asistente «Crear plantilla desde imagen cloud» (B2) ---

    def _actualizar_accion_plantilla_imagen(self, libre: bool) -> None:
        """Habilita «Crear plantilla desde imagen cloud…» (RF-B2.1): con conexión y sin una
        transferencia, un lote o un asistente ya en marcha."""
        sesion = self._sesion
        # Con la mínima 8.4 (D2) el asistente no depende de la versión: basta con conexión.
        ocupado = self.origen.transferencia_activa or self._dialogo_b2 is not None
        self._accion_plantilla_imagen.setEnabled(bool(sesion is not None and libre and not ocupado))
        self._accion_plantilla_imagen.setToolTip("")

    def _abrir_plantilla_imagen(self) -> None:
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None or self._dialogo_b2 is not None:
            return
        if self._creando or self._lote_en_curso or self.origen.transferencia_activa:
            self.statusBar().showMessage(
                self.tr(
                    "Hay una transferencia, un lote o una simulación en curso. Espera a que "
                    "termine o cancélala."
                )
            )
            return
        dialogo = DialogoPlantillaImagen(
            sesion=sesion,
            reloj=self._deps.reloj,
            lanzador=self._lanzador,
            transferencias=self.origen.servicio_transferencias,
            inv=inv,
            avanzado=self.avanzado,
            nodo=self.formulario.nodo_efectivo(),
            fabrica_creacion=self._fabrica_adaptada(),
            parent=self,
        )
        self._dialogo_b2 = dialogo
        dialogo.terminada.connect(self._tras_plantilla_imagen)
        dialogo.finished.connect(lambda _r: self._cerrar_dialogo_b2(dialogo))
        self._actualizar_acciones()
        dialogo.open()

    def _tras_plantilla_imagen(self, _estado: object) -> None:
        """La plantilla ya existe: se relee la lista de «Clonar una plantilla» (RF-B2.11)."""
        self.origen.cargar_plantillas(forzar=True)
        self.statusBar().showMessage(self.tr("Plantilla creada. Ya puedes clonarla."))
        self._descubrir()  # refresca VMID y espacio libre

    def _cerrar_dialogo_b2(self, dialogo: DialogoPlantillaImagen) -> None:
        if self._dialogo_b2 is dialogo:
            self._dialogo_b2 = None
        dialogo.deleteLater()
        self._actualizar_acciones()
        self._timer_validar.start()

    # --- Fase D (D1): «Importar desde libvirt» ---

    def _actualizar_accion_importar_libvirt(self, libre: bool) -> None:
        """Habilita «Importar desde libvirt…» (RF-D1.1): con conexión, sin un lote por filas y sin
        otro asistente o trabajo en marcha; sin conexión dice por qué."""
        sesion = self._sesion
        libre = libre and not self.bloque_lote.es_por_filas
        self._accion_importar_libvirt.setEnabled(
            bool(sesion is not None and self._inv is not None and libre)
            and self._dialogo_libvirt is None
        )
        motivo = (
            ""
            if sesion is not None
            else self.tr("Conéctate a un servidor para traer una máquina de libvirt.")
        )
        self._accion_importar_libvirt.setStatusTip(motivo)
        self._accion_importar_libvirt.setToolTip(motivo)

    def _formulario_modificado(self) -> bool:
        """¿El usuario ya escribió algo en el formulario? (el origen elegido no cuenta)."""
        cfg = self.formulario.configuracion()
        if cfg.nombre.strip():
            return True
        base = self._cfg_ultima_aplicada
        if base is None:
            return False
        sin_origen = dataclasses.replace(
            cfg, origen=base.origen, detalle_origen=base.detalle_origen, tipo_so=base.tipo_so
        )
        return not hardware_igual(sin_origen, base)

    def _nodos_de_destino_libvirt(self) -> tuple[str, ...]:
        """Servidores donde puede acabar la máquina: los elegidos del lote o, si no hay, todos los
        que están en línea (RF-D1.6)."""
        inv = self._inv
        if inv is None:
            return ()
        elegidos = self._nodos_destino_lote(self.formulario.configuracion())
        if elegidos:
            return elegidos
        return tuple(n.nombre for n in inv.topologia.nodos if n.en_linea)

    def _abrir_importar_libvirt(self) -> None:
        sesion, inv = self._sesion, self._inv
        if sesion is None or inv is None or self._dialogo_libvirt is not None:
            return
        if (
            self._creando
            or self._lote_en_curso
            or self._planificando
            or self._iniciando_lote
            or self.bloque_lote.es_por_filas
        ):
            return
        self._gen_libvirt += 1
        dialogo = DialogoImportarLibvirt(
            self,
            inv=inv,
            nodos=self._nodos_de_destino_libvirt(),
            nodo=self.formulario.nodo_efectivo() or None,
            cantidad=self.bloque_lote.cantidad_valor(),
            formulario_modificado=self._formulario_modificado(),
        )
        self._dialogo_libvirt = dialogo
        gen = self._gen_libvirt
        dialogo.pide_lectura.connect(lambda ruta: self._leer_libvirt(dialogo, gen, ruta))
        dialogo.pide_propuesta.connect(
            lambda dominio, mac, nodo: self._proponer_libvirt(dialogo, dominio, mac, nodo)
        )
        dialogo.accepted.connect(lambda: self._aplicar_libvirt(dialogo))
        dialogo.finished.connect(lambda _r: self._libvirt_cerrado(dialogo))
        self._actualizar_acciones()
        dialogo.open()

    def _leer_libvirt(self, dialogo: DialogoImportarLibvirt, gen: int, ruta: Path) -> None:
        """Lee el XML en un trabajador (RNF-D6); un resultado de otra lectura se descarta."""
        self._gen_libvirt += 1
        gen = self._gen_libvirt
        self._lanzador.lanzar(
            leer_xml_libvirt,
            ruta,
            al_terminar=lambda d: self._libvirt_leido(dialogo, gen, d, None),
            al_fallar=lambda e: self._libvirt_leido(dialogo, gen, None, e),
        )

    def _libvirt_leido(
        self,
        dialogo: DialogoImportarLibvirt,
        gen: int,
        dominio: DominioLibvirt | None,
        error: ErrorProxLaunch | None,
    ) -> None:
        if gen != self._gen_libvirt or dialogo is not self._dialogo_libvirt:
            return  # archivo abandonado, sesión nueva o diálogo cerrado
        if error is not None and es_sesion_caducada(error):
            self._manejar_fallo(error, durante="al leer el XML")
        dialogo.establecer_resultado(dominio, error)

    def _proponer_libvirt(
        self,
        dialogo: DialogoImportarLibvirt,
        dominio: DominioLibvirt,
        conservar_mac: bool,
        nodo: str,
    ) -> None:
        """Calcula la vista previa (puro y rápido: no abre archivos ni usa la red)."""
        if dialogo is not self._dialogo_libvirt:
            return
        propuesta = proponer(
            dominio,
            self.formulario.configuracion(),
            self._inv,
            nodo or None,
            conservar_mac=conservar_mac,
        )
        dialogo.establecer_propuesta(propuesta)

    def _aplicar_libvirt(self, dialogo: DialogoImportarLibvirt) -> None:
        """«Rellenar el formulario»: una sola aplicación de la propuesta (CL-D23)."""
        propuesta = dialogo.propuesta_aceptada
        if propuesta is None or dialogo is not self._dialogo_libvirt:
            return
        nodo = dialogo.nodo_elegido
        if nodo and nodo != self.formulario.nodo_efectivo() and not self.bloque_lote.es_lote:
            # La vista previa se evaluó contra ese servidor: el formulario pasa a usarlo.
            self.formulario.usar_nodo_manual(nodo)
        self.formulario.aplicar_propuesta_libvirt(propuesta, dialogo.macs_origen)
        self.statusBar().showMessage(
            self.tr("Formulario rellenado desde libvirt. Elige la imagen de cada disco.")
        )
        self._timer_validar.start()

    def _libvirt_cerrado(self, dialogo: DialogoImportarLibvirt) -> None:
        if self._dialogo_libvirt is dialogo:
            self._dialogo_libvirt = None
        dialogo.deleteLater()
        self._actualizar_acciones()

    def _cerrar_dialogo_libvirt(self) -> None:
        """Cierra el asistente (otro servidor o sesión cerrada) y descarta lo que aún llegue."""
        self._gen_libvirt += 1
        dialogo = self._dialogo_libvirt
        if dialogo is not None:
            dialogo.reject()

    # --- Fase D (D2, D3): arquitectura del servidor, mapeos y modelos de CPU ---

    def _al_pedir_mapeos(self) -> None:
        """La sección «Hardware del clúster» se abrió: se leen los mapeos (RNF-D4)."""
        self.origen.cargar_mapeos()

    def _al_pedir_cpus(self, nodos: object) -> None:
        """El tipo de CPU pide los modelos de los nodos elegidos (RNF-D4)."""
        if isinstance(nodos, (tuple, list, set, frozenset)):
            self.origen.cargar_cpus([str(n) for n in nodos])

    def _al_leer_hardware(self, info: object) -> None:
        """Mapeos y modelos de CPU leídos: se entregan a la sección y al desplegable de CPU."""
        if info is None or isinstance(info, InfoHardwareCluster):
            self.formulario.establecer_hardware(info)
            if info is not None and (info.cpus or info.errores_cpu):
                self.formulario.establecer_cpus(info.cpus, info.errores_cpu)
            self._timer_validar.start()

    def _al_forzar_arquitectura(self, nodo: str, arq: object) -> None:
        """El usuario fijó a mano la arquitectura de un servidor (solo en memoria, DT-D6) o pidió
        volver a detectarla (``None``)."""
        inv, sesion = self._inv, self._sesion
        if inv is None or sesion is None:
            return
        elegida = arq if isinstance(arq, Arquitectura) else None
        nuevo = forzar(inv, nodo, elegida)
        inv.arquitecturas = dict(nuevo.arquitecturas)
        self.formulario.establecer_arquitecturas(inv)
        if elegida is None:
            # Sin marca manual el nodo queda sin dato: se detecta de nuevo, fuera del hilo de la
            # interfaz y con los modelos de CPU ya leídos (nunca provocan otra lectura).
            cpus = (
                inv.catalogo.hardware.cpus.get(nodo)
                if inv.catalogo and inv.catalogo.hardware
                else None
            )
            self._lanzador.lanzar(
                detectar_arquitectura,
                sesion,
                nodo,
                cpus,
                inv.recursos_arquitectura,
                al_terminar=lambda r: self._tras_detectar_arquitectura(sesion, r),
                al_fallar=lambda e: self._manejar_fallo(e, durante="al detectar la arquitectura"),
            )
        self._timer_validar.start()

    def _tras_detectar_arquitectura(
        self, sesion: Sesion, resultado: tuple[str, ArquitecturaNodo]
    ) -> None:
        inv = self._inv
        if inv is None or sesion is not self._sesion:
            return  # otra sesión: lo leído ya no vale
        nodo, info = resultado
        actual = inv.arquitecturas.get(nodo)
        if actual is not None and actual.fuente.value == "manual":
            return  # el usuario fijó otra mientras tanto: manda la suya
        inv.arquitecturas[nodo] = info
        self.formulario.establecer_arquitecturas(inv)
        self._timer_validar.start()

    # --- Fase B: espera de la IP de cada máquina (B3) ---

    def _crear_espera(
        self,
        lote: _Lote,
        libro: Libro,
        *,
        solo_pendientes: bool,
        solo_vmids: Collection[int] | None = None,
    ) -> EsperaIp | None:
        """Una ``EsperaIp`` nueva para UNA ejecución del motor (o ``None`` si nadie pidió IP).

        ``solo_vmids`` (QA-M6, «Reintentar ajustes»): solo cuentan esas máquinas, y solo las que
        se encenderán.
        """
        entradas = libro.instantanea()
        if solo_vmids is not None:
            pide = any(
                e.elemento.cfg.esperar_ip
                and e.elemento.cfg.encender
                and e.elemento.vmid in solo_vmids
                for e in entradas
            )
        else:
            pide = any(
                e.elemento.cfg.esperar_ip
                and (not solo_pendientes or e.estado == EstadoMV.PENDIENTE)
                for e in entradas
            )
        if not pide:
            return None
        espera = crear_espera_ip(lote.sesion, self._deps.reloj, libro, lote.puente.observar)
        lote.esperas.append(espera)
        return espera

    def _arrancar_espera(self, lote: _Lote, espera: EsperaIp | None) -> None:
        """Lanza ``espera.ejecutar()`` en su propio hilo (antes que el motor, que le entrega las
        máquinas encendidas)."""
        if espera is None:
            return
        lote.esperas_vivas += 1
        self._lanzador.lanzar_espera(
            espera,
            al_terminar=lambda _r: self._tras_espera(lote),
            al_fallar=lambda e: self._tras_espera(lote, e),
        )
        self._timer_lote.start()

    def _tras_espera(self, lote: _Lote, error: ErrorProxLaunch | None = None) -> None:
        """Terminó una ``EsperaIp``: ya no queda nada por esperar de las máquinas que le tocaban."""
        lote.esperas_vivas = max(0, lote.esperas_vivas - 1)
        if error is not None:
            _log.warning("La espera de IP terminó con un error: %s", error.codigo)
        if not self._vigente(lote):
            return
        if lote.modo_uno:
            self._actualizar_ip_uno(lote)
        elif lote.libro is not None:
            self._tick_lote_final(lote)
            self._actualizar_espera_ui(lote)
            if error is not None:
                self.progreso_lote.mostrar_error(
                    self.tr("La espera de la IP terminó de forma inesperada: {m}").format(
                        m=texto_error(error)
                    )
                )

    def _pendientes_ip(self, lote: _Lote) -> int:
        """Máquinas creadas cuya IP aún se espera."""
        if lote.esperas_vivas == 0:
            return 0
        return sum(
            1
            for e in lote.puente.instantanea()
            if e.elemento.cfg.esperar_ip
            and e.ip is None
            and e.estado in (EstadoMV.OK, EstadoMV.CON_AVISOS)
        )

    def _actualizar_espera_ui(self, lote: _Lote) -> None:
        if lote.modo_uno or lote is not self._lote:
            return
        self.progreso_lote.establecer_espera_ip(
            self._pendientes_ip(lote), creacion_terminada=lote.terminado
        )

    def _cancelar_esperas(self, lote: _Lote, vmids: frozenset[int] | None = None) -> None:
        """Deja de esperar la IP (``None`` = todas las máquinas del lote). No toca el servidor.

        ``EsperaIp.cancelar`` bloquea hasta que termina la petición en vuelo, así que NUNCA se
        llama aquí (hilo de la interfaz): va a un hilo de fondo. Deshacer es la excepción y la
        hace su propio trabajador antes del primer ``DELETE`` (``deshacer_lotes``).
        """
        for espera in lote.esperas:
            cancelar_espera_en_fondo(espera, vmids)

    @staticmethod
    def _sin_mas_objetivos(lote: _Lote) -> None:
        """El motor ya no entregará más máquinas a las esperas del lote (idempotente, QA-B2)."""
        for espera in lote.esperas:
            espera.sin_mas_objetivos()

    def _dejar_de_esperar_ip(self) -> None:
        """«Dejar de esperar la IP»: las máquinas pasan a «se dejó de esperar» y el lote no se
        deshace (CA-B3.5.3)."""
        lote = self._lote
        if lote is not None and not lote.cerrado:
            self._cancelar_esperas(lote)

    def _exportar_ips(self) -> None:
        """«Exportar IPs…»: CSV «nombre → IP» (el diálogo de guardado confirma la sobrescritura)."""
        lote = self._lote
        if lote is None:
            return
        entradas = lote.libro.instantanea() if lote.libro else lote.puente.instantanea()
        ruta = elegir_para_guardar(
            self,
            TipoArchivo.CSV,
            nombre_archivo_sugerido(TipoArchivo.CSV, f"ips-lote-{lote.plan.id_lote}"),
        )
        if ruta is None:
            return
        self._lanzador.lanzar(
            guardar_ips,
            ruta,
            entradas,
            al_terminar=lambda r: self.statusBar().showMessage(
                self.tr("IPs guardadas en «{archivo}»").format(archivo=r.name)
            ),
            al_fallar=self._mostrar_error_archivo,
        )

    def _actualizar_ip_uno(self, lote: _Lote) -> None:
        """Una sola máquina: añade al resultado la línea de la IP (esperando, obtenida…)."""
        if not lote.modo_uno or lote.libro is None or not lote.terminado:
            return
        entradas = lote.libro.instantanea()
        if not entradas or not entradas[0].elemento.cfg.esperar_ip:
            return
        e = entradas[0]
        if e.ip is not None:
            linea = texto_ip_en_uno(e.ip, ip_fija=_ip_fija_de(e.elemento.cfg))
        elif lote.esperas_vivas > 0 and e.estado in (EstadoMV.OK, EstadoMV.CON_AVISOS):
            linea = texto_espera_ip_en_uno(e.elemento.cfg.plazo_ip_s)
        else:
            return
        esperando = e.ip is None and lote.esperas_vivas > 0
        if linea == self._linea_ip_uno or self._ultimo_resultado is None:
            self.progreso.ofrecer_dejar_de_esperar_ip(esperando)
            return
        texto = self.progreso.texto_mensaje
        if self._linea_ip_uno and texto.endswith(self._linea_ip_uno):
            texto = texto[: -len(self._linea_ip_uno)].rstrip("\n")
        self._linea_ip_uno = linea
        resultado = self._ultimo_resultado
        oculto = self.progreso.boton_deshacer.isHidden()
        self.progreso.mostrar_resultado(f"{texto}\n{linea}", resultado.desenlace, resultado.upid)
        self.progreso.ofrecer_reintentar_ajustes(tiene_ajustes_pendientes(e))
        self.progreso.boton_deshacer.setVisible(not oculto)
        self.progreso.ofrecer_dejar_de_esperar_ip(esperando)

    # --- Fase B: contraseña de cloud-init (DT-B1, §9.1) ---

    def _olvidar_secretos(self, lote: _Lote | None) -> None:
        """Olvida las contraseñas del lote (``Secreto.olvidar``). Se llama al descartarlo: se
        cierra su resultado, se empieza otro lote, se desconecta o se sale."""
        if lote is not None:
            olvidar_secretos_de_plan(lote.plan)

    @staticmethod
    def _necesita_secretos(lote: _Lote) -> bool:
        """El lote aún puede usar sus contraseñas: se ejecuta, tiene una continuación pendiente o
        alguna máquina sigue por enviar, dudosa o con la contraseña por reenviar («Reintentar
        ajustes»), o se puede reintentar con un lote nuevo (que reutiliza la contraseña)."""
        if lote.cerrado:
            return False
        if lote.libro is None or lote.continuacion is not None or not lote.terminado:
            return True
        entradas = lote.libro.instantanea()
        if hay_contrasena_pendiente(entradas):
            return True
        sigue = _ESTADOS_REINTENTABLES | ESTADOS_DUDOSOS | ESTADOS_EN_CURSO
        return any(e.estado in sigue for e in entradas)

    def _olvidar_si_no_se_necesita(self, lote: _Lote) -> None:
        """El motor terminó: la contraseña se olvida ya si ninguna máquina la necesita más.

        Mientras se necesite (ver ``_necesita_secretos``) se conserva y se olvida al descartar el
        lote: se cierra de verdad su resultado, se empieza otro, se desconecta o se sale.
        """
        if lote.libro is None or lote.continuacion is not None:
            return
        if self._necesita_secretos(lote):
            return
        self._olvidar_secretos(lote)

    def _olvidar_filas_en_pantalla(self, salvo: Collection[Secreto] = ()) -> None:
        """QA-M4: olvida las contraseñas de las filas del lote importado o «por filas» que se
        descarta (todas las interpretadas del CSV y las de la tabla), salvo ``salvo`` y las de un
        lote que se ejecuta o puede reintentarse (comparte esas mismas contraseñas)."""
        filas: list[Any] = []
        origen = self._origen_lote
        if origen is not None and origen.resultado is not None:
            filas.extend(origen.resultado.filas)
        definicion = self.panel_filas.definicion
        if definicion is not None:
            filas.extend(definicion.filas)
        if not filas:
            return
        conservar = list(salvo)
        for lt in (*self._lotes_previos, *([self._lote] if self._lote is not None else [])):
            if self._necesita_secretos(lt):
                conservar.extend(secretos_de_plan(lt.plan))
        olvidar_secretos_de_filas(filas, salvo=conservar)

    def _mostrar_error_archivo(self, error: ErrorProxLaunch) -> None:
        """Error al leer o escribir un archivo: banner rojo y barra de estado (sin diálogo)."""
        texto = texto_fallo(error)
        self._errores_sesion = [texto]
        self._pintar_avisos()
        self.statusBar().showMessage(texto.splitlines()[0] if texto else "")

    # --- Perfil de máquina en el formulario ---

    def _fijar_perfil_inicial(self, inv: Inventario) -> None:
        """Formulario recién abierto: el selector muestra el perfil predeterminado (CA-P05.4)."""
        cfg = self.formulario.configuracion()
        self._cfg_ultima_aplicada = cfg
        # Formulario pristino: base de «cambios sin guardar» (RF-G08, §6.8).
        if self._origen_lote is None:
            self._huella_guardada = self._huella_de(self._definicion_actual())
        try:
            predeterminado = self._almacen_perfiles.obtener(ID_PREDETERMINADO)
        except ErrorProxLaunch:
            self.selector_perfil.marcar_aplicado(None)
            return
        coincide = hardware_igual(aplicar_perfil(predeterminado, cfg, inv).cfg, cfg)
        self.selector_perfil.marcar_aplicado(ID_PREDETERMINADO if coincide else None)

    def _al_cambiar_formulario(self) -> None:
        """Tras cualquier edición el selector dice «<perfil> (modificado)» (CA-P05.8)."""
        if self._aplicando or self._cfg_ultima_aplicada is None:
            return
        modificado = not hardware_igual(self.formulario.configuracion(), self._cfg_ultima_aplicada)
        self.selector_perfil.marcar_modificado(modificado)

    def _recargar_selector(self, actual_id: str | None) -> None:
        self.selector_perfil.establecer_perfiles(self._almacen_perfiles.todos(), actual_id)

    def _al_elegir_perfil(self, id_perfil: str) -> None:
        """Aplica un perfil: solo hardware, sin red (INV-M1). Pide confirmar si hay cambios."""
        inv = self._inv
        if inv is None or self._lote_en_curso or self._creando or self.bloque_lote.es_por_filas:
            self.selector_perfil.restaurar()
            return
        try:
            perfil = self._almacen_perfiles.obtener(id_perfil)
        except ErrorProxLaunch as error:
            self._mostrar_error_archivo(error)
            self.selector_perfil.restaurar()
            return
        base = self._cfg_ultima_aplicada
        if base is not None and not hardware_igual(self.formulario.configuracion(), base):
            acepta = confirmar(
                self,
                self.tr("Cambiar de perfil"),
                self.tr("Se reemplazarán los ajustes de hardware que cambiaste."),
                self.tr("Reemplazar"),
                self.tr("Cancelar"),
            )
            if not acepta:
                self.selector_perfil.restaurar()
                return
        self._aplicar_perfil_elegido(perfil, inv)

    def _aplicar_perfil_elegido(self, perfil: PerfilMaquina, inv: Inventario) -> None:
        actual = self.formulario.configuracion()
        resultado = aplicar_perfil(perfil, actual, inv)
        if perfil.config.origen == OrigenSO.DISCO_VACIO:
            # Un perfil sin origen sugerido no cambia cómo se crea la máquina (solo su SO).
            resultado.cfg.origen, resultado.cfg.detalle_origen = (
                actual.origen,
                actual.detalle_origen,
            )
        # Fase D (CA-D6.2.2): un perfil no toca el hardware del clúster ni la MAC conservada de
        # cada tarjeta (las que ya había se mantienen por posición).
        for i, red in enumerate(resultado.cfg.redes):
            if i < len(actual.redes):
                red.mac_conservada = actual.redes[i].mac_conservada
        self._aplicando = True
        try:
            self.formulario.aplicar_hardware(
                resultado.cfg, asistente=True, conservar_fase_c=True, conservar_fase_d=True
            )
        finally:
            self._aplicando = False
        self._cfg_ultima_aplicada = self.formulario.configuracion()
        self.selector_perfil.marcar_aplicado(perfil.id)
        self.selector_perfil.mostrar_avisos([texto_aviso_pista(a) for a in resultado.avisos])
        self.statusBar().showMessage(
            self.tr("Perfil «{nombre}» aplicado").format(nombre=perfil.nombre)
        )
        self._timer_validar.start()

    def _actualizar_compatibilidad(self, cfg: ConfiguracionVM, *, en_lote: bool) -> None:
        """Panel «Compatibilidad del perfil» con la validación existente (CA-P07.1)."""
        sesion, inv = self._sesion, self._inv
        id_perfil = self.selector_perfil.perfil_actual_id
        if sesion is None or inv is None or id_perfil is None:
            self.selector_perfil.mostrar_compatibilidad([], [])
            return
        try:
            perfil = self._almacen_perfiles.obtener(id_perfil)
        except ErrorProxLaunch:
            self.selector_perfil.mostrar_compatibilidad([], [])
            return
        if cfg.info_cloudinit is None:
            # Sin lo que dice la plantilla, V-B20 avisaría «no se pudo comprobar» sin motivo.
            cfg = dataclasses.replace(cfg, info_cloudinit=self.origen.info_cloudinit(cfg))
        problemas = evaluar_compatibilidad(cfg, perfil.config, inv, sesion.capacidades)
        # El nombre y el VMID no son del perfil: sus errores no son de compatibilidad.
        problemas = [p for p in problemas if p.campo not in ("nombre", "vmid")]
        errores: list[str] = []
        avisos: list[str] = []
        for p in problemas:
            texto = texto_problema(p)
            campo = nombre_campo(p.campo) if p.campo else ""
            linea = f"{campo}: {texto}" if campo else texto
            (errores if p.severidad == Severidad.ERROR else avisos).append(linea)
        self.selector_perfil.mostrar_compatibilidad(
            list(dict.fromkeys(errores)), list(dict.fromkeys(avisos))
        )

    def _guardar_perfil(self) -> None:
        """«Guardar como perfil de máquina…» (RF-P03)."""
        if not self._formulario_listo or self._lote_en_curso or self._creando:
            return
        dialogo = DialogoGuardarPerfil(
            self._almacen_perfiles,
            self.formulario.configuracion(),
            avanzado=self.avanzado,
            parent=self,
        )
        aceptado = dialogo.exec() == QDialog.DialogCode.Accepted
        perfil = getattr(dialogo, "perfil_creado", None)
        dialogo.deleteLater()
        if not aceptado or perfil is None:
            return
        self._cfg_ultima_aplicada = self.formulario.configuracion()
        self._recargar_selector(perfil.id)
        self.selector_perfil.marcar_aplicado(perfil.id)
        self.statusBar().showMessage(
            self.tr("Perfil «{nombre}» guardado").format(nombre=perfil.nombre)
        )

    def _actualizar_perfil(self) -> None:
        """«Guardar cambios en el perfil «X»»: reemplaza el hardware del perfil del usuario."""
        id_perfil = self.selector_perfil.perfil_actual_id
        if id_perfil is None or not self._formulario_listo or self._lote_en_curso:
            return
        try:
            perfil = self._almacen_perfiles.obtener(id_perfil)
        except ErrorProxLaunch as error:
            self._mostrar_error_archivo(error)
            return
        acepta = confirmar(
            self,
            self.tr("Guardar cambios en el perfil"),
            self.tr("Se reemplazará el hardware guardado en el perfil «{nombre}».").format(
                nombre=perfil.nombre
            ),
            self.tr("Guardar cambios"),
            self.tr("Cancelar"),
        )
        if not acepta:
            return
        config = config_desde_configuracion(self.formulario.configuracion(), con_pistas=True)
        try:
            self._almacen_perfiles.actualizar(id_perfil, config)
        except ErrorProxLaunch as error:
            self._mostrar_error_archivo(error)
            return
        self._cfg_ultima_aplicada = self.formulario.configuracion()
        self._recargar_selector(id_perfil)
        self.selector_perfil.marcar_aplicado(id_perfil)
        self.statusBar().showMessage(
            self.tr("Perfil «{nombre}» actualizado").format(nombre=perfil.nombre)
        )

    def _administrar_perfiles(self) -> None:
        """«Administrar perfiles…» (avanzado): lista, duplicar, renombrar, eliminar, E/I."""
        if self._lote_en_curso or self._creando:
            return
        dialogo = DialogoPerfilesMaquina(
            self._almacen_perfiles,
            self._lanzador,
            app_version=self._deps.version_app,
            tema=self._deps.gestor_tema.tema_actual,
            al_resultado_tardio=self._mostrar_resultado_tardio,
            parent=self,
        )
        dialogo.perfiles_cambiados.connect(self._al_cambiar_lista_perfiles)
        dialogo.usar_pedido.connect(self._usar_perfil_pedido)
        dialogo.crear_pedido.connect(self._guardar_perfil)
        dialogo.exec()
        dialogo.deleteLater()

    def _al_cambiar_lista_perfiles(self, cambiados: object) -> None:
        """Si el perfil aplicado se eliminó o cambió, el selector pasa a «Personalizado»."""
        actual = self.selector_perfil.perfil_actual_id
        ids = cambiados if isinstance(cambiados, (set, frozenset)) else frozenset()
        self._recargar_selector(None if actual in ids else actual)

    def _usar_perfil_pedido(self, perfil: object) -> None:
        if isinstance(perfil, PerfilMaquina) and perfil.id:
            self._al_elegir_perfil(perfil.id)

    # --- Cambios sin guardar (RF-G08) ---

    def _definicion_actual(self) -> DefinicionLote:
        return self.bloque_lote.definicion(self.formulario.configuracion())

    def _huella_de(self, definicion: DefinicionLote) -> dict[str, object] | None:
        """Huella de lo que se guardaría (``None`` si no se puede serializar)."""
        try:
            return lote_a_dict(LoteGuardado("", definicion))
        except (ValueError, TypeError, KeyError, ErrorProxLaunch):
            return None

    def _hay_cambios_sin_guardar(self) -> bool:
        """Hay un lote cargado, importado o guardado y el actual ya no coincide con él."""
        if self._huella_guardada is None or not self._formulario_listo:
            return False
        actual = self._huella_de(self._definicion_actual())
        return actual is None or actual != self._huella_guardada

    def _preguntar_guardar_cambios(self) -> str:
        """«Guardar / No guardar / Cancelar» con el foco en Cancelar: ``guardar``, ``descartar`` o
        ``cancelar``."""
        caja = QMessageBox(self)
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setWindowTitle(self.tr("Cambios sin guardar"))
        caja.setText(self.tr("¿Guardar el lote antes de continuar?"))
        caja.setInformativeText(self.tr("Si no lo guardas, se perderán los cambios del lote."))
        guardar = caja.addButton(self.tr("Guardar"), QMessageBox.ButtonRole.AcceptRole)
        descartar = caja.addButton(self.tr("No guardar"), QMessageBox.ButtonRole.DestructiveRole)
        cancelar = caja.addButton(self.tr("Cancelar"), QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(cancelar)
        caja.setEscapeButton(cancelar)
        cancelar.setFocus()
        caja.exec()
        elegido = caja.clickedButton()
        if elegido is guardar:
            return "guardar"
        if elegido is descartar:
            return "descartar"
        return "cancelar"

    def _confirmar_cambios(self, continuar: Callable[[], None]) -> None:
        """Ejecuta ``continuar`` si no hay cambios sin guardar o el usuario los descarta; si
        elige «Guardar», lo ejecuta cuando el archivo ya se escribió; con «Cancelar», nada."""
        if not self._hay_cambios_sin_guardar():
            continuar()
            return
        respuesta = self._preguntar_guardar_cambios()
        if respuesta == "descartar":
            continuar()
        elif respuesta == "guardar":
            self._guardar_lote(despues=continuar)

    def _cerrar_confirmado(self) -> None:
        self._cierre_confirmado = True
        self.close()

    # --- Guardar un lote (RF-G01, RF-G02, RF-G07) ---

    def _carpeta_lotes(self) -> Path | None:
        """Carpeta sugerida de lotes, creada con permisos privados al usarla (CA-X03.2)."""
        carpeta = self._deps.directorio_lotes
        try:
            crear_carpeta_privada(carpeta)
        except OSError:
            _log.warning("No se pudo crear la carpeta de lotes")
            return None
        return carpeta

    def _nombre_sugerido_lote(self, definicion: DefinicionLote) -> str:
        if definicion.es_por_filas:
            origen = self._origen_lote
            return origen.nombre.rsplit(".", 1)[0] if origen is not None else ""
        if usa_nombre_de_plantilla(definicion):
            return definicion.plantilla.nombre
        return definicion.patron.prefijo

    def _version_proxmox_texto(self) -> str | None:
        sesion = self._sesion
        return sesion.version.texto if sesion is not None else None

    def _guardar_lote(
        self,
        *,
        como: bool = False,
        despues: Callable[[], None] | None = None,
        para_cerrar: bool = False,
    ) -> None:
        """«Guardar lote…»: errores de reglas no impiden guardar un borrador (CA-G02.1)."""
        if not self._formulario_listo:
            return
        if not self.bloque_lote.es_por_filas:
            malos = self.formulario.campos_no_numericos()
            if malos:
                texto = self.tr(
                    "No se puede guardar el lote: {campos} no es un número. Corrígelo e inténtalo "
                    "de nuevo."
                ).format(campos=", ".join(f"«{m}»" for m in malos))
                self._errores_sesion = [texto]
                self._pintar_avisos()
                self.statusBar().showMessage(texto)
                return
        definicion = self._definicion_actual()
        archivo_origen = self._ruta_lote.name if self._ruta_lote is not None and not como else None
        dialogo = DialogoGuardarLote(
            nombre_sugerido=self._nombre_sugerido_lote(definicion),
            hay_problemas=self._hay_problemas,
            archivo_origen=archivo_origen,
            parent=self,
        )
        if not dialogo.ejecutar():
            dialogo.deleteLater()
            return
        nombre, accion, sugerido = dialogo.nombre, dialogo.accion, dialogo.nombre_archivo_sugerido
        dialogo.deleteLater()
        if accion == AccionGuardarLote.SOBRESCRIBIR and self._ruta_lote is not None:
            ruta: Path | None = self._ruta_lote
        else:
            ruta = elegir_para_guardar(
                self, TipoArchivo.LOTE, sugerido, carpeta=self._carpeta_lotes()
            )
        if ruta is None:
            return
        lote = LoteGuardado(nombre, definicion, self._version_proxmox_texto())
        if para_cerrar:
            # Mientras se escribe, otro intento de cerrar se ignora y la ventana no se toca.
            self._guardando_para_cerrar = True
            self.setEnabled(False)
        self._lanzador.lanzar(
            guardar_lote_guardado,
            ruta,
            lote,
            self._deps.version_app,
            al_terminar=lambda r: self._lote_guardado(r, lote, despues),
            al_fallar=lambda e: self._fallo_guardar_lote(e),
        )

    def _liberar_cierre_en_guardado(self) -> None:
        if self._guardando_para_cerrar:
            self._guardando_para_cerrar = False
            self.setEnabled(True)

    def _fallo_guardar_lote(self, error: ErrorProxLaunch) -> None:
        self._liberar_cierre_en_guardado()
        self._mostrar_error_archivo(error)

    def _lote_guardado(
        self, ruta: Path, lote: LoteGuardado, despues: Callable[[], None] | None
    ) -> None:
        self._liberar_cierre_en_guardado()
        self._ruta_lote = ruta
        if self._origen_lote is None:
            # Un lote guardado cuenta como lote de archivo: cambiar de servidor no lo reinicia.
            self._origen_lote = _OrigenLote("guardado", lote.nombre)
        self._huella_guardada = self._huella_de(lote.definicion)
        self._errores_sesion = []
        self._pintar_avisos()
        self.statusBar().showMessage(
            self.tr("Lote guardado en «{archivo}»").format(archivo=ruta.name)
        )
        if despues is not None:
            despues()

    # --- Abrir un lote guardado (RF-G03..G06) ---

    def _abrir_lote(self) -> None:
        if not self._formulario_listo or self._lote_en_curso or self._planificando:
            return
        self._confirmar_cambios(self._elegir_y_leer_lote)

    def _elegir_y_leer_lote(self) -> None:
        ruta = elegir_para_abrir(self, TipoArchivo.LOTE)
        if ruta is None:
            return
        self.statusBar().showMessage(self.tr("Leyendo el lote…"))
        self._lanzador.lanzar(
            leer_lote_guardado,
            ruta,
            al_terminar=lambda archivo: self._lote_leido(archivo, ruta),
            al_fallar=self._mostrar_error_archivo,  # el formulario no cambia (carga atómica)
        )

    def _lote_leido(self, archivo: Any, ruta: Path) -> None:
        """Vuelca el lote leído de una vez en el hilo de la interfaz (RNF-M11). No crea nada."""
        lote: LoteGuardado = archivo.lote
        definicion = lote.definicion
        self._olvidar_filas_en_pantalla()  # QA-M4: el lote anterior se descarta
        self._errores_sesion = []
        self._aplicando = True
        try:
            if definicion.es_por_filas:
                origen = _OrigenLote("guardado", lote.nombre, total_filas=0)
                self._entrar_por_filas(definicion, origen)
                if definicion.opciones is not None:
                    # Las opciones de lote del archivo vuelven al formulario (ida y vuelta).
                    self.formulario.aplicar_opciones_lote(definicion.opciones)
                self._origen_lote = origen
            else:
                self._mostrar_modo_filas(False)
                self.formulario.aplicar_hardware(definicion.plantilla)
                if usa_nombre_de_plantilla(definicion) and definicion.plantilla.nombre:
                    self.formulario.establecer_nombre(definicion.plantilla.nombre)
                self.bloque_lote.establecer_definicion(definicion)
                self.resumen_lote.establecer_total_filas_archivo(None)
                self._origen_lote = _OrigenLote("guardado", lote.nombre)
        finally:
            self._aplicando = False
        self._ruta_lote = ruta
        self.selector_perfil.marcar_aplicado(None)  # un lote cargado es «Personalizado»
        self._cfg_ultima_aplicada = self.formulario.configuracion()
        avisos = [texto_aviso_archivo(a) for a in archivo.avisos]
        aviso_version = self._aviso_version_lote(lote.version_proxmox)
        if aviso_version:
            avisos.append(aviso_version)
        self.panel_avisos_archivo.mostrar(avisos)
        self._al_editar_plantilla()  # el resumen anterior ya no vale (CA-G04.2)
        self._actualizar_desajustes()
        self._huella_guardada = self._huella_de(self._definicion_actual())
        self.statusBar().showMessage(self.tr("Lote «{nombre}» cargado").format(nombre=lote.nombre))
        self._timer_validar.start()

    def _aviso_version_lote(self, version: str | None) -> str:
        """CA-G04.6: el lote se guardó con una versión de Proxmox mayor que la del servidor."""
        inv = self._inv
        m = re.match(r"(\d+)\.(\d+)", version or "")
        if m is None or inv is None:
            return ""
        guardada = (int(m.group(1)), int(m.group(2)))
        if guardada <= (inv.version.mayor, inv.version.menor):
            return ""
        return self.tr(
            "El lote se guardó con Proxmox {guardada}; este servidor tiene {actual}. Algunas "
            "opciones podrían no estar disponibles."
        ).format(guardada=version, actual=f"{inv.version.mayor}.{inv.version.menor}")

    def _actualizar_desajustes(self) -> None:
        """Valores del lote que el servidor no tiene (E-M15): nunca se sustituyen solos."""
        inv = self._inv
        if inv is None or self._origen_lote is None:
            self.panel_no_encaja.establecer_desajustes(())
            return
        definicion = self._definicion_actual()
        self.origen.cargar_necesidades(definicion)
        self.panel_no_encaja.establecer_desajustes(
            desajustes(definicion, inv), [f.origen for f in definicion.filas]
        )

    def _sustituir_desajuste(self, desajuste: object, nuevo: object) -> None:
        """«Usar otro…» o «Pasar a Automático»: acción explícita del usuario."""
        if not isinstance(desajuste, Desajuste) or not (nuevo is None or isinstance(nuevo, str)):
            return
        if self._lote_en_curso:
            return
        try:
            definicion = sustituir(self._definicion_actual(), desajuste, nuevo)
        except ValueError:
            return
        self._aplicando = True
        try:
            if definicion.es_por_filas:
                self.bloque_lote.actualizar_filas(definicion)
                self.panel_filas.actualizar_filas(definicion, self.panel_filas.titulo)
            else:
                self.formulario.aplicar_hardware(definicion.plantilla)
                self.bloque_lote.establecer_definicion(definicion)
        finally:
            self._aplicando = False
        self._al_editar_plantilla()
        self._actualizar_desajustes()
        self._timer_validar.start()

    # --- Lote por filas (D-22) ---

    def _mostrar_modo_filas(self, activo: bool) -> None:
        """Con un lote por filas la tabla sustituye al formulario y al resumen de una máquina."""
        self.panel_filas.setVisible(activo)
        self.formulario.setVisible(not activo)
        self.selector_perfil.setVisible(not activo)
        self.resumen.setVisible(not activo)
        self._actualizar_acciones()

    def _entrar_por_filas(self, definicion: DefinicionLote, origen: _OrigenLote) -> None:
        """Muestra el lote por filas: bloque reducido y tabla de solo lectura. No crea (INV-M6)."""
        self.bloque_lote.establecer_por_filas(definicion)
        self.panel_filas.establecer(
            definicion,
            origen=origen.nombre,
            desde_archivo=origen.tipo == "csv",
            puede_revisar=origen.tabla is not None,
        )
        self.resumen_lote.establecer_total_filas_archivo(origen.total_filas or None)
        self._mostrar_modo_filas(True)

    def _salir_de_por_filas(self) -> None:
        if not self.bloque_lote.es_por_filas or self._lote_en_curso:
            return
        self._confirmar_cambios(self._salir_de_por_filas_confirmado)

    def _salir_de_por_filas_confirmado(self) -> None:
        if not self.bloque_lote.es_por_filas or self._lote_en_curso:
            return  # pudo cambiar mientras se guardaba el lote
        self._olvidar_filas_en_pantalla()  # QA-M4: se descartan las filas y sus contraseñas
        self.bloque_lote.salir_de_por_filas()
        self._mostrar_modo_filas(False)
        self._origen_lote = None
        self._ruta_lote = None
        self.panel_no_encaja.establecer_desajustes(())
        self.panel_avisos_archivo.mostrar([])
        self.resumen_lote.establecer_total_filas_archivo(None)
        self._al_editar_plantilla()
        # Base de «cambios sin guardar»: el formulario tal como queda al salir.
        self._huella_guardada = self._huella_de(self._definicion_actual())
        self._timer_validar.start()

    def _etiqueta_fila(self, definicion: DefinicionLote, indice: int | None) -> str | None:
        if indice is None or not 0 <= indice < len(definicion.filas):
            return None
        origen = definicion.filas[indice].origen
        return str(origen if origen is not None else indice + 1)

    def _revalidar_por_filas(self) -> None:
        """Capa 1 del lote por filas (V-L01, V-M07, V-M10, V-02): se muestra junto a la tabla."""
        cfg = self.formulario.configuracion()
        problemas = self.bloque_lote.problemas(cfg)
        self.bloque_lote.aplicar_problemas(problemas)
        definicion = self.bloque_lote.definicion(cfg)
        errores = [p for p in problemas if p.severidad.value == "error"]
        textos = list(
            dict.fromkeys(
                texto_problema_lote(p, fila=self._etiqueta_fila(definicion, p.indice))
                for p in errores
            )
        )
        self._hay_problemas = bool(errores)
        self.panel_filas.mostrar_problemas(textos)
        self.panel_filas.establecer_bloqueo_resumen(
            self.tr("Corrige los errores marcados para poder ver el resumen.") if textos else None
        )
        self.panel_filas.bloquear(self._creando or self._lote_lleno_o_ocupado())
        if self._origen_lote is not None:
            self._actualizar_desajustes()

    def _lote_lleno_o_ocupado(self) -> bool:
        return self._lote_en_curso or self._planificando or self._iniciando_lote

    def _actualizar_filas(self, definicion: DefinicionLote, *, replanificar: bool) -> None:
        """Cambia las filas del lote (quitar o reasignar VMID) y vuelve a mostrar lo que toque."""
        if not definicion.filas:
            self._salir_de_por_filas_confirmado()  # acción explícita: sin segunda pregunta
            return
        self.bloque_lote.actualizar_filas(definicion)
        origen = self._origen_lote
        nombre = origen.nombre if origen is not None else ""
        self.panel_filas.actualizar_filas(
            definicion,
            texto_titulo_filas(
                len(definicion.filas),
                nombre,
                desde_archivo=origen is not None and origen.tipo == "csv",
            ),
        )
        if replanificar:
            self._ver_resumen_lote()
        else:
            self._al_editar_plantilla()
        self._timer_validar.start()

    def _quitar_filas(self, indices: object) -> None:
        """«Quitar las filas seleccionadas» de la tabla (el resumen anterior deja de valer)."""
        if not isinstance(indices, tuple) or self._lote_en_curso:
            return
        try:
            nueva = sin_filas(self._definicion_actual(), indices)
        except ValueError:
            return
        self._actualizar_filas(nueva, replanificar=False)

    def _quitar_filas_que_no_caben(self, indices: object) -> None:
        """«Quitar las filas que no caben» (CA-C08.6): replanifica con las que sí caben."""
        plan = self.resumen_lote.plan
        if self._reintento is not None:
            return  # el plan es el de un reintento: no es el lote del formulario
        if plan is None or not isinstance(indices, tuple) or self._lote_lleno_o_ocupado():
            return
        try:
            nueva = sin_filas(plan.definicion, indices)
        except ValueError:
            return
        self._actualizar_filas(nueva, replanificar=True)

    def _asignar_automaticamente(self, indices: object) -> None:
        """VMID explícito ocupado: «Asignar automáticamente» (acción explícita, CA-C09.3)."""
        plan = self.resumen_lote.plan
        if self._reintento is not None:
            return  # el plan es el de un reintento: no es el lote del formulario
        if plan is None or not isinstance(indices, tuple) or self._lote_lleno_o_ocupado():
            return
        definicion = plan.definicion
        try:
            for i in indices:
                definicion = reemplazar_fila(
                    definicion, i, dataclasses.replace(definicion.filas[i], vmid=None)
                )
        except (ValueError, IndexError):
            return
        self._actualizar_filas(definicion, replanificar=True)

    # --- Importar desde CSV (RF-C01..C09, C13, C15) ---

    def _nuevo_dialogo_csv(self) -> DialogoImportarCsv:
        perfil_base = self.selector_perfil.perfil_actual_id or ID_PREDETERMINADO
        return DialogoImportarCsv(
            self,
            perfiles=self._almacen_perfiles.todos(),
            perfil_base_id=perfil_base,
            inv=self._inv,
            nodo_referencia=self.formulario.nodo_efectivo() or None,
            lanzador=self._lanzador,
            encender_base=self.formulario.chk_encender.isChecked(),
            avanzado=self.avanzado,
            alias_extra=alias_columnas_csv(),
            tema=self._deps.gestor_tema.tema_actual,
            al_resultado_tardio=self._mostrar_resultado_tardio,
            hardware_base=self.formulario.configuracion().hardware_cluster,
        )

    def _mostrar_resultado_tardio(self, texto: str, es_error: bool) -> None:
        """Resultado de una escritura que terminó cuando su diálogo ya estaba cerrado."""
        if es_error:
            self._errores_sesion = [texto]
            self._pintar_avisos()
        self.statusBar().showMessage(texto.splitlines()[0] if texto else "")

    def _importar_csv(self) -> None:
        if self._lote_en_curso or self._planificando or self._iniciando_lote:
            return
        self._confirmar_cambios(self._importar_csv_ya)

    def _importar_csv_ya(self) -> None:
        dialogo = self._nuevo_dialogo_csv()
        elegido = dialogo.ejecutar()
        try:
            if elegido is None:
                return  # el formulario no cambia (carga atómica)
            resultado, numeros = elegido
            self._aplicar_importacion(resultado, numeros, dialogo.tabla_csv, dialogo.nombre_archivo)
        finally:
            dialogo.deleteLater()

    def _revisar_filas(self) -> None:
        """«Revisar filas…»: reabre la vista previa del mismo CSV, sin releerlo."""
        origen = self._origen_lote
        if origen is None or origen.tabla is None or origen.resultado is None:
            return
        if self._lote_lleno_o_ocupado():
            return
        dialogo = self._nuevo_dialogo_csv()
        # Se reinterpreta contra el inventario ACTUAL antes de mostrar: el servidor pudo cambiar
        # desde la importación (storages, bridges, nodos).
        resultado_actual = origen.resultado
        with contextlib.suppress(ErrorProxLaunch):  # si falla se muestra el anterior
            resultado_actual = interpretar(
                origen.tabla,
                perfil_base=dialogo.perfil_base,
                perfiles=self._almacen_perfiles.todos(),
                inv=self._inv,
                nodo_referencia=self.formulario.nodo_efectivo() or None,
                alias_extra=alias_columnas_csv(),
                hardware_base=self.formulario.configuracion().hardware_cluster,
            )
        dialogo.mostrar_resultado(
            origen.tabla,
            resultado_actual,
            origen.nombre,
            propio=resultado_actual is not origen.resultado,
        )
        elegido = dialogo.ejecutar()
        try:
            if elegido is None:
                return
            resultado, numeros = elegido
            self._aplicar_importacion(resultado, numeros, origen.tabla, origen.nombre)
        finally:
            dialogo.deleteLater()

    def _aplicar_importacion(
        self,
        resultado: ResultadoImportacion,
        numeros: tuple[int, ...],
        tabla: TablaCsv | None,
        nombre_archivo: str,
    ) -> None:
        """Convierte las filas elegidas en un lote por filas. NO habilita «Crear» (INV-M6)."""
        try:
            filas = filas_lote(resultado, numeros)
        except ValueError:
            self.statusBar().showMessage(self.tr("No se pudieron importar las filas elegidas."))
            return
        if not filas:
            return
        algoritmo = Algoritmo(self.bloque_lote.combo_algoritmo.currentData())
        definicion = definicion_por_filas(
            filas,
            plantilla_base=copy.deepcopy(filas[0].cfg),
            algoritmo=algoritmo,
            vmid_inicial=None,
            etiquetar=self.bloque_lote.chk_etiquetar.isChecked(),
        )
        origen = _OrigenLote("csv", nombre_archivo, tabla, resultado, len(resultado.filas))
        # QA-M4: el lote anterior se descarta, pero no las contraseñas que comparta el nuevo.
        self._olvidar_filas_en_pantalla(salvo=secretos_de_filas(resultado.filas))
        self._entrar_por_filas(definicion, origen)
        self._origen_lote = origen
        self._ruta_lote = None
        self._huella_guardada = _SIN_GUARDAR  # importado y sin guardar (RF-G08)
        self.panel_no_encaja.establecer_desajustes(())
        self.panel_avisos_archivo.mostrar([])
        self._al_editar_plantilla()
        self.statusBar().showMessage(
            self.tr("Se importaron %n máquinas desde «{archivo}»", None, len(filas)).format(
                archivo=nombre_archivo
            )
        )
        self._timer_validar.start()

    def _descargar_plantilla_csv(self) -> None:
        descargar_plantilla(
            self,
            self._lanzador,
            al_terminar=lambda ruta: self.statusBar().showMessage(
                self.tr("Plantilla guardada en «{archivo}»").format(archivo=ruta.name)
            ),
            al_fallar=self._mostrar_error_archivo,
        )

    def _guardar_informe_csv(self) -> None:
        """«Guardar el informe del lote como CSV…» (RF-C14)."""
        informe = self._informe_actual() or self._informe_de_simulacion()
        if informe is None:
            return
        ruta = elegir_para_guardar(self, TipoArchivo.CSV, nombre_archivo_csv_sugerido(informe))
        if ruta is None:
            return
        self._lanzador.lanzar(
            escribir_informe_csv,
            ruta,
            informe,
            al_terminar=lambda r: self.statusBar().showMessage(
                self.tr("Informe guardado en «{archivo}»").format(archivo=r.name)
            ),
            al_fallar=self._mostrar_error_archivo,
        )

    # --- Cierre -----------------------------------------------------------------------

    def closeEvent(self, ev: QCloseEvent) -> None:
        """Cierra la ventana; si el cierre acaba ignorado, la confirmación previa se descarta."""
        if self._guardando_para_cerrar:
            ev.ignore()  # ya hay un cierre esperando a que termine el guardado
            return
        self._evaluar_cierre(ev)
        if not ev.isAccepted():
            self._cierre_confirmado = False

    def _cancelar_transferencia_al_cerrar(self) -> bool:
        """Pregunta (foco en «Cancelar») y, si se cierra, cancela y espera con tope (CA-O12.4)."""
        if not confirmar(
            self,
            QCoreApplication.translate("VentanaPrincipal", "Hay una transferencia en curso"),
            QCoreApplication.translate(
                "VentanaPrincipal",
                "Se está subiendo o descargando un archivo. Si cierras, se cancelará: puede quedar "
                "un archivo incompleto en el servidor y ProxLaunch no puede borrarlo.",
            ),
            QCoreApplication.translate("VentanaPrincipal", "Cancelar la transferencia y cerrar"),
            QCoreApplication.translate("VentanaPrincipal", "Seguir en ProxLaunch"),
        ):
            return False
        self.origen.cancelar_transferencia()
        self.origen.esperar_fin_de_transferencia()
        return True

    def _evaluar_cierre(self, ev: QCloseEvent) -> None:
        """CA-20.8 y RF-L23: con una tarea o un lote en curso se pide confirmación.

        Con un lote cargado o importado y cambios sin guardar se pregunta antes (RF-G08); si hay
        un lote en ejecución prevalece la confirmación de RF-L23 (un solo diálogo).
        """
        if (
            not self._cierre_confirmado
            and not self._lote_en_curso
            and not self._creando
            and self._hay_cambios_sin_guardar()
        ):
            respuesta = self._preguntar_guardar_cambios()
            if respuesta == "cancelar":
                ev.ignore()
                return
            if respuesta == "guardar":
                ev.ignore()
                self._guardar_lote(despues=self._cerrar_confirmado, para_cerrar=True)
                return
        if self.origen.transferencia_activa and not self._cancelar_transferencia_al_cerrar():
            ev.ignore()
            return
        lote = self._lote
        if lote is not None and not lote.modo_uno and self._lote_en_curso:
            snap = lote.puente.instantanea()
            terminadas = sum(1 for e in snap if e.estado not in ESTADOS_EN_CURSO)
            if not confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Hay un lote en curso"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "Hay un lote en curso ({x} de {n} terminadas). Si cierras, las tareas ya "
                    "enviadas seguirán en Proxmox, pero ProxLaunch no enviará el resto ni podrá "
                    "deshacer lo creado.",
                ).format(x=terminadas, n=len(snap)),
                QCoreApplication.translate("VentanaPrincipal", "Cerrar de todos modos"),
                QCoreApplication.translate("VentanaPrincipal", "Seguir en ProxLaunch"),
            ):
                ev.ignore()
                return
            lote.control.dejar_de_esperar()
            if lote.control_rollback is not None:
                lote.control_rollback.cancelar()
                lote.control_rollback.dejar_de_esperar()  # B1: el «Deshacer» también se corta
            self._guardar_informe_parcial(lote)
        elif lote is not None and lote.modo_uno and lote.deshaciendo and not lote.cerrado:
            # B1: un «Deshacer» de una sola máquina se corta al cerrar (con lotes, ver arriba).
            if not confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Hay un «Deshacer» en curso"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "Se están eliminando máquinas. Si cierras, ProxLaunch dejará de esperar: "
                    "las eliminaciones ya enviadas seguirán en Proxmox y el resto no se hará.",
                ),
                QCoreApplication.translate("VentanaPrincipal", "Cerrar de todos modos"),
                QCoreApplication.translate("VentanaPrincipal", "Seguir en ProxLaunch"),
            ):
                ev.ignore()
                return
            if lote.control_rollback is not None:
                lote.control_rollback.cancelar()
                lote.control_rollback.dejar_de_esperar()
            lote.control.dejar_de_esperar()
        elif lote is not None and lote.modo_uno and self._creando:
            lote.control.dejar_de_esperar()
        solo_espera_ip = (
            lote is not None
            and lote.esperas_vivas > 0
            and not lote.cerrado
            and not self._lote_en_curso
            and not self._creando
        )
        # B3 (CA-B3.5.5): la espera de IP no hace nada en el servidor; solo se avisa.
        if solo_espera_ip and not confirmar(
            self,
            QCoreApplication.translate(
                "VentanaPrincipal", "Se está esperando la IP de las máquinas"
            ),
            texto_confirmar_cerrar_con_espera_ip(),
            QCoreApplication.translate("VentanaPrincipal", "Cerrar de todos modos"),
            QCoreApplication.translate("VentanaPrincipal", "Seguir en ProxLaunch"),
        ):
            ev.ignore()
            return
        dialogo_inv = self._dialogo_inventario
        if dialogo_inv is not None and dialogo_inv.hay_trabajo:
            if not confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Hay un «Deshacer» en curso"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "Se están eliminando máquinas desde «Lotes en el servidor». Si cierras, "
                    "ProxLaunch dejará de esperar: las eliminaciones ya enviadas seguirán en "
                    "Proxmox y el resto no se hará.",
                ),
                QCoreApplication.translate("VentanaPrincipal", "Cerrar de todos modos"),
                QCoreApplication.translate("VentanaPrincipal", "Seguir en ProxLaunch"),
            ):
                ev.ignore()
                return
            dialogo_inv.cancelar_borrado()
        dialogo_b2 = self._dialogo_b2
        if dialogo_b2 is not None and dialogo_b2.en_curso:
            if not confirmar(
                self,
                QCoreApplication.translate("VentanaPrincipal", "Hay una plantilla en creación"),
                QCoreApplication.translate(
                    "VentanaPrincipal",
                    "El asistente de plantillas está trabajando. Si cierras, ProxLaunch dejará "
                    "de esperar: lo que ya se envió seguirá en Proxmox y no se borrará nada.",
                ),
                QCoreApplication.translate("VentanaPrincipal", "Cerrar de todos modos"),
                QCoreApplication.translate("VentanaPrincipal", "Seguir en ProxLaunch"),
            ):
                ev.ignore()
                return
            dialogo_b2.cancelar_trabajo()
        if self._creando:
            boton = QMessageBox.question(
                self,
                self.tr("Hay una máquina en creación"),
                self.tr(
                    "Se está creando una máquina. Si cierras ProxLaunch, la tarea sigue "
                    "ejecutándose en el servidor Proxmox, pero ya no verás su resultado. "
                    "¿Cerrar de todos modos?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if boton != QMessageBox.StandardButton.Yes:
                ev.ignore()
                return
        # Se avisa, se cancela y se espera un tope corto. Si algún hilo sigue (p. ej. una
        # petición de red bloqueada) no se fuerza la salida: los hilos del pool no impiden
        # que el proceso termine al cerrar la aplicación y la tarea sigue en Proxmox.
        if self._lanzador.hay_activos:
            self.statusBar().showMessage(self.tr("Cerrando..."))
            self.setEnabled(False)
            QApplication.processEvents()
        # Al salir se descartan los lotes: se deja de esperar la IP y se olvidan las contraseñas.
        for lt in (*self._lotes_previos, *([self._lote] if self._lote is not None else [])):
            self._cancelar_esperas(lt)
            self._olvidar_secretos(lt)
        self._olvidar_filas_en_pantalla()  # QA-M4
        self._lanzador.cancelar_todos()
        terminaron = self._lanzador.esperar(3000)
        sesion = self._sesion
        if sesion is not None and not terminaron:
            # B1: un hilo sigue vivo y podría renovar el ticket tras cerrar la sesión (el
            # cliente suelta el autenticador). No se cierra la sesión: el proceso termina de
            # todos modos y los hilos del pool no lo retienen.
            _log.warning("Hay hilos activos al cerrar: no se cierra la sesión para no renovar")
        elif sesion is not None:
            try:
                self._deps.servicio_conexion.cerrar_sesion(sesion)
            except Exception:  # cerrar la ventana nunca debe fallar
                _log.warning("No se pudo cerrar la sesión limpiamente", exc_info=True)
        super().closeEvent(ev)
