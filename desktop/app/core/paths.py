"""Resolución de rutas de la aplicación (modo desarrollo y modo empaquetado)."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_root() -> Path:
    """Carpeta base del proyecto: junto al .exe si está empaquetado, o ``desktop/`` en desarrollo."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    """Carpeta de datos editable. Se puede sobrescribir con DESKTOP_DATA_DIR (útil en tests)."""
    env = os.environ.get("DESKTOP_DATA_DIR")
    root = Path(env).resolve() if env else app_root() / "data"
    root.mkdir(parents=True, exist_ok=True)
    return root


def data_path(*parts: str) -> Path:
    return data_dir().joinpath(*parts)


def reportes_dir() -> Path:
    """Carpeta raíz de los espacios de trabajo de cada informe."""
    p = data_path("reportes")
    p.mkdir(parents=True, exist_ok=True)
    return p


def base_excel() -> Path:
    return data_path("base", "base_0.xlsx")


def plantilla_excel() -> Path:
    return data_path("plantilla", "base_0.json")


def plantilla_backups_dir() -> Path:
    p = data_path("plantilla", "backups")
    p.mkdir(parents=True, exist_ok=True)
    return p


def plantilla_sync_file() -> Path:
    return data_path("plantilla", "base_0.sync.json")


def backups_dir() -> Path:
    p = data_path("base", "backups")
    p.mkdir(parents=True, exist_ok=True)
    return p


def informes_dir() -> Path:
    p = data_path("base", "informes")
    p.mkdir(parents=True, exist_ok=True)
    return p


def json_productos() -> Path:
    return data_path("json", "gemini-code.json")


def json_backups_dir() -> Path:
    p = data_path("json", "backups")
    p.mkdir(parents=True, exist_ok=True)
    return p


def stock_file() -> Path:
    return data_path("test_stock.txt")


def ventas_mod_dir() -> Path:
    p = data_path("ventas_mod")
    p.mkdir(parents=True, exist_ok=True)
    return p


def ventas_input_file() -> Path:
    return ventas_mod_dir() / "Ventas_Rango_de_fechas.xls"


def resultado_file() -> Path:
    p = data_path("resultado")
    p.mkdir(parents=True, exist_ok=True)
    return p / "resultado.csv"


def ventas_compilatorio_dir() -> Path:
    p = data_path("ventas_compilatorio")
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_file() -> Path:
    """Base de datos SQLite de la app (usuarios e historial)."""
    return data_path("app.db")


def ensure_data_layout() -> None:
    """Crea las carpetas de trabajo si no existen."""
    for fn in (
        backups_dir,
        informes_dir,
        ventas_mod_dir,
        ventas_compilatorio_dir,
        lambda: data_path("resultado"),
        lambda: data_path("plantilla"),
        plantilla_backups_dir,
        lambda: data_path("json"),
        json_backups_dir,
    ):
        fn()
