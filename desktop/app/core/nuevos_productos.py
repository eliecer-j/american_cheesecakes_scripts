"""Detección de productos que están en el merge (resultado.csv) pero no en el Excel base,
y agregado de esos productos al modelo (y opcionalmente al mapeo JSON)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pandas as pd

from .excel_base import operaciones
from .excel_base.generador import SHEET_NAME_DEFAULT, get_sheet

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


def _num(valor) -> int | None:
    try:
        if valor is None or pd.isna(valor):
            return None
    except Exception:
        pass
    try:
        return int(round(float(valor)))
    except Exception:
        return None


def cargar_mapeo(json_file: str | Path) -> dict:
    with open(json_file, "r", encoding="utf-8") as f:
        return json.load(f)


def guardar_mapeo(mapeo: dict, json_file: str | Path) -> None:
    json_file = Path(json_file)
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(mapeo, f, ensure_ascii=False, indent=1)


def mapa_inverso(mapeo: dict) -> dict[str, str]:
    """merge_name -> excel_name (si hay varios, gana el primero)."""
    inverso: dict[str, str] = {}
    for excel_name, merge_name in mapeo.items():
        inverso.setdefault(merge_name, excel_name)
    return inverso


def detectar_candidatos(
    model: dict,
    resultado_file: str | Path,
    json_file: str | Path,
    nombre_hoja: str | None = None,
) -> list[dict]:
    """Devuelve los productos de resultado.csv que no tienen equivalente en la hoja base."""
    resultado_file = Path(resultado_file)
    json_file = Path(json_file)
    if not resultado_file.exists():
        raise FileNotFoundError(f"No existe resultado.csv: {resultado_file}")
    if not json_file.exists():
        raise FileNotFoundError(f"No existe el mapeo JSON: {json_file}")

    mapeo = cargar_mapeo(json_file)
    inverso = mapa_inverso(mapeo)
    df = pd.read_csv(resultado_file, sep="|")
    excel_names = {n.strip() for n in operaciones.nombres_en_excel(model, nombre_hoja)}

    candidatos: list[dict] = []
    vistos: set[str] = set()
    columnas = set(df.columns.tolist())

    for _, row in df.iterrows():
        nombre_merge = row.get("nombre")
        if not isinstance(nombre_merge, str) or not nombre_merge.strip():
            continue
        if nombre_merge in vistos:
            continue
        vistos.add(nombre_merge)
        excel_sugerido = inverso.get(nombre_merge, nombre_merge).strip()
        if excel_sugerido in excel_names:
            continue

        ventas = {s: (_num(row.get(s)) if s in columnas else None) for s in SUCURSALES}
        stock = {s: (_num(row.get(f"{s}_stock")) if f"{s}_stock" in columnas else None) for s in SUCURSALES}
        candidatos.append(
            {
                "nombre_merge": nombre_merge,
                "nombre_excel_sugerido": excel_sugerido,
                "en_json": nombre_merge in inverso,
                "ventas": ventas,
                "stock": stock,
                "fabrica": _num(row.get("fabrica")) if "fabrica" in columnas else None,
                "valor": _num(row.get("valor")) if "valor" in columnas else None,
                "total_ventas": sum(v for v in ventas.values() if v is not None),
                "total_stock": sum(v for v in stock.values() if v is not None),
            }
        )
    return candidatos


def agregar_seleccionados(
    model: dict,
    seleccionados: list[dict],
    json_file: str | Path,
    nombre_hoja: str | None = None,
) -> dict:
    """Agrega varios productos al modelo de forma transaccional y actualiza el mapeo JSON.

    Cada elemento de ``seleccionados``: {
        "nombre_merge": str,
        "nombre_excel": str,
        "despues_de_fila": int,
        "guardar_json": bool,
    }
    """
    if not seleccionados:
        raise ValueError("No hay productos seleccionados para agregar.")
    nombre_hoja = nombre_hoja or SHEET_NAME_DEFAULT
    json_file = Path(json_file)
    if not json_file.exists():
        raise FileNotFoundError(f"No existe el mapeo JSON: {json_file}")

    copia = copy.deepcopy(model)
    sheet = get_sheet(copia, nombre_hoja)
    filas_producto = {p["fila"] for p in operaciones.listar_productos(copia, nombre_hoja)}

    # procesar filas de abajo hacia arriba; las secciones (vacías o por id) se resuelven dinámicamente
    ordenados = sorted(
        seleccionados,
        key=lambda s: int(s["despues_de_fila"]) if s.get("despues_de_fila") is not None else -1,
        reverse=True,
    )
    agregados: list[dict] = []
    mapeo = cargar_mapeo(json_file)
    mapeo_original = copy.deepcopy(mapeo)

    for sel in ordenados:
        nombre_excel = (sel.get("nombre_excel") or "").strip()
        if not nombre_excel:
            raise ValueError("El nombre en Excel no puede estar vacío.")
        if sel.get("seccion_id") is not None and sel.get("despues_de_fila") is None:
            res = operaciones.agregar_producto_en_seccion(
                copia,
                nombre_excel,
                int(sel["seccion_id"]),
                nombre_merge=sel.get("nombre_merge"),
                nombre_hoja=nombre_hoja,
            )
        else:
            despues = int(sel["despues_de_fila"])
            if despues not in filas_producto:
                raise ValueError(f"La fila de referencia {despues} no es una fila de producto válida.")
            res = operaciones.agregar_producto(
                copia,
                nombre_excel,
                despues,
                nombre_merge=sel.get("nombre_merge"),
                nombre_hoja=nombre_hoja,
            )
        if sel.get("guardar_json", True) and sel.get("nombre_merge") and nombre_excel != sel["nombre_merge"]:
            mapeo[nombre_excel] = sel["nombre_merge"]
        elif sel.get("guardar_json", True) and sel.get("nombre_merge") and nombre_excel in mapeo:
            # ya existía una equivalencia para ese nombre: actualizarla
            mapeo[nombre_excel] = sel["nombre_merge"]
        agregados.append(res)

    # éxito: aplicar cambios al modelo original y guardar JSON
    model.clear()
    model.update(copia)
    if mapeo != mapeo_original:
        guardar_mapeo(mapeo, json_file)

    return {
        "agregados": agregados,
        "json_actualizado": mapeo != mapeo_original,
        "resumen": f"{len(agregados)} producto(s) agregados al Excel base",
    }
