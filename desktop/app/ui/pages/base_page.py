"""Página base para los procesos que se ejecutan en segundo plano."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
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

from ...core import history, informes
from ..widgets import Card, LogConsole, OutputList, Worker, abrir_carpeta


def configurar_tabla(tabla: QTableWidget, headers: list[str], stretch_col: int | None = None) -> None:
    tabla.setColumnCount(len(headers))
    tabla.setHorizontalHeaderLabels(headers)
    tabla.verticalHeader().setVisible(False)
    tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
    tabla.setSelectionMode(QAbstractItemView.SingleSelection)
    tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tabla.setAlternatingRowColors(True)
    tabla.setShowGrid(False)
    header = tabla.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeToContents)
    if stretch_col is not None:
        header.setSectionResizeMode(stretch_col, QHeaderView.Stretch)
    else:
        header.setStretchLastSection(True)
    tabla.verticalHeader().setDefaultSectionSize(32)


class ProcessPage(QWidget):
    proceso = ""
    titulo = ""
    descripcion = ""
    icono = ""
    usa_informe = True
    ver_historial = Signal(str)

    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.informe: dict | None = None
        self.ctx: informes.ReportContext | None = None
        self._worker: Worker | None = None
        self._inicio = 0.0
        self._entradas: list[str] = []
        self._log_lineas: list[str] = []
        self._construir_base()

    # ------------------------------------------------------------------ construcción
    def _construir_base(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        contenedor = QWidget()
        contenedor.setObjectName("pageContent")
        contenedor.setStyleSheet("QWidget#pageContent { background: transparent; }")
        scroll.setWidget(contenedor)
        raiz.addWidget(scroll)

        self.layout_contenido = QVBoxLayout(contenedor)
        self.layout_contenido.setContentsMargins(30, 24, 30, 28)
        self.layout_contenido.setSpacing(16)

        titulo = QLabel(self.titulo)
        titulo.setObjectName("pageTitle")
        self.layout_contenido.addWidget(titulo)
        desc = QLabel(self.descripcion)
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        self.layout_contenido.addWidget(desc)

        self.lbl_informe = QLabel("")
        self.lbl_informe.setObjectName("reportBadge")
        self.lbl_informe.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_informe.setVisible(False)
        self.layout_contenido.addWidget(self.lbl_informe, 0, Qt.AlignLeft)

        # --- formulario
        self.form_card = Card("Configuración")
        self.form_layout = QFormLayout()
        self.form_layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.form_layout.setHorizontalSpacing(18)
        self.form_layout.setVerticalSpacing(12)
        self.form_card.layout_v.addLayout(self.form_layout)
        self.construir_formulario(self.form_layout)

        self.btn_ejecutar = QPushButton(f"{self.icono}  Ejecutar")
        self.btn_ejecutar.setMinimumHeight(40)
        self.btn_ejecutar.setMinimumWidth(180)
        self.btn_ejecutar.clicked.connect(self.ejecutar)
        fila_acciones = QHBoxLayout()
        fila_acciones.addStretch(1)
        fila_acciones.addWidget(self.btn_ejecutar)
        self.form_card.layout_v.addLayout(fila_acciones)
        self.layout_contenido.addWidget(self.form_card)

        # --- estado
        self.status = QLabel("")
        self.status.setObjectName("statusBanner")
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setMinimumWidth(0)
        self.status.setVisible(False)
        self.layout_contenido.addWidget(self.status)

        # --- salidas
        self.output_card = Card("Archivos generados")
        self.output_list = OutputList()
        self.output_card.layout_v.addWidget(self.output_list)
        self.output_card.setVisible(False)
        self.layout_contenido.addWidget(self.output_card)

        # --- consola
        log_card = Card("Registro de la ejecución")
        self.console = LogConsole()
        log_card.layout_v.addWidget(self.console)
        self.layout_contenido.addWidget(log_card)

        # --- últimas ejecuciones
        self.recent_card = Card("Últimas ejecuciones")
        self.recent_table = QTableWidget()
        self.recent_table.setMinimumHeight(118)
        self.recent_table.setMaximumHeight(132)
        self.recent_table.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        configurar_tabla(self.recent_table, ["Fecha", "Estado", "Resumen", "Usuario"], stretch_col=2)
        self.recent_table.doubleClicked.connect(self._abrir_reciente)
        self.recent_card.layout_v.addWidget(self.recent_table)
        btn_hist = QPushButton("Ver historial completo →")
        btn_hist.setProperty("variant", "ghost")
        btn_hist.setCursor(Qt.PointingHandCursor)
        btn_hist.clicked.connect(lambda: self.ver_historial.emit(self.proceso))
        fila_h = QHBoxLayout()
        fila_h.addStretch(1)
        fila_h.addWidget(btn_hist)
        self.recent_card.layout_v.addLayout(fila_h)
        self.layout_contenido.addWidget(self.recent_card)
        self.layout_contenido.addStretch(1)

        self._recientes: list[dict] = []

    # ------------------------------------------------------------------ hooks
    def construir_formulario(self, form: QFormLayout) -> None:  # pragma: no cover - lo implementan las hijas
        raise NotImplementedError

    def preparar(self) -> tuple:
        """Devuelve (fn(log), entradas) o lanza excepción para avisar al usuario."""
        raise NotImplementedError

    def al_cambiar_informe(self) -> None:
        pass

    def _al_finalizar(self, resultado: dict) -> None:
        pass

    def _al_fallar(self, mensaje: str, tb: str) -> None:
        pass

    # ------------------------------------------------------------------ informe activo
    def set_informe(self, informe: dict | None) -> None:
        self.informe = informe
        self.ctx = informes.contexto(informe) if informe else None
        if informe:
            self.lbl_informe.setText(f"📁  Informe: {informe['nombre']}  ·  {informe['fecha_reporte']}")
            self.lbl_informe.setVisible(True)
        else:
            self.lbl_informe.setVisible(False)
        self.al_cambiar_informe()
        self.refrescar_recientes()

    def _informe_id(self) -> int | None:
        return self.informe["id"] if self.informe else None

    def _registrar_salidas(self, salidas: list[str], proceso: str | None = None, categoria: str = "salida") -> None:
        if not self.informe:
            return
        for salida in salidas:
            informes.registrar_archivo(self.informe["id"], proceso or self.proceso, salida, categoria)

    # ------------------------------------------------------------------ ejecución
    def ejecutar(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        try:
            fn, entradas = self.preparar()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Revisa los datos", str(exc))
            return
        self._lanzar(fn, entradas)

    def _lanzar(self, fn, entradas: list[str]) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._entradas = [str(e) for e in (entradas or []) if e]
        self._log_lineas = []
        self.console.clear()
        self.status.setVisible(False)
        self.output_card.setVisible(False)
        self.btn_ejecutar.setEnabled(False)
        self.btn_ejecutar.setText("Ejecutando…")
        self._inicio = time.perf_counter()

        worker = Worker(fn, self)
        worker.log_signal.connect(self._on_log)
        worker.done.connect(self._on_done)
        worker.failed.connect(self._on_failed)
        self._worker = worker
        worker.start()

    def _on_log(self, texto: str) -> None:
        self._log_lineas.append(texto)
        self.console.agregar(texto)

    def _texto_log(self) -> str:
        return "\n".join(self._log_lineas)

    def _on_done(self, resultado: dict) -> None:
        duracion = time.perf_counter() - self._inicio
        salidas = resultado.get("salidas", [])
        resumen = resultado.get("resumen", "")
        history.agregar_entrada(
            self.proceso,
            "ok",
            self.usuario.get("usuario"),
            self._entradas,
            salidas,
            resumen,
            self._texto_log(),
            duracion,
            resultado.get("extra") or {},
            informe_id=self._informe_id(),
        )
        self._registrar_salidas(salidas)
        self._restaurar_boton()
        self.mostrar_status(f"✓ Completado en {duracion:.2f} s — {resumen}", "ok")
        self.output_list.set_salidas(salidas)
        self.output_card.setVisible(bool(salidas))
        self.refrescar_recientes()
        self._al_finalizar(resultado)

    def _on_failed(self, mensaje: str, tb: str) -> None:
        duracion = time.perf_counter() - self._inicio
        self.console.agregar("\n" + tb)
        history.agregar_entrada(
            self.proceso,
            "error",
            self.usuario.get("usuario"),
            self._entradas,
            [],
            mensaje,
            self._texto_log() + "\n" + tb,
            duracion,
            {"error": mensaje},
            informe_id=self._informe_id(),
        )
        self._restaurar_boton()
        self.mostrar_status(f"✗ Error: {mensaje}", "error")
        self.refrescar_recientes()
        self._al_fallar(mensaje, tb)
        QMessageBox.critical(self, "Error en la ejecución", mensaje)

    def _restaurar_boton(self) -> None:
        self.btn_ejecutar.setEnabled(True)
        self.btn_ejecutar.setText(f"{self.icono}  Ejecutar")

    def mostrar_status(self, texto: str, estado: str) -> None:
        self.status.setProperty("estado", estado)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(texto)
        self.status.setVisible(True)

    # ------------------------------------------------------------------ historial reciente
    def refrescar_recientes(self) -> None:
        if self.usa_informe and not self.informe:
            self._recientes = []
        else:
            self._recientes = history.ultimas(self.proceso, 3, informe_id=self._informe_id())
        tabla = self.recent_table
        tabla.clearSpans()
        tabla.setRowCount(len(self._recientes))
        for i, e in enumerate(self._recientes):
            fecha = str(e.get("fecha", "")).replace("T", " ")[:16]
            estado = "✓ OK" if e.get("estado") == "ok" else "✗ Error"
            valores = [fecha, estado, e.get("resumen", ""), e.get("usuario", "")]
            for j, v in enumerate(valores):
                item = QTableWidgetItem(str(v))
                if j == 1:
                    item.setForeground(QColor("#047857") if e.get("estado") == "ok" else QColor("#b91c1c"))
                tabla.setItem(i, j, item)
        if not self._recientes:
            tabla.setRowCount(1)
            item = QTableWidgetItem("Aún no hay ejecuciones registradas para este proceso.")
            item.setForeground(QColor("#94a3b8"))
            tabla.setItem(0, 0, item)
            tabla.setSpan(0, 0, 1, 4)

    def _abrir_reciente(self, index) -> None:
        fila = index.row()
        if fila < 0 or fila >= len(self._recientes):
            return
        salidas = self._recientes[fila].get("salidas") or []
        if salidas:
            abrir_carpeta(salidas[0])

    def refresh(self) -> None:
        self.refrescar_recientes()

    def tiene_tarea(self) -> bool:
        return self._worker is not None and self._worker.isRunning()
