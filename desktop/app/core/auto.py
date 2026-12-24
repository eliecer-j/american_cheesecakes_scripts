"""Proceso 3: genera el informe Excel con los valores de resultado.csv.

El libro base ya no se lee del .xlsx: se construye desde la plantilla JSON (modelo)
con el generador, se copia la hoja y se llenan los valores igual que el script original.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from . import ajustes, nuevos_productos
from .excel_base.generador import SHEET_NAME_DEFAULT, build_workbook, load_model

ENCABEZADOS = [
    "AMERICAN CUPS",
    "None",
    "VENTAS DIARIAS POR PRODUCTO DEL 18,19,20 DE SEPTIEMBRE DEL 2026",
    "TORTAS",
    "PRODUCTOS DE SAL",
    "GALLETERIA",
    "BEBIDAS FRIAS",
    "VENTAS DE SEPTIEMBRE 18,19,20 DEL 2026",
    "P BROWNIES",
    "PRODUCTO",
    "MED 10PX",
    "TOTAL CAFÉ POR ALMACEN",
    "PROMOCION",
]

COLUMNAS_EXCEL = {
    "salitre": {"venta": 3, "stock": 4},
    "andino": {"venta": 5, "stock": 6},
    "titan": {"venta": 7, "stock": 8},
    "colina": {"venta": 9, "stock": 10},
    "santafe": {"venta": 11, "stock": 12},
    "chia": {"venta": 13, "stock": 14},
    "calle 79": {"venta": 15, "stock": 16},
    "calle 109": {"venta": 17, "stock": 18},
    "calle 122": {"venta": 19, "stock": 20},
    "cedritos": {"venta": 21, "stock": 22},
    "fabrica": 23,
    "valor": 24,
}


def run_auto(
    model_file: str | Path,
    resultado_file: str | Path,
    json_file: str | Path,
    output_dir: str | Path,
    log=None,
    nombre_hoja: str | None = None,
) -> dict:
    log = log or (lambda *_: None)
    model_file = Path(model_file)
    resultado_file = Path(resultado_file)
    json_file = Path(json_file)
    output_dir = Path(output_dir)

    if not resultado_file.exists():
        raise FileNotFoundError(f"No existe resultado.csv: {resultado_file}")
    if not json_file.exists():
        raise FileNotFoundError(f"No existe el mapeo JSON: {json_file}")

    nombre_hoja = (nombre_hoja or ajustes.obtener("auto_hoja_base", SHEET_NAME_DEFAULT) or SHEET_NAME_DEFAULT).strip()
    hoja_salida = (ajustes.obtener("auto_hoja_salida", "modificado") or "modificado").strip()[:31]
    prefijo_archivo = ajustes.obtener("auto_prefijo_archivo", "base_0_")
    sufijo_archivo = ajustes.obtener("auto_sufijo_archivo", "_modificado")

    log("Cargando plantilla del Excel base…")
    modelo = load_model(model_file)
    wb = build_workbook(modelo)
    if nombre_hoja not in wb.sheetnames:
        raise ValueError(f"La hoja base '{nombre_hoja}' no existe en la plantilla (hojas: {', '.join(wb.sheetnames)}).")
    original = wb[nombre_hoja]
    hoja_copia = wb.copy_worksheet(original)
    hoja_copia.title = hoja_salida
    ws = hoja_copia

    resultado = pd.read_csv(resultado_file, sep="|")

    # cambiar los nombres de resultado.csv por los nombres reales del Excel base:
    # primero por el mapeo JSON y, si falta, por coincidencia normalizada
    nombres_resultado = resultado["nombre"].tolist() if "nombre" in resultado.columns else []
    equivalencias = nuevos_productos.construir_equivalencias(
        modelo, nombres_resultado, json_file, nombre_hoja=nombre_hoja
    )
    for idx, result in resultado.iterrows():
        nombre_original = result.get("nombre")
        if isinstance(nombre_original, str):
            nombre_excel = equivalencias.get(nombre_original)
            if nombre_excel and nombre_excel != nombre_original:
                resultado.loc[idx, "nombre"] = nombre_excel

    log("Generando informe…")
    log("Generando :::___")
    for fila in range(3, ws.max_row + 1):
        nombre_excel = ws.cell(fila, 2).value
        nombre_excel = str(nombre_excel).strip()
        for _, result in resultado.iterrows():
            if nombre_excel == result["nombre"]:
                for sucursal in ("salitre", "andino", "titan", "colina", "santafe", "chia", "calle 79", "calle 109", "calle 122", "cedritos"):
                    ws.cell(row=fila, column=COLUMNAS_EXCEL[sucursal]["venta"], value=result[sucursal])
                    ws.cell(row=fila, column=COLUMNAS_EXCEL[sucursal]["stock"], value=result[f"{sucursal}_stock"])
                ws.cell(row=fila, column=COLUMNAS_EXCEL["fabrica"], value=result["fabrica"])
                ws.cell(row=fila, column=COLUMNAS_EXCEL["valor"], value=result["valor"])

    ####### nombres para el resumen (se calcula antes de dejar solo la hoja exportada)
    lista_nombres_resultado = [r["nombre"] for _, r in resultado.iterrows()]
    lista_nombres_excel = []
    for fila in range(3, ws.max_row + 1):
        nombre_excel = ws.cell(fila, 2).value
        nombre_excel = str(nombre_excel).strip()
        if nombre_excel in ENCABEZADOS:
            continue
        lista_nombres_excel.append(nombre_excel)

    excel_sin_datos = [n for n in lista_nombres_excel if n not in lista_nombres_resultado]
    sobrantes = [n for n in lista_nombres_resultado if n not in lista_nombres_excel]
    con_datos = len(lista_nombres_excel) - len(excel_sin_datos)

    # exportar únicamente la hoja modificada (con los datos del informe)
    for hoja in list(wb.worksheets):
        if hoja is not hoja_copia:
            wb.remove(hoja)
    wb.active = 0

    output_dir.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now()
    archivo_salida = output_dir / f"{prefijo_archivo}{ahora.strftime('%Y-%m-%d-%H-%M-%S')}{sufijo_archivo}.xlsx"
    wb.save(archivo_salida)
    log(f"\nARCHIVO BASE GUARDADO ==> {archivo_salida}")
    log(f"Hoja exportada: {hoja_salida} (solo hoja modificada)")

    log(f"\nFilas del informe: {len(lista_nombres_excel)}")
    log(f"  ✓ Con datos:      {con_datos}")
    log(f"  ⚠ Sin datos:       {len(excel_sin_datos)}  (producto nuevo o sin ventas este período)")
    for nombre in excel_sin_datos:
        log(f"      - {nombre}")
    log(f"  ⚠ Sobrantes en resultado.csv: {len(sobrantes)}  (existen en ventas/stock pero no en el Excel)")
    for nombre in sobrantes:
        log(f"      - {nombre}")

    resumen = (
        f"{len(lista_nombres_excel)} filas · {con_datos} con datos · "
        f"{len(excel_sin_datos)} sin datos · {len(sobrantes)} sobrantes"
    )
    return {
        "salidas": [str(archivo_salida)],
        "resumen": resumen,
        "extra": {
            "filas": len(lista_nombres_excel),
            "con_datos": con_datos,
            "sin_datos": excel_sin_datos,
            "sobrantes": sobrantes,
            "hoja_exportada": hoja_salida,
        },
    }
