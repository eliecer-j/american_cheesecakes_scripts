"""Historial persistente de ejecuciones en SQLite (tabla ``historial``)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from . import ajustes, db

MAX_ENTRADAS = 200


def _fila_a_dict(row) -> dict:
    try:
        extra = json.loads(row["extra"]) if row["extra"] else {}
    except Exception:
        extra = {}
    try:
        entradas = json.loads(row["entradas"]) if row["entradas"] else []
        salidas = json.loads(row["salidas"]) if row["salidas"] else []
    except Exception:
        entradas, salidas = [], []
    return {
        "id": row["uid"],
        "fecha": row["fecha"],
        "proceso": row["proceso"],
        "estado": row["estado"],
        "usuario": row["usuario"],
        "duracion": row["duracion"],
        "entradas": entradas,
        "salidas": salidas,
        "resumen": row["resumen"],
        "log": row["log"],
        "extra": extra,
        "informe_id": row["informe_id"] if "informe_id" in row.keys() else None,
    }


def cargar_historial(
    path: str | Path | None = None,
    limite: int | None = None,
    informe_id: int | None = None,
) -> list[dict]:
    if limite is None:
        limite = ajustes.historial_maximo(path)
    con = db.conectar(path)
    try:
        if informe_id is None:
            filas = con.execute(
                "SELECT * FROM historial ORDER BY id DESC LIMIT ?", (int(limite),)
            ).fetchall()
        else:
            filas = con.execute(
                "SELECT * FROM historial WHERE informe_id = ? ORDER BY id DESC LIMIT ?",
                (int(informe_id), int(limite)),
            ).fetchall()
        return [_fila_a_dict(f) for f in filas]
    finally:
        con.close()


def agregar_entrada(
    proceso: str,
    estado: str,
    usuario: str | None = None,
    entradas: list[str | Path] | None = None,
    salidas: list[str | Path] | None = None,
    resumen: str = "",
    log: str = "",
    duracion: float = 0.0,
    extra: dict | None = None,
    path: str | Path | None = None,
    informe_id: int | None = None,
) -> dict:
    """Registra una ejecución. ``estado``: 'ok' o 'error'."""
    ahora = datetime.now()
    uid = uuid.uuid4().hex[:12]
    fecha = ahora.isoformat(timespec="seconds")
    entradas_lista = [str(p) for p in (entradas or [])]
    salidas_lista = [str(p) for p in (salidas or [])]
    extra = extra or {}
    con = db.conectar(path)
    try:
        with con:
            con.execute(
                """INSERT INTO historial
                   (uid, fecha, proceso, estado, usuario, duracion, entradas, salidas, resumen, log, extra, informe_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    uid,
                    fecha,
                    proceso,
                    estado,
                    usuario or "—",
                    round(float(duracion), 2),
                    json.dumps(entradas_lista, ensure_ascii=False),
                    json.dumps(salidas_lista, ensure_ascii=False),
                    resumen,
                    log,
                    json.dumps(extra, ensure_ascii=False),
                    informe_id,
                ),
            )
            # conservar solo las últimas N entradas (ajuste "historial_max")
            maximo = ajustes.historial_maximo(path)
            con.execute(
                "DELETE FROM historial WHERE id NOT IN (SELECT id FROM historial ORDER BY id DESC LIMIT ?)",
                (maximo,),
            )
    finally:
        con.close()
    return {
        "id": uid,
        "fecha": fecha,
        "proceso": proceso,
        "estado": estado,
        "usuario": usuario or "—",
        "duracion": round(float(duracion), 2),
        "entradas": entradas_lista,
        "salidas": salidas_lista,
        "resumen": resumen,
        "log": log,
        "extra": extra,
        "informe_id": informe_id,
    }


def eliminar_entrada(entry_id: str, path: str | Path | None = None) -> None:
    con = db.conectar(path)
    try:
        with con:
            con.execute("DELETE FROM historial WHERE uid = ?", (entry_id,))
    finally:
        con.close()


def limpiar_historial(path: str | Path | None = None) -> None:
    con = db.conectar(path)
    try:
        with con:
            con.execute("DELETE FROM historial")
    finally:
        con.close()


def limpiar_historial_informe(informe_id: int, path: str | Path | None = None) -> None:
    con = db.conectar(path)
    try:
        with con:
            con.execute("DELETE FROM historial WHERE informe_id = ?", (int(informe_id),))
    finally:
        con.close()


def filtrar(entradas: list[dict], proceso: str | None = None, texto: str = "") -> list[dict]:
    resultado = entradas
    if proceso:
        resultado = [e for e in resultado if e.get("proceso") == proceso]
    texto = (texto or "").strip().lower()
    if texto:
        def coincide(e: dict) -> bool:
            campos = [
                e.get("proceso", ""),
                e.get("usuario", ""),
                e.get("resumen", ""),
                " ".join(e.get("salidas", [])),
                " ".join(e.get("entradas", [])),
            ]
            return any(texto in str(c).lower() for c in campos)

        resultado = [e for e in resultado if coincide(e)]
    return resultado


def ultimas(
    proceso: str | None = None,
    limite: int = 3,
    path: str | Path | None = None,
    informe_id: int | None = None,
) -> list[dict]:
    entradas = cargar_historial(path, informe_id=informe_id)
    entradas = filtrar(entradas, proceso=proceso)
    return entradas[:limite]
