"""Módulo de Ajustes: parametrización de la aplicación (persistida en SQLite)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...core import ajustes, paths
from ..widgets import Card, FilePicker, abrir_carpeta


class AjustesPage(QWidget):
    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self._construir()
        self.refresh()

    # ------------------------------------------------------------------ construcción
    @staticmethod
    def _label(texto: str) -> QLabel:
        lbl = QLabel(texto)
        lbl.setObjectName("fieldLabel")
        return lbl

    @staticmethod
    def _hint(texto: str) -> QLabel:
        lbl = QLabel(texto)
        lbl.setObjectName("hint")
        lbl.setWordWrap(True)
        lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lbl.setMinimumWidth(0)
        return lbl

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

        titulo = QLabel("Ajustes")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel(
            "Parametriza el comportamiento de la aplicación. Los cambios se guardan en la base de datos SQLite "
            "y se aplican a los nuevos informes, exportaciones y procesos."
        )
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self.feedback = QLabel("")
        self.feedback.setObjectName("statusBanner")
        self.feedback.setProperty("estado", "ok")
        self.feedback.setWordWrap(True)
        self.feedback.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.feedback.setMinimumWidth(0)
        self.feedback.setVisible(False)
        lay.addWidget(self.feedback)

        # ---------------- Informes
        card_inf = Card("Informes")
        form = QFormLayout()
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(10)
        self.input_prefijo_informe = QLineEdit()
        self.input_prefijo_informe.setPlaceholderText("informe_")
        form.addRow(self._label("Prefijo del nombre de los informes"), self.input_prefijo_informe)
        self.picker_stock_semilla = FilePicker(
            None, filtro="Archivos de texto (*.txt *.csv);;Todos los archivos (*)"
        )
        self.picker_stock_semilla.edit.setPlaceholderText(str(paths.stock_file()))
        form.addRow(self._label("Stock semilla para nuevos informes"), self.picker_stock_semilla)
        card_inf.layout_v.addLayout(form)
        card_inf.layout_v.addWidget(
            self._hint(
                f"Ej.: con el prefijo 'informe_' los informes se nombran informe_AAAA-MM-DD. "
                f"Si el stock semilla queda vacío se usa {paths.stock_file()}."
            )
        )
        lay.addWidget(card_inf)

        # ---------------- Informe Excel
        card_auto = Card("Informe Excel (exportación)")
        form2 = QFormLayout()
        form2.setHorizontalSpacing(18)
        form2.setVerticalSpacing(10)
        self.input_auto_prefijo = QLineEdit()
        self.input_auto_prefijo.setPlaceholderText("base_0_")
        form2.addRow(self._label("Prefijo del archivo generado"), self.input_auto_prefijo)
        self.input_auto_sufijo = QLineEdit()
        self.input_auto_sufijo.setPlaceholderText("_modificado")
        form2.addRow(self._label("Sufijo del archivo generado"), self.input_auto_sufijo)
        self.input_hoja_base = QLineEdit()
        self.input_hoja_base.setPlaceholderText("base_0_navidad")
        form2.addRow(self._label("Hoja base de la plantilla"), self.input_hoja_base)
        self.input_hoja_salida = QLineEdit()
        self.input_hoja_salida.setPlaceholderText("modificado")
        self.input_hoja_salida.setMaxLength(31)
        form2.addRow(self._label("Nombre de la hoja exportada"), self.input_hoja_salida)
        card_auto.layout_v.addLayout(form2)
        card_auto.layout_v.addWidget(
            self._hint(
                "El archivo exportado contiene únicamente la hoja de salida (por defecto 'modificado'), "
                "con los datos del informe ya llenos. El nombre del archivo será: prefijo + fecha/hora + sufijo."
            )
        )
        lay.addWidget(card_auto)

        # ---------------- Base Excel
        card_base = Card("Base Excel")
        self.chk_respaldo = QCheckBox("Respaldo automático al regenerar el Excel base")
        self.chk_respaldo.setToolTip("Crear una copia de respaldo en data/base/backups antes de regenerar el Excel base")
        card_base.layout_v.addWidget(self.chk_respaldo)
        card_base.layout_v.addWidget(
            self._hint("Los respaldos se guardan en data/base/backups.")
        )
        lay.addWidget(card_base)

        # ---------------- Historial
        card_hist = Card("Historial")
        form3 = QFormLayout()
        form3.setHorizontalSpacing(18)
        form3.setVerticalSpacing(10)
        self.spin_historial_max = QSpinBox()
        self.spin_historial_max.setRange(20, 5000)
        self.spin_historial_max.setSingleStep(10)
        self.spin_historial_max.setSuffix(" entradas")
        form3.addRow(self._label("Máximo de ejecuciones a conservar"), self.spin_historial_max)
        card_hist.layout_v.addLayout(form3)
        lay.addWidget(card_hist)

        # ---------------- Ventas del Mes
        card_vm = Card("Ventas del Mes")
        form4 = QFormLayout()
        form4.setHorizontalSpacing(18)
        form4.setVerticalSpacing(10)
        self.picker_ventas_mes = FilePicker(
            None,
            modo="save",
            filtro="Archivos Excel (*.xlsx);;Todos los archivos (*)",
        )
        self.picker_ventas_mes.edit.setPlaceholderText(
            str(paths.ventas_compilatorio_dir() / "resultados.xlsx")
        )
        form4.addRow(self._label("Archivo de salida por defecto"), self.picker_ventas_mes)
        card_vm.layout_v.addLayout(form4)
        card_vm.layout_v.addWidget(
            self._hint(
                "Ventas del Mes es un módulo independiente de los informes. Si queda vacío se usa "
                "data/ventas_compilatorio/resultados.xlsx."
            )
        )
        lay.addWidget(card_vm)

        # ---------------- Datos
        card_datos = Card("Datos")
        self.lbl_datos = QLabel("")
        self.lbl_datos.setObjectName("hint")
        self.lbl_datos.setWordWrap(True)
        self.lbl_datos.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_datos.setMinimumWidth(0)
        card_datos.layout_v.addWidget(self.lbl_datos)
        btn_datos = QPushButton("📂  Abrir carpeta de datos")
        btn_datos.setProperty("variant", "secondary")
        btn_datos.clicked.connect(lambda: abrir_carpeta(paths.data_dir()))
        fila_datos = QHBoxLayout()
        fila_datos.addWidget(btn_datos)
        fila_datos.addStretch(1)
        card_datos.layout_v.addLayout(fila_datos)
        lay.addWidget(card_datos)

        # ---------------- acciones
        fila_acc = QHBoxLayout()
        fila_acc.setSpacing(10)
        self.btn_guardar = QPushButton("💾  Guardar ajustes")
        self.btn_guardar.setMinimumHeight(40)
        self.btn_guardar.clicked.connect(self._guardar)
        self.btn_restablecer = QPushButton("↺  Restablecer valores")
        self.btn_restablecer.setProperty("variant", "secondary")
        self.btn_restablecer.setMinimumHeight(40)
        self.btn_restablecer.clicked.connect(self._restablecer)
        fila_acc.addWidget(self.btn_guardar)
        fila_acc.addWidget(self.btn_restablecer)
        fila_acc.addStretch(1)
        lay.addLayout(fila_acc)
        lay.addStretch(1)

        # campos flexibles para que el formulario no desborde en ventanas angostas o con fuente grande
        for campo in (
            self.input_prefijo_informe,
            self.input_auto_prefijo,
            self.input_auto_sufijo,
            self.input_hoja_base,
            self.input_hoja_salida,
            self.spin_historial_max,
        ):
            campo.setMinimumWidth(80)
            campo.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for picker in (self.picker_stock_semilla, self.picker_ventas_mes):
            picker.setMinimumWidth(140)
            picker.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    # ------------------------------------------------------------------ datos
    def refresh(self) -> None:
        valores = ajustes.obtener_todo()
        self.input_prefijo_informe.setText(valores.get("informe_prefijo", "informe_"))
        stock = valores.get("stock_semilla", "")
        self.picker_stock_semilla.set_ruta(stock if stock else None)
        self.input_auto_prefijo.setText(valores.get("auto_prefijo_archivo", "base_0_"))
        self.input_auto_sufijo.setText(valores.get("auto_sufijo_archivo", "_modificado"))
        self.input_hoja_base.setText(valores.get("auto_hoja_base", "base_0_navidad"))
        self.input_hoja_salida.setText(valores.get("auto_hoja_salida", "modificado"))
        self.chk_respaldo.setChecked(ajustes.como_bool(valores.get("base_respaldo_auto", "1")))
        try:
            self.spin_historial_max.setValue(int(valores.get("historial_max", "200")))
        except Exception:
            self.spin_historial_max.setValue(200)
        vm = valores.get("ventas_mes_salida", "")
        self.picker_ventas_mes.set_ruta(vm if vm else None)
        self.lbl_datos.setText(
            f"Carpeta de datos: {paths.data_dir()}\n"
            f"Base de datos SQLite: {paths.db_file()}\n"
            f"Plantilla del Excel base: {paths.plantilla_excel()}"
        )

    # ------------------------------------------------------------------ acciones
    def _mostrar_feedback(self, texto: str, estado: str = "ok") -> None:
        self.feedback.setProperty("estado", estado)
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.feedback.setText(texto)
        self.feedback.setVisible(True)

    def _guardar(self) -> None:
        prefijo = self.input_prefijo_informe.text().strip()
        if not prefijo:
            self._mostrar_feedback("El prefijo de informes no puede estar vacío.", "error")
            return
        stock = self.picker_stock_semilla.texto()
        if stock and not Path(stock).exists():
            self._mostrar_feedback(f"El archivo de stock semilla no existe: {stock}", "error")
            return
        hoja_base = self.input_hoja_base.text().strip() or "base_0_navidad"
        hoja_salida = self.input_hoja_salida.text().strip() or "modificado"
        if len(hoja_salida) > 31:
            self._mostrar_feedback("El nombre de la hoja exportada no puede superar 31 caracteres.", "error")
            return
        vm = self.picker_ventas_mes.texto()
        if vm and not vm.lower().endswith(".xlsx"):
            self._mostrar_feedback("El archivo de salida de Ventas del Mes debe terminar en .xlsx.", "error")
            return
        try:
            ajustes.guardar(
                {
                    "informe_prefijo": prefijo,
                    "stock_semilla": stock,
                    "auto_prefijo_archivo": self.input_auto_prefijo.text(),
                    "auto_sufijo_archivo": self.input_auto_sufijo.text(),
                    "auto_hoja_base": hoja_base,
                    "auto_hoja_salida": hoja_salida,
                    "base_respaldo_auto": self.chk_respaldo.isChecked(),
                    "historial_max": str(self.spin_historial_max.value()),
                    "ventas_mes_salida": vm,
                }
            )
        except Exception as exc:  # noqa: BLE001
            self._mostrar_feedback(f"No se pudieron guardar los ajustes: {exc}", "error")
            return
        self.refresh()
        self._mostrar_feedback("✓ Ajustes guardados correctamente.", "ok")

    def _restablecer(self) -> None:
        resp = QMessageBox.question(
            self,
            "Restablecer ajustes",
            "¿Restablecer todos los ajustes a sus valores por defecto?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return
        ajustes.restablecer()
        self.refresh()
        self._mostrar_feedback("Ajustes restablecidos a los valores por defecto.", "info")
