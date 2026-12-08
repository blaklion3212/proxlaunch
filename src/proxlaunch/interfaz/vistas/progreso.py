"""Panel de progreso por etapas (RF-20): barra naranja con texto, sin porcentaje falso."""

from __future__ import annotations

from PySide6.QtCore import QCoreApplication, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from proxlaunch.interfaz.textos import texto_etapa
from proxlaunch.interfaz.vistas.campos import poner_propiedad
from proxlaunch.interfaz.vistas.detalles_tecnicos import DetallesTecnicos
from proxlaunch.interfaz.vistas.panel_reservas import PanelReservas
from proxlaunch.nucleo.modelos.tarea import Desenlace, Etapa
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM

ETAPAS = (Etapa.VALIDANDO, Etapa.ENVIANDO, Etapa.CREANDO, Etapa.COMPROBANDO, Etapa.LISTO)
# Un clon añade la etapa «Ajustando» (etiquetas, procesadores, memoria, disco) antes de terminar.
ETAPAS_CON_AJUSTES = (
    Etapa.VALIDANDO,
    Etapa.ENVIANDO,
    Etapa.CREANDO,
    Etapa.COMPROBANDO,
    Etapa.AJUSTANDO,
    Etapa.LISTO,
)


class PanelProgreso(QGroupBox):
    """Muestra la etapa actual, el UPID (monoespaciado y copiable) y el desenlace."""

    crear_otra = Signal()
    seguir_esperando = Signal()
    comprobar_ahora = Signal()
    volver = Signal()
    deshacer_solicitado = Signal()
    crear_sin_etiquetas = Signal()
    reintentar_ajustes_solicitado = Signal()  # MVP 4: clon PARCIAL con ajustes pendientes (E-O24)
    dejar_de_esperar_ip_solicitado = Signal()  # B3: «Dejar de esperar la IP»

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(QCoreApplication.translate("PanelProgreso", "Progreso"), parent)
        self._etapas_activas: tuple[Etapa, ...] = ETAPAS
        self.barra = QProgressBar()
        self.barra.setRange(0, len(ETAPAS))
        self.barra.setValue(0)
        self.barra.setFormat("")
        self._etapas = QVBoxLayout()
        self._etapas.setSpacing(2)
        self._lbl_etapas: dict[Etapa, QLabel] = {}
        for etapa in ETAPAS_CON_AJUSTES:
            lbl = QLabel(texto_etapa(etapa))
            lbl.setProperty("secundario", True)
            self._lbl_etapas[etapa] = lbl
            self._etapas.addWidget(lbl)
        self._mensaje = QLabel()
        self._mensaje.setTextFormat(Qt.TextFormat.PlainText)
        self._mensaje.setWordWrap(True)
        self._mensaje.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._upid_titulo = QLabel(
            QCoreApplication.translate("PanelProgreso", "Identificador de la tarea (UPID):")
        )
        self._upid_titulo.setProperty("secundario", True)
        # Campo de solo lectura: monoespaciado, seleccionable y sin forzar el ancho del panel.
        self._upid = QLineEdit()
        self._upid.setReadOnly(True)
        self._upid.setProperty("mono", True)
        self._copiar = QPushButton(QCoreApplication.translate("PanelProgreso", "Copiar UPID"))
        self._copiar.clicked.connect(self._copiar_upid)
        self.detalles = DetallesTecnicos()
        self.boton_crear_otra = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Crear otra")
        )
        self.boton_crear_otra.setProperty("primario", True)
        self.boton_seguir = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Seguir esperando")
        )
        self.boton_comprobar = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Comprobar ahora")
        )
        self.boton_volver = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Volver al formulario")
        )
        self.boton_deshacer = QPushButton(QCoreApplication.translate("PanelProgreso", "Deshacer…"))
        self.boton_deshacer.clicked.connect(self.deshacer_solicitado)
        self.boton_sin_etiquetas = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Crear sin etiquetas")
        )
        self.boton_sin_etiquetas.clicked.connect(self.crear_sin_etiquetas)
        self.boton_reintentar_ajustes = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Reintentar ajustes")
        )
        self.boton_reintentar_ajustes.setToolTip(
            QCoreApplication.translate(
                "PanelProgreso",
                "Vuelve a aplicar las etiquetas, los procesadores, la memoria o el tamaño del "
                "disco que no se pudieron cambiar tras clonar. No crea máquinas nuevas.",
            )
        )
        self.boton_reintentar_ajustes.clicked.connect(self.reintentar_ajustes_solicitado)
        self.boton_dejar_ip = QPushButton(
            QCoreApplication.translate("PanelProgreso", "Dejar de esperar la IP")
        )
        self.boton_dejar_ip.setToolTip(
            QCoreApplication.translate(
                "PanelProgreso",
                "Deja de preguntar a la máquina por su IP. La máquina no se toca.",
            )
        )
        self.boton_dejar_ip.clicked.connect(self.dejar_de_esperar_ip_solicitado)
        self.boton_crear_otra.clicked.connect(self.crear_otra)
        self.boton_seguir.clicked.connect(self.seguir_esperando)
        self.boton_comprobar.clicked.connect(self.comprobar_ahora)
        self.boton_volver.clicked.connect(self.volver)
        self.panel_reservas = PanelReservas()  # 0.9.1: órdenes ZFS de la máquina creada
        fila_upid = QHBoxLayout()
        fila_upid.addWidget(self._upid, 1)
        fila_upid.addWidget(self._copiar)
        fila_botones = QHBoxLayout()
        for b in (
            self.boton_crear_otra,
            self.boton_seguir,
            self.boton_comprobar,
            self.boton_volver,
            self.boton_deshacer,
            self.boton_reintentar_ajustes,
            self.boton_sin_etiquetas,
            self.boton_dejar_ip,
        ):
            fila_botones.addWidget(b)
        fila_botones.addStretch(1)
        capa = QVBoxLayout(self)
        capa.addWidget(self.barra)
        capa.addLayout(self._etapas)
        capa.addWidget(self._mensaje)
        capa.addWidget(self._upid_titulo)
        capa.addLayout(fila_upid)
        capa.addWidget(self.detalles)
        capa.addWidget(self.panel_reservas)
        capa.addLayout(fila_botones)
        self.reiniciar()

    def reiniciar(self) -> None:
        """Estado inicial, antes de crear nada."""
        self._etapas_activas = ETAPAS
        self.barra.setRange(0, len(ETAPAS))
        self.barra.setValue(0)
        self.barra.setFormat(QCoreApplication.translate("PanelProgreso", "Sin tareas en curso"))
        for etapa, lbl in self._lbl_etapas.items():
            lbl.setText(texto_etapa(etapa))
            poner_propiedad(lbl, "secundario", True)
            poner_propiedad(lbl, "exito", False)
            lbl.setVisible(etapa in ETAPAS)  # «Ajustando» solo aparece en un clon
        self._mensaje.clear()
        self._mensaje.hide()
        self.establecer_upid(None)
        self.detalles.limpiar()
        self.panel_reservas.limpiar()
        self._botones(False, False, False, False)

    def _botones(self, otra: bool, seguir: bool, comprobar: bool, volver: bool) -> None:
        self.boton_crear_otra.setVisible(otra)
        self.boton_seguir.setVisible(seguir)
        self.boton_comprobar.setVisible(comprobar)
        self.boton_volver.setVisible(volver)
        self.boton_deshacer.setVisible(False)
        self.boton_sin_etiquetas.setVisible(False)
        self.boton_reintentar_ajustes.setVisible(False)
        self.boton_dejar_ip.setVisible(False)

    def iniciar(self) -> None:
        """Comienza el seguimiento de una creación."""
        self.reiniciar()
        self.establecer_etapa(Etapa.VALIDANDO)

    def establecer_etapa(self, etapa: Etapa) -> None:
        """Marca la etapa actual: barra por etapas, sin porcentaje."""
        if etapa == Etapa.AJUSTANDO and self._etapas_activas is not ETAPAS_CON_AJUSTES:
            self._etapas_activas = ETAPAS_CON_AJUSTES
            self.barra.setRange(0, len(ETAPAS_CON_AJUSTES))
            self._lbl_etapas[Etapa.AJUSTANDO].show()
        etapas = self._etapas_activas
        indice = etapas.index(etapa)
        self.barra.setValue(indice + 1 if etapa == Etapa.LISTO else indice)
        self.barra.setFormat(texto_etapa(etapa))
        for e in ETAPAS_CON_AJUSTES:
            lbl = self._lbl_etapas[e]
            base = texto_etapa(e)
            # «Ajustando» oculta (no es un clon) cuenta como pendiente hasta que termina todo.
            i = etapas.index(e) if e in etapas else len(etapas)
            if i < indice or etapa == Etapa.LISTO:
                lbl.setText("✓ " + base)
                poner_propiedad(lbl, "secundario", False)
                poner_propiedad(lbl, "exito", True)
            elif i == indice:
                lbl.setText("● " + base)
                poner_propiedad(lbl, "secundario", False)
                poner_propiedad(lbl, "exito", False)
            else:
                lbl.setText(base)
                poner_propiedad(lbl, "secundario", True)
                poner_propiedad(lbl, "exito", False)

    def establecer_upid(self, upid: str | None) -> None:
        visible = bool(upid)
        self._upid.setText(upid or "")
        for w in (self._upid, self._upid_titulo, self._copiar):
            w.setVisible(visible)

    def _copiar_upid(self) -> None:
        QApplication.clipboard().setText(self._upid.text())

    def mostrar_resultado(self, texto: str, desenlace: Desenlace, upid: str | None) -> None:
        """Muestra el mensaje final con el color del desenlace y los botones que correspondan."""
        self.establecer_upid(upid)
        ok = desenlace in (Desenlace.OK, Desenlace.CON_AVISOS)
        poner_propiedad(self._mensaje, "exito", desenlace == Desenlace.OK)
        poner_propiedad(
            self._mensaje,
            "aviso",
            desenlace
            in (Desenlace.CON_AVISOS, Desenlace.TIEMPO_AGOTADO, Desenlace.CONEXION_PERDIDA),
        )
        poner_propiedad(self._mensaje, "error", desenlace in (Desenlace.ERROR, Desenlace.PARCIAL))
        self._mensaje.setText(texto)
        self._mensaje.show()
        self.boton_comprobar.setText(
            QCoreApplication.translate("PanelProgreso", "Comprobar")
            if not upid
            else QCoreApplication.translate("PanelProgreso", "Comprobar ahora")
        )
        if desenlace == Desenlace.TIEMPO_AGOTADO:
            self._botones(False, True, True, True)
        elif desenlace == Desenlace.CONEXION_PERDIDA:
            self._botones(False, False, True, True)
        else:
            self._botones(ok, False, False, not ok)
        # CA-L18.13: también con una sola máquina se puede deshacer lo creado.
        self.boton_deshacer.setVisible(
            desenlace in (Desenlace.OK, Desenlace.CON_AVISOS, Desenlace.PARCIAL)
        )

    def mostrar_reservas(self, reservas: tuple[ReservaVM, ...]) -> None:
        """Bloque «Discos que reservan todo su tamaño» de la máquina creada (RF-T4.7)."""
        self.panel_reservas.establecer(reservas)

    def ofrecer_sin_etiquetas(self, visible: bool) -> None:
        """Muestra «Crear sin etiquetas» (el servidor rechazó la etiqueta de una sola máquina)."""
        self.boton_sin_etiquetas.setVisible(visible)

    def ofrecer_reintentar_ajustes(self, visible: bool) -> None:
        """Muestra «Reintentar ajustes» (clon creado al que le faltan ajustes, E-O24)."""
        self.boton_reintentar_ajustes.setVisible(visible)

    def ofrecer_dejar_de_esperar_ip(self, visible: bool) -> None:
        """Muestra «Dejar de esperar la IP» mientras se espera la IP de la máquina (B3)."""
        self.boton_dejar_ip.setVisible(visible)

    def mostrar_progreso_mensaje(self, texto: str) -> None:
        """Mensaje intermedio (por ejemplo, mientras se vuelve a comprobar)."""
        poner_propiedad(self._mensaje, "exito", False)
        poner_propiedad(self._mensaje, "error", False)
        poner_propiedad(self._mensaje, "aviso", False)
        self._mensaje.setText(texto)
        self._mensaje.show()
        self.panel_reservas.limpiar()  # un nuevo intento o un deshacer: las órdenes ya no valen
        self._botones(False, False, False, False)

    @property
    def texto_mensaje(self) -> str:
        return self._mensaje.text()

    @property
    def texto_upid(self) -> str:
        return self._upid.text()
