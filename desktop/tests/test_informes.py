"""Pruebas de informes: creación, migración, aislamiento de archivos/historial y borrado."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from app.core import auto, db, history, informes, merge, paths, ventas


def test_migracion_inicial(data_tmp):
    history.agregar_entrada("ventas", "ok", "admin", [], [], "legacy", "log", 0.1)
    inf = informes.migrar_datos_iniciales(usuario="admin")
    assert inf is not None
    assert inf["nombre"].startswith("informe_")
    assert inf["creado_por"] == "admin"

    ctx = informes.contexto(inf)
    assert ctx.stock_file.exists()
    assert (ctx.ventas_mod_dir / "ventas.csv").exists()
    assert ctx.resultado_file.exists()
    assert (ctx.ventas_compilatorio_dir / "resultados.xlsx").exists()

    archivos = informes.listar_archivos(inf["id"])
    procesos = {a["proceso"] for a in archivos}
    assert {"ventas", "merge", "ventas_mes"} <= procesos

    entradas = history.cargar_historial(informe_id=inf["id"])
    assert len(entradas) == 1 and entradas[0]["resumen"] == "legacy"

    # idempotente
    assert informes.migrar_datos_iniciales() is None
    assert len(informes.listar_informes()) == 1


def test_crear_informe_nombres_y_carpetas(data_tmp):
    f = "2026-12-22"
    a = informes.crear_informe(fecha_reporte=f, usuario="admin")
    assert a["nombre"] == "informe_2026-12-22"
    b = informes.crear_informe(fecha_reporte=f, usuario="admin")
    assert b["nombre"] == "informe_2026-12-22_2"
    c = informes.crear_informe(nombre="especial ventas", fecha_reporte=f)
    assert c["nombre"] == "especial ventas"

    ctx = informes.contexto(a)
    assert ctx.stock_file.exists()
    for carpeta in (ctx.ventas_mod_dir, ctx.resultado_dir, ctx.informes_dir, ctx.ventas_compilatorio_dir, ctx.backups_dir):
        assert carpeta.is_dir()
    assert ctx.base_dir != informes.contexto(b).base_dir

    with pytest.raises(ValueError):
        informes.crear_informe(nombre="Informe_2026-12-22", fecha_reporte=f)
    with pytest.raises(ValueError):
        informes.crear_informe(fecha_reporte="22-12-2026")
    with pytest.raises(ValueError):
        informes.crear_informe(nombre="x" * 81)

    assert informes.sugerir_nombre(f) == "informe_2026-12-22_3"

    lista = informes.listar_informes()
    assert len(lista) == 3
    assert {i["nombre"] for i in lista} == {"informe_2026-12-22", "informe_2026-12-22_2", "especial ventas"}


def test_aislamiento_archivos_historial_y_borrado(data_tmp):
    r1 = informes.crear_informe(fecha_reporte="2026-12-20", usuario="admin")
    r2 = informes.crear_informe(fecha_reporte="2026-12-21", usuario="admin")
    xls = data_tmp / "ventas_mod" / "Ventas_Rango_de_fechas.xls"

    for r in (r1, r2):
        ctx = informes.contexto(r)
        shutil.copy2(xls, ctx.ventas_input_file)
        res_v = ventas.run_ventas(ctx.ventas_input_file, ctx.ventas_mod_dir)
        informes.registrar_archivo(r["id"], "ventas", ctx.ventas_mod_dir / "montos.csv")
        history.agregar_entrada(
            "ventas", "ok", "admin", [str(ctx.ventas_input_file)], res_v["salidas"], "ok", "", 0.1, informe_id=r["id"]
        )
        res_m = merge.run_merge(ctx.stock_file, ctx.ventas_mod_dir / "ventas.csv", ctx.resultado_file)
        for salida in res_m["salidas"]:
            informes.registrar_archivo(r["id"], "merge", salida)
        history.agregar_entrada("merge", "ok", "admin", [], res_m["salidas"], "ok", "", 0.1, informe_id=r["id"])

    ctx1, ctx2 = informes.contexto(r1), informes.contexto(r2)
    assert ctx1.resultado_file != ctx2.resultado_file
    assert ctx1.resultado_file.exists() and ctx2.resultado_file.exists()

    h1 = history.cargar_historial(informe_id=r1["id"])
    h2 = history.cargar_historial(informe_id=r2["id"])
    assert len(h1) == 2 and len(h2) == 2
    assert all(str(ctx1.base_dir) in s for e in h1 for s in e["salidas"])
    assert all(str(ctx2.base_dir) in s for e in h2 for s in e["salidas"])

    a1 = informes.listar_archivos(r1["id"])
    a2 = informes.listar_archivos(r2["id"])
    assert {x["ruta"] for x in a1}.isdisjoint({x["ruta"] for x in a2})
    assert all(str(ctx1.base_dir) in x["ruta"] for x in a1)

    # auto usando las rutas del informe 2 guarda la salida en la carpeta de ese informe
    res_auto = auto.run_auto(
        paths.plantilla_excel(), ctx2.resultado_file, paths.json_productos(), ctx2.informes_dir
    )
    salida_auto = Path(res_auto["salidas"][0])
    assert salida_auto.parent == ctx2.informes_dir
    informes.registrar_archivo(r2["id"], "auto", salida_auto)
    assert any(a["nombre"] == salida_auto.name for a in informes.listar_archivos(r2["id"], proceso="auto"))

    # eliminar r1 con su carpeta no afecta a r2
    res = informes.eliminar_informe(r1["id"], borrar_carpeta=True)
    assert res["carpeta_borrada"]
    assert informes.obtener_informe(r1["id"]) is None
    assert not ctx1.base_dir.exists()
    assert informes.obtener_informe(r2["id"]) is not None
    assert ctx2.resultado_file.exists()
    assert history.cargar_historial(informe_id=r1["id"]) == []
    assert len(history.cargar_historial(informe_id=r2["id"])) == 2
    assert len(informes.listar_archivos(r2["id"])) == 3

    lista = informes.listar_informes()
    assert len(lista) == 1 and lista[0]["id"] == r2["id"]
    assert lista[0]["n_ejecuciones"] == 2
    assert lista[0]["n_archivos"] == 3


def test_migracion_esquema_sqlite_antiguo(tmp_path):
    dbpath = tmp_path / "app.db"
    con = sqlite3.connect(dbpath)
    con.executescript(
        """
        CREATE TABLE usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL UNIQUE,
            nombre TEXT NOT NULL,
            rol TEXT NOT NULL DEFAULT 'usuario',
            password_hash TEXT NOT NULL,
            creado TEXT NOT NULL,
            actualizado TEXT
        );
        CREATE TABLE historial (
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
            extra TEXT NOT NULL DEFAULT '{}'
        );
        INSERT INTO historial (uid, fecha, proceso, estado, usuario)
        VALUES ('abc123', '2026-12-01T10:00:00', 'ventas', 'ok', 'admin');
        """
    )
    con.commit()
    con.close()

    con = db.conectar(dbpath)
    try:
        columnas = {r["name"] for r in con.execute("PRAGMA table_info(historial)").fetchall()}
        assert "informe_id" in columnas
        tablas = {r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        assert {"informes", "archivos_informe", "historial", "usuarios"} <= tablas
        assert con.execute("SELECT COUNT(*) FROM historial").fetchone()[0] == 1
    finally:
        con.close()

    # el historial previo se puede asignar a un informe nuevo (migración de datos)
    inf = informes.crear_informe(nombre="informe_migrado", fecha_reporte="2026-12-01", path=dbpath)
    row = db.conectar(dbpath).execute("SELECT informe_id FROM historial WHERE uid='abc123'").fetchone()
    assert row["informe_id"] is None
    con = db.conectar(dbpath)
    with con:
        con.execute("UPDATE historial SET informe_id = ? WHERE uid = 'abc123'", (inf["id"],))
    con.close()
    assert len(history.cargar_historial(dbpath, informe_id=inf["id"])) == 1
