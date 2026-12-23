"""Página del proceso 3: Informe Excel."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QLabel

from ...core import auto, paths
from ..widgets import FilePicker
from .base_page import ProcessPage


class AutoPage(ProcessPage):
    proceso = "auto"
    titulo = "Informe Excel"
    descripcion = (
        "Copia la hoja base_0_navidad, llena las ventas y el stock de cada producto con los datos de "
        "resultado.csv y guarda el informe en la carpeta informes del informe activo. También lista los "
        "productos sin datos o sobrantes."
    )
    icono = "📊"

    def construir_formulario(self, form) -> None:
        lbl0 = QLabel("Plantilla del Excel base (catálogo maestro)")
        lbl0.setObjectName("fieldLabel")
        self.picker_modelo = FilePicker(
            paths.plantilla_excel(), filtro="Plantilla JSON (*.json);;Todos los archivos (*)"
        )
        form.addRow(lbl0, self.picker_modelo)

        lbl1 = QLabel("Resultado del merge del informe")
        lbl1.setObjectName("fieldLabel")
        self.picker_resultado = FilePicker(
            None, filtro="Archivos CSV (*.csv);;Todos los archivos (*)"
        )
        form.addRow(lbl1, self.picker_resultado)

        lbl2 = QLabel("Mapeo de productos (JSON maestro)")
        lbl2.setObjectName("fieldLabel")
        self.picker_json = FilePicker(
            paths.json_productos(), filtro="Archivos JSON (*.json);;Todos los archivos (*)"
        )
        form.addRow(lbl2, self.picker_json)

        lbl3 = QLabel("Carpeta de informes del informe")
        lbl3.setObjectName("fieldLabel")
        self.picker_salida = FilePicker(None, directorio=True)
        form.addRow(lbl3, self.picker_salida)

    def al_cambiar_informe(self) -> None:
        if self.ctx:
            self.picker_modelo.set_ruta(paths.plantilla_excel())
            self.picker_resultado.set_ruta(self.ctx.resultado_file)
            self.picker_json.set_ruta(paths.json_productos())
            self.picker_salida.set_ruta(self.ctx.informes_dir)
        else:
            for picker in (self.picker_resultado, self.picker_salida):
                picker.set_ruta(None)

    def preparar(self):
        if not self.ctx:
            raise ValueError("Primero abre o crea un informe.")
        modelo = Path(self.picker_modelo.texto())
        resultado = Path(self.picker_resultado.texto())
        mapeo = Path(self.picker_json.texto())
        salida = Path(self.picker_salida.texto())
        if not self.picker_modelo.texto() or not self.picker_resultado.texto() or not self.picker_json.texto() or not self.picker_salida.texto():
            raise ValueError("Completa todas las rutas para generar el informe.")
        for ruta, nombre in ((modelo, "plantilla"), (resultado, "resultado.csv"), (mapeo, "mapeo JSON")):
            if not ruta.exists():
                raise FileNotFoundError(f"No existe el archivo de {nombre}: {ruta}")
        fn = lambda log: auto.run_auto(modelo, resultado, mapeo, salida, log)  # noqa: E731
        return fn, [str(modelo), str(resultado), str(mapeo)]
