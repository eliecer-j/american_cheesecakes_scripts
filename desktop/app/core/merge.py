"""Proceso 2: une ventas.csv con el stock (test_stock.txt) y genera resultado/resultado.csv."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

COLUMNAS_FILE_VENTAS = [
    "familia",
    "producto",
    "variacion",
    "salitre",
    "andino",
    "titan",
    "colina",
    "santafe",
    "chia",
    "calle 79",
    "calle 109",
    "calle 122",
    "cedritos",
    "fabrica",
    "valor",
]

COLUMNAS_FILE_STOCK = [
    "familia",
    "producto",
    "variacion",
    "salitre",
    "andino",
    "titan",
    "colina",
    "santafe",
    "chia",
    "calle 79",
    "calle 109",
    "calle 122",
    "cedritos",
]

SUCURSALES = [
    "salitre",
    "andino",
    "titan",
    "colina",
    "santafe",
    "chia",
    "calle 79",
    "calle 109",
    "calle 122",
    "cedritos",
]


def run_merge(
    stock_file: str | Path,
    ventas_file: str | Path,
    output_file: str | Path,
    log=None,
) -> dict:
    log = log or (lambda *_: None)
    stock_file = Path(stock_file)
    ventas_file = Path(ventas_file)
    output_file = Path(output_file)
    if not stock_file.exists():
        raise FileNotFoundError(f"No existe el archivo de stock: {stock_file}")
    if not ventas_file.exists():
        raise FileNotFoundError(f"No existe el archivo de ventas: {ventas_file}")

    log(f"Leyendo stock: {stock_file.name}")
    stock = pd.read_csv(stock_file, sep="|")
    log(f"Leyendo ventas: {ventas_file.name}")
    ventas = pd.read_csv(ventas_file, sep="|")

    ventas.columns = ventas.columns.str.lower()
    stock.columns = stock.columns.str.lower()

    if set(ventas.columns.tolist()) != set(COLUMNAS_FILE_VENTAS):
        raise ValueError("Las columnas del archivo de ventas no coinciden con las esperadas")

    if set(stock.columns.tolist()) != set(COLUMNAS_FILE_STOCK):
        raise ValueError("Las columnas del archivo de stock no coinciden con las esperadas")

    stock = stock.fillna(".")
    ventas = ventas.fillna(".")

    ventas["productos"] = ventas["producto"].str.strip()
    ventas["variacion"] = ventas["variacion"].str.strip()
    ventas["nombre"] = ventas["productos"].str.upper() + " " + ventas["variacion"].str.upper()
    ventas["nombre"] = (
        ventas["familia"].str.upper() + " " + ventas["producto"].str.upper() + " " + ventas["variacion"].str.upper()
    )

    stock["producto"] = stock["producto"].str.strip()
    stock["variacion"] = stock["variacion"].str.strip()
    stock["nombre"] = (
        stock["familia"].str.upper() + " " + stock["producto"].str.upper() + " " + stock["variacion"].str.upper()
    )

    stock["nombre"] = stock["nombre"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    ventas["nombre"] = ventas["nombre"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    stock = stock.rename(columns={col: f"{col}_stock" for col in SUCURSALES})
    resultado = pd.merge(ventas, stock, on="nombre", how="outer", suffixes=("_ventas", "_stock"))

    columnas = ["nombre"]
    for sucursal in SUCURSALES:
        columnas.append(f"{sucursal}")
        columnas.append(f"{sucursal}_stock")
    columnas.append("fabrica")
    columnas.append("valor")

    for col in resultado.columns:
        if pd.api.types.is_numeric_dtype(resultado[col]):
            resultado[col] = pd.to_numeric(resultado[col], errors="coerce").round().astype("Int64")

    mask = resultado["familia_ventas"].isna()
    cols_numericas = resultado.select_dtypes(include="number").columns
    resultado.loc[mask, cols_numericas] = resultado.loc[mask, cols_numericas].fillna(0)

    sucursales_stock = [f"{i}_stock" for i in SUCURSALES]
    resultado[sucursales_stock] = resultado[sucursales_stock].astype("Int64")

    mask = (
        resultado["familia_ventas"].isin(["BEBIDAS CALIENTES"])
        | resultado["nombre"].isin(
            [
                "CHEESECAKE MINI BITES POR 12 UNIDADES .",
                "CHEESECAKE MINI BITES POR 4 UNIDADES .",
                "CHEESECAKE MINI BITES POR 8 UNIDADES .",
                "CHEESECAKE MINI BITES POR 16 UNIDADES .",
                "GRUPO BEBIDAS FRIAS VASO LECHE .",
                "GRUPO BEBIDAS FRIAS SODA DE FRUTA FRUTOS ROJOS",
                "GRUPO BEBIDAS FRIAS SODA DE FRUTA MARACUYA",
                "GRUPO BEBIDAS FRIAS SODA DE FRUTA LULO",
            ]
        )
        | resultado["familia_stock"].isin(["BEBIDAS CALIENTES"])
    )

    ### sumar aritos
    aritos = resultado.loc[resultado[["familia_ventas", "familia_stock"]].eq("ARITOS").any(axis=1), "nombre"].to_list()
    if "ARITOS ARITO CHOCOFLAN ." in aritos:
        aritos.remove("ARITOS ARITO CHOCOFLAN .")

    mask_aritos = resultado["nombre"].isin(aritos)
    suma = resultado.loc[mask_aritos, columnas].sum(numeric_only=True)
    mask_destino = resultado["nombre"].eq("ARITOS ARITO .")
    resultado.loc[mask_destino, suma.index] = suma.values
    ################

    resultado.loc[mask, sucursales_stock] = pd.NA
    resultado["valor"] = pd.to_numeric(resultado["valor"], errors="coerce").round().astype("Int64")

    output_file.parent.mkdir(parents=True, exist_ok=True)
    resultado[columnas].to_csv(output_file, sep="|", index=False)

    log("\nArchivo resultado.csv generado correctamente. 👍")
    return {"salidas": [str(output_file)], "resumen": f"{len(resultado)} filas en resultado.csv"}
