"""Página del proceso 2: Unir Stock."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QPushButton, QSizePolicy, QWidget

from ...core import merge
from ..widgets import FilePicker, abrir_en_bloc_de_notas
from .base_page import ProcessPage


class MergePage(ProcessPage):
    proceso = "merge"
    titulo = "Unir Stock"
    descripcion = (
        "Une las ventas generadas con el archivo de stock (test_stock.txt) y crea "
        "resultado/resultado.csv del informe activo con ventas y stock por sucursal."
    )
    icono = "🔗"

    def construir_formulario(self, form) -> None:
        lbl1 = QLabel("Archivo de stock")
        lbl1.setObjectName("fieldLabel")
        self.picker_stock = FilePicker(
            None, filtro="Archivos de texto (*.txt *.csv);;Todos los archivos (*)"
        )
        form.addRow(lbl1, self.picker_stock)
        self.btn_notas = QPushButton("📝  Abrir en Bloc de notas")
        self.btn_notas.setProperty("variant", "secondary")
        self.btn_notas.setToolTip("Abrir el archivo de stock en el Bloc de notas para editarlo y guardarlo")
        self.btn_notas.clicked.connect(self._abrir_stock_notas)

        lbl2 = QLabel("Archivo de ventas (.csv)")
        lbl2.setObjectName("fieldLabel")
        self.picker_ventas = FilePicker(
            None, filtro="Archivos CSV (*.csv);;Todos los archivos (*)"
        )
        form.addRow(lbl2, self.picker_ventas)

        lbl3 = QLabel("Archivo de salida")
        lbl3.setObjectName("fieldLabel")
        self.picker_salida = FilePicker(
            None,
            modo="save",
            filtro="Archivos CSV (*.csv);;Todos los archivos (*)",
        )
        form.addRow(lbl3, self.picker_salida)

        hint = QLabel(
            "Puedes editar el stock desde la app con el Bloc de notas: guarda los cambios y luego ejecuta Unir Stock."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint.setMinimumWidth(0)
        contenedor_stock = QWidget()
        fila_stock = QHBoxLayout(contenedor_stock)
        fila_stock.setContentsMargins(0, 0, 0, 0)
        fila_stock.setSpacing(10)
        fila_stock.addWidget(hint, 1)
        fila_stock.addWidget(self.btn_notas)
        form.addRow("", contenedor_stock)

    def al_cambiar_informe(self) -> None:
        if self.ctx:
            self.picker_stock.set_ruta(self.ctx.stock_file)
            self.picker_ventas.set_ruta(self.ctx.ventas_mod_dir / "ventas.csv")
            self.picker_salida.set_ruta(self.ctx.resultado_file)
            self.btn_notas.setEnabled(True)
        else:
            for picker in (self.picker_stock, self.picker_ventas, self.picker_salida):
                picker.set_ruta(None)
            self.btn_notas.setEnabled(False)

    def _abrir_stock_notas(self) -> None:
        if not self.picker_stock.texto():
            QMessageBox.information(self, "Sin archivo de stock", "Selecciona primero el archivo de stock (.txt).")
            return
        ruta = Path(self.picker_stock.texto())
        if not ruta.exists():
            QMessageBox.warning(self, "Archivo no encontrado", f"El archivo de stock no existe:\n{ruta}")
            return
        if not abrir_en_bloc_de_notas(ruta):
            QMessageBox.warning(self, "No se pudo abrir", f"No se pudo abrir el archivo en el Bloc de notas:\n{ruta}")

    def preparar(self):
        if not self.ctx:
            raise ValueError("Primero abre o crea un informe.")
        stock = Path(self.picker_stock.texto())
        ventas = Path(self.picker_ventas.texto())
        salida = Path(self.picker_salida.texto())
        if not self.picker_stock.texto() or not self.picker_ventas.texto() or not self.picker_salida.texto():
            raise ValueError("Completa las tres rutas: stock, ventas y archivo de salida.")
        if not stock.exists():
            raise FileNotFoundError(f"No existe el archivo de stock: {stock}")
        if not ventas.exists():
            raise FileNotFoundError(f"No existe el archivo de ventas: {ventas}")
        fn = lambda log: merge.run_merge(stock, ventas, salida, log)  # noqa: E731
        return fn, [str(stock), str(ventas)]
