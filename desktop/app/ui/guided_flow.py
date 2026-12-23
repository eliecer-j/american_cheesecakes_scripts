"""Asistente guiado por pasos para crear y completar un informe.

Cada pantalla pide una sola cosa y, al completarse con éxito, avanza a la siguiente.
El estado se calcula a partir de los archivos del informe para poder retomar el
recorrido donde se quedó.
"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import auto, flujo, history, informes, merge, paths, ventas
from ..core import nuevos_productos as np
from ..core.excel_base import operaciones, servicio
from .pages.base_page import configurar_tabla
from .widgets import FilePicker, OutputList, Worker, abrir_en_bloc_de_notas


# --------------------------------------------------------------------------- base de pasos
class WizardStep(QWidget):
    avanzar = Signal()
    atras = Signal()

    def __init__(self, wizard: "GuidedFlow", clave: str, kicker: str, titulo: str, subtitulo: str, parent=None):
        super().__init__(parent)
        self.wizard = wizard
        self.clave = clave
        self._ya_terminado = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self.lbl_kicker = QLabel(kicker)
        self.lbl_kicker.setObjectName("wizardKicker")
        self.lbl_kicker.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        lay.addWidget(self.lbl_kicker)

        self.lbl_titulo = QLabel(titulo)
        self.lbl_titulo.setObjectName("wizardTitle")
        self.lbl_titulo.setWordWrap(True)
        self.lbl_titulo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        lay.addWidget(self.lbl_titulo)

        self.lbl_subtitulo = QLabel(subtitulo)
        self.lbl_subtitulo.setObjectName("wizardSubtitle")
        self.lbl_subtitulo.setWordWrap(True)
        self.lbl_subtitulo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Maximum)
        self.lbl_subtitulo.setMinimumWidth(0)
        lay.addWidget(self.lbl_subtitulo)

        self.card = QFrame()
        self.card.setObjectName("wizardCard")
        self.cuerpo = QVBoxLayout(self.card)
        self.cuerpo.setContentsMargins(26, 24, 26, 24)
        self.cuerpo.setSpacing(14)
        lay.addWidget(self.card)

        self.status = QLabel("")
        self.status.setObjectName("statusBanner")
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setMinimumWidth(0)
        self.status.setVisible(False)
        lay.addWidget(self.status)

        self.footer = QHBoxLayout()
        self.footer.setSpacing(10)
        self.btn_atras = QPushButton("←  Atrás")
        self.btn_atras.setObjectName("wizardBack")
        self.btn_atras.setCursor(Qt.PointingHandCursor)
        self.btn_atras.clicked.connect(self.atras.emit)
        self.btn_atras.setVisible(False)

        self.btn_primario = QPushButton("Continuar →")
        self.btn_primario.setObjectName("wizardPrimary")
        self.btn_primario.setCursor(Qt.PointingHandCursor)
        self.btn_primario.setMinimumWidth(220)
        self.btn_primario.setMinimumHeight(46)
        self.btn_primario.clicked.connect(self._click_primario)

        self.footer.addWidget(self.btn_atras)
        self.footer.addStretch(1)
        self.footer.addWidget(self.btn_primario)
        lay.addLayout(self.footer)
        lay.addStretch(1)

        self.construir_cuerpo(self.cuerpo)

    # ------------------------------------------------------------------ hooks
    def construir_cuerpo(self, layout: QVBoxLayout) -> None:  # pragma: no cover - lo implementan las hijas
        raise NotImplementedError

    def ejecutar_primario(self) -> None:  # pragma: no cover
        raise NotImplementedError

    def al_entrar(self) -> None:
        pass

    def procesando(self) -> bool:
        return False

    # ------------------------------------------------------------------ utilidades
    def set_primario(self, texto: str, enabled: bool = True) -> None:
        self.btn_primario.setText(texto)
        self.btn_primario.setEnabled(enabled)

    def set_puede_atras(self, visible: bool) -> None:
        self.btn_atras.setVisible(visible)
        self.btn_atras.setEnabled(visible)

    def _click_primario(self) -> None:
        if self.procesando():
            return
        if self._ya_terminado:
            self.avanzar.emit()
            return
        self.ejecutar_primario()

    def mostrar_status(self, texto: str, estado: str = "info") -> None:
        self.status.setProperty("estado", estado)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(texto)
        self.status.setVisible(True)

    def ocultar_status(self) -> None:
        self.status.setVisible(False)


# --------------------------------------------------------------------------- paso 1: datos
class PasoDatos(WizardStep):
    creado = Signal(dict)

    def __init__(self, wizard: "GuidedFlow"):
        self._nombre_editado = False
        self._creado = False
        super().__init__(
            wizard,
            "datos",
            "NUEVO INFORME",
            "Comencemos con tu informe",
            "Cada informe tiene su propia carpeta, su historial y sus archivos. "
            "Solo completa estos datos y el asistente te guiará por el resto.",
        )
        self.set_primario("Crear y comenzar →")

    def construir_cuerpo(self, layout: QVBoxLayout) -> None:
        self.fecha = QDateEdit()
        self.fecha.setObjectName("wizardInput")
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat("yyyy-MM-dd")
        self.fecha.setDate(QDate.currentDate())
        self.fecha.setMinimumHeight(40)
        self.fecha.dateChanged.connect(self._on_fecha_cambio)
        layout.addWidget(self._etiqueta("Fecha del informe"))
        layout.addWidget(self.fecha)

        self.nombre = QLineEdit()
        self.nombre.setObjectName("wizardInput")
        self.nombre.setMinimumHeight(40)
        self.nombre.setText(informes.sugerir_nombre())
        self.nombre.textEdited.connect(self._marcar_nombre_editado)
        layout.addWidget(self._etiqueta("Nombre"))
        layout.addWidget(self.nombre)

        self.descripcion = QLineEdit()
        self.descripcion.setObjectName("wizardInput")
        self.descripcion.setMinimumHeight(40)
        self.descripcion.setPlaceholderText("Opcional (ej. ventas del fin de semana)")
        layout.addWidget(self._etiqueta("Descripción"))
        layout.addWidget(self.descripcion)

        hint = QLabel("El nombre se sugiere automáticamente con la fecha; puedes cambiarlo si lo necesitas.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)

    @staticmethod
    def _etiqueta(texto: str) -> QLabel:
        lbl = QLabel(texto)
        lbl.setObjectName("fieldLabel")
        return lbl

    def _marcar_nombre_editado(self, _texto: str) -> None:
        self._nombre_editado = True

    def _on_fecha_cambio(self, fecha: QDate) -> None:
        if not self._nombre_editado:
            self.nombre.setText(informes.sugerir_nombre(fecha.toString("yyyy-MM-dd")))

    def ejecutar_primario(self) -> None:
        if self._creado:
            return
        self.ocultar_status()
        try:
            informe = informes.crear_informe(
                nombre=self.nombre.text(),
                fecha_reporte=self.fecha.date().toString("yyyy-MM-dd"),
                descripcion=self.descripcion.text(),
                usuario=self.wizard.usuario.get("usuario"),
            )
        except Exception as exc:  # noqa: BLE001
            self.mostrar_status(f"✗ {exc}", "error")
            return
        self._creado = True
        self.set_primario("Creando…", enabled=False)
        self.creado.emit(informe)


# --------------------------------------------------------------------------- pasos con proceso
class ProcessStep(WizardStep):
    proceso = ""
    texto_ejecutar = "Ejecutar y continuar →"

    def __init__(self, wizard: "GuidedFlow", clave: str, kicker: str, titulo: str, subtitulo: str):
        self._worker: Worker | None = None
        self._inicio = 0.0
        self._log_lineas: list[str] = []
        self._entradas: list[str] = []
        self._resultado: dict | None = None
        super().__init__(wizard, clave, kicker, titulo, subtitulo)
        self.set_primario(self.texto_ejecutar)

        self.btn_repetir = QPushButton("Ejecutar de nuevo")
        self.btn_repetir.setObjectName("wizardBack")
        self.btn_repetir.setCursor(Qt.PointingHandCursor)
        self.btn_repetir.clicked.connect(self._repetir)
        self.btn_repetir.setVisible(False)
        self.footer.insertWidget(1, self.btn_repetir)

        self._timer_avance = QTimer(self)
        self._timer_avance.setSingleShot(True)
        self._timer_avance.timeout.connect(self._auto_avanzar)

    # ------------------------------------------------------------------ hooks de hijas
    def preparar(self) -> tuple:  # pragma: no cover - lo implementan las hijas
        raise NotImplementedError

    def al_completar(self, resultado: dict) -> None:
        pass

    # ------------------------------------------------------------------ estado
    def procesando(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def marcar_hecho_si_ya(self) -> None:
        if self._ya_terminado or self.procesando():
            return
        if self.wizard.paso_hecho(self.clave):
            self._ya_terminado = True
            self.set_primario("Continuar →")
            self.btn_repetir.setVisible(True)

    def _repetir(self) -> None:
        if self.procesando():
            return
        self._ya_terminado = False
        self._resultado = None
        self.btn_repetir.setVisible(False)
        self.ocultar_status()
        self.set_primario(self.texto_ejecutar)
        self.ejecutar_primario()

    # ------------------------------------------------------------------ ejecución
    def ejecutar_primario(self) -> None:
        if self.procesando():
            return
        try:
            fn, entradas = self.preparar()
        except Exception as exc:  # noqa: BLE001
            self.mostrar_status(f"✗ {exc}", "error")
            return
        self._lanzar(fn, entradas)

    def _lanzar(self, fn, entradas: list[str]) -> None:
        if self.procesando():
            return
        self._ya_terminado = False
        self._entradas = [str(e) for e in (entradas or []) if e]
        self._log_lineas = []
        self._resultado = None
        self._timer_avance.stop()
        self.ocultar_status()
        self.btn_repetir.setVisible(False)
        self.btn_primario.setEnabled(False)
        self.btn_primario.setText("Procesando…")
        self.btn_atras.setEnabled(False)
        self._inicio = time.perf_counter()

        worker = Worker(fn, self)
        worker.log_signal.connect(self._on_log)
        worker.done.connect(self._on_done)
        worker.failed.connect(self._on_failed)
        self._worker = worker
        worker.start()

    def _on_log(self, texto: str) -> None:
        self._log_lineas.append(texto)

    def _on_done(self, resultado: dict) -> None:
        duracion = time.perf_counter() - self._inicio
        salidas = resultado.get("salidas", [])
        resumen = resultado.get("resumen", "")
        history.agregar_entrada(
            self.proceso,
            "ok",
            self.wizard.usuario.get("usuario"),
            self._entradas,
            salidas,
            resumen,
            "\n".join(self._log_lineas),
            duracion,
            resultado.get("extra") or {},
            informe_id=self.wizard.informe_id(),
        )
        for salida in salidas:
            if self.wizard.informe_id() is not None:
                informes.registrar_archivo(self.wizard.informe_id(), self.proceso, salida)
        self._worker = None
        self._resultado = resultado
        self._ya_terminado = True
        self.wizard.registrar_resultado(self.clave, resultado)
        self.set_primario("Continuar →")
        self.btn_repetir.setVisible(True)
        self.wizard.refrescar_navegacion()
        self.mostrar_status(f"✓ Completado en {duracion:.2f} s — {resumen}", "ok")
        self.al_completar(resultado)
        self._timer_avance.start(1100)

    def _on_failed(self, mensaje: str, tb: str) -> None:
        duracion = time.perf_counter() - self._inicio
        history.agregar_entrada(
            self.proceso,
            "error",
            self.wizard.usuario.get("usuario"),
            self._entradas,
            [],
            mensaje,
            "\n".join(self._log_lineas) + "\n" + tb,
            duracion,
            {"error": mensaje},
            informe_id=self.wizard.informe_id(),
        )
        self._worker = None
        self._ya_terminado = False
        self.set_primario(self.texto_ejecutar)
        self.wizard.refrescar_navegacion()
        self.mostrar_status(f"✗ {mensaje}", "error")

    def _auto_avanzar(self) -> None:
        if not self.isVisible() or not self._ya_terminado or self.procesando():
            return
        self.avanzar.emit()


class PasoVentas(ProcessStep):
    proceso = "ventas"
    texto_ejecutar = "Generar tablas y continuar →"

    def __init__(self, wizard: "GuidedFlow"):
        super().__init__(
            wizard,
            "ventas",
            "VENTAS",
            "Sube el archivo de ventas",
            "Selecciona el archivo descargado de Tibco (.xls o .xlsx). "
            "Generaremos montos, sucursales y ventas para este informe.",
        )

    def construir_cuerpo(self, layout: QVBoxLayout) -> None:
        lbl = QLabel("Archivo de ventas")
        lbl.setObjectName("fieldLabel")
        layout.addWidget(lbl)
        self.picker_input = FilePicker(
            None,
            filtro="Archivos Excel (*.xls *.xlsx);;Todos los archivos (*)",
            placeholder="Arrastra el archivo aquí o pulsa Examinar…",
        )
        self.picker_input.edit.setMinimumHeight(38)
        self.picker_input.btn.setMinimumHeight(38)
        layout.addWidget(self.picker_input)

        self.lbl_salida = QLabel("")
        self.lbl_salida.setObjectName("hint")
        self.lbl_salida.setWordWrap(True)
        self.lbl_salida.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_salida.setMinimumWidth(0)
        layout.addWidget(self.lbl_salida)

    def al_entrar(self) -> None:
        ctx = self.wizard.ctx
        if not ctx:
            return
        if not self.picker_input.texto() and ctx.ventas_input_file.exists():
            self.picker_input.set_ruta(ctx.ventas_input_file)
        self.lbl_salida.setText(f"Salida: {ctx.ventas_mod_dir}")

    def preparar(self):
        ctx = self.wizard.ctx
        if not ctx:
            raise ValueError("Primero crea o abre un informe.")
        if not self.picker_input.texto():
            raise ValueError("Selecciona el archivo de ventas (.xls o .xlsx).")
        entrada = Path(self.picker_input.texto())
        if not entrada.exists():
            raise FileNotFoundError(f"No existe el archivo: {entrada}")
        salida = ctx.ventas_mod_dir
        fn = lambda log: ventas.run_ventas(entrada, salida, log)  # noqa: E731
        return fn, [str(entrada)]


class PasoStock(ProcessStep):
    proceso = "merge"
    texto_ejecutar = "Unir stock y continuar →"

    def __init__(self, wizard: "GuidedFlow"):
        super().__init__(
            wizard,
            "stock",
            "STOCK",
            "Revisa el stock",
            "El archivo de stock ya está copiado en la carpeta de este informe. "
            "Si necesitas ajustar cantidades, edítalo y guarda los cambios antes de continuar.",
        )

    def construir_cuerpo(self, layout: QVBoxLayout) -> None:
        lbl = QLabel("Archivo de stock del informe")
        lbl.setObjectName("fieldLabel")
        layout.addWidget(lbl)
        self.lbl_stock = QLabel("")
        self.lbl_stock.setObjectName("wizardPath")
        self.lbl_stock.setWordWrap(True)
        self.lbl_stock.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lbl_stock.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_stock.setMinimumWidth(0)
        layout.addWidget(self.lbl_stock)

        self.btn_notas = QPushButton("📝  Abrir en Bloc de notas")
        self.btn_notas.setProperty("variant", "secondary")
        self.btn_notas.setMinimumHeight(38)
        self.btn_notas.clicked.connect(self._abrir_notas)
        fila = QHBoxLayout()
        hint = QLabel(
            "Al continuar, se unirá este stock con ventas.csv del paso anterior "
            "y se generará resultado/resultado.csv."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint.setMinimumWidth(0)
        fila.addWidget(hint, 1)
        fila.addWidget(self.btn_notas, 0, Qt.AlignTop)
        layout.addLayout(fila)

    def al_entrar(self) -> None:
        ctx = self.wizard.ctx
        if ctx:
            self.lbl_stock.setText(str(ctx.stock_file))
            self.btn_notas.setEnabled(ctx.stock_file.exists())

    def _abrir_notas(self) -> None:
        ctx = self.wizard.ctx
        if not ctx:
            return
        if not ctx.stock_file.exists():
            self.mostrar_status(f"✗ No existe el archivo de stock: {ctx.stock_file}", "error")
            return
        if not abrir_en_bloc_de_notas(ctx.stock_file):
            self.mostrar_status("✗ No se pudo abrir el archivo en el Bloc de notas.", "error")
            return
        self.mostrar_status("Se abrió el stock en el Bloc de notas. Guarda los cambios y luego continúa.", "info")

    def preparar(self):
        ctx = self.wizard.ctx
        if not ctx:
            raise ValueError("Primero crea o abre un informe.")
        stock = ctx.stock_file
        ventas_csv = ctx.ventas_mod_dir / "ventas.csv"
        if not stock.exists():
            raise FileNotFoundError(f"No existe el archivo de stock: {stock}")
        if not ventas_csv.exists():
            raise FileNotFoundError("Falta generar Ventas antes de unir el stock. Vuelve al paso anterior.")
        salida = ctx.resultado_file
        fn = lambda log: merge.run_merge(stock, ventas_csv, salida, log)  # noqa: E731
        return fn, [str(stock), str(ventas_csv)]


class PasoExcel(ProcessStep):
    proceso = "auto"
    texto_ejecutar = "Generar informe Excel y continuar →"

    def __init__(self, wizard: "GuidedFlow"):
        super().__init__(
            wizard,
            "excel",
            "INFORME EXCEL",
            "Genera el informe Excel",
            "Con ventas y stock unidos, llenaremos la plantilla del Excel base y guardaremos "
            "únicamente la hoja modificada dentro de este informe.",
        )

    def construir_cuerpo(self, layout: QVBoxLayout) -> None:
        self.lbl_detalle = QLabel("")
        self.lbl_detalle.setObjectName("wizardInfo")
        self.lbl_detalle.setWordWrap(True)
        self.lbl_detalle.setTextFormat(Qt.RichText)
        self.lbl_detalle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_detalle.setMinimumWidth(0)
        layout.addWidget(self.lbl_detalle)

    def al_entrar(self) -> None:
        ctx = self.wizard.ctx
        if not ctx:
            return
        self.lbl_detalle.setText(
            "Se usarán:<br>"
            f"• <b>Datos:</b> {ctx.resultado_file.name} (resultado de ventas + stock)<br>"
            "• <b>Catálogo:</b> plantilla del Excel base y mapeo de productos<br>"
            f"• <b>Salida:</b> carpeta {ctx.informes_dir.name}/ de este informe"
        )

    def preparar(self):
        ctx = self.wizard.ctx
        if not ctx:
            raise ValueError("Primero crea o abre un informe.")
        modelo = paths.plantilla_excel()
        resultado = ctx.resultado_file
        mapeo = paths.json_productos()
        salida = ctx.informes_dir
        if not resultado.exists():
            raise FileNotFoundError("Falta resultado.csv. Vuelve al paso de Unir stock.")
        for ruta, nombre in ((modelo, "plantilla"), (mapeo, "mapeo JSON")):
            if not ruta.exists():
                raise FileNotFoundError(f"No existe el archivo de {nombre}: {ruta}")
        fn = lambda log: auto.run_auto(modelo, resultado, mapeo, salida, log)  # noqa: E731
        return fn, [str(modelo), str(resultado), str(mapeo)]


# --------------------------------------------------------------------------- paso condicional: productos nuevos
class PasoProductos(WizardStep):
    def __init__(self, wizard: "GuidedFlow"):
        self._worker: Worker | None = None
        self._inicio = 0.0
        self._log_lineas: list[str] = []
        self._model: dict = {}
        self.candidatos: list[dict] = []
        self.secciones: list[dict] = []
        self._actual: dict | None = None
        self._inicializado = False
        self._error_deteccion = False
        self._seccion_a_seleccionar: str | None = None
        super().__init__(
            wizard,
            "productos",
            "PRODUCTOS NUEVOS",
            "Productos nuevos",
            "Estos productos aparecen en ventas/stock pero todavía no tienen fila en el Excel base. "
            "Puedes agregarlos ahora o continuar y revisarlos después.",
        )
        self.set_primario("Continuar →")

    def construir_cuerpo(self, layout: QVBoxLayout) -> None:
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("hint")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_info.setMinimumWidth(0)
        layout.addWidget(self.lbl_info)

        self.lbl_vacio = QLabel("")
        self.lbl_vacio.setObjectName("wizardInfo")
        self.lbl_vacio.setWordWrap(True)
        self.lbl_vacio.setVisible(False)
        layout.addWidget(self.lbl_vacio)

        self.panel = QWidget()
        panel_lay = QVBoxLayout(self.panel)
        panel_lay.setContentsMargins(0, 0, 0, 0)
        panel_lay.setSpacing(12)

        self.tabla = QTableWidget()
        self.tabla.setMinimumHeight(130)
        self.tabla.setMaximumHeight(200)
        self.tabla.setMinimumWidth(0)
        self.tabla.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        configurar_tabla(self.tabla, ["Producto en el merge", "Ventas", "Stock"], stretch_col=0)
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabla.itemSelectionChanged.connect(self._on_seleccion)
        panel_lay.addWidget(self.tabla)

        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        self.input_nombre = QLineEdit()
        self.input_nombre.setObjectName("wizardInput")
        self.input_nombre.setMinimumHeight(38)
        self.input_nombre.setPlaceholderText("Nombre que aparecerá en el Excel")
        form.addRow(self._etiqueta("Nombre en Excel"), self.input_nombre)

        self.combo_seccion = QComboBox()
        self.combo_seccion.setObjectName("wizardInput")
        self.combo_seccion.setMinimumHeight(38)
        self.combo_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_seccion.setMinimumContentsLength(16)
        self.combo_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.combo_seccion.currentIndexChanged.connect(self._on_seccion)
        form.addRow(self._etiqueta("Sección del Excel"), self.combo_seccion)

        self.combo_despues = QComboBox()
        self.combo_despues.setObjectName("wizardInput")
        self.combo_despues.setMinimumHeight(38)
        self.combo_despues.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_despues.setMinimumContentsLength(16)
        self.combo_despues.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        form.addRow(self._etiqueta("Insertar después de"), self.combo_despues)
        panel_lay.addLayout(form)

        fila = QHBoxLayout()
        self.chk_json = QCheckBox("Guardar equivalencia en el mapeo JSON")
        self.chk_json.setChecked(True)
        self.btn_agregar = QPushButton("➕  Agregar al Excel base")
        self.btn_agregar.setProperty("variant", "secondary")
        self.btn_agregar.setMinimumHeight(38)
        self.btn_agregar.clicked.connect(self._agregar)
        fila.addWidget(self.chk_json, 1)
        fila.addWidget(self.btn_agregar)
        panel_lay.addLayout(fila)

        self.btn_mostrar_nueva_seccion = QPushButton("➕  Crear sección nueva en el Excel base")
        self.btn_mostrar_nueva_seccion.setProperty("variant", "ghost")
        self.btn_mostrar_nueva_seccion.setCursor(Qt.PointingHandCursor)
        self.btn_mostrar_nueva_seccion.clicked.connect(self._toggle_nueva_seccion)
        panel_lay.addWidget(self.btn_mostrar_nueva_seccion, 0, Qt.AlignLeft)

        self.panel_nueva_seccion = QFrame()
        self.panel_nueva_seccion.setObjectName("wizardSubcard")
        self.panel_nueva_seccion.setVisible(False)
        sub_lay = QVBoxLayout(self.panel_nueva_seccion)
        sub_lay.setContentsMargins(14, 12, 14, 12)
        sub_lay.setSpacing(10)
        sub_form = QFormLayout()
        sub_form.setHorizontalSpacing(14)
        sub_form.setVerticalSpacing(8)
        self.input_seccion_nueva = QLineEdit()
        self.input_seccion_nueva.setObjectName("wizardInput")
        self.input_seccion_nueva.setMinimumHeight(36)
        self.input_seccion_nueva.setPlaceholderText("Ej. TEMPORADA, POSTRES NUEVOS…")
        sub_form.addRow(self._etiqueta("Nombre de la sección"), self.input_seccion_nueva)
        self.combo_plantilla_seccion = QComboBox()
        self.combo_plantilla_seccion.setObjectName("wizardInput")
        self.combo_plantilla_seccion.setMinimumHeight(36)
        self.combo_plantilla_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_plantilla_seccion.setMinimumContentsLength(16)
        self.combo_plantilla_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        sub_form.addRow(self._etiqueta("Estilo (plantilla)"), self.combo_plantilla_seccion)
        self.combo_despues_seccion = QComboBox()
        self.combo_despues_seccion.setObjectName("wizardInput")
        self.combo_despues_seccion.setMinimumHeight(36)
        self.combo_despues_seccion.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.combo_despues_seccion.setMinimumContentsLength(16)
        self.combo_despues_seccion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        sub_form.addRow(self._etiqueta("Insertar después de"), self.combo_despues_seccion)
        sub_lay.addLayout(sub_form)
        hint_sub = QLabel(
            "Se crea vacía clonando el encabezado de la sección de estilo; luego podrás agregarle "
            "productos en esa nueva sección."
        )
        hint_sub.setObjectName("hint")
        hint_sub.setWordWrap(True)
        sub_lay.addWidget(hint_sub)
        fila_sub = QHBoxLayout()
        fila_sub.addStretch(1)
        self.btn_crear_seccion = QPushButton("➕  Crear sección en el Excel base")
        self.btn_crear_seccion.setProperty("variant", "secondary")
        self.btn_crear_seccion.setMinimumHeight(36)
        self.btn_crear_seccion.clicked.connect(self._crear_seccion)
        fila_sub.addWidget(self.btn_crear_seccion)
        sub_lay.addLayout(fila_sub)
        panel_lay.addWidget(self.panel_nueva_seccion)
        layout.addWidget(self.panel)

    @staticmethod
    def _etiqueta(texto: str) -> QLabel:
        lbl = QLabel(texto)
        lbl.setObjectName("fieldLabel")
        return lbl

    # ------------------------------------------------------------------ ocupado
    def procesando(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _set_ocupado(self, ocupado: bool) -> None:
        habilitar = not ocupado
        has = bool(self.candidatos)
        self.tabla.setEnabled(habilitar and has)
        self.input_nombre.setEnabled(habilitar and has)
        self.combo_seccion.setEnabled(habilitar and has)
        self.combo_despues.setEnabled(habilitar and has)
        self.chk_json.setEnabled(habilitar and has)
        self.btn_agregar.setEnabled(habilitar and self._actual is not None)
        self.btn_mostrar_nueva_seccion.setEnabled(habilitar and has)
        self.input_seccion_nueva.setEnabled(habilitar and has)
        self.combo_plantilla_seccion.setEnabled(habilitar and has)
        self.combo_despues_seccion.setEnabled(habilitar and has)
        self.btn_crear_seccion.setEnabled(habilitar and has)
        self.btn_primario.setEnabled(habilitar)
        self.btn_atras.setEnabled(habilitar)
        self.set_primario("Procesando…" if ocupado else "Continuar →", enabled=habilitar)
        if ocupado:
            self.btn_atras.setEnabled(False)
        else:
            self.wizard.refrescar_navegacion()

    # ------------------------------------------------------------------ entrada / carga
    def al_entrar(self) -> None:
        auto_saltar = not self._inicializado and getattr(self.wizard, "_saltar_si_vacio", True)
        self._inicializado = True
        self._cargar(auto_saltar=auto_saltar)

    def _cargar(self, auto_saltar: bool = False, limpiar_status: bool = True) -> None:
        if self.procesando():
            return
        if limpiar_status:
            self.ocultar_status()
        ctx = self.wizard.ctx
        if not ctx:
            self._error_deteccion = True
            self._mostrar_vacio("Abre o crea un informe para revisar productos nuevos.")
            return
        try:
            self._model = servicio.cargar_modelo()
            self.secciones = self._secciones_editables(self._model)
            self._poblar_secciones()
            self.candidatos = np.detectar_candidatos(
                self._model, ctx.resultado_file, paths.json_productos()
            )
            self._error_deteccion = False
        except Exception as exc:  # noqa: BLE001
            self._model = {}
            self.secciones = []
            self.candidatos = []
            self._error_deteccion = True
            self._mostrar_vacio("No se pudieron revisar los productos nuevos.")
            self.mostrar_status(f"✗ {exc}", "error")
            return

        self._poblar_tabla()
        n = len(self.candidatos)
        if n:
            self.panel.setVisible(True)
            self.lbl_vacio.setVisible(False)
            self.lbl_info.setText(f"{n} producto(s) nuevo(s) detectado(s). Selecciona uno para agregarlo o continúa.")
            self.tabla.selectRow(0)
            self._on_seleccion()
        else:
            self.panel.setVisible(False)
            self.lbl_vacio.setVisible(True)
            self.lbl_vacio.setText("✓ Todos los productos de ventas/stock ya están en el Excel base.")
            self.lbl_info.setText("")
            self._actual = None
            if auto_saltar:
                self.wizard.marcar_omitido("productos")
                QTimer.singleShot(0, self.avanzar.emit)

    def _mostrar_vacio(self, texto: str) -> None:
        self.panel.setVisible(False)
        self.lbl_vacio.setVisible(True)
        self.lbl_vacio.setText(texto)
        self.lbl_info.setText("")
        self.candidatos = []
        self._actual = None

    @staticmethod
    def _secciones_editables(model: dict) -> list[dict]:
        todas = operaciones.obtener_secciones(model)
        return [
            s
            for i, s in enumerate(todas)
            if s["productos"] or i < len(todas) - 1
        ]

    def _poblar_tabla(self) -> None:
        tabla = self.tabla
        tabla.blockSignals(True)
        tabla.clearSpans()
        tabla.setRowCount(max(1, len(self.candidatos)))
        if not self.candidatos:
            item = QTableWidgetItem("No hay productos pendientes por agregar.")
            item.setForeground(QColor("#64748b"))
            tabla.setItem(0, 0, item)
            tabla.setSpan(0, 0, 1, 3)
        else:
            for i, c in enumerate(self.candidatos):
                valores = [c["nombre_merge"], str(c["total_ventas"]), str(c["total_stock"])]
                for j, v in enumerate(valores):
                    item = QTableWidgetItem(v)
                    if j in (1, 2):
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    tabla.setItem(i, j, item)
        tabla.blockSignals(False)

    def _poblar_secciones(self) -> None:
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

    def _seccion_por_id(self, sid) -> dict | None:
        return next((s for s in self.secciones if s["id"] == sid), None)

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
            self._actual = None
            self.input_nombre.clear()
            self.btn_agregar.setEnabled(False)
            return
        c = self.candidatos[fila]
        self._actual = c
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

    # ------------------------------------------------------------------ nueva sección
    def _toggle_nueva_seccion(self) -> None:
        visible = not self.panel_nueva_seccion.isVisible()
        self.panel_nueva_seccion.setVisible(visible)
        self.btn_mostrar_nueva_seccion.setText(
            "−  Ocultar creación de sección" if visible else "➕  Crear sección nueva en el Excel base"
        )
        if visible:
            self.input_seccion_nueva.setFocus()

    def _seleccionar_seccion_por_nombre(self, nombre: str) -> None:
        for i, s in enumerate(self.secciones):
            if s["nombre"].strip().upper() == nombre.strip().upper():
                idx = self.combo_seccion.findData(s["id"])
                if idx >= 0:
                    self.combo_seccion.blockSignals(True)
                    self.combo_seccion.setCurrentIndex(idx)
                    self.combo_seccion.blockSignals(False)
                    self._poblar_productos_seccion()
                return

    def _crear_seccion(self) -> None:
        if self.procesando():
            return
        if not self.wizard.ctx:
            self.mostrar_status("✗ Primero crea o abre un informe.", "error")
            return
        nombre = self.input_seccion_nueva.text().strip()
        if not nombre:
            self.mostrar_status("✗ Escribe el nombre de la nueva sección.", "error")
            return
        if any(
            s["nombre"].strip().upper() == nombre.upper()
            for s in operaciones.obtener_secciones(self._model)
        ):
            self.mostrar_status(f"✗ Ya existe una sección llamada '{nombre}'.", "error")
            return
        plantilla_id = self.combo_plantilla_seccion.currentData()
        despues_id = self.combo_despues_seccion.currentData()
        if plantilla_id is None or despues_id is None:
            self.mostrar_status("✗ Selecciona el estilo y la sección de referencia.", "error")
            return

        def tarea(log):
            log(f"Agregando sección '{nombre}' al Excel base…")
            model = servicio.cargar_modelo()
            res = operaciones.agregar_seccion(
                model,
                nombre,
                None,
                despues_de_seccion_id=despues_id,
                plantilla_seccion_id=plantilla_id,
            )
            log(f"Sección agregada (encabezado fila {res['fila_encabezado']}).")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(model, log=log)
            return {
                "salidas": [regen["salidas"][0]],
                "resumen": f"Sección '{nombre}' agregada al Excel base",
                "extra": {
                    "respaldo": regen.get("respaldo"),
                    "seccion": nombre,
                    "seccion_agregada": nombre,
                    "fila_encabezado": res["fila_encabezado"],
                },
            }

        self.ocultar_status()
        self._inicio = time.perf_counter()
        self._log_lineas = []
        self._entradas = [str(paths.plantilla_excel())]
        self._seccion_a_seleccionar = nombre
        self._set_ocupado(True)
        worker = Worker(tarea, self)
        worker.log_signal.connect(self._on_log)
        worker.done.connect(self._on_add_done)
        worker.failed.connect(self._on_add_failed)
        self._worker = worker
        worker.start()

    # ------------------------------------------------------------------ agregar
    def _agregar(self) -> None:
        if self.procesando():
            return
        ctx = self.wizard.ctx
        if not ctx:
            self.mostrar_status("✗ Primero crea o abre un informe.", "error")
            return
        if self._actual is None:
            self.mostrar_status("✗ Selecciona un producto de la lista.", "error")
            return
        nombre = self.input_nombre.text().strip()
        if not nombre:
            self.mostrar_status("✗ Escribe el nombre que tendrá el producto en el Excel.", "error")
            return
        seccion = self._seccion_por_id(self.combo_seccion.currentData())
        if not seccion:
            self.mostrar_status("✗ Selecciona la sección donde insertar el producto.", "error")
            return
        es_vacia = not seccion["productos"]
        despues = self.combo_despues.currentData()
        if not es_vacia and despues is None:
            self.mostrar_status("✗ Selecciona el producto después del cual insertarlo.", "error")
            return

        resultado_file = ctx.resultado_file
        json_file = paths.json_productos()
        cand = dict(self._actual)
        seleccion = {
            "nombre_merge": cand["nombre_merge"],
            "nombre_excel": nombre,
            "despues_de_fila": None if es_vacia else int(despues),
            "seccion_id": seccion["id"] if es_vacia else None,
            "guardar_json": self.chk_json.isChecked(),
        }

        def tarea(log):
            log(f"Agregando '{nombre}' al Excel base…")
            model = servicio.cargar_modelo()
            res = np.agregar_seleccionados(model, [seleccion], json_file)
            ag = res["agregados"][0]
            log(f"Producto insertado en la fila {ag['fila']}.")
            if res["json_actualizado"]:
                log("Mapeo JSON actualizado.")
            log("Regenerando Excel base…")
            regen = servicio.regenerar_excel_base(model, log=log)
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

        self.ocultar_status()
        self._inicio = time.perf_counter()
        self._log_lineas = []
        self._entradas = [str(resultado_file), str(json_file)]
        self._set_ocupado(True)
        worker = Worker(tarea, self)
        worker.log_signal.connect(self._on_log)
        worker.done.connect(self._on_add_done)
        worker.failed.connect(self._on_add_failed)
        self._worker = worker
        worker.start()

    def _on_log(self, texto: str) -> None:
        self._log_lineas.append(texto)

    def _on_add_done(self, resultado: dict) -> None:
        duracion = time.perf_counter() - self._inicio
        salidas = resultado.get("salidas", [])
        resumen = resultado.get("resumen", "")
        history.agregar_entrada(
            "nuevos_productos",
            "ok",
            self.wizard.usuario.get("usuario"),
            self._entradas,
            salidas,
            resumen,
            "\n".join(self._log_lineas),
            duracion,
            resultado.get("extra") or {},
            informe_id=self.wizard.informe_id(),
        )
        for salida in salidas:
            if self.wizard.informe_id() is not None:
                informes.registrar_archivo(self.wizard.informe_id(), "nuevos_productos", salida)
        self._worker = None
        seccion_nueva = self._seccion_a_seleccionar
        self._seccion_a_seleccionar = None
        self._cargar(auto_saltar=False, limpiar_status=False)
        self._set_ocupado(False)
        if seccion_nueva:
            self._seleccionar_seccion_por_nombre(seccion_nueva)
            self.input_seccion_nueva.clear()
            self.panel_nueva_seccion.setVisible(False)
            self.btn_mostrar_nueva_seccion.setText("➕  Crear sección nueva en el Excel base")
        self.mostrar_status(f"✓ {resumen} ({duracion:.2f} s)", "ok")

    def _on_add_failed(self, mensaje: str, tb: str) -> None:
        duracion = time.perf_counter() - self._inicio
        history.agregar_entrada(
            "nuevos_productos",
            "error",
            self.wizard.usuario.get("usuario"),
            self._entradas,
            [],
            mensaje,
            "\n".join(self._log_lineas) + "\n" + tb,
            duracion,
            {"error": mensaje},
            informe_id=self.wizard.informe_id(),
        )
        self._worker = None
        self._seccion_a_seleccionar = None
        self._cargar(auto_saltar=False, limpiar_status=False)
        self._set_ocupado(False)
        self.mostrar_status(f"✗ {mensaje}", "error")

    def ejecutar_primario(self) -> None:
        if not self.procesando():
            self.avanzar.emit()


# --------------------------------------------------------------------------- paso final
class PasoFinal(WizardStep):
    def __init__(self, wizard: "GuidedFlow"):
        super().__init__(
            wizard,
            "listo",
            "RESUMEN",
            "¡Informe listo!",
            "Tu informe quedó generado y sus archivos están guardados en su propia carpeta.",
        )
        self.set_primario("Volver al inicio →")

    def construir_cuerpo(self, layout: QVBoxLayout) -> None:
        self.lbl_resumen = QLabel("")
        self.lbl_resumen.setObjectName("wizardInfo")
        self.lbl_resumen.setWordWrap(True)
        self.lbl_resumen.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_resumen.setMinimumWidth(0)
        layout.addWidget(self.lbl_resumen)

        self.metricas_widget = QWidget()
        self.metricas_lay = QHBoxLayout(self.metricas_widget)
        self.metricas_lay.setContentsMargins(0, 0, 0, 0)
        self.metricas_lay.setSpacing(10)
        layout.addWidget(self.metricas_widget)

        self.lbl_archivos = QLabel("Archivos principales")
        self.lbl_archivos.setObjectName("fieldLabel")
        layout.addWidget(self.lbl_archivos)

        self.outputs = OutputList()
        layout.addWidget(self.outputs)

        self.lbl_aviso = QLabel("")
        self.lbl_aviso.setObjectName("wizardWarning")
        self.lbl_aviso.setWordWrap(True)
        self.lbl_aviso.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_aviso.setMinimumWidth(0)
        self.lbl_aviso.setVisible(False)
        layout.addWidget(self.lbl_aviso)

        fila = QHBoxLayout()
        fila.setSpacing(10)
        self.btn_productos = QPushButton("Revisar productos nuevos")
        self.btn_productos.setProperty("variant", "secondary")
        self.btn_productos.setVisible(False)
        self.btn_productos.clicked.connect(lambda: self.wizard.abrir_herramienta.emit("nuevos_productos"))
        self.btn_archivos = QPushButton("Ver archivos del informe")
        self.btn_archivos.setProperty("variant", "secondary")
        self.btn_archivos.clicked.connect(lambda: self.wizard.abrir_herramienta.emit("archivos"))
        self.btn_nuevo = QPushButton("Crear otro informe")
        self.btn_nuevo.setProperty("variant", "secondary")
        self.btn_nuevo.clicked.connect(self.wizard.iniciar_nuevo)
        fila.addWidget(self.btn_productos)
        fila.addWidget(self.btn_archivos)
        fila.addWidget(self.btn_nuevo)
        fila.addStretch(1)
        layout.addLayout(fila)

    def _limpiar_metricas(self) -> None:
        while self.metricas_lay.count():
            item = self.metricas_lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _metrica(self, texto: str) -> QLabel:
        lbl = QLabel(texto)
        lbl.setObjectName("wizardMetric")
        lbl.setAlignment(Qt.AlignCenter)
        return lbl

    def al_entrar(self) -> None:
        self.ocultar_status()
        informe = self.wizard.informe
        ctx = self.wizard.ctx
        if not informe or not ctx:
            self.lbl_resumen.setText("No hay un informe activo.")
            self.outputs.set_salidas([])
            self.metricas_widget.setVisible(False)
            self.lbl_aviso.setVisible(False)
            self.btn_productos.setVisible(False)
            return

        self.lbl_subtitulo.setText(
            f"El informe «{informe['nombre']}» quedó generado y sus archivos están guardados en su carpeta."
        )
        self.lbl_resumen.setText(
            f"<b>{informe['nombre']}</b> · fecha {informe.get('fecha_reporte', '')}"
            + (f"<br><span style='color:#64748b'>{informe.get('descripcion', '')}</span>"
               if informe.get("descripcion") else "")
        )

        # resultado de la generación (de esta sesión o del historial)
        resultado = self.wizard.resultados.get("excel")
        extra = {}
        if resultado:
            extra = resultado.get("extra") or {}
        else:
            recientes = history.ultimas("auto", 1, informe_id=informe["id"])
            if recientes:
                extra = recientes[0].get("extra") or {}

        self._limpiar_metricas()
        if extra:
            filas = extra.get("filas")
            con_datos = extra.get("con_datos")
            sin_datos = extra.get("sin_datos") or []
            sobrantes = extra.get("sobrantes") or []
            if filas is not None:
                self.metricas_lay.addWidget(self._metrica(f"{filas}\nfilas"))
                self.metricas_lay.addWidget(self._metrica(f"{con_datos or 0}\ncon datos"))
                self.metricas_lay.addWidget(self._metrica(f"{len(sin_datos)}\nsin datos"))
                self.metricas_lay.addWidget(self._metrica(f"{len(sobrantes)}\nsobrantes"))
                self.metricas_lay.addStretch(1)
                self.metricas_widget.setVisible(True)
            else:
                self.metricas_widget.setVisible(False)
            if sobrantes:
                nombres = ", ".join(str(n) for n in sobrantes[:4])
                if len(sobrantes) > 4:
                    nombres += ", …"
                self.lbl_aviso.setText(
                    f"⚠ {len(sobrantes)} producto(s) de resultado.csv no están en el Excel base: {nombres}. "
                    "Puedes agregarlos desde «Productos nuevos» y luego volver atrás para regenerar el Excel."
                )
                self.lbl_aviso.setVisible(True)
                self.btn_productos.setVisible(True)
            else:
                self.lbl_aviso.setVisible(False)
                self.btn_productos.setVisible(False)
        else:
            self.metricas_widget.setVisible(False)
            self.lbl_aviso.setVisible(False)
            self.btn_productos.setVisible(False)

        salidas: list[str] = []
        if ctx.informes_dir.is_dir():
            excels = sorted(
                [p for p in ctx.informes_dir.iterdir() if p.is_file() and p.suffix.lower() == ".xlsx"],
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if excels:
                salidas.append(str(excels[0]))
        if ctx.resultado_file.exists():
            salidas.append(str(ctx.resultado_file))
        self.outputs.set_salidas(salidas)
        self.lbl_archivos.setVisible(bool(salidas))
        self.outputs.setVisible(bool(salidas))

    def ejecutar_primario(self) -> None:
        self.wizard.salir_a_inicio.emit()


# --------------------------------------------------------------------------- flujo guiado
class GuidedFlow(QWidget):
    salir_a_inicio = Signal()
    informe_cambiado = Signal(object)
    abrir_herramienta = Signal(str)

    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.informe: dict | None = None
        self.ctx: informes.ReportContext | None = None
        self.resultados: dict[str, dict] = {}
        self._ruta: list[str] = []
        self._pasos: dict[str, WizardStep] = {}
        self._omitidos: set[str] = set()
        self._clave_actual: str | None = None
        self._saltar_si_vacio = True
        self._construir()

    # ------------------------------------------------------------------ construcción
    def _construir(self) -> None:
        self.setObjectName("wizardRoot")
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # cabecera con progreso, centrada y siempre visible
        header = QWidget()
        header.setObjectName("wizardHeader")
        h = QHBoxLayout(header)
        h.setContentsMargins(24, 16, 24, 6)
        h.addStretch(1)
        caja = QWidget()
        caja.setMaximumWidth(860)
        vc = QVBoxLayout(caja)
        vc.setContentsMargins(0, 0, 0, 0)
        vc.setSpacing(8)
        self.lbl_paso = QLabel("")
        self.lbl_paso.setObjectName("wizardStepCount")
        self.progress = QProgressBar()
        self.progress.setObjectName("wizardProgress")
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        vc.addWidget(self.lbl_paso)
        vc.addWidget(self.progress)
        h.addWidget(caja, 20)
        h.addStretch(1)
        raiz.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        cont = QWidget()
        cont.setObjectName("wizardContent")
        cont.setStyleSheet("QWidget#wizardContent { background: transparent; }")
        scroll.setWidget(cont)
        raiz.addWidget(scroll, 1)

        hc = QHBoxLayout(cont)
        hc.setContentsMargins(24, 12, 24, 28)
        hc.addStretch(1)
        self.columna = QWidget()
        self.columna.setMaximumWidth(860)
        col_lay = QVBoxLayout(self.columna)
        col_lay.setContentsMargins(0, 0, 0, 0)
        col_lay.setSpacing(0)
        self.stack = QStackedWidget()
        col_lay.addWidget(self.stack)
        hc.addWidget(self.columna, 20)
        hc.addStretch(1)

    # ------------------------------------------------------------------ ciclo de vida
    def _limpiar(self) -> None:
        self._timer_stop_todos()
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self._pasos = {}
        self._ruta = []
        self._omitidos = set()
        self._clave_actual = None
        self.resultados = {}

    def _timer_stop_todos(self) -> None:
        for paso in list(getattr(self, "_pasos", {}).values()):
            timer = getattr(paso, "_timer_avance", None)
            if timer is not None:
                timer.stop()

    def limpiar(self) -> None:
        """Deja el asistente vacío (por ejemplo, si se elimina el informe activo)."""
        self._limpiar()
        self.informe = None
        self.ctx = None
        self.lbl_paso.setText("")
        self.progress.setValue(0)

    def iniciar_nuevo(self) -> None:
        self._limpiar()
        self.informe = None
        self.ctx = None
        self._ruta = ["datos", "ventas", "stock", "productos", "excel", "listo"]
        paso = PasoDatos(self)
        self._conectar(paso)
        self._pasos["datos"] = paso
        self.stack.addWidget(paso)
        self.informe_cambiado.emit(None)
        self._mostrar_paso("datos")

    def abrir_informe(self, informe: dict) -> None:
        self._limpiar()
        self.informe = informe
        self.ctx = informes.contexto(informe)
        self._ruta = ["ventas", "stock", "productos", "excel", "listo"]
        self._crear_pasos_restantes()
        inicio = flujo.primer_paso_pendiente(informe)
        if inicio not in self._pasos:
            inicio = "ventas"
        self._mostrar_paso(inicio)

    def _crear_pasos_restantes(self) -> None:
        for clave, clase in (
            ("ventas", PasoVentas),
            ("stock", PasoStock),
            ("productos", PasoProductos),
            ("excel", PasoExcel),
            ("listo", PasoFinal),
        ):
            if clave in self._pasos:
                continue
            paso = clase(self)
            self._conectar(paso)
            self._pasos[clave] = paso
            self.stack.addWidget(paso)

    def _conectar(self, paso: WizardStep) -> None:
        paso.avanzar.connect(lambda s=paso: self._avanzar_desde(s))
        paso.atras.connect(lambda s=paso: self._volver_desde(s))
        if isinstance(paso, PasoDatos):
            paso.creado.connect(self._on_informe_creado)

    def _on_informe_creado(self, informe: dict) -> None:
        self.informe = informe
        self.ctx = informes.contexto(informe)
        self.resultados = {}
        self._crear_pasos_restantes()
        self.informe_cambiado.emit(informe)
        inicio = flujo.primer_paso_pendiente(informe)
        if inicio not in self._pasos:
            inicio = "ventas"
        self._mostrar_paso(inicio)

    # ------------------------------------------------------------------ navegación
    def _mostrar_paso(self, clave: str, auto_saltar: bool = True) -> None:
        paso = self._pasos.get(clave)
        if paso is None:
            return
        self._clave_actual = clave
        self.stack.setCurrentWidget(paso)
        self._actualizar_progreso()
        if isinstance(paso, ProcessStep):
            paso.marcar_hecho_si_ya()
        self.refrescar_navegacion()
        self._saltar_si_vacio = auto_saltar
        try:
            paso.al_entrar()
        finally:
            self._saltar_si_vacio = True

    def ir_a_paso(self, clave: str) -> None:
        """Muestra un paso existente del recorrido (sin saltar automáticamente)."""
        if clave in self._pasos:
            self._mostrar_paso(clave, auto_saltar=False)

    def _puede_atras(self, clave: str | None) -> bool:
        if clave is None:
            return False
        return clave in ("stock", "productos", "excel", "listo")

    def _paso_anterior(self, clave: str) -> str | None:
        if clave not in self._ruta:
            return None
        i = self._ruta.index(clave)
        while i > 0:
            i -= 1
            cand = self._ruta[i]
            if cand == "datos":
                continue
            if cand in self._omitidos:
                continue
            if cand in self._pasos:
                return cand
        return None

    def refrescar_navegacion(self) -> None:
        paso = self._pasos.get(self._clave_actual or "")
        if paso is None:
            return
        puede = self._puede_atras(self._clave_actual)
        if paso.procesando():
            puede = False
        paso.set_puede_atras(puede)
        if isinstance(paso, ProcessStep):
            paso.btn_repetir.setVisible(
                bool(paso._ya_terminado) and not paso.procesando()
            )

    def _actualizar_progreso(self) -> None:
        if not self._ruta or self._clave_actual is None:
            return
        total = len(self._ruta)
        idx = self._ruta.index(self._clave_actual) + 1
        etiqueta = flujo.ETIQUETAS.get(self._clave_actual, "")
        self.lbl_paso.setText(f"Paso {idx} de {total}  ·  {etiqueta}")
        self.progress.setValue(int(round(100 * idx / total)))

    def _avanzar_desde(self, paso: WizardStep) -> None:
        if self.stack.currentWidget() is not paso:
            return
        if paso.procesando():
            return
        clave = self._clave_actual
        if clave is None:
            return
        if clave == "listo":
            self.salir_a_inicio.emit()
            return
        i = self._ruta.index(clave)
        for cand in self._ruta[i + 1:]:
            if cand in self._pasos:
                self._mostrar_paso(cand)
                return

    def _volver_desde(self, paso: WizardStep) -> None:
        if self.stack.currentWidget() is not paso or paso.procesando():
            return
        prev = self._paso_anterior(self._clave_actual or "")
        if prev:
            self._mostrar_paso(prev, auto_saltar=False)

    # ------------------------------------------------------------------ API para los pasos
    def informe_id(self) -> int | None:
        return self.informe["id"] if self.informe else None

    def paso_hecho(self, clave: str) -> bool:
        if not self.informe:
            return False
        estado = flujo.estado_pasos(self.informe)
        return bool(estado.get(clave, False))

    def registrar_resultado(self, clave: str, resultado: dict) -> None:
        self.resultados[clave] = resultado

    def marcar_omitido(self, clave: str) -> None:
        self._omitidos.add(clave)

    def tiene_tarea(self) -> bool:
        return any(p.procesando() for p in self._pasos.values())

    def paso_actual(self) -> WizardStep | None:
        return self._pasos.get(self._clave_actual or "")
