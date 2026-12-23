"""Proceso 4: tabla pivotada por sucursal y fecha a partir del archivo de ventas del mes."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def run_ventas_mes(input_file: str | Path, output_file: str | Path, log=None) -> dict:
    log = log or (lambda *_: None)
    path = Path(input_file).absolute().resolve()
    output_file = Path(output_file)

    if not path.exists():
        raise FileNotFoundError(f"El archivo {path} no existe.")
    if path.suffix.lower() != ".xlsx":
        raise ValueError(f"El archivo {path} no es un archivo .xlsx.")

    log(f"Leyendo archivo: {path.name}")
    df = pd.read_excel(path, engine="openpyxl", sheet_name="Movimiento Caja Rango Fechas", skiprows=1)
    if "Fecha y Hora" not in df.columns or "Sucursal" not in df.columns or "V. Cobrado" not in df.columns:
        raise ValueError(
            "El archivo no contiene las columnas necesarias: 'Fecha y Hora', 'Sucursal', 'V. Cobrado'."
        )

    log("\nGenerando tabla:::")
    df["Fecha y Hora"] = pd.to_datetime(df["Fecha y Hora"]).dt.normalize()

    cero = (df["Anulado"] == "S") | (df["Anulado"] == "s")
    df.loc[cero, "V. Cobrado"] = 0

    tabla = df.pivot_table(
        index="Fecha y Hora",
        columns="Sucursal",
        values="V. Cobrado",
        aggfunc="sum",
        fill_value=0,
    )

    output_file.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_excel(
        output_file,
        engine="openpyxl",
        sheet_name="Movimiento fechas agrupadas",
        index=True,
    )
    log(f"\nArchivo {output_file} generado correctamente. 👍")
    return {"salidas": [str(output_file)], "resumen": f"{len(tabla)} fechas · {len(tabla.columns)} sucursales"}
