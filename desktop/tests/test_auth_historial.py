"""Pruebas de login local (auth en SQLite) e historial (SQLite)."""

from __future__ import annotations

import pytest

from app.core import auth, history


def test_admin_por_defecto_y_autenticacion(tmp_path):
    users = tmp_path / "app.db"
    assert auth.ensure_default_admin(users) is True
    assert auth.ensure_default_admin(users) is False  # ya existe

    admin = auth.autenticar("admin", "admin123", users)
    assert admin is not None
    assert admin["usuario"] == "admin"
    assert admin["rol"] == "admin"
    assert "password" not in admin and "password_hash" not in admin

    assert auth.autenticar("admin", "mala", users) is None
    assert auth.autenticar("nadie", "admin123", users) is None
    assert auth.usa_password_default(users) is True

    raw = users.read_bytes()
    assert b"admin123" not in raw  # nunca se guarda en texto plano


def test_crear_usuario_cambiar_password_y_eliminar(tmp_path):
    users = tmp_path / "app.db"
    auth.ensure_default_admin(users)
    creado = auth.crear_usuario("Maria", "clave1", nombre="María", path=users)
    assert creado["usuario"] == "maria"
    assert auth.autenticar("MARIA", "clave1", users)["nombre"] == "María"

    with pytest.raises(ValueError):
        auth.crear_usuario("maria", "otra", path=users)
    with pytest.raises(ValueError):
        auth.crear_usuario("ab", "otra", path=users)
    with pytest.raises(ValueError):
        auth.crear_usuario("juan", "12", path=users)

    with pytest.raises(ValueError):
        auth.cambiar_password("maria", "incorrecta", "nueva1", users)
    auth.cambiar_password("maria", "clave1", "nueva1", users)
    assert auth.autenticar("maria", "clave1", users) is None
    assert auth.autenticar("maria", "nueva1", users) is not None

    auth.restablecer_password("maria", "reset1", users)
    assert auth.autenticar("maria", "reset1", users) is not None

    with pytest.raises(ValueError):
        auth.eliminar_usuario("maria", solicitante="maria", path=users)
    auth.eliminar_usuario("maria", solicitante="admin", path=users)
    assert auth.obtener_usuario("maria", users) is None


def test_historial_crud_y_filtros(tmp_path):
    hist = tmp_path / "app.db"
    e1 = history.agregar_entrada(
        "ventas", "ok", "admin", ["in.xls"], ["ventas.csv"], "3 archivos", "log ok", 1.5, path=hist
    )
    e2 = history.agregar_entrada(
        "auto", "error", "maria", ["resultado.csv"], [], "falló", "traceback", 0.2, {"error": "x"}, path=hist
    )
    e3 = history.agregar_entrada("auto", "ok", "admin", ["r.csv"], ["informe.xlsx"], "ok", "log", 2.0, path=hist)

    entradas = history.cargar_historial(hist)
    assert [e["id"] for e in entradas] == [e3["id"], e2["id"], e1["id"]]
    assert entradas[1]["extra"] == {"error": "x"}

    assert len(history.filtrar(entradas, proceso="auto")) == 2
    assert len(history.filtrar(entradas, texto="ventas.csv")) == 1
    assert len(history.filtrar(entradas, proceso="auto", texto="maria")) == 1
    assert len(history.ultimas("auto", 1, hist)) == 1
    assert history.ultimas("auto", 1, hist)[0]["id"] == e3["id"]

    history.eliminar_entrada(e2["id"], hist)
    assert len(history.cargar_historial(hist)) == 2

    history.limpiar_historial(hist)
    assert history.cargar_historial(hist) == []


def test_historial_tope_200(tmp_path):
    hist = tmp_path / "app.db"
    for i in range(205):
        history.agregar_entrada("merge", "ok", "admin", [], [], str(i), "", 0.1, path=hist)
    entradas = history.cargar_historial(hist)
    assert len(entradas) == 200
    assert entradas[0]["resumen"] == "204"
