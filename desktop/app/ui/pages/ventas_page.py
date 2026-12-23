"""Página del proceso 1: Ventas."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QLabel, QSizePolicy

from ...core import ventas
from ..widgets import FilePicker
from .base_page import ProcessPage


class VentasPage(ProcessPage):
    proceso = "ventas"
    titulo = "Ventas"
    descripcion = (
        "Genera las tablas ventas, sucursales y montos (.csv) a partir del archivo de ventas "
        "descargado de Tibco. Los archivos se guardan en la carpeta ventas_mod del informe activo."
    )
    icono = "🧾"

    def construir_formulario(self, form) -> None:
        lbl = QLabel("Archivo de ventas")
        lbl.setObjectName("fieldLabel")
        self.picker_input = FilePicker(
            None,
            filtro="Archivos Excel (*.xls *.xlsx);;Todos los archivos (*)",
        )
        form.addRow(lbl, self.picker_input)

        lbl_out = QLabel("Carpeta de salida del informe")
        lbl_out.setObjectName("fieldLabel")
        self.lbl_salida = QLabel("")
        self.lbl_salida.setObjectName("hint")
        self.lbl_salida.setWordWrap(True)
        self.lbl_salida.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_salida.setMinimumWidth(0)
        form.addRow(lbl_out, self.lbl_salida)

    def al_cambiar_informe(self) -> None:
        if self.ctx:
            self.picker_input.set_ruta(self.ctx.ventas_input_file)
            self.lbl_salida.setText(str(self.ctx.ventas_mod_dir))
        else:
            self.picker_input.set_ruta(None)
            self.lbl_salida.setText("Abre o crea un informe para comenzar.")

    def preparar(self):
        if not self.ctx:
            raise ValueError("Primero abre o crea un informe.")
        if not self.picker_input.texto():
            raise ValueError("Selecciona el archivo de ventas (.xls).")
        entrada = Path(self.picker_input.texto())
        if not entrada.exists():
            raise FileNotFoundError(f"No existe el archivo: {entrada}")
        salida = self.ctx.ventas_mod_dir
        fn = lambda log: ventas.run_ventas(entrada, salida, log)  # noqa: E731
        return fn, [str(entrada)]
