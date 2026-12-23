"""Pantalla de inicio: listado de informes. El alta se hace dentro del asistente guiado."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core import flujo, informes
from ..widgets import Card, abrir_carpeta
from .base_page import configurar_tabla


class InformesPage(QWidget):
    nuevo_informe = Signal()
    abrir_informe = Signal(dict)
    ver_historial_informe = Signal(dict)
    informe_eliminado = Signal(int)

    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self._informes: list[dict] = []
        self._construir()
        self.refresh()

    def _construir(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        cont = QWidget()
        cont.setObjectName("pageContent")
        cont.setStyleSheet("QWidget#pageContent { background: transparent; }")
        scroll.setWidget(cont)
        raiz.addWidget(scroll)

        lay = QVBoxLayout(cont)
        lay.setContentsMargins(34, 28, 34, 30)
        lay.setSpacing(16)

        cabecera = QHBoxLayout()
        vbox = QVBoxLayout()
        vbox.setSpacing(4)
        titulo = QLabel("Mis informes")
        titulo.setObjectName("pageTitle")
        vbox.addWidget(titulo)
        desc = QLabel(
            "Elige un informe para continuar donde quedaste o crea uno nuevo. "
            "El asistente te guiará paso a paso, sin necesidad de conocer los módulos."
        )
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        desc.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        desc.setMinimumWidth(0)
        vbox.addWidget(desc)
        cabecera.addLayout(vbox, 1)
        self.btn_nuevo = QPushButton("＋  Nuevo informe")
        self.btn_nuevo.setMinimumHeight(44)
        self.btn_nuevo.setMinimumWidth(190)
        self.btn_nuevo.setCursor(Qt.PointingHandCursor)
        self.btn_nuevo.clicked.connect(self._nuevo)
        cabecera.addWidget(self.btn_nuevo, 0, Qt.AlignTop)
        lay.addLayout(cabecera)

        self.feedback = QLabel("")
        self.feedback.setObjectName("statusBanner")
        self.feedback.setProperty("estado", "info")
        self.feedback.setWordWrap(True)
        self.feedback.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.feedback.setMinimumWidth(0)
        self.feedback.setVisible(False)
        lay.addWidget(self.feedback)

        card = Card("Informes guardados")
        self.tabla = QTableWidget()
        self.tabla.setMinimumHeight(300)
        self.tabla.setMinimumWidth(0)
        self.tabla.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        configurar_tabla(
            self.tabla,
            ["Informe", "Fecha", "Estado", "Última actividad"],
            stretch_col=0,
        )
        self.tabla.itemSelectionChanged.connect(self._on_seleccion)
        self.tabla.doubleClicked.connect(lambda *_: self._abrir())
        card.layout_v.addWidget(self.tabla)

        fila = QHBoxLayout()
        fila.setSpacing(8)
        self.btn_abrir = QPushButton("▶  Continuar informe")
        self.btn_abrir.setEnabled(False)
        self.btn_abrir.clicked.connect(self._abrir)
        self.btn_carpeta = QPushButton("Abrir carpeta")
        self.btn_carpeta.setProperty("variant", "secondary")
        self.btn_carpeta.setEnabled(False)
        self.btn_carpeta.clicked.connect(self._carpeta)
        self.btn_historial = QPushButton("🕘  Historial")
        self.btn_historial.setProperty("variant", "secondary")
        self.btn_historial.setEnabled(False)
        self.btn_historial.clicked.connect(self._historial)
        fila.addWidget(self.btn_abrir)
        fila.addWidget(self.btn_carpeta)
        fila.addWidget(self.btn_historial)
        fila.addStretch(1)
        card.layout_v.addLayout(fila)

        fila2 = QHBoxLayout()
        fila2.setSpacing(8)
        hint = QLabel("Doble clic sobre un informe para continuar o ver su resumen.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint.setMinimumWidth(0)
        self.btn_actualizar = QPushButton("🔄  Actualizar")
        self.btn_actualizar.setProperty("variant", "secondary")
        self.btn_actualizar.clicked.connect(self.refresh)
        self.btn_eliminar = QPushButton("🗑  Eliminar")
        self.btn_eliminar.setProperty("variant", "danger")
        self.btn_eliminar.setEnabled(False)
        self.btn_eliminar.clicked.connect(self._eliminar)
        fila2.addWidget(hint, 1)
        fila2.addWidget(self.btn_actualizar)
        fila2.addWidget(self.btn_eliminar)
        card.layout_v.addLayout(fila2)
        lay.addWidget(card)
        lay.addStretch(1)

    # ------------------------------------------------------------------ datos
    def refresh(self) -> None:
        seleccionado_id = None
        sel = self._seleccionado(silencioso=True)
        if sel:
            seleccionado_id = sel["id"]
        self._informes = informes.listar_informes()
        tabla = self.tabla
        tabla.blockSignals(True)
        tabla.clearSpans()
        if not self._informes:
            tabla.setRowCount(1)
            item = QTableWidgetItem("Aún no hay informes. Pulsa «Nuevo informe» para crear el primero.")
            item.setForeground(QColor("#64748b"))
            tabla.setItem(0, 0, item)
            tabla.setSpan(0, 0, 1, 4)
        else:
            tabla.setRowCount(len(self._informes))
            for i, inf in enumerate(self._informes):
                actividad = str(inf.get("ultima_actividad") or "").replace("T", " ")[:16]
                estado_txt, estado_clave = flujo.resumen_estado(inf)
                valores = [inf["nombre"], inf.get("fecha_reporte", ""), estado_txt, actividad]
                for j, v in enumerate(valores):
                    item = QTableWidgetItem(str(v))
                    if j == 1:
                        item.setTextAlignment(Qt.AlignCenter)
                    if j == 0:
                        fuente = item.font()
                        fuente.setBold(True)
                        item.setFont(fuente)
                    if j == 2:
                        item.setForeground(
                            QColor("#047857")
                            if estado_clave == "completo"
                            else QColor("#2563eb")
                            if estado_clave == "en_curso"
                            else QColor("#64748b")
                        )
                    tabla.setItem(i, j, item)
        tabla.blockSignals(False)
        if self._informes:
            fila_sel = 0
            if seleccionado_id is not None:
                for i, inf in enumerate(self._informes):
                    if inf["id"] == seleccionado_id:
                        fila_sel = i
                        break
            tabla.selectRow(fila_sel)
        self._on_seleccion()

    def _seleccionado(self, silencioso: bool = False) -> dict | None:
        if not getattr(self, "_informes", None):
            return None
        fila = self.tabla.currentRow()
        if 0 <= fila < len(self._informes):
            return self._informes[fila]
        return None

    def _on_seleccion(self) -> None:
        sel = self._seleccionado(silencioso=True)
        hay = sel is not None
        for btn in (self.btn_abrir, self.btn_carpeta, self.btn_historial, self.btn_eliminar):
            btn.setEnabled(hay)
        if hay:
            _texto, clave = flujo.resumen_estado(sel)
            self.btn_abrir.setText("📂  Ver resumen" if clave == "completo" else "▶  Continuar informe")

    def _mostrar_feedback(self, texto: str, estado: str = "info") -> None:
        self.feedback.setProperty("estado", estado)
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.feedback.setText(texto)
        self.feedback.setVisible(True)

    # ------------------------------------------------------------------ acciones
    def _nuevo(self) -> None:
        self.nuevo_informe.emit()

    def _abrir(self) -> None:
        sel = self._seleccionado()
        if sel:
            self.abrir_informe.emit(sel)

    def _carpeta(self) -> None:
        sel = self._seleccionado()
        if not sel:
            return
        ctx = informes.contexto(sel)
        ctx.ensure_dirs()
        abrir_carpeta(ctx.base_dir)

    def _historial(self) -> None:
        sel = self._seleccionado()
        if sel:
            self.ver_historial_informe.emit(sel)

    def _eliminar(self) -> None:
        sel = self._seleccionado()
        if not sel:
            return
        box = QMessageBox(self)
        box.setWindowTitle("Eliminar informe")
        box.setIcon(QMessageBox.Warning)
        box.setText(f"¿Eliminar el informe '{sel['nombre']}'?")
        box.setInformativeText(
            "Se borrarán su registro, su historial y su lista de archivos de la base de datos.\n"
            "¿Querés borrar también la carpeta con los archivos generados?"
        )
        btn_todo = box.addButton("Sí, borrar todo", QMessageBox.DestructiveRole)
        btn_solo = box.addButton("Solo el registro", QMessageBox.AcceptRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked not in (btn_todo, btn_solo):
            return
        borrar_carpeta = clicked == btn_todo
        try:
            informes.eliminar_informe(sel["id"], borrar_carpeta=borrar_carpeta)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "No se pudo eliminar", str(exc))
            return
        self.refresh()
        self.informe_eliminado.emit(sel["id"])
        self._mostrar_feedback(
            f"Informe '{sel['nombre']}' eliminado"
            + (" junto con su carpeta." if borrar_carpeta else " (la carpeta se conservó).")
        )
