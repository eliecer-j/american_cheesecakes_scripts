"""Generador del libro Excel base a partir del modelo declarativo (plantilla JSON)."""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook

from .estilos import (
    aplicar_estilo,
    color_a_dict,
    color_desde_dict,
    estilo_celda_a_dict,
    estilo_celda_desde_dict,
)

SHEET_NAME_DEFAULT = "base_0_navidad"


# --------------------------------------------------------------------------- carga / guardado
def load_model(path: str | Path) -> dict:
    path = Path(path)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_model(model: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(model, f, ensure_ascii=False, separators=(",", ":"))


# --------------------------------------------------------------------------- utilidades de modelo
def get_sheet(model: dict, nombre: str | None = None) -> dict:
    nombre = nombre or SHEET_NAME_DEFAULT
    for hoja in model["hojas"]:
        if hoja["nombre"] == nombre:
            return hoja
    raise KeyError(f"No existe la hoja '{nombre}' en la plantilla")


def es_formula(valor) -> bool:
    return isinstance(valor, str) and valor.startswith("=")


# --------------------------------------------------------------------------- render
_PAGE_SETUP_FIELDS = (
    "orientation",
    "paperSize",
    "scale",
    "fitToWidth",
    "fitToHeight",
    "firstPageNumber",
    "useFirstPageNumber",
    "draft",
    "pageOrder",
    "blackAndWhite",
    "horizontalDpi",
    "verticalDpi",
    "copies",
)
_MARGIN_FIELDS = ("left", "right", "top", "bottom", "header", "footer")
_PRINT_OPTIONS_FIELDS = ("horizontalCentered", "verticalCentered", "headings", "gridLines")
_SHEET_FORMAT_FIELDS = (
    "baseColWidth",
    "defaultColWidth",
    "defaultRowHeight",
    "customHeight",
    "zeroHeight",
    "thickTop",
    "thickBottom",
    "outlineLevelRow",
    "outlineLevelCol",
)


def build_workbook(model: dict) -> Workbook:
    """Construye un ``Workbook`` de openpyxl replicando el modelo (valores, fórmulas, estilos, merges)."""
    estilos = [estilo_celda_desde_dict(e) for e in model.get("estilos", [])]
    wb = Workbook()
    wb.remove(wb.active)
    if model.get("calc_full_on_load") is not None and wb.calculation is not None:
        wb.calculation.fullCalcOnLoad = bool(model["calc_full_on_load"])

    for hoja in model["hojas"]:
        ws = wb.create_sheet(title=hoja["nombre"])

        # filas y celdas
        for r_idx, fila in enumerate(hoja.get("filas", []), start=1):
            alto = fila.get("alto")
            if alto is not None or fila.get("oculta"):
                rd = ws.row_dimensions[r_idx]
                if alto is not None:
                    rd.height = alto
                if fila.get("oculta"):
                    rd.hidden = True
            for col_str, celda in fila.get("celdas", {}).items():
                valor, sidx = celda[0], celda[1]
                cell = ws.cell(row=r_idx, column=int(col_str))
                if valor is not None:
                    cell.value = valor
                if sidx:
                    aplicar_estilo(cell, estilos[sidx - 1])

        # anchos de columna
        for col_letter, dim in hoja.get("columnas", {}).items():
            cd = ws.column_dimensions[col_letter]
            if dim.get("ancho") is not None:
                cd.width = dim["ancho"]
            if dim.get("oculta"):
                cd.hidden = True
            if dim.get("bestFit"):
                cd.bestFit = True

        # celdas combinadas
        for rango in hoja.get("combinadas", []):
            ws.merge_cells(rango)

        # configuración de impresión
        if hoja.get("print_area"):
            ws.print_area = hoja["print_area"]
        if hoja.get("print_title_rows"):
            ws.print_title_rows = hoja["print_title_rows"]
        if hoja.get("print_title_cols"):
            ws.print_title_cols = hoja["print_title_cols"]
        if hoja.get("freeze_panes"):
            ws.freeze_panes = hoja["freeze_panes"]

        page_setup = hoja.get("page_setup") or {}
        for campo in _PAGE_SETUP_FIELDS:
            if campo in page_setup and page_setup[campo] is not None:
                setattr(ws.page_setup, campo, page_setup[campo])

        margins = hoja.get("margins") or {}
        for campo in _MARGIN_FIELDS:
            if campo in margins and margins[campo] is not None:
                setattr(ws.page_margins, campo, margins[campo])

        print_options = hoja.get("print_options") or {}
        for campo in _PRINT_OPTIONS_FIELDS:
            if campo in print_options and print_options[campo] is not None:
                setattr(ws.print_options, campo, print_options[campo])

        setup_pr = hoja.get("page_setup_pr") or {}
        for campo in ("fitToPage", "autoPageBreaks"):
            if campo in setup_pr and setup_pr[campo] is not None:
                setattr(ws.sheet_properties.pageSetUpPr, campo, setup_pr[campo])

        sheet_format = hoja.get("sheet_format") or {}
        for campo in _SHEET_FORMAT_FIELDS:
            if campo in sheet_format and sheet_format[campo] is not None:
                setattr(ws.sheet_format, campo, sheet_format[campo])

        if hoja.get("tab_color"):
            ws.sheet_properties.tabColor = color_desde_dict(hoja["tab_color"])
        if hoja.get("estado"):
            ws.sheet_state = hoja["estado"]

        view = hoja.get("view") or {}
        if "showGridLines" in view:
            ws.sheet_view.showGridLines = view["showGridLines"]
        if view.get("zoomScale") is not None:
            ws.sheet_view.zoomScale = view["zoomScale"]

    return wb


def generate_workbook_file(model: dict, output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = build_workbook(model)
    wb.save(output_path)
    return output_path


# --------------------------------------------------------------------------- extracción (modelo <- workbook)
def _valor_a_json(valor):
    if isinstance(valor, (str, int, float, bool)) or valor is None:
        return valor
    return str(valor)


def sheet_to_model(ws, default_style: dict) -> dict:
    """Convierte una hoja de openpyxl a la estructura serializable del modelo."""
    estilos: list[dict] = []
    indice_estilos: dict[str, int] = {}

    def registrar_estilo(estilo: dict) -> int:
        if estilo == default_style:
            return 0
        clave = json.dumps(estilo, sort_keys=True, ensure_ascii=False)
        if clave not in indice_estilos:
            estilos.append(estilo)
            indice_estilos[clave] = len(estilos)
        return indice_estilos[clave]

    filas = []
    max_row = ws.max_row
    max_col = ws.max_column
    for r in range(1, max_row + 1):
        fila: dict = {}
        alto = ws.row_dimensions[r].height if r in ws.row_dimensions else None
        if alto is not None:
            fila["alto"] = alto
        if r in ws.row_dimensions and ws.row_dimensions[r].hidden:
            fila["oculta"] = True
        celdas: dict[str, list] = {}
        for c in range(1, max_col + 1):
            cell = ws.cell(row=r, column=c)
            estilo = estilo_celda_a_dict(cell)
            valor = _valor_a_json(cell.value)
            sidx = registrar_estilo(estilo)
            if valor is None and sidx == 0:
                continue
            celdas[str(c)] = [valor, sidx]
        if celdas:
            fila["celdas"] = celdas
        filas.append(fila)

    columnas = {}
    for key, dim in ws.column_dimensions.items():
        info = {}
        if dim.width is not None:
            info["ancho"] = dim.width
        if dim.hidden:
            info["oculta"] = True
        if dim.bestFit:
            info["bestFit"] = True
        if dim.customWidth:
            info["customWidth"] = True
        if info:
            columnas[key] = info

    page_setup = {}
    for campo in _PAGE_SETUP_FIELDS:
        valor = getattr(ws.page_setup, campo, None)
        if valor is not None:
            page_setup[campo] = valor

    margins = {}
    for campo in _MARGIN_FIELDS:
        valor = getattr(ws.page_margins, campo, None)
        if valor is not None:
            margins[campo] = valor

    print_options = {}
    for campo in _PRINT_OPTIONS_FIELDS:
        valor = getattr(ws.print_options, campo, None)
        if valor is not None:
            print_options[campo] = valor

    setup_pr = {}
    try:
        setup_pr["fitToPage"] = ws.sheet_properties.pageSetUpPr.fitToPage
        setup_pr["autoPageBreaks"] = ws.sheet_properties.pageSetUpPr.autoPageBreaks
    except Exception:
        pass

    sheet_format = {}
    for campo in _SHEET_FORMAT_FIELDS:
        valor = getattr(ws.sheet_format, campo, None)
        if valor is not None:
            sheet_format[campo] = valor

    return {
        "nombre": ws.title,
        "estado": ws.sheet_state,
        "max_row": max_row,
        "max_col": max_col,
        "filas": filas,
        "combinadas": sorted(str(r) for r in ws.merged_cells.ranges),
        "columnas": columnas,
        "print_area": str(ws.print_area) if ws.print_area else None,
        "print_title_rows": ws.print_title_rows,
        "print_title_cols": ws.print_title_cols,
        "freeze_panes": ws.freeze_panes,
        "page_setup": page_setup,
        "margins": margins,
        "print_options": print_options,
        "page_setup_pr": setup_pr,
        "sheet_format": sheet_format,
        "tab_color": color_a_dict(ws.sheet_properties.tabColor) if ws.sheet_properties.tabColor else None,
        "view": {
            "showGridLines": ws.sheet_view.showGridLines,
            "zoomScale": ws.sheet_view.zoomScale,
        },
        "_estilos": estilos,  # se consolida en workbook_to_model
    }


def workbook_to_model(wb, origen: str = "base/base_0.xlsx") -> dict:
    """Convierte un workbook completo al modelo serializable."""
    default_ws = Workbook().active
    default_style = estilo_celda_a_dict(default_ws["A1"])

    todas_hojas = []
    estilos_globales: list[dict] = []
    indice_global: dict[str, int] = {}

    for ws in wb.worksheets:
        hoja = sheet_to_model(ws, default_style)
        locales = hoja.pop("_estilos")
        # reindexar estilos locales -> globales
        mapa = {0: 0}
        for local_idx, estilo in enumerate(locales, start=1):
            clave = json.dumps(estilo, sort_keys=True, ensure_ascii=False)
            if clave not in indice_global:
                estilos_globales.append(estilo)
                indice_global[clave] = len(estilos_globales)
            mapa[local_idx] = indice_global[clave]
        for fila in hoja["filas"]:
            for celda in fila.get("celdas", {}).values():
                celda[1] = mapa.get(celda[1], 0)
        todas_hojas.append(hoja)

    return {
        "version": 1,
        "origen": origen,
        "calc_full_on_load": wb.calculation.fullCalcOnLoad if wb.calculation else None,
        "estilos": estilos_globales,
        "hojas": todas_hojas,
    }
