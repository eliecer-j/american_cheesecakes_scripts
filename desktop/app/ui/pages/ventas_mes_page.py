"""Sección independiente: Ventas del Mes (no hace parte del flujo de informes)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QLabel, QSizePolicy

from ...core import ajustes, ventas_mes
from ..widgets import FilePicker
from .base_page import ProcessPage


class VentasMesPage(ProcessPage):
    proceso = "ventas_mes"
    usa_informe = False
    titulo = "Ventas del Mes"
    descripcion = (
        "Módulo independiente de los informes. Toma el archivo de movimientos de caja (.xlsx) y genera "
        "resultados.xlsx con la tabla pivotada por sucursal y fecha. Las facturas anuladas se toman con valor cero."
    )
    icono = "📅"

    def __init__(self, usuario: dict, parent=None):
        self._salida_default: Path | None = None
        super().__init__(usuario, parent)
        self.aplicar_ajustes()

    def construir_formulario(self, form) -> None:
        lbl1 = QLabel("Archivo de ventas del mes (.xlsx)")
        lbl1.setObjectName("fieldLabel")
        self.picker_input = FilePicker(
            None,
            filtro="Archivos Excel (*.xlsx);;Todos los archivos (*)",
            placeholder="Selecciona el archivo .xlsx (hoja «Movimiento Caja Rango Fechas»)…",
        )
        form.addRow(lbl1, self.picker_input)

        lbl2 = QLabel("Archivo de salida")
        lbl2.setObjectName("fieldLabel")
        self.picker_salida = FilePicker(
            None,
            modo="save",
            filtro="Archivos Excel (*.xlsx);;Todos los archivos (*)",
        )
        form.addRow(lbl2, self.picker_salida)

        hint = QLabel(
            "Este proceso no pertenece a ningún informe: su salida se guarda en la ruta configurada aquí "
            "(por defecto data/ventas_compilatorio/resultados.xlsx). Puedes cambiarla en ⚙️ Ajustes."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        hint.setMinimumWidth(0)
        form.addRow("", hint)

    def aplicar_ajustes(self) -> None:
        nueva = ajustes.ventas_mes_salida_path()
        actual = self.picker_salida.texto()
        if not actual or (self._salida_default is not None and Path(actual) == self._salida_default):
            self.picker_salida.set_ruta(nueva)
        self._salida_default = nueva

    def preparar(self):
        if not self.picker_input.texto():
            raise ValueError("Selecciona el archivo de ventas del mes (.xlsx).")
        entrada = Path(self.picker_input.texto())
        if not self.picker_salida.texto():
            raise ValueError("Indica el archivo de salida.")
        salida = Path(self.picker_salida.texto())
        if not entrada.exists():
            raise FileNotFoundError(f"No existe el archivo: {entrada}")
        fn = lambda log: ventas_mes.run_ventas_mes(entrada, salida, log)  # noqa: E731
        return fn, [str(entrada)]
