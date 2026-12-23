"""Ajustes parametrizables de la aplicación, persistidos en SQLite (tabla ``ajustes``)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import db, paths

DEFAULTS: dict[str, str] = {
    # Informes
    "informe_prefijo": "informe_",
    "stock_semilla": "",  # vacío = data/test_stock.txt
    # Informe Excel (auto)
    "auto_prefijo_archivo": "base_0_",
    "auto_sufijo_archivo": "_modificado",
    "auto_hoja_base": "base_0_navidad",
    "auto_hoja_salida": "modificado",
    # Base Excel
    "base_respaldo_auto": "1",
    # Historial
    "historial_max": "200",
    # Ventas del Mes
    "ventas_mes_salida": "",  # vacío = data/ventas_compilatorio/resultados.xlsx
}


def _valor_a_texto(valor) -> str:
    if isinstance(valor, bool):
        return "1" if valor else "0"
    return str(valor)


def obtener_todo(path: str | Path | None = None) -> dict[str, str]:
    resultado = dict(DEFAULTS)
    con = db.conectar(path)
    try:
        for fila in con.execute("SELECT clave, valor FROM ajustes").fetchall():
            resultado[fila["clave"]] = fila["valor"]
    finally:
        con.close()
    return resultado


def obtener(clave: str, default: str | None = None, path: str | Path | None = None) -> str:
    valor_default = DEFAULTS.get(clave, default if default is not None else "")
    con = db.conectar(path)
    try:
        fila = con.execute("SELECT valor FROM ajustes WHERE clave = ?", (clave,)).fetchone()
        return fila["valor"] if fila else valor_default
    finally:
        con.close()


def establecer(clave: str, valor, path: str | Path | None = None) -> None:
    texto = _valor_a_texto(valor)
    ahora = datetime.now().isoformat(timespec="seconds")
    con = db.conectar(path)
    try:
        with con:
            con.execute(
                """INSERT INTO ajustes (clave, valor, actualizado) VALUES (?, ?, ?)
                   ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor, actualizado = excluded.actualizado""",
                (clave, texto, ahora),
            )
    finally:
        con.close()


def guardar(valores: dict, path: str | Path | None = None) -> None:
    con = db.conectar(path)
    ahora = datetime.now().isoformat(timespec="seconds")
    try:
        with con:
            for clave, valor in valores.items():
                if clave not in DEFAULTS:
                    continue
                con.execute(
                    """INSERT INTO ajustes (clave, valor, actualizado) VALUES (?, ?, ?)
                       ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor, actualizado = excluded.actualizado""",
                    (clave, _valor_a_texto(valor), ahora),
                )
    finally:
        con.close()


def restablecer(path: str | Path | None = None) -> None:
    con = db.conectar(path)
    try:
        with con:
            con.execute("DELETE FROM ajustes")
    finally:
        con.close()


def como_bool(valor) -> bool:
    return str(valor).strip().lower() in ("1", "true", "si", "sí", "yes", "on")


def obtener_bool(clave: str, default: bool = True, path: str | Path | None = None) -> bool:
    return como_bool(obtener(clave, "1" if default else "0", path))


def _resolver_ruta(raw: str, default: Path) -> Path:
    raw = (raw or "").strip()
    if not raw:
        return default
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = paths.data_dir() / p
    return p


def stock_semilla_path(path: str | Path | None = None) -> Path:
    return _resolver_ruta(obtener("stock_semilla", "", path), paths.stock_file())


def ventas_mes_salida_path(path: str | Path | None = None) -> Path:
    default = paths.ventas_compilatorio_dir() / "resultados.xlsx"
    return _resolver_ruta(obtener("ventas_mes_salida", "", path), default)


def informe_prefijo(path: str | Path | None = None) -> str:
    valor = (obtener("informe_prefijo", "informe_", path) or "").strip()
    return valor or "informe_"


def historial_maximo(path: str | Path | None = None) -> int:
    try:
        n = int(str(obtener("historial_max", "200", path)).strip())
        return min(max(n, 20), 5000)
    except Exception:
        return 200
