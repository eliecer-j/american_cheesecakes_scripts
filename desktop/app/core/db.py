"""Conexión, esquema y migraciones SQLite de la aplicación (data/app.db)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import paths

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    rol TEXT NOT NULL DEFAULT 'usuario',
    password_hash TEXT NOT NULL,
    creado TEXT NOT NULL,
    actualizado TEXT
);

CREATE TABLE IF NOT EXISTS informes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL COLLATE NOCASE UNIQUE,
    fecha_reporte TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    creado_por TEXT,
    creado_en TEXT NOT NULL,
    carpeta TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'abierto'
);

CREATE TABLE IF NOT EXISTS historial (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT NOT NULL UNIQUE,
    fecha TEXT NOT NULL,
    proceso TEXT NOT NULL,
    estado TEXT NOT NULL,
    usuario TEXT NOT NULL,
    duracion REAL NOT NULL DEFAULT 0,
    entradas TEXT NOT NULL DEFAULT '[]',
    salidas TEXT NOT NULL DEFAULT '[]',
    resumen TEXT NOT NULL DEFAULT '',
    log TEXT NOT NULL DEFAULT '',
    extra TEXT NOT NULL DEFAULT '{}',
    informe_id INTEGER REFERENCES informes(id)
);

CREATE TABLE IF NOT EXISTS archivos_informe (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    informe_id INTEGER NOT NULL REFERENCES informes(id) ON DELETE CASCADE,
    proceso TEXT NOT NULL,
    ruta TEXT NOT NULL,
    nombre TEXT NOT NULL,
    categoria TEXT NOT NULL DEFAULT 'salida',
    fecha TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL,
    actualizado TEXT
);
"""


def ruta_db(path: str | Path | None = None) -> Path:
    return Path(path) if path else paths.db_file()


def _migrar(con: sqlite3.Connection) -> None:
    """Migraciones incrementales para bases de datos creadas con versiones anteriores."""
    columnas = {row["name"] for row in con.execute("PRAGMA table_info(historial)").fetchall()}
    if "informe_id" not in columnas:
        con.execute("ALTER TABLE historial ADD COLUMN informe_id INTEGER REFERENCES informes(id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_historial_fecha ON historial (fecha DESC)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_historial_proceso ON historial (proceso)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_historial_usuario ON historial (usuario)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_historial_informe ON historial (informe_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_archivos_informe ON archivos_informe (informe_id)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_archivos_proceso ON archivos_informe (proceso)")


def conectar(path: str | Path | None = None) -> sqlite3.Connection:
    ruta = ruta_db(path)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(ESQUEMA)
    _migrar(con)
    con.commit()
    return con
