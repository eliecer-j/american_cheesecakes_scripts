"""Página: Historial de ejecuciones y archivos generados (SQLite), filtrable por informe."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core import history, informes
from ..widgets import Card, OutputList
from .base_page import configurar_tabla

PROCESOS = {
    "ventas": "🧾 Ventas",
    "merge": "🔗 Unir Stock",
    "auto": "📊 Informe Excel",
    "ventas_mes": "📅 Ventas del Mes",
    "nuevos_productos": "🆕 Nuevos productos",
    "base_excel": "📗 Base Excel",
}


class HistorialPage(QWidget):
    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.informe: dict | None = None
        self._visibles: list[dict] = []
        self._entrada_actual: dict | None = None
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
        lay.setContentsMargins(30, 24, 30, 28)
        lay.setSpacing(16)

        titulo = QLabel("Historial")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel(
            "Consulta lo que se ha ejecutado o generado: proceso, usuario, fecha, archivos de salida, "
            "resumen y registro completo. Por defecto se muestra solo el informe activo."
        )
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self.lbl_informe = QLabel("")
        self.lbl_informe.setObjectName("reportBadge")
        self.lbl_informe.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_informe.setVisible(False)
        lay.addWidget(self.lbl_informe, 0, Qt.AlignLeft)

        # filtros
        card_f = Card()
        fila = QHBoxLayout()
        fila.setSpacing(10)
        lbl_a = QLabel("Ámbito")
        lbl_a.setObjectName("fieldLabel")
        self.combo_ambito = QComboBox()
        self.combo_ambito.addItem("Informe actual", "actual")
        self.combo_ambito.addItem("Todos los informes", "todos")
        self.combo_ambito.setMinimumWidth(150)
        self.combo_ambito.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.combo_ambito.currentIndexChanged.connect(self._aplicar_filtros)
        lbl = QLabel("Proceso")
        lbl.setObjectName("fieldLabel")
        self.combo_proceso = QComboBox()
        self.combo_proceso.addItem("Todos los procesos", None)
        for clave, etiqueta in PROCESOS.items():
            self.combo_proceso.addItem(etiqueta, clave)
        self.combo_proceso.setMinimumWidth(150)
        self.combo_proceso.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.combo_proceso.currentIndexChanged.connect(self._aplicar_filtros)
        fila.addWidget(lbl_a)
        fila.addWidget(self.combo_ambito)
        fila.addWidget(lbl)
        fila.addWidget(self.combo_proceso)
        fila.addStretch(1)
        card_f.layout_v.addLayout(fila)

        fila2 = QHBoxLayout()
        fila2.setSpacing(10)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar por archivo, usuario, resumen…")
        self.buscar.setMinimumWidth(80)
        self.buscar.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.buscar.textChanged.connect(self._aplicar_filtros)
        self.btn_actualizar = QPushButton("🔄  Actualizar")
        self.btn_actualizar.setProperty("variant", "secondary")
        self.btn_actualizar.clicked.connect(self.refresh)
        self.btn_limpiar = QPushButton("🧹  Limpiar")
        self.btn_limpiar.setToolTip("Limpiar el historial visible (del informe actual o de todos)")
        self.btn_limpiar.setProperty("variant", "danger")
        self.btn_limpiar.clicked.connect(self._limpiar)
        fila2.addWidget(self.buscar, 1)
        fila2.addWidget(self.btn_actualizar)
        fila2.addWidget(self.btn_limpiar)
        card_f.layout_v.addLayout(fila2)
        lay.addWidget(card_f)

        self.feedback = QLabel("")
        self.feedback.setObjectName("statusBanner")
        self.feedback.setProperty("estado", "info")
        self.feedback.setWordWrap(True)
        self.feedback.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.feedback.setMinimumWidth(0)
        self.feedback.setVisible(False)
        lay.addWidget(self.feedback)

        split = QSplitter(Qt.Vertical)
        split.setChildrenCollapsible(False)

        # tabla
        card_t = Card("Ejecuciones")
        self.tabla = QTableWidget()
        self.tabla.setMinimumHeight(240)
        self.tabla.setMinimumWidth(0)
        self.tabla.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        configurar_tabla(
            self.tabla,
            ["Fecha", "Informe", "Proceso", "Usuario", "Estado", "Duración", "Resumen"],
            stretch_col=6,
        )
        self.tabla.itemSelectionChanged.connect(self._on_seleccion)
        card_t.layout_v.addWidget(self.tabla)
        split.addWidget(card_t)

        # detalle
        card_d = Card("Detalle de la ejecución")
        self.lbl_info = QLabel("Selecciona una ejecución para ver su detalle.")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_info.setMinimumWidth(0)
        self.lbl_info.setTextFormat(Qt.RichText)
        card_d.layout_v.addWidget(self.lbl_info)
        lbl_sal = QLabel("Archivos generados")
        lbl_sal.setObjectName("fieldLabel")
        card_d.layout_v.addWidget(lbl_sal)
        self.outputs = OutputList()
        self.outputs.set_salidas([])
        card_d.layout_v.addWidget(self.outputs)
        lbl_log = QLabel("Registro")
        lbl_log.setObjectName("fieldLabel")
        card_d.layout_v.addWidget(lbl_log)
        self.consola = QPlainTextEdit()
        self.consola.setObjectName("console")
        self.consola.setReadOnly(True)
        self.consola.setMinimumHeight(130)
        self.consola.setMaximumHeight(200)
        card_d.layout_v.addWidget(self.consola)
        fila_d = QHBoxLayout()
        self.btn_eliminar = QPushButton("🗑  Eliminar registro")
        self.btn_eliminar.setProperty("variant", "danger")
        self.btn_eliminar.setEnabled(False)
        self.btn_eliminar.clicked.connect(self._eliminar)
        self.lbl_entradas = QLabel("")
        self.lbl_entradas.setObjectName("hint")
        self.lbl_entradas.setWordWrap(True)
        self.lbl_entradas.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_entradas.setMinimumWidth(0)
        self.lbl_entradas.setTextInteractionFlags(Qt.TextSelectableByMouse)
        fila_d.addWidget(self.btn_eliminar)
        fila_d.addWidget(self.lbl_entradas, 1)
        card_d.layout_v.addLayout(fila_d)
        split.addWidget(card_d)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay.addWidget(split)
        lay.addStretch(1)

    # ------------------------------------------------------------------ informe activo
    def set_informe(self, informe: dict | None) -> None:
        self.informe = informe
        if informe:
            self.lbl_informe.setText(f"📁  Informe: {informe['nombre']}  ·  {informe['fecha_reporte']}")
            self.lbl_informe.setVisible(True)
        else:
            self.lbl_informe.setVisible(False)
        self.refresh()

    # ------------------------------------------------------------------ datos
    def refresh(self, proceso: str | None = None) -> None:
        if proceso is not None:
            idx = self.combo_proceso.findData(proceso)
            if idx >= 0:
                self.combo_proceso.blockSignals(True)
                self.combo_proceso.setCurrentIndex(idx)
                self.combo_proceso.blockSignals(False)
            if self.informe:
                self.combo_ambito.blockSignals(True)
                self.combo_ambito.setCurrentIndex(0)
                self.combo_ambito.blockSignals(False)
        self._aplicar_filtros()

    def _aplicar_filtros(self) -> None:
        proceso = self.combo_proceso.currentData()
        ambito = self.combo_ambito.currentData()
        if ambito == "actual":
            if self.informe:
                entradas = history.cargar_historial(informe_id=self.informe["id"])
            else:
                entradas = []
        else:
            entradas = history.cargar_historial()
        self._nombres = {i["id"]: i["nombre"] for i in informes.listar_informes()}
        self._visibles = history.filtrar(entradas, proceso=proceso, texto=self.buscar.text())
        self._poblar_tabla()
        self._mostrar_detalle(None)

    def _poblar_tabla(self) -> None:
        tabla = self.tabla
        tabla.blockSignals(True)
        tabla.clearSpans()
        tabla.setRowCount(max(1, len(self._visibles)))
        if not self._visibles:
            tabla.setRowCount(1)
            item = QTableWidgetItem("No hay ejecuciones que coincidan con el filtro.")
            item.setForeground(QColor("#64748b"))
            tabla.setItem(0, 0, item)
            tabla.setSpan(0, 0, 1, 7)
            tabla.blockSignals(False)
            return
        for i, e in enumerate(self._visibles):
            fecha = str(e.get("fecha", "")).replace("T", " ")[:19]
            estado = "✓ OK" if e.get("estado") == "ok" else "✗ Error"
            proceso_txt = PROCESOS.get(e.get("proceso", ""), e.get("proceso", ""))
            informe_txt = self._nombres.get(e.get("informe_id"), "—")
            valores = [
                fecha,
                informe_txt,
                proceso_txt,
                e.get("usuario", ""),
                estado,
                f"{e.get('duracion', 0)} s",
                e.get("resumen", ""),
            ]
            for j, v in enumerate(valores):
                item = QTableWidgetItem(str(v))
                if j == 4:
                    item.setForeground(QColor("#047857") if e.get("estado") == "ok" else QColor("#b91c1c"))
                tabla.setItem(i, j, item)
        tabla.blockSignals(False)
        tabla.selectRow(0)
        self._on_seleccion()

    def _on_seleccion(self) -> None:
        fila = self.tabla.currentRow()
        if fila < 0 or fila >= len(self._visibles):
            self._mostrar_detalle(None)
            return
        self._mostrar_detalle(self._visibles[fila])

    def _mostrar_detalle(self, e: dict | None) -> None:
        if not e:
            self.lbl_info.setText("Selecciona una ejecución para ver su detalle.")
            self.outputs.set_salidas([])
            self.consola.clear()
            self.lbl_entradas.setText("")
            self.btn_eliminar.setEnabled(False)
            self._entrada_actual = None
            return
        self._entrada_actual = e
        estado_color = "#047857" if e.get("estado") == "ok" else "#b91c1c"
        estado_txt = "Completado" if e.get("estado") == "ok" else "Error"
        proceso_txt = PROCESOS.get(e.get("proceso", ""), e.get("proceso", ""))
        informe_txt = self._nombres.get(e.get("informe_id"), "—")
        fecha = str(e.get("fecha", "")).replace("T", " ")
        self.lbl_info.setText(
            f"<b>{proceso_txt}</b> · informe <b>{informe_txt}</b> · {fecha} · usuario "
            f"<b>{e.get('usuario', '—')}</b> · <span style='color:{estado_color}'><b>{estado_txt}</b></span> · "
            f"{e.get('duracion', 0)} s<br><span style='color:#334155'>{e.get('resumen', '')}</span>"
        )
        self.outputs.set_salidas(e.get("salidas") or [])
        self.consola.setPlainText(e.get("log") or "(sin registro)")
        entradas = e.get("entradas") or []
        self.lbl_entradas.setText(("Entradas: " + " · ".join(entradas)) if entradas else "")
        self.btn_eliminar.setEnabled(True)

    # ------------------------------------------------------------------ acciones
    def _mostrar_feedback(self, texto: str, estado: str = "info") -> None:
        self.feedback.setProperty("estado", estado)
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.feedback.setText(texto)
        self.feedback.setVisible(True)

    def _eliminar(self) -> None:
        e = self._entrada_actual
        if not e:
            return
        resp = QMessageBox.question(
            self,
            "Eliminar registro",
            "¿Eliminar esta entrada del historial? El archivo generado no se borra del disco.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return
        history.eliminar_entrada(e["id"])
        self._aplicar_filtros()
        self._mostrar_feedback("Registro eliminado del historial.", "info")

    def _limpiar(self) -> None:
        ambito = self.combo_ambito.currentData()
        if ambito == "actual":
            if not self.informe:
                return
            texto = f"¿Borrar todo el historial del informe '{self.informe['nombre']}'?"
        else:
            texto = "¿Borrar todo el historial de todos los informes? Esta acción no se puede deshacer."
        resp = QMessageBox.question(
            self,
            "Limpiar historial",
            texto,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return
        if ambito == "actual" and self.informe:
            history.limpiar_historial_informe(self.informe["id"])
        else:
            history.limpiar_historial()
        self._aplicar_filtros()
        self._mostrar_feedback("Historial limpiado.", "info")
