"""Página: Base Excel (modelo editable desde la app y regeneración del .xlsx)."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core import history, informes, paths
from ...core import nuevos_productos as np
from ...core.excel_base import operaciones, servicio
from ..widgets import Card, LogConsole, OutputList, Worker

ROL_DATOS = Qt.UserRole


class BaseExcelPage(QWidget):
    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.informe: dict | None = None
        self.model: dict = {}
        self.secciones: list[dict] = []
        self.todas_secciones: list[dict] = []
        self._seleccion: dict | None = None
        self._seleccion_seccion: dict | None = None
        self._worker: Worker | None = None
        self._inicio = 0.0
        self._log_lineas: list[str] = []
        self._contexto: dict = {}
        self._reseleccionar: str | None = None
        self._construir()
        self._recargar()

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

        titulo = QLabel("Base Excel")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel(
            "El Excel base (catálogo maestro) se genera desde la plantilla editable (data/plantilla/base_0.json). "
            "Aquí puedes renombrar, agregar o eliminar productos y secciones, y regenerar el archivo conservando "
            "el formato, las fórmulas y los estilos originales. Los cambios aplican a este y a los futuros informes."
        )
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self.lbl_informe = QLabel("")
        self.lbl_informe.setObjectName("reportBadge")
        self.lbl_informe.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_informe.setVisible(False)
        lay.addWidget(self.lbl_informe, 0, Qt.AlignLeft)

        self.aviso_externo = QLabel(
            "⚠ Se detectaron cambios en base_0.xlsx hechos fuera de la app. "
            "Pulsa «Importar cambios detectados» para actualizar la plantilla (se guardarán respaldos)."
        )
        self.aviso_externo.setObjectName("statusBanner")
        self.aviso_externo.setProperty("estado", "warn")
        self.aviso_externo.setWordWrap(True)
        self.aviso_externo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.aviso_externo.setMinimumWidth(0)
        self.aviso_externo.setVisible(False)
        lay.addWidget(self.aviso_externo)

        # resumen
        card_res = Card("Resumen")
        fila = QHBoxLayout()
        self.lbl_resumen = QLabel("")
        self.lbl_resumen.setWordWrap(True)
        self.lbl_resumen.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_resumen.setMinimumWidth(0)
        self.lbl_resumen.setTextFormat(Qt.RichText)
        botones_res = QVBoxLayout()
        botones_res.setSpacing(8)
        self.btn_importar = QPushButton("📥  Importar cambios desde Excel base")
        self.btn_importar.setProperty("variant", "secondary")
        self.btn_importar.setToolTip(
            "Reemplaza la plantilla de la app con el contenido de base_0.xlsx editado (con respaldo previo)"
        )
        self.btn_importar.clicked.connect(self._importar_excel)
        self.btn_regenerar = QPushButton("🔄  Reconstruir Excel base")
        self.btn_regenerar.setProperty("variant", "secondary")
        self.btn_regenerar.setToolTip("Genera base_0.xlsx desde la plantilla actual (con respaldo)")
        self.btn_regenerar.clicked.connect(self._regenerar)
        self.btn_regenerar.setVisible(False)
        botones_res.addWidget(self.btn_importar)
        botones_res.addWidget(self.btn_regenerar)
        fila.addWidget(self.lbl_resumen, 1)
        fila.addLayout(botones_res)
        card_res.layout_v.addLayout(fila)
        aviso = QLabel(
            "Cada cambio dentro de la app (agregar, renombrar o eliminar) guarda la plantilla, crea un "
            "respaldo en data/base/backups y regenera automáticamente data/base/base_0.xlsx. "
            "Si editas el Excel base por fuera, usa «Importar cambios»."
        )
        aviso.setObjectName("hint")
        aviso.setWordWrap(True)
        aviso.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        aviso.setMinimumWidth(0)
        card_res.layout_v.addWidget(aviso)
        lay.addWidget(card_res)

        self.status = QLabel("")
        self.status.setObjectName("statusBanner")
        self.status.setWordWrap(True)
        self.status.setVisible(False)
        lay.addWidget(self.status)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)

        # --- árbol
        card_tree = Card("Estructura de la hoja base_0_navidad")
        titulo_arbol = card_tree.layout_v.itemAt(0).widget()
        titulo_arbol.setWordWrap(True)
        titulo_arbol.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        titulo_arbol.setMinimumWidth(0)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar producto o sección…")
        self.buscar.textChanged.connect(self._filtrar_arbol)
        card_tree.layout_v.addWidget(self.buscar)
        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels(["Producto / sección", "Fila"])
        self.arbol.setAlternatingRowColors(True)
        self.arbol.setMinimumHeight(360)
        self.arbol.setMinimumWidth(0)
        self.arbol.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.arbol.setColumnWidth(0, 330)
        self.arbol.itemSelectionChanged.connect(self._on_seleccion)
        card_tree.layout_v.addWidget(self.arbol)
        fila_hint = QHBoxLayout()
        fila_hint.setSpacing(8)
        hint = QLabel("Selecciona un producto para editarlo o una sección para eliminarla.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint.setMinimumWidth(0)
        self.btn_eliminar_seccion = QPushButton("🗑  Eliminar sección")
        self.btn_eliminar_seccion.setProperty("variant", "danger")
        self.btn_eliminar_seccion.setEnabled(False)
        self.btn_eliminar_seccion.setToolTip(
            "Elimina la sección seleccionada: encabezado, productos y subtotales"
        )
        self.btn_eliminar_seccion.clicked.connect(self._eliminar_seccion)
        fila_hint.addWidget(hint, 1)
        fila_hint.addWidget(self.btn_eliminar_seccion)
        card_tree.layout_v.addLayout(fila_hint)
        split.addWidget(card_tree)

        # --- panel derecho
        panel = QWidget()
        panel_lay = QVBoxLayout(panel)
        panel_lay.setContentsMargins(0, 0, 0, 0)
        panel_lay.setSpacing(12)

        card_edit = Card("Producto seleccionado")
        self.lbl_sel = QLabel("Ningún producto seleccionado.")
        self.lbl_sel.setObjectName("hint")
        self.lbl_sel.setWordWrap(True)
        self.lbl_sel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_sel.setMinimumWidth(0)
        card_edit.layout_v.addWidget(self.lbl_sel)
        lbl_n = QLabel("Nombre en el Excel")
        lbl_n.setObjectName("fieldLabel")
        card_edit.layout_v.addWidget(lbl_n)
        self.input_nombre = QLineEdit()
        self.input_nombre.setPlaceholderText("Nombre del producto en la columna B")
        card_edit.layout_v.addWidget(self.input_nombre)
        fila_btns = QHBoxLayout()
        self.btn_renombrar = QPushButton("✏  Renombrar")
        self.btn_renombrar.setEnabled(False)
        self.btn_renombrar.clicked.connect(self._renombrar)
        self.btn_eliminar = QPushButton("🗑  Eliminar")
        self.btn_eliminar.setProperty("variant", "danger")
        self.btn_eliminar.setEnabled(False)
        self.btn_eliminar.clicked.connect(self._eliminar)
        fila_btns.addWidget(self.btn_renombrar)
        fila_btns.addWidget(self.btn_eliminar)
        fila_btns.addStretch(1)
        card_edit.layout_v.addLayout(fila_btns)
        panel_lay.addWidget(card_edit)

        card_add = Card("Agregar producto manual")
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        lbl1 = QLabel("Nombre nuevo")
        lbl1.setObjectName("fieldLabel")
        self.input_nuevo = QLineEdit()
        self.input_nuevo.setPlaceholderText("Nombre que aparecerá en la columna B")
        form.addRow(lbl1, self.input_nuevo)
        lbl2 = QLabel("Sección")
        lbl2.setObjectName("fieldLabel")
        self.combo_seccion = QComboBox()
        self.combo_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_seccion.setMinimumContentsLength(16)
        self.combo_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.combo_seccion.currentIndexChanged.connect(self._poblar_productos_seccion)
        form.addRow(lbl2, self.combo_seccion)
        lbl3 = QLabel("Insertar después de")
        lbl3.setObjectName("fieldLabel")
        self.combo_despues = QComboBox()
        self.combo_despues.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_despues.setMinimumContentsLength(16)
        self.combo_despues.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form.addRow(lbl3, self.combo_despues)
        card_add.layout_v.addLayout(form)
        self.btn_agregar = QPushButton("➕  Agregar producto")
        self.btn_agregar.setMinimumHeight(36)
        self.btn_agregar.clicked.connect(self._agregar)
        card_add.layout_v.addWidget(self.btn_agregar)
        panel_lay.addWidget(card_add)

        card_sec = Card("Agregar sección nueva")
        form_sec = QFormLayout()
        form_sec.setHorizontalSpacing(14)
        form_sec.setVerticalSpacing(10)
        lbl_s1 = QLabel("Nombre de la sección")
        lbl_s1.setObjectName("fieldLabel")
        self.input_seccion_nueva = QLineEdit()
        self.input_seccion_nueva.setPlaceholderText("Ej. TEMPORADA, POSTRES NUEVOS…")
        self.input_seccion_nueva.setMinimumWidth(80)
        self.input_seccion_nueva.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_sec.addRow(lbl_s1, self.input_seccion_nueva)
        lbl_s2 = QLabel("Estilo (plantilla)")
        lbl_s2.setObjectName("fieldLabel")
        self.combo_plantilla_seccion = QComboBox()
        self.combo_plantilla_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_plantilla_seccion.setMinimumContentsLength(14)
        self.combo_plantilla_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_sec.addRow(lbl_s2, self.combo_plantilla_seccion)
        lbl_s3 = QLabel("Insertar después de")
        lbl_s3.setObjectName("fieldLabel")
        self.combo_despues_seccion = QComboBox()
        self.combo_despues_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_despues_seccion.setMinimumContentsLength(14)
        self.combo_despues_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form_sec.addRow(lbl_s3, self.combo_despues_seccion)
        card_sec.layout_v.addLayout(form_sec)
        hint_sec = QLabel(
            "Clona el encabezado de la sección de estilo y crea la sección vacía; luego agrégale productos "
            "con «Agregar producto manual»."
        )
        hint_sec.setObjectName("hint")
        hint_sec.setWordWrap(True)
        hint_sec.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint_sec.setMinimumWidth(0)
        card_sec.layout_v.addWidget(hint_sec)
        self.btn_agregar_seccion = QPushButton("➕  Agregar sección al Excel base")
        self.btn_agregar_seccion.setMinimumHeight(36)
        self.btn_agregar_seccion.clicked.connect(self._agregar_seccion)
        card_sec.layout_v.addWidget(self.btn_agregar_seccion)
        panel_lay.addWidget(card_sec)

        card_log = Card("Registro")
        self.console = LogConsole()
        self.console.setMinimumHeight(120)
        self.console.setMaximumHeight(180)
        card_log.layout_v.addWidget(self.console)
        self.outputs = OutputList()
        card_log.layout_v.addWidget(self.outputs)
        panel_lay.addWidget(card_log)
        panel_lay.addStretch(1)
        panel.setMinimumWidth(360)
        split.addWidget(panel)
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

    def _informe_id(self) -> int | None:
        return self.informe["id"] if self.informe else None

    def _registrar_salidas(
        self,
        salidas: list[str],
        respaldo: str | None = None,
        respaldos_extra: list[str] | None = None,
    ) -> None:
        if not self.informe:
            return
        for salida in salidas:
            informes.registrar_archivo(self.informe["id"], "base_excel", salida, "salida")
        vistos: set[str] = set()
        for ruta in [respaldo, *(respaldos_extra or [])]:
            if ruta and ruta not in vistos:
                vistos.add(ruta)
                informes.registrar_archivo(self.informe["id"], "base_excel", ruta, "respaldo")

    # ------------------------------------------------------------------ carga / árbol
    def _recargar(self) -> None:
        self.model = servicio.cargar_modelo()
        todas = operaciones.obtener_secciones(self.model)
        self.todas_secciones = todas
        self.secciones = [s for i, s in enumerate(todas) if s["productos"] or i < len(todas) - 1]
        self._poblar_arbol()
        self._poblar_combos()
        total_prod = sum(len(s["productos"]) for s in self.secciones)
        hojas = ", ".join(h["nombre"] for h in self.model.get("hojas", []))
        agregados = len(self.model.get("meta", {}).get("productos_agregados", []))
        self.lbl_resumen.setText(
            f"<b>{len(self.secciones)}</b> secciones · <b>{total_prod}</b> productos"
            + (f" · <b>{agregados}</b> agregados desde la app" if agregados else "")
            + f" · Hojas: {hojas}<br>"
            + f"<span style='color:#64748b'>Plantilla: {paths.plantilla_excel()}</span><br>"
            + f"<span style='color:#64748b'>Excel base generado: {paths.base_excel()}</span>"
        )
        if self._reseleccionar:
            self._seleccionar_por_nombre(self._reseleccionar)
            self._reseleccionar = None
        self._on_seleccion()
        self._actualizar_aviso_externo()

    def _actualizar_aviso_externo(self) -> None:
        excel = paths.base_excel()
        faltante = not excel.exists()
        externo = False
        pendiente = False
        if not faltante:
            try:
                externo = servicio.excel_modificado_externamente()
                if not externo:
                    pendiente = servicio.plantilla_pendiente_de_regenerar()
            except Exception:  # noqa: BLE001
                externo = False
                pendiente = False
        ocupado = self._ocupado()

        if faltante:
            self.aviso_externo.setText(
                "⚠ No existe el Excel base (data/base/base_0.xlsx). "
                "Puedes reconstruirlo desde la plantilla actual."
            )
            self.aviso_externo.setVisible(True)
            self.btn_regenerar.setText("🔄  Reconstruir Excel base")
            self.btn_regenerar.setToolTip("Genera base_0.xlsx desde la plantilla actual")
            self.btn_regenerar.setVisible(True)
            self.btn_regenerar.setEnabled(not ocupado)
            self.btn_importar.setText("📥  Importar cambios desde Excel base")
            self.btn_importar.setEnabled(False)
            return

        if externo:
            self.aviso_externo.setText(
                "⚠ Se detectaron cambios en base_0.xlsx hechos fuera de la app. "
                "Usa «Importar cambios detectados» para conservarlos o «Descartar y reconstruir» "
                "para volver a la plantilla actual (se guardarán respaldos)."
            )
            self.aviso_externo.setVisible(True)
            self.btn_regenerar.setText("🔄  Descartar y reconstruir")
            self.btn_regenerar.setToolTip(
                "Reemplaza base_0.xlsx con la plantilla actual. Los cambios externos quedan en respaldo."
            )
            self.btn_regenerar.setVisible(True)
            self.btn_regenerar.setEnabled(not ocupado)
            self.btn_importar.setText("📥  Importar cambios detectados")
            self.btn_importar.setEnabled(not ocupado)
            return

        if pendiente:
            self.aviso_externo.setText(
                "⚠ La plantilla cambió y el Excel base está desactualizado. "
                "Pulsa «Reconstruir Excel base» para regenerarlo."
            )
            self.aviso_externo.setVisible(True)
            self.btn_regenerar.setText("🔄  Reconstruir Excel base")
            self.btn_regenerar.setToolTip("Genera base_0.xlsx desde la plantilla actual")
            self.btn_regenerar.setVisible(True)
            self.btn_regenerar.setEnabled(not ocupado)
            self.btn_importar.setText("📥  Importar cambios desde Excel base")
            self.btn_importar.setEnabled(not ocupado)
            return

        self.aviso_externo.setVisible(False)
        self.btn_regenerar.setVisible(False)
        self.btn_importar.setText("📥  Importar cambios desde Excel base")
        self.btn_importar.setEnabled(not ocupado)

    def _poblar_arbol(self) -> None:
        self.arbol.blockSignals(True)
        self.arbol.clear()
        for sec in self.secciones:
            top = QTreeWidgetItem([f"{sec['nombre']}  ({len(sec['productos'])})", str(sec["fila_encabezado"])])
            top.setData(0, ROL_DATOS, {"tipo": "seccion", "id": sec["id"]})
            fuente = top.font(0)
            fuente.setBold(True)
            top.setFont(0, fuente)
            for prod in sec["productos"]:
                hijo = QTreeWidgetItem([prod["nombre"], str(prod["fila"])])
                hijo.setData(
                    0,
                    ROL_DATOS,
                    {"tipo": "producto", "fila": prod["fila"], "nombre": prod["nombre"], "seccion": sec["nombre"]},
                )
                top.addChild(hijo)
            self.arbol.addTopLevelItem(top)
        self.arbol.expandAll()
        self.arbol.blockSignals(False)
        self._filtrar_arbol(self.buscar.text())

    def _poblar_combos(self) -> None:
        self.combo_seccion.blockSignals(True)
        self.combo_seccion.clear()
        for s in self.secciones:
            self.combo_seccion.addItem(f"{s['nombre']}  ·  fila {s['fila_encabezado']}", s["id"])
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
        self.btn_agregar_seccion.setEnabled(bool(con_productos) and not self._ocupado())

    def _poblar_productos_seccion(self) -> None:
        sid = self.combo_seccion.currentData()
        sec = next((s for s in self.secciones if s["id"] == sid), None)
        self.combo_despues.clear()
        if not sec:
            return
        if not sec["productos"]:
            self.combo_despues.addItem("— Sección vacía: se agregará como primer producto —", None)
            return
        for p in sec["productos"]:
            self.combo_despues.addItem(f"{p['nombre']}  (fila {p['fila']})", p["fila"])
        self.combo_despues.setCurrentIndex(self.combo_despues.count() - 1)

    def _filtrar_arbol(self, texto: str) -> None:
        texto = (texto or "").strip().lower()
        for i in range(self.arbol.topLevelItemCount()):
            top = self.arbol.topLevelItem(i)
            nombre_sec = top.text(0).lower()
            coincide_sec = bool(texto) and texto in nombre_sec
            alguno = False
            for j in range(top.childCount()):
                hijo = top.child(j)
                visible = not texto or coincide_sec or texto in hijo.text(0).lower()
                hijo.setHidden(not visible)
                alguno = alguno or visible
            top.setHidden(bool(texto) and not coincide_sec and not alguno)
            if texto and (coincide_sec or alguno):
                top.setExpanded(True)

    def _seleccionar_por_nombre(self, nombre: str) -> None:
        for i in range(self.arbol.topLevelItemCount()):
            top = self.arbol.topLevelItem(i)
            for j in range(top.childCount()):
                hijo = top.child(j)
                if hijo.text(0) == nombre:
                    self.arbol.setCurrentItem(hijo)
                    hijo.setHidden(False)
                    top.setHidden(False)
                    return

    def _on_seleccion(self) -> None:
        item = self.arbol.currentItem()
        datos = item.data(0, ROL_DATOS) if item else None
        self._seleccion = None
        self._seleccion_seccion = None
        if datos and datos.get("tipo") == "seccion":
            sec = next((s for s in self.secciones if s["id"] == datos.get("id")), None)
            self._seleccion_seccion = sec
            self.input_nombre.clear()
            self.btn_renombrar.setEnabled(False)
            self.btn_eliminar.setEnabled(False)
            if sec is None:
                self.lbl_sel.setText("Sección no encontrada.")
                self.btn_eliminar_seccion.setEnabled(False)
                return
            es_totales = bool(self.todas_secciones) and sec["id"] == self.todas_secciones[-1]["id"]
            self.lbl_sel.setText(
                f"<b>Sección: {sec['nombre']}</b> · fila {sec['fila_encabezado']} · "
                f"{len(sec['productos'])} producto(s)"
                + (
                    "<br><span style='color:#b91c1c'>Sección de totales: no se puede eliminar.</span>"
                    if es_totales
                    else "<br><span style='color:#64748b'>Puedes eliminarla con el botón «Eliminar sección».</span>"
                )
            )
            self.btn_eliminar_seccion.setToolTip(
                "La sección de totales no se puede eliminar."
                if es_totales
                else "Elimina la sección seleccionada: encabezado, productos y subtotales"
            )
            self.btn_eliminar_seccion.setEnabled(not es_totales and not self._ocupado())
            return
        self.btn_eliminar_seccion.setEnabled(False)
        if not datos or datos.get("tipo") != "producto":
            self.lbl_sel.setText("Ningún producto seleccionado.")
            self.input_nombre.clear()
            self.btn_renombrar.setEnabled(False)
            self.btn_eliminar.setEnabled(False)
            return
        self._seleccion = datos
        agregado = operaciones.es_agregado(self.model, datos["nombre"])
        self.lbl_sel.setText(
            f"<b>{datos['nombre']}</b> · fila {datos['fila']} · sección {datos['seccion']}"
            + (" · <span style='color:#1d4ed8'>agregado desde la app</span>" if agregado else "")
        )
        self.input_nombre.setText(datos["nombre"])
        self.btn_renombrar.setEnabled(True)
        self.btn_eliminar.setEnabled(True)

    # ------------------------------------------------------------------ estado / hilo
    def _ocupado(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _set_ocupado(self, ocupado: bool) -> None:
        habilitar = not ocupado
        self.btn_regenerar.setEnabled(habilitar)
        self.btn_importar.setEnabled(habilitar and paths.base_excel().exists())
        self.btn_renombrar.setEnabled(habilitar and self._seleccion is not None)
        self.btn_eliminar.setEnabled(habilitar and self._seleccion is not None)
        self.btn_eliminar_seccion.setEnabled(habilitar and self._seleccion_seccion is not None)
        self.btn_agregar_seccion.setEnabled(
            habilitar and self.combo_plantilla_seccion.count() > 0 and self.combo_despues_seccion.count() > 0
        )
        self.btn_agregar.setEnabled(habilitar)
        self.arbol.setEnabled(habilitar)
        self.buscar.setEnabled(habilitar)
        self.input_nombre.setEnabled(habilitar)
        self.input_nuevo.setEnabled(habilitar)
        self.combo_seccion.setEnabled(habilitar)
        self.combo_despues.setEnabled(habilitar)
        self.input_seccion_nueva.setEnabled(habilitar)
        self.combo_plantilla_seccion.setEnabled(habilitar)
        self.combo_despues_seccion.setEnabled(habilitar)

    def _mostrar_status(self, texto: str, estado: str) -> None:
        self.status.setProperty("estado", estado)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(texto)
        self.status.setVisible(True)

    def _lanzar(
        self,
        fn,
        resumen_ok: str,
        extra: dict | None = None,
        entradas: list[str] | None = None,
    ) -> None:
        if self._ocupado():
            return
        self._log_lineas = []
        self.console.clear()
        self.outputs.set_salidas([])
        self._inicio = time.perf_counter()
        self._contexto = {
            "entradas": entradas if entradas is not None else [str(paths.plantilla_excel())],
            "extra": extra or {},
            "resumen_ok": resumen_ok,
        }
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
        salidas = resultado.get("salidas", [])
        resumen = self._contexto.get("resumen_ok") or resultado.get("resumen", "")
        extra = dict(self._contexto.get("extra") or {})
        extra.update(resultado.get("extra") or {})
        if resultado.get("respaldo"):
            extra["respaldo"] = resultado["respaldo"]
        history.agregar_entrada(
            "base_excel",
            "ok",
            self.usuario.get("usuario"),
            self._contexto.get("entradas", []),
            salidas,
            resumen,
            "\n".join(self._log_lineas),
            duracion,
            extra,
            informe_id=self._informe_id(),
        )
        respaldos = resultado.get("respaldos") or {}
        respaldos_extra = [v for v in respaldos.values() if v] if isinstance(respaldos, dict) else list(respaldos)
        self._registrar_salidas(salidas, resultado.get("respaldo"), respaldos_extra)
        self._worker = None
        self._recargar()
        self._set_ocupado(False)
        self.outputs.set_salidas(salidas)
        self._mostrar_status(f"✓ {resumen} ({duracion:.2f} s)", "ok")

    def _on_failed(self, mensaje: str, tb: str) -> None:
        duracion = time.perf_counter() - self._inicio
        self.console.agregar("\n" + tb)
        history.agregar_entrada(
            "base_excel",
            "error",
            self.usuario.get("usuario"),
            self._contexto.get("entradas", []),
            [],
            mensaje,
            "\n".join(self._log_lineas) + "\n" + tb,
            duracion,
            {"error": mensaje},
            informe_id=self._informe_id(),
        )
        self._worker = None
        self._recargar()
        self._set_ocupado(False)
        self._mostrar_status(f"✗ Error: {mensaje}", "error")
        QMessageBox.critical(self, "Error", mensaje)

    @staticmethod
    def _adjuntar_mapeo(regen: dict, mapeo_res: dict) -> dict:
        extra = regen.setdefault("extra", {})
        extra["mapeo_actualizado"] = bool(mapeo_res.get("actualizado"))
        if mapeo_res.get("renombrados"):
            extra["mapeo_renombrados"] = mapeo_res["renombrados"]
        if mapeo_res.get("eliminados"):
            extra["mapeo_eliminados"] = mapeo_res["eliminados"]
        if mapeo_res.get("respaldo"):
            regen.setdefault("respaldos", {})["mapeo"] = mapeo_res["respaldo"]
        if mapeo_res.get("actualizado"):
            regen.setdefault("salidas", []).append(str(paths.json_productos()))
        return regen

    # ------------------------------------------------------------------ acciones
    def _renombrar(self) -> None:
        if self._ocupado() or not self._seleccion:
            return
        fila = self._seleccion["fila"]
        actual = self._seleccion["nombre"]
        nuevo = self.input_nombre.text().strip()
        if not nuevo:
            QMessageBox.warning(self, "Nombre requerido", "Escribe el nuevo nombre del producto.")
            return
        if nuevo == actual:
            QMessageBox.information(self, "Sin cambios", "El nombre es el mismo.")
            return

        def tarea(log):
            operaciones.renombrar_producto(self.model, fila, nuevo)
            log(f"Producto renombrado: '{actual}' → '{nuevo}'")
            mapeo_res = np.renombrar_en_mapeo(paths.json_productos(), actual, nuevo)
            if mapeo_res.get("actualizado"):
                log("Mapeo JSON actualizado con el nuevo nombre.")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(self.model, log=log)
            return self._adjuntar_mapeo(regen, mapeo_res)

        self._reseleccionar = nuevo
        self._lanzar(tarea, f"Producto renombrado a '{nuevo}'", {"nombre_anterior": actual, "nombre_nuevo": nuevo})

    def _agregar(self) -> None:
        if self._ocupado():
            return
        nombre = self.input_nuevo.text().strip()
        if not nombre:
            QMessageBox.warning(self, "Nombre requerido", "Escribe el nombre del producto nuevo.")
            return
        seccion_id = self.combo_seccion.currentData()
        seccion = next((s for s in self.secciones if s["id"] == seccion_id), None)
        if not seccion:
            QMessageBox.warning(self, "Ubicación requerida", "Selecciona la sección donde insertar el producto.")
            return
        es_vacia = not seccion["productos"]
        despues = self.combo_despues.currentData()
        if not es_vacia and despues is None:
            QMessageBox.warning(self, "Ubicación requerida", "Selecciona el producto de referencia.")
            return

        def tarea(log):
            if es_vacia:
                res = operaciones.agregar_producto_en_seccion(self.model, nombre, int(seccion_id))
            else:
                res = operaciones.agregar_producto(self.model, nombre, int(despues))
            log(f"Producto '{nombre}' agregado en la fila {res['fila']}.")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(self.model, log=log)
            regen.setdefault("extra", {})["producto"] = nombre
            regen["resumen"] = f"Producto '{nombre}' agregado a la plantilla y al Excel base"
            return regen

        self._reseleccionar = nombre
        self._lanzar(tarea, f"Producto '{nombre}' agregado", {"nombre_nuevo": nombre})
        self.input_nuevo.clear()

    def _eliminar(self) -> None:
        if self._ocupado() or not self._seleccion:
            return
        fila = self._seleccion["fila"]
        nombre = self._seleccion["nombre"]
        resp = QMessageBox.question(
            self,
            "Eliminar producto",
            f"¿Eliminar '{nombre}' del Excel base?\n\nSe regenerará el archivo y se guardará un respaldo del actual.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return

        def tarea(log):
            operaciones.eliminar_producto(self.model, fila)
            log(f"Producto eliminado: '{nombre}'")
            mapeo_res = np.eliminar_del_mapeo(paths.json_productos(), [nombre])
            if mapeo_res.get("actualizado"):
                log("Equivalencia eliminada del mapeo JSON.")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(self.model, log=log)
            regen["resumen"] = f"Producto '{nombre}' eliminado de la plantilla y del Excel base"
            return self._adjuntar_mapeo(regen, mapeo_res)

        self._lanzar(tarea, f"Producto '{nombre}' eliminado", {"nombre_eliminado": nombre})

    def _eliminar_seccion(self) -> None:
        if self._ocupado() or not self._seleccion_seccion:
            return
        sec = self._seleccion_seccion
        nombre = sec["nombre"]
        sec_id = sec["id"]
        n_prod = len(sec["productos"])
        resp = QMessageBox.question(
            self,
            "Eliminar sección",
            f"¿Eliminar la sección '{nombre}' del Excel base?\n\n"
            f"Se eliminarán su encabezado, sus {n_prod} producto(s) y sus subtotales. "
            "Se ajustarán las fórmulas y se regenerará el Excel base con un respaldo previo.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return

        def tarea(log):
            res = operaciones.eliminar_seccion(self.model, sec_id)
            log(
                f"Sección eliminada: '{res['nombre']}' "
                f"({res['filas_eliminadas']} filas, {len(res['productos'])} productos)"
            )
            mapeo_res = np.eliminar_del_mapeo(paths.json_productos(), res["productos"])
            if mapeo_res.get("actualizado"):
                log("Equivalencias de la sección eliminadas del mapeo JSON.")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(self.model, log=log)
            regen["resumen"] = f"Sección '{res['nombre']}' eliminada de la plantilla y del Excel base"
            regen.setdefault("extra", {}).update(
                {
                    "seccion_eliminada": res["nombre"],
                    "productos_eliminados": res["productos"],
                }
            )
            return self._adjuntar_mapeo(regen, mapeo_res)

        self._seleccion_seccion = None
        self.btn_eliminar_seccion.setEnabled(False)
        self._lanzar(
            tarea,
            f"Sección '{nombre}' eliminada de la plantilla y del Excel base",
            {"seccion_eliminada": nombre},
        )

    def _agregar_seccion(self) -> None:
        if self._ocupado():
            return
        nombre_seccion = self.input_seccion_nueva.text().strip()
        if not nombre_seccion:
            QMessageBox.warning(self, "Nombre requerido", "Escribe el nombre de la nueva sección.")
            return
        if any(s["nombre"].strip().upper() == nombre_seccion.upper() for s in self.todas_secciones):
            QMessageBox.warning(self, "Sección duplicada", f"Ya existe una sección llamada '{nombre_seccion}'.")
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
            regen["resumen"] = f"Sección '{nombre_seccion}' agregada a la plantilla y al Excel base"
            regen.setdefault("extra", {}).update(
                {
                    "seccion_agregada": nombre_seccion,
                    "fila_encabezado": res["fila_encabezado"],
                }
            )
            return regen

        self._lanzar(
            tarea,
            f"Sección '{nombre_seccion}' agregada a la plantilla y al Excel base",
            {"seccion_agregada": nombre_seccion},
        )
        self.input_seccion_nueva.clear()

    def _importar_excel(self) -> None:
        if self._ocupado():
            return
        resp = QMessageBox.question(
            self,
            "Importar cambios desde Excel base",
            "¿Importar el contenido de base_0.xlsx a la plantilla de la app?\n\n"
            "Se reemplazará la plantilla actual con lo que tenga el Excel (productos, fórmulas, estilos "
            "y secciones). Antes se crearán respaldos del Excel y de la plantilla.\n\n"
            "Si no has editado el Excel manualmente, usa «Regenerar Excel base» para no sobrescribir "
            "cambios hechos dentro de la app.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return

        def tarea(log):
            return servicio.importar_excel_base(log=log)

        self._reseleccionar = None
        self._lanzar(
            tarea,
            "Plantilla actualizada desde el Excel base",
            {"accion": "importar_excel_base"},
            entradas=[str(paths.base_excel())],
        )

    def _regenerar(self) -> None:
        if self._ocupado():
            return
        try:
            externo = servicio.excel_modificado_externamente()
        except Exception:  # noqa: BLE001
            externo = False
        if externo:
            resp = QMessageBox.question(
                self,
                "Descartar cambios externos",
                "Hay cambios en base_0.xlsx hechos fuera de la app.\n\n"
                "¿Descartarlos y reconstruir el Excel base desde la plantilla actual?\n"
                "Se guardará un respaldo del Excel antes de reemplazarlo.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if resp != QMessageBox.Yes:
                return

        def tarea(log):
            return servicio.regenerar_excel_base(self.model, log=log)

        self._lanzar(tarea, "Excel base reconstruido desde la plantilla")

    def _recargar_externo(self) -> None:
        if not self._ocupado():
            self._recargar()

    def refresh(self) -> None:
        self._recargar_externo()

    def tiene_tarea(self) -> bool:
        return self._ocupado()
