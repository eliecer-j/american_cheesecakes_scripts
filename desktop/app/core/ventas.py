"""Proceso 1: genera montos.csv, sucursales.csv y ventas.csv a partir del archivo de ventas."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def run_ventas(input_file: str | Path, output_dir: str | Path, log=None) -> dict:
    log = log or (lambda *_: None)
    input_file = Path(input_file)
    output_dir = Path(output_dir)
    if not input_file.exists():
        raise FileNotFoundError(f"No existe el archivo de ventas: {input_file}")
    output_dir.mkdir(parents=True, exist_ok=True)

    log(f"Leyendo archivo de ventas: {input_file.name}")
    df = pd.read_excel(input_file)

    for col in ["FAMILIA", "PRODUCTO", "VARIACION"]:
        df[col] = df[col].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    montos = df.copy()
    sucursales = df.copy()
    ventas = df.copy()

    # tabla de montos
    montos = (
        montos.drop(columns=["SUCURSAL", "CANTIDAD"])
        .groupby(["FAMILIA", "PRODUCTO", "VARIACION"], dropna=False)["MONTO"]
        .sum()
        .reset_index()
    )

    # tabla de sucursales
    columnas_table_sucursales = [col for col in df.columns if col not in ["SUCURSAL", "MONTO"]]
    sucursales = (
        sucursales.drop(columns=columnas_table_sucursales)
        .groupby("SUCURSAL", dropna=False)
        .sum()
        .reset_index()
    )

    # tabla de ventas por sucursal
    columnas_index = [col for col in ventas.columns if col not in ["SUCURSAL", "CANTIDAD"]]
    for col in columnas_index:
        ventas[col] = ventas[col].fillna("SIN DATO")

    ventas = ventas.pivot_table(
        index=columnas_index,
        columns="SUCURSAL",
        values="CANTIDAD",
        aggfunc="sum",
        fill_value=0,
    ).reset_index()
    ventas = ventas.drop(columns=["MONTO"])

    for col in ["FAMILIA", "PRODUCTO", "VARIACION"]:
        ventas[col] = ventas[col].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    columnas_ventas = [col for col in ventas.columns if col not in ["FAMILIA", "PRODUCTO", "VARIACION"]]
    columnas_identificadoras = ["FAMILIA", "PRODUCTO", "VARIACION"]
    ventas = ventas.groupby(columnas_identificadoras, dropna=False)[columnas_ventas].sum().reset_index()

    # escribir cantidades como enteros: evita que Excel lea "7.0" como 70
    ventas[columnas_ventas] = ventas[columnas_ventas].round().astype("Int64")

    ventas.columns.name = None  # elimina el "SUCURSAL" fantasma en el índice
    ventas[["FAMILIA", "PRODUCTO", "VARIACION"]] = ventas[["FAMILIA", "PRODUCTO", "VARIACION"]].replace(
        "SIN DATO", pd.NA
    )

    ventas = ventas.rename(columns={"C.C. TITAN": "TITAN", "CC PARQUE COLINA": "COLINA"})

    ventas = ventas.merge(montos, on=["FAMILIA", "PRODUCTO", "VARIACION"], how="left")
    ventas = ventas.rename(columns={"MONTO": "VALOR"})
    ventas["VALOR"] = ventas["VALOR"].astype("Int64")

    salidas = [
        output_dir / "montos.csv",
        output_dir / "sucursales.csv",
        output_dir / "ventas.csv",
    ]
    montos.to_csv(salidas[0], sep="|", index=False)
    sucursales.to_csv(salidas[1], sep="|", index=False)
    ventas.to_csv(salidas[2], sep="|", index=False)

    log("\nArchivos montos.csv, sucursales.csv y ventas.csv generados correctamente. 👍")
    resumen = f"{len(ventas)} productos/sucursales procesados · {len(df)} filas de entrada"
    return {"salidas": [str(p) for p in salidas], "resumen": resumen}
