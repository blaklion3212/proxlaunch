"""Diálogo con el informe del lote: texto monoespaciado, copiar y guardar (RF-L19)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QWidget,
)

from proxlaunch.interfaz.desplazable import hacer_desplazable
from proxlaunch.interfaz.informe_lote import guardar_con_dialogo, texto_informe
from proxlaunch.interfaz.textos import texto_fallo
from proxlaunch.interfaz.vistas.panel_reservas import PanelReservas
from proxlaunch.nucleo.errores import ErrorProxLaunch
from proxlaunch.nucleo.lote.modelos import InformeLote


class DialogoInforme(QDialog):
    """Muestra el informe y permite copiarlo o guardarlo (el mismo texto en ambos casos)."""

    def __init__(self, informe: InformeLote, carpeta: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._informe = informe
        self._carpeta = carpeta
        self.texto = texto_informe(informe)
        self.setWindowTitle(
            QCoreApplication.translate("DialogoInforme", "Simulación del lote")
            if informe.es_simulacion
            else QCoreApplication.translate("DialogoInforme", "Informe del lote")
        )
        self.resize(760, 520)
        self.editor = QPlainTextEdit()
        self.editor.setReadOnly(True)
        self.editor.setProperty("mono", True)
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.editor.setPlainText(self.texto)
        self.editor.setAccessibleName(
            QCoreApplication.translate("DialogoInforme", "Texto del informe")
        )
        self._estado = QLabel()
        self._estado.setProperty("secundario", True)
        self.boton_copiar = QPushButton(
            QCoreApplication.translate("DialogoInforme", "Copiar informe")
        )
        self.boton_guardar = QPushButton(
            QCoreApplication.translate("DialogoInforme", "Guardar informe…")
        )
        self.boton_cerrar = QPushButton(QCoreApplication.translate("DialogoInforme", "Cerrar"))
        self.boton_copiar.clicked.connect(self._copiar)
        self.boton_guardar.clicked.connect(self._guardar)
        self.boton_cerrar.clicked.connect(self.accept)
        fila = QHBoxLayout()
        fila.addWidget(self.boton_copiar)
        fila.addWidget(self.boton_guardar)
        fila.addStretch(1)
        fila.addWidget(self.boton_cerrar)
        capa, capa_pie, _ = hacer_desplazable(self)
        capa.addWidget(self.editor, 1)
        # 0.9.1: órdenes ZFS copiables (solo si alguna máquina quedó con discos que reservan todo)
        self.panel_reservas = PanelReservas()
        self.panel_reservas.establecer(informe.reservas)
        capa.addWidget(self.panel_reservas)
        capa_pie.addWidget(self._estado)
        capa_pie.addLayout(fila)

    def _copiar(self) -> None:
        QApplication.clipboard().setText(self.texto)
        self._estado.setText(QCoreApplication.translate("DialogoInforme", "Informe copiado."))

    def _guardar(self) -> None:
        try:
            ruta = guardar_con_dialogo(self, self._informe, self._carpeta)
        except ErrorProxLaunch as error:
            self._estado.setText(texto_fallo(error))
            return
        if ruta is not None:
            self._estado.setText(
                QCoreApplication.translate("DialogoInforme", "Guardado en {ruta}").format(
                    ruta=str(ruta)
                )
            )
