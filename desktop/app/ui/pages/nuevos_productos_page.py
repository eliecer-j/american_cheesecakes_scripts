"""Página: Nuevos productos (están en el merge pero no en el Excel base)."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core import auto, history, informes, paths
from ...core import nuevos_productos as np
from ...core.excel_base import operaciones, servicio
from ..widgets import Card, FilePicker, LogConsole, OutputList, Worker
from .base_page import configurar_tabla


class NuevosProductosPage(QWidget):
    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.informe: dict | None = None
        self.ctx: informes.ReportContext | None = None
        self.model: dict = {}
        self.candidatos: list[dict] = []
        self.secciones: list[dict] = []
        self._actual: dict | None = None
        self._worker: Worker | None = None
        self._inicio = 0.0
        self._log_lineas: list[str] = []
        self._contexto_historial: dict = {}
        self._construir()
        self.refresh()

    # ------------------------------------------------------------------ construcción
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

        titulo = QLabel("Nuevos productos")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel(
            "Detecta los productos que existen en el merge (resultado.csv) pero todavía no tienen fila en el "
            "Excel base. Al agregarlos se insertan en la sección elegida, se guarda su equivalencia en el JSON "
            "y se regenera el Excel base (con respaldo previo). Aquí también puedes agregar una sección nueva "
            "al Excel base. Los cambios actualizan el catálogo maestro."
        )
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self.lbl_informe = QLabel("")
        self.lbl_informe.setObjectName("reportBadge")
        self.lbl_informe.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_informe.setVisible(False)
        lay.addWidget(self.lbl_informe, 0, Qt.AlignLeft)

        # fuentes
        card_fuentes = Card("Fuentes de datos")
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        lbl1 = QLabel("Resultado del merge")
        lbl1.setObjectName("fieldLabel")
        self.picker_resultado = FilePicker(
            paths.resultado_file(), filtro="Archivos CSV (*.csv);;Todos los archivos (*)"
        )
        form.addRow(lbl1, self.picker_resultado)
        lbl2 = QLabel("Mapeo de productos (JSON)")
        lbl2.setObjectName("fieldLabel")
        self.picker_json = FilePicker(
            paths.json_productos(), filtro="Archivos JSON (*.json);;Todos los archivos (*)"
        )
        form.addRow(lbl2, self.picker_json)
        card_fuentes.layout_v.addLayout(form)
        fila_det = QHBoxLayout()
        self.lbl_conteo = QLabel("")
        self.lbl_conteo.setObjectName("hint")
        self.lbl_conteo.setWordWrap(True)
        self.lbl_conteo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_conteo.setMinimumWidth(0)
        self.btn_detectar = QPushButton("🔍  Detectar nuevamente")
        self.btn_detectar.setProperty("variant", "secondary")
        self.btn_detectar.clicked.connect(self.refresh)
        fila_det.addWidget(self.lbl_conteo, 1)
        fila_det.addWidget(self.btn_detectar)
        card_fuentes.layout_v.addLayout(fila_det)
        lay.addWidget(card_fuentes)

        self.status = QLabel("")
        self.status.setObjectName("statusBanner")
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setMinimumWidth(0)
        self.status.setVisible(False)
        lay.addWidget(self.status)

        # split principal
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)

        # --- izquierda: candidatos
        card_cand = Card(f"Productos candidatos")
        self.tabla = QTableWidget()
        configurar_tabla(self.tabla, ["Producto en el merge", "Ventas", "Stock", "Valor", "En JSON"], stretch_col=0)
        self.tabla.setMinimumHeight(300)
        self.tabla.setMinimumWidth(0)
        self.tabla.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabla.itemSelectionChanged.connect(self._on_seleccion)
        card_cand.layout_v.addWidget(self.tabla)
        hint = QLabel("Selecciona un producto de la lista para configurar cómo se agregará al Excel base.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint.setMinimumWidth(0)
        card_cand.layout_v.addWidget(hint)
        split.addWidget(card_cand)

        # --- derecha: editor
        panel = QWidget()
        panel_lay = QVBoxLayout(panel)
        panel_lay.setContentsMargins(0, 0, 0, 0)
        panel_lay.setSpacing(12)

        card_edit = Card("Agregar al Excel base")
        self.lbl_preview = QLabel("Selecciona un candidato.")
        self.lbl_preview.setObjectName("hint")
        self.lbl_preview.setWordWrap(True)
        self.lbl_preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_preview.setMinimumWidth(0)
        card_edit.layout_v.addWidget(self.lbl_preview)

        form2 = QFormLayout()
        form2.setHorizontalSpacing(14)
        form2.setVerticalSpacing(10)
        lbl_n = QLabel("Nombre en Excel")
        lbl_n.setObjectName("fieldLabel")
        self.input_nombre = QLineEdit()
        self.input_nombre.setPlaceholderText("Nombre que aparecerá en la columna B del Excel")
        form2.addRow(lbl_n, self.input_nombre)

        lbl_s = QLabel("Sección del Excel")
        lbl_s.setObjectName("fieldLabel")
        self.combo_seccion = QComboBox()
        self.combo_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_seccion.setMinimumContentsLength(16)
        self.combo_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.combo_seccion.currentIndexChanged.connect(self._on_seccion)
        form2.addRow(lbl_s, self.combo_seccion)

        lbl_d = QLabel("Insertar después de")
        lbl_d.setObjectName("fieldLabel")
        self.combo_despues = QComboBox()
        self.combo_despues.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_despues.setMinimumContentsLength(16)
        self.combo_despues.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form2.addRow(lbl_d, self.combo_despues)
        card_edit.layout_v.addLayout(form2)

        self.chk_json = QCheckBox("Guardar equivalencia en el mapeo JSON")
        self.chk_json.setToolTip("Escribe el par nombre Excel → nombre merge en data/json/gemini-code.json")
        self.chk_json.setChecked(True)
        card_edit.layout_v.addWidget(self.chk_json)

        self.btn_agregar = QPushButton("➕  Agregar al Excel base")
        self.btn_agregar.setMinimumHeight(38)
        self.btn_agregar.clicked.connect(self._agregar)
        card_edit.layout_v.addWidget(self.btn_agregar)

        self.btn_informe = QPushButton("📊  Generar informe ahora")
        self.btn_informe.setProperty("variant", "secondary")
        self.btn_informe.setMinimumHeight(38)
        self.btn_informe.setVisible(False)
        self.btn_informe.clicked.connect(self._generar_informe)
        card_edit.layout_v.addWidget(self.btn_informe)
        panel_lay.addWidget(card_edit)

        card_log = Card("Registro")
        self.console = LogConsole()
        self.console.setMinimumHeight(130)
        self.console.setMaximumHeight(200)
        card_log.layout_v.addWidget(self.console)
        self.outputs = OutputList()
        card_log.layout_v.addWidget(self.outputs)
        panel_lay.addWidget(card_log)
        panel_lay.addStretch(1)
        panel.setMinimumWidth(420)
        split.addWidget(panel)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay.addWidget(split)

        # --- agregar sección nueva al Excel base
        card_sec = Card("Agregar sección nueva al Excel base")
        form_sec = QFormLayout()
        form_sec.setHorizontalSpacing(16)
        form_sec.setVerticalSpacing(10)
        lbl_s1 = QLabel("Nombre de la sección")
        lbl_s1.setObjectName("fieldLabel")
        self.input_seccion_nueva = QLineEdit()
        self.input_seccion_nueva.setPlaceholderText("Ej. TEMPORADA, POSTRES NUEVOS…")
        self.input_seccion_nueva.setMinimumWidth(80)
        self.input_seccion_nueva.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_sec.addRow(lbl_s1, self.input_seccion_nueva)
        lbl_s3 = QLabel("Estilo (plantilla)")
        lbl_s3.setObjectName("fieldLabel")
        self.combo_plantilla_seccion = QComboBox()
        self.combo_plantilla_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_plantilla_seccion.setMinimumContentsLength(16)
        self.combo_plantilla_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_sec.addRow(lbl_s3, self.combo_plantilla_seccion)
        lbl_s4 = QLabel("Insertar después de")
        lbl_s4.setObjectName("fieldLabel")
        self.combo_despues_seccion = QComboBox()
        self.combo_despues_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_despues_seccion.setMinimumContentsLength(16)
        self.combo_despues_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_sec.addRow(lbl_s4, self.combo_despues_seccion)
        card_sec.layout_v.addLayout(form_sec)
        hint_sec = QLabel(
            "Clona el encabezado de la sección de estilo y crea la sección vacía; después puedes agregarle "
            "productos con «Agregar al Excel base» o desde Base Excel. También puedes agregar o eliminar "
            "secciones desde Herramientas → Base Excel."
        )
        hint_sec.setObjectName("hint")
        hint_sec.setWordWrap(True)
        hint_sec.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint_sec.setMinimumWidth(0)
        card_sec.layout_v.addWidget(hint_sec)
        self.btn_agregar_seccion = QPushButton("➕  Agregar sección al Excel base")
        self.btn_agregar_seccion.setMinimumHeight(38)
        self.btn_agregar_seccion.clicked.connect(self._agregar_seccion)
        card_sec.layout_v.addWidget(self.btn_agregar_seccion)
        lay.addWidget(card_sec)
        lay.addStretch(1)

    # ------------------------------------------------------------------ informe activo
    def set_informe(self, informe: dict | None) -> None:
        self.informe = informe
        self.ctx = informes.contexto(informe) if informe else None
        if informe:
            self.lbl_informe.setText(f"📁  Informe: {informe['nombre']}  ·  {informe['fecha_reporte']}")
            self.lbl_informe.setVisible(True)
            self.picker_resultado.set_ruta(self.ctx.resultado_file)
            self.picker_json.set_ruta(paths.json_productos())
        else:
            self.lbl_informe.setVisible(False)
        self.refresh()

    def _informe_id(self) -> int | None:
        return self.informe["id"] if self.informe else None

    def _registrar_salidas(self, salidas: list[str], proceso: str) -> None:
        if not self.informe:
            return
        for salida in salidas:
            informes.registrar_archivo(self.informe["id"], proceso, salida, "salida")

    # ------------------------------------------------------------------ datos
    def _rutas(self) -> tuple[Path, Path]:
        return Path(self.picker_resultado.texto()), Path(self.picker_json.texto())

    def refresh(self) -> None:
        if self._ocupado():
            return
        if not self.informe:
            self.candidatos = []
            self.secciones = []
            self._poblar_tabla()
            self._poblar_secciones()
            self.lbl_conteo.setText("Abre o crea un informe para detectar productos nuevos.")
            self._limpiar_editor()
            return
        try:
            self.model = servicio.cargar_modelo()
        except Exception as exc:  # noqa: BLE001
            self.model = {}
            self.secciones = []
            self.candidatos = []
            self._poblar_tabla()
            self._poblar_secciones()
            self._limpiar_editor()
            self._mostrar_status(f"✗ {exc}", "error")
            return
        self.secciones = self._secciones_editables(self.model)
        self._poblar_secciones()
        try:
            resultado, json_file = self._rutas()
            if not resultado.exists():
                raise FileNotFoundError(f"No existe resultado.csv: {resultado}")
            if not json_file.exists():
                raise FileNotFoundError(f"No existe el mapeo JSON: {json_file}")
            self.candidatos = np.detectar_candidatos(self.model, resultado, json_file)
        except Exception as exc:  # noqa: BLE001
            self.candidatos = []
            self._poblar_tabla()
            self._limpiar_editor()
            self._mostrar_status(f"✗ {exc}", "error")
            return
        self.status.setVisible(False)
        self._poblar_tabla()
        n = len(self.candidatos)
        self.lbl_conteo.setText(
            f"{n} producto(s) del merge no están en el Excel base." if n else "✓ Todos los productos del merge ya están en el Excel base."
        )
        if n:
            self.tabla.selectRow(0)
            self._on_seleccion()
        else:
            self._limpiar_editor()

    def _poblar_tabla(self) -> None:
        self.tabla.clearSpans()
        self.tabla.blockSignals(True)
        self.tabla.setRowCount(max(1, len(self.candidatos)))
        if not self.candidatos:
            self.tabla.setRowCount(1)
            item = QTableWidgetItem("No hay productos pendientes por agregar.")
            item.setForeground(QColor("#64748b"))
            self.tabla.setItem(0, 0, item)
            self.tabla.setSpan(0, 0, 1, 5)
        else:
            for i, c in enumerate(self.candidatos):
                vals = [
                    c["nombre_merge"],
                    str(c["total_ventas"]),
                    str(c["total_stock"]),
                    f"{c['valor'] or 0:,}".replace(",", "."),
                    "Sí" if c["en_json"] else "No",
                ]
                for j, v in enumerate(vals):
                    item = QTableWidgetItem(v)
                    if j in (1, 2, 3):
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.tabla.setItem(i, j, item)
        self.tabla.blockSignals(False)
        self._actual = None

    @staticmethod
    def _secciones_editables(model: dict) -> list[dict]:
        todas = operaciones.obtener_secciones(model)
        # incluir secciones vacías (recién creadas) menos la sección final de totales
        return [
            s
            for i, s in enumerate(todas)
            if s["productos"] or i < len(todas) - 1
        ]

    def _poblar_secciones(self) -> None:
        self.combo_seccion.blockSignals(True)
        self.combo_seccion.clear()
        for s in self.secciones:
            etiqueta = f"{s['nombre']}  ·  fila {s['fila_encabezado']}"
            self.combo_seccion.addItem(etiqueta, s["id"])
        self.combo_seccion.blockSignals(False)
        self._poblar_productos_seccion()

        con_productos = [s for s in self.secciones if s["productos"]]
        for combo in (self.combo_plantilla_seccion, self.combo_despues_seccion):
            combo.blockSignals(True)
            combo.clear()
            for s in con_productos:
                combo.addItem(f"{s['nombre']}  ·  fila {s['fila_encabezado']}", s["id"])
            combo.blockSignals(False)
        if self.combo_plantilla_seccion.count():
            idx = next(
                (i for i, s in enumerate(con_productos) if s["nombre"].strip().upper() == "PRODUCTOS DE SAL"),
                0,
            )
            self.combo_plantilla_seccion.setCurrentIndex(idx)
        if self.combo_despues_seccion.count():
            self.combo_despues_seccion.setCurrentIndex(self.combo_despues_seccion.count() - 1)
        self.btn_agregar_seccion.setEnabled(bool(self.informe) and not self._ocupado())

    def _seccion_por_id(self, sid) -> dict | None:
        for s in self.secciones:
            if s["id"] == sid:
                return s
        return None

    def _on_seccion(self) -> None:
        self._poblar_productos_seccion()

    def _poblar_productos_seccion(self) -> None:
        sid = self.combo_seccion.currentData()
        sec = self._seccion_por_id(sid)
        self.combo_despues.clear()
        if not sec:
            return
        if not sec["productos"]:
            self.combo_despues.addItem("— Sección vacía: se agregará como primer producto —", None)
            return
        for p in sec["productos"]:
            self.combo_despues.addItem(f"{p['nombre']}  (fila {p['fila']})", p["fila"])
        self.combo_despues.setCurrentIndex(self.combo_despues.count() - 1)

    def _seccion_sugerida(self, nombre_merge: str) -> int | None:
        upper = (nombre_merge or "").upper()
        for s in self.secciones:
            partes = [p for p in s["nombre"].upper().split() if len(p) >= 4]
            if s["nombre"].upper() in upper or any(p in upper for p in partes):
                return s["id"]
        return self.secciones[0]["id"] if self.secciones else None

    def _on_seleccion(self) -> None:
        fila = self.tabla.currentRow()
        if fila < 0 or fila >= len(self.candidatos):
            self._limpiar_editor()
            return
        c = self.candidatos[fila]
        self._actual = c
        ventas_txt = " · ".join(f"{k.capitalize()}: {v or 0}" for k, v in c["ventas"].items())
        self.lbl_preview.setText(
            f"<b>{c['nombre_merge']}</b><br>Ventas: {c['total_ventas']} · Stock: {c['total_stock']} · "
            f"Valor: {c['valor'] or 0}<br><span style='color:#64748b'>{ventas_txt}</span>"
        )
        self.input_nombre.setText(c["nombre_excel_sugerido"])
        self.chk_json.setChecked(True)
        sid = self._seccion_sugerida(c["nombre_merge"])
        if sid is not None:
            idx = self.combo_seccion.findData(sid)
            if idx >= 0:
                self.combo_seccion.blockSignals(True)
                self.combo_seccion.setCurrentIndex(idx)
                self.combo_seccion.blockSignals(False)
        self._poblar_productos_seccion()
        self.btn_agregar.setEnabled(True)

    def _limpiar_editor(self) -> None:
        self._actual = None
        self.lbl_preview.setText("Selecciona un candidato.")
        self.input_nombre.clear()
        self.btn_agregar.setEnabled(False)

    # ------------------------------------------------------------------ estado / hilo
    def _ocupado(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _mostrar_status(self, texto: str, estado: str) -> None:
        self.status.setProperty("estado", estado)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(texto)
        self.status.setVisible(True)

    def _set_ocupado(self, ocupado: bool) -> None:
        self.btn_agregar.setEnabled(not ocupado and self._actual is not None)
        self.btn_detectar.setEnabled(not ocupado)
        self.btn_informe.setEnabled(not ocupado)
        self.combo_seccion.setEnabled(not ocupado)
        self.combo_despues.setEnabled(not ocupado)
        self.input_nombre.setEnabled(not ocupado)
        self.chk_json.setEnabled(not ocupado)
        self.tabla.setEnabled(not ocupado)
        self.btn_agregar_seccion.setEnabled(not ocupado and bool(self.informe))
        self.input_seccion_nueva.setEnabled(not ocupado)
        self.combo_plantilla_seccion.setEnabled(not ocupado)
        self.combo_despues_seccion.setEnabled(not ocupado)

    def _lanzar(self, fn, proceso: str, entradas: list[str], resumen_extra: dict | None = None) -> None:
        self._log_lineas = []
        self.console.clear()
        self.outputs.set_salidas([])
        self._inicio = time.perf_counter()
        self._contexto_historial = {"proceso": proceso, "entradas": entradas, "extra": resumen_extra or {}}
        self._set_ocupado(True)
        worker = Worker(fn, self)
        worker.log_signal.connect(self._on_log)
        worker.done.connect(self._on_done)
        worker.failed.connect(self._on_failed)
        self._worker = worker
        worker.start()

    def _on_log(self, texto: str) -> None:
        self._log_lineas.append(texto)
        self.console.agregar(texto)

    def _on_done(self, resultado: dict) -> None:
        duracion = time.perf_counter() - self._inicio
        ctx = self._contexto_historial
        salidas = resultado.get("salidas", [])
        resumen = resultado.get("resumen", "")
        extra = dict(ctx.get("extra") or {})
        extra.update(resultado.get("extra") or {})
        history.agregar_entrada(
            ctx["proceso"],
            "ok",
            self.usuario.get("usuario"),
            ctx["entradas"],
            salidas,
            resumen,
            "\n".join(self._log_lineas),
            duracion,
            extra,
            informe_id=self._informe_id(),
        )
        self._registrar_salidas(salidas, ctx["proceso"])
        self._worker = None
        self._set_ocupado(False)
        self.outputs.set_salidas(salidas)
        self._mostrar_status(f"✓ {resumen} ({duracion:.2f} s)", "ok")
        if ctx["proceso"] == "nuevos_productos":
            self.btn_informe.setVisible(True)
        # recargar modelo y candidatos desde disco
        self._recargar_candidatos_sin_worker()

    def _on_failed(self, mensaje: str, tb: str) -> None:
        duracion = time.perf_counter() - self._inicio
        ctx = self._contexto_historial
        self.console.agregar("\n" + tb)
        history.agregar_entrada(
            ctx["proceso"],
            "error",
            self.usuario.get("usuario"),
            ctx["entradas"],
            [],
            mensaje,
            "\n".join(self._log_lineas) + "\n" + tb,
            duracion,
            {"error": mensaje},
            informe_id=self._informe_id(),
        )
        self._worker = None
        self._set_ocupado(False)
        self._mostrar_status(f"✗ Error: {mensaje}", "error")
        self._recargar_candidatos_sin_worker()
        QMessageBox.critical(self, "Error", mensaje)

    def _recargar_candidatos_sin_worker(self) -> None:
        # evita el guard de _ocupado() porque ya limpiamos self._worker
        if not self.informe:
            self.secciones = []
            self._poblar_tabla()
            self._poblar_secciones()
            self._limpiar_editor()
            return
        try:
            self.model = servicio.cargar_modelo()
        except Exception:  # noqa: BLE001
            self.model = {}
        self.secciones = self._secciones_editables(self.model)
        self._poblar_secciones()
        try:
            resultado, json_file = self._rutas()
            self.candidatos = np.detectar_candidatos(self.model, resultado, json_file)
        except Exception:  # noqa: BLE001
            self.candidatos = []
        self._poblar_tabla()
        n = len(self.candidatos)
        if n:
            self.lbl_conteo.setText(f"{n} producto(s) del merge no están en el Excel base.")
            self.tabla.selectRow(0)
            self._on_seleccion()
        else:
            self.lbl_conteo.setText(
                "✓ Todos los productos del merge ya están en el Excel base." if self.informe else ""
            )
            self._limpiar_editor()

    # ------------------------------------------------------------------ acciones
    def _agregar(self) -> None:
        if self._ocupado():
            return
        if not self.informe:
            QMessageBox.information(self, "Sin informe", "Primero abre o crea un informe.")
            return
        if self._actual is None:
            QMessageBox.information(self, "Selecciona un producto", "Elige un producto de la lista de candidatos.")
            return
        nombre = self.input_nombre.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Nombre requerido", "Escribe el nombre que tendrá el producto en el Excel.")
            return
        seccion_id = self.combo_seccion.currentData()
        seccion = self._seccion_por_id(seccion_id)
        if not seccion:
            QMessageBox.warning(self, "Ubicación requerida", "Selecciona la sección donde insertar el producto.")
            return
        es_vacia = not seccion["productos"]
        despues = self.combo_despues.currentData()
        if not es_vacia and despues is None:
            QMessageBox.warning(self, "Ubicación requerida", "Selecciona el producto después del cual insertarlo.")
            return
        resultado, json_file = self._rutas()
        cand = dict(self._actual)
        seleccion = {
            "nombre_merge": cand["nombre_merge"],
            "nombre_excel": nombre,
            "despues_de_fila": None if es_vacia else int(despues),
            "seccion_id": seccion_id if es_vacia else None,
            "guardar_json": self.chk_json.isChecked(),
        }

        def tarea(log):
            log(f"Agregando '{nombre}' al Excel base…")
            res = np.agregar_seleccionados(self.model, [seleccion], json_file)
            ag = res["agregados"][0]
            log(f"Producto insertado en la fila {ag['fila']}.")
            if res["json_actualizado"]:
                log("Mapeo JSON actualizado.")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(self.model, log=log)
            salidas = [regen["salidas"][0]]
            if res["json_actualizado"]:
                salidas.append(str(json_file))
            return {
                "salidas": salidas,
                "resumen": f"'{nombre}' agregado al Excel base",
                "extra": {
                    "respaldo": regen.get("respaldo"),
                    "json_actualizado": res["json_actualizado"],
                    "nombre_excel": nombre,
                    "nombre_merge": cand["nombre_merge"],
                    "fila_nueva": ag["fila"],
                },
            }

        self._lanzar(tarea, "nuevos_productos", [str(resultado), str(json_file)])

    def _agregar_seccion(self) -> None:
        if self._ocupado():
            return
        if not self.informe:
            QMessageBox.information(self, "Sin informe", "Primero abre o crea un informe.")
            return
        nombre_seccion = self.input_seccion_nueva.text().strip()
        if not nombre_seccion:
            QMessageBox.warning(self, "Nombre requerido", "Escribe el nombre de la nueva sección.")
            return
        plantilla_id = self.combo_plantilla_seccion.currentData()
        despues_id = self.combo_despues_seccion.currentData()
        if plantilla_id is None or despues_id is None:
            QMessageBox.warning(self, "Ubicación requerida", "Selecciona el estilo y la sección de referencia.")
            return

        def tarea(log):
            log(f"Agregando sección '{nombre_seccion}' al Excel base…")
            res = operaciones.agregar_seccion(
                self.model,
                nombre_seccion,
                None,
                despues_de_seccion_id=despues_id,
                plantilla_seccion_id=plantilla_id,
            )
            log(f"Sección agregada (encabezado fila {res['fila_encabezado']}).")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(self.model, log=log)
            return {
                "salidas": [regen["salidas"][0]],
                "resumen": f"Sección '{nombre_seccion}' agregada al Excel base",
                "extra": {
                    "respaldo": regen.get("respaldo"),
                    "seccion": nombre_seccion,
                },
            }

        self._lanzar(tarea, "nuevos_productos", [str(paths.plantilla_excel())])
        self.input_seccion_nueva.clear()

    def _generar_informe(self) -> None:
        if self._ocupado():
            return
        if not self.ctx:
            return
        modelo = paths.plantilla_excel()
        resultado = self.ctx.resultado_file
        mapeo = paths.json_productos()
        salida = self.ctx.informes_dir

        def tarea(log):
            return auto.run_auto(modelo, resultado, mapeo, salida, log)

        self._lanzar(tarea, "auto", [str(modelo), str(resultado), str(mapeo)])

    def tiene_tarea(self) -> bool:
        return self._ocupado()

    def refresh_externo(self) -> None:
        self.refresh()
