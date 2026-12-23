"""Extrae el modelo JSON desde un libro Excel existente (extracción de una sola vez)."""

from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from .generador import save_model, workbook_to_model


def extraer_modelo(excel_path: str | Path, modelo_path: str | Path, origen: str | None = None) -> dict:
    excel_path = Path(excel_path)
    wb = load_workbook(excel_path)
    modelo = workbook_to_model(wb, origen=origen or excel_path.name)
    save_model(modelo, modelo_path)
    return modelo
