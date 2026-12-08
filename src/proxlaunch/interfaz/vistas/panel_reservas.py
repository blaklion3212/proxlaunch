"""Bloque «Discos que reservan todo su tamaño» con botones Copiar (0.9.1, RF-T4).

Lista, por máquina creada en un ZFS sin sparse, las órdenes ``zfs set refreservation=none`` que
el administrador puede ejecutar, con un botón Copiar por orden y «Copiar todas» (incluye
``pvesm set <id> --sparse 1`` por almacenamiento afectado). ProxLaunch NO ejecuta nada: solo
copia texto plano al portapapeles. Todo se pinta como texto plano (nada de HTML): los nombres
vienen del servidor (RF-T6.5).
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from proxlaunch.interfaz.textos_t import (
    lineas_reserva,
    ordenes_de_reservas,
    ordenes_sparse_de,
    texto_cabecera_reserva,
    texto_estado_copiado,
    texto_explicacion_reservas,
    texto_nota_futuras,
    texto_nota_no_ejecuta,
    titulo_reservas,
)
from proxlaunch.nucleo.ocupacion.ordenes import ReservaVM


def _etiqueta(texto: str, *, mono: bool = False, secundario: bool = False) -> QLabel:
    lbl = QLabel(texto)
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.TextFormat.PlainText)  # datos del servidor: nunca como HTML
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if mono:
        lbl.setProperty("mono", True)
    if secundario:
        lbl.setProperty("secundario", True)
    return lbl


class PanelReservas(QWidget):
    """Bloque del informe con las órdenes copiables; oculto si no hay nada que corregir."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._reservas: tuple[ReservaVM, ...] = ()
        self._capa = QVBoxLayout(self)
        self._capa.setContentsMargins(0, 0, 0, 0)
        self._estado = QLabel()
        self.boton_copiar_todas = QPushButton()
        self.botones_copiar: list[QPushButton] = []
        self.hide()

    # --- Contenido ---------------------------------------------------------------------

    def limpiar(self) -> None:
        """Quita el bloque (sin reservas, nueva creación o máquina deshecha)."""
        self.establecer(())

    def establecer(self, reservas: Sequence[ReservaVM]) -> None:
        """Dibuja el bloque de ``reservas``; sin ninguna, se oculta."""
        self._reservas = tuple(reservas)
        self.botones_copiar = []
        self._vaciar()
        if not self._reservas:
            self.hide()
            return
        titulo = _etiqueta(titulo_reservas())
        fuente = titulo.font()
        fuente.setBold(True)
        titulo.setFont(fuente)
        self._capa.addWidget(titulo)
        self._capa.addWidget(_etiqueta(texto_explicacion_reservas()))
        for r in self._reservas:
            self._capa.addWidget(_etiqueta("• " + texto_cabecera_reserva(r) + ":"))
            for linea in lineas_reserva(r):
                if linea.copiar is None:
                    self._capa.addWidget(_etiqueta(linea.texto, secundario=True))
                else:
                    self._capa.addLayout(self._fila_copiable(linea.texto, linea.copiar))
        sparse = ordenes_sparse_de(self._reservas)
        if sparse:
            self._capa.addWidget(_etiqueta(texto_nota_futuras()))
            for orden in sparse:
                self._capa.addLayout(self._fila_copiable(orden, orden))
        self._capa.addWidget(_etiqueta(texto_nota_no_ejecuta(self._reservas), secundario=True))
        self.boton_copiar_todas = QPushButton(
            QCoreApplication.translate("PanelReservas", "Copiar todas")
        )
        self.boton_copiar_todas.clicked.connect(self._copiar_todas)
        self.boton_copiar_todas.setVisible(bool(self.ordenes_todas()))
        self._estado = QLabel()
        self._estado.setProperty("secundario", True)
        fila = QHBoxLayout()
        fila.addWidget(self.boton_copiar_todas)
        fila.addWidget(self._estado, 1)
        self._capa.addLayout(fila)
        self.show()

    def _fila_copiable(self, texto: str, copiar: str) -> QHBoxLayout:
        fila = QHBoxLayout()
        fila.addWidget(_etiqueta(texto, mono=True), 1)
        boton = QPushButton(QCoreApplication.translate("PanelReservas", "Copiar"))
        boton.setAccessibleName(
            QCoreApplication.translate("PanelReservas", "Copiar «{texto}»").format(
                texto=texto.replace("\n", " ")
            )
        )
        boton.clicked.connect(lambda _c=False, t=copiar: self._copiar(t))
        self.botones_copiar.append(boton)
        fila.addWidget(boton)
        return fila

    def _vaciar(self) -> None:
        """Quita y libera todo lo dibujado (se reconstruye entero en cada ``establecer``)."""
        self._vaciar_capa(self._capa)

    @staticmethod
    def _vaciar_capa(capa: QLayout) -> None:
        while capa.count():
            item = capa.takeAt(0)
            if item is None:
                continue
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
            sub = item.layout()
            if sub is not None:
                PanelReservas._vaciar_capa(sub)

    # --- Copiado -----------------------------------------------------------------------

    def ordenes_todas(self) -> list[str]:
        """Todas las órdenes del bloque (por disco y ``pvesm set``), una por elemento."""
        return ordenes_de_reservas(self._reservas)

    def texto_todas(self) -> str:
        return "\n".join(self.ordenes_todas())

    def _copiar(self, texto: str) -> None:
        QApplication.clipboard().setText(texto)  # texto plano, sin formato
        self._estado.setText(texto_estado_copiado())

    def _copiar_todas(self) -> None:
        self._copiar(self.texto_todas())
