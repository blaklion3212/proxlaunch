"""Bloque «qué pedir al administrador» (RF-D5.2): el texto a la vista y un botón que copia la
orden (solo la orden, en texto plano). Las órdenes llegan ya construidas y validadas
(``textos_d``); sin ninguna, el botón no se muestra."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication, QPushButton, QVBoxLayout, QWidget

from proxlaunch.interfaz.vistas.campos import mensaje, poner_mensaje


class BloqueOrdenAdmin(QWidget):
    """Texto para el administrador y «Copiar la orden». Oculto mientras no haya texto."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ordenes: tuple[str, ...] = ()
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(4)
        self.texto = mensaje(aviso=True)
        self.texto.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.boton_copiar = QPushButton()
        self.boton_copiar.setAutoDefault(False)
        self.boton_copiar.clicked.connect(self.copiar)
        capa.addWidget(self.texto)
        capa.addWidget(self.boton_copiar, 0, Qt.AlignmentFlag.AlignLeft)
        self.poner(None)

    def poner(self, texto: str | None, ordenes: Sequence[str] = ()) -> None:
        """Muestra ``texto`` (``None`` o vacío oculta el bloque) con las órdenes a copiar."""
        self._ordenes = tuple(ordenes) if texto else ()
        poner_mensaje(self.texto, texto, aviso=True)
        self.boton_copiar.setText(
            QCoreApplication.translate("BloqueOrdenAdmin", "Copiar la orden")
            if len(self._ordenes) == 1
            else QCoreApplication.translate("BloqueOrdenAdmin", "Copiar las órdenes")
        )
        self.boton_copiar.setVisible(bool(self._ordenes))
        self.setVisible(bool(texto))

    def copiar(self) -> None:
        if self._ordenes:
            QApplication.clipboard().setText("\n".join(self._ordenes))
