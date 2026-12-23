"""Autenticación local de usuarios en SQLite (tabla ``usuarios``, contraseñas PBKDF2)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime
from pathlib import Path

from . import db

ITERACIONES = 200_000
USUARIO_DEFAULT = "admin"
PASSWORD_DEFAULT = "admin123"


# --------------------------------------------------------------------------- hashing
def hash_password(password: str, salt: str | None = None, iteraciones: int = ITERACIONES) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iteraciones)
    return f"pbkdf2_sha256${iteraciones}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algoritmo, iteraciones_s, salt, esperado = stored.split("$")
        if algoritmo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iteraciones_s)
        )
        return hmac.compare_digest(digest.hex(), esperado)
    except Exception:
        return False


def _norm(usuario: str) -> str:
    return (usuario or "").strip().lower()


def _sin_hash(row) -> dict:
    return {
        "usuario": row["usuario"],
        "nombre": row["nombre"],
        "rol": row["rol"],
        "creado": row["creado"],
        "actualizado": row["actualizado"],
    }


# --------------------------------------------------------------------------- API
def ensure_default_admin(path: str | Path | None = None) -> bool:
    """Crea el usuario admin/admin123 si no existe ningún usuario. Devuelve True si lo creó."""
    con = db.conectar(path)
    try:
        total = con.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()["n"]
        if total > 0:
            return False
        with con:
            con.execute(
                "INSERT INTO usuarios (usuario, nombre, rol, password_hash, creado) VALUES (?, ?, ?, ?, ?)",
                (
                    USUARIO_DEFAULT,
                    "Administrador",
                    "admin",
                    hash_password(PASSWORD_DEFAULT),
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
        return True
    finally:
        con.close()


def listar_usuarios(path: str | Path | None = None) -> list[dict]:
    ensure_default_admin(path)
    con = db.conectar(path)
    try:
        filas = con.execute("SELECT * FROM usuarios ORDER BY usuario").fetchall()
        return [_sin_hash(f) for f in filas]
    finally:
        con.close()


def obtener_usuario(usuario: str, path: str | Path | None = None) -> dict | None:
    ensure_default_admin(path)
    con = db.conectar(path)
    try:
        row = con.execute("SELECT * FROM usuarios WHERE usuario = ?", (_norm(usuario),)).fetchone()
        return _sin_hash(row) if row else None
    finally:
        con.close()


def autenticar(usuario: str, password: str, path: str | Path | None = None) -> dict | None:
    """Devuelve el usuario (sin hash) si las credenciales son válidas; si no, None."""
    ensure_default_admin(path)
    objetivo = _norm(usuario)
    if not objetivo or not password:
        return None
    con = db.conectar(path)
    try:
        row = con.execute("SELECT * FROM usuarios WHERE usuario = ?", (objetivo,)).fetchone()
        if row and verify_password(password, row["password_hash"]):
            return _sin_hash(row)
        return None
    finally:
        con.close()


def crear_usuario(
    usuario: str,
    password: str,
    nombre: str = "",
    rol: str = "usuario",
    path: str | Path | None = None,
) -> dict:
    ensure_default_admin(path)
    usuario = _norm(usuario)
    if not usuario or len(usuario) < 3:
        raise ValueError("El usuario debe tener al menos 3 caracteres.")
    if any(c.isspace() for c in usuario):
        raise ValueError("El usuario no puede contener espacios.")
    if len(password or "") < 4:
        raise ValueError("La contraseña debe tener al menos 4 caracteres.")
    rol = rol if rol in ("admin", "usuario") else "usuario"
    con = db.conectar(path)
    try:
        if con.execute("SELECT 1 FROM usuarios WHERE usuario = ?", (usuario,)).fetchone():
            raise ValueError(f"El usuario '{usuario}' ya existe.")
        nuevo = {
            "usuario": usuario,
            "nombre": (nombre or usuario).strip(),
            "rol": rol,
            "creado": datetime.now().isoformat(timespec="seconds"),
            "actualizado": None,
        }
        with con:
            con.execute(
                "INSERT INTO usuarios (usuario, nombre, rol, password_hash, creado) VALUES (?, ?, ?, ?, ?)",
                (usuario, nuevo["nombre"], rol, hash_password(password), nuevo["creado"]),
            )
        return nuevo
    finally:
        con.close()


def cambiar_password(
    usuario: str,
    password_actual: str,
    password_nueva: str,
    path: str | Path | None = None,
) -> None:
    if autenticar(usuario, password_actual, path) is None:
        raise ValueError("La contraseña actual no es correcta.")
    if len(password_nueva or "") < 4:
        raise ValueError("La nueva contraseña debe tener al menos 4 caracteres.")
    con = db.conectar(path)
    try:
        with con:
            con.execute(
                "UPDATE usuarios SET password_hash = ?, actualizado = ? WHERE usuario = ?",
                (hash_password(password_nueva), datetime.now().isoformat(timespec="seconds"), _norm(usuario)),
            )
    finally:
        con.close()


def restablecer_password(usuario: str, password_nueva: str, path: str | Path | None = None) -> None:
    """Cambio por administrador (sin pedir la actual)."""
    if len(password_nueva or "") < 4:
        raise ValueError("La nueva contraseña debe tener al menos 4 caracteres.")
    con = db.conectar(path)
    try:
        with con:
            cur = con.execute(
                "UPDATE usuarios SET password_hash = ?, actualizado = ? WHERE usuario = ?",
                (hash_password(password_nueva), datetime.now().isoformat(timespec="seconds"), _norm(usuario)),
            )
        if cur.rowcount == 0:
            raise ValueError(f"El usuario '{usuario}' no existe.")
    finally:
        con.close()


def eliminar_usuario(usuario: str, solicitante: str | None = None, path: str | Path | None = None) -> None:
    objetivo = _norm(usuario)
    if solicitante and _norm(solicitante) == objetivo:
        raise ValueError("No puedes eliminar tu propio usuario.")
    con = db.conectar(path)
    try:
        fila = con.execute("SELECT id FROM usuarios WHERE usuario = ?", (objetivo,)).fetchone()
        if not fila:
            raise ValueError(f"El usuario '{usuario}' no existe.")
        total = con.execute("SELECT COUNT(*) AS n FROM usuarios").fetchone()["n"]
        if total <= 1:
            raise ValueError("Debe quedar al menos un usuario.")
        with con:
            con.execute("DELETE FROM usuarios WHERE id = ?", (fila["id"],))
    finally:
        con.close()


def usa_password_default(path: str | Path | None = None) -> bool:
    """True si el usuario admin sigue teniendo la contraseña inicial admin123."""
    ensure_default_admin(path)
    con = db.conectar(path)
    try:
        row = con.execute("SELECT password_hash FROM usuarios WHERE usuario = ?", (USUARIO_DEFAULT,)).fetchone()
        return bool(row and verify_password(PASSWORD_DEFAULT, row["password_hash"]))
    finally:
        con.close()
