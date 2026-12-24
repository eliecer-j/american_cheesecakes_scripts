"""Pruebas de detección/agregado de productos nuevos y regeneración del Excel base."""

from __future__ import annotations

import copy

import pytest
from openpyxl import load_workbook

from app.core import auto, history, paths
from app.core import nuevos_productos as np
from app.core.excel_base import operaciones, servicio


def test_detectar_candidatos(data_tmp):
    modelo = servicio.cargar_modelo()
    candidatos = np.detectar_candidatos(modelo, paths.resultado_file(), paths.json_productos())
    assert len(candidatos) > 0
    nombres = {c["nombre_merge"] for c in candidatos}
    # ningún candidato debe existir ya en el Excel (directo o vía mapeo JSON)
    mapeo = np.cargar_mapeo(paths.json_productos())
    inv = np.mapa_inverso(mapeo)
    en_excel = set(operaciones.nombres_en_excel(modelo))
    for nombre in nombres:
        assert inv.get(nombre, nombre).strip() not in en_excel
    assert all("total_ventas" in c and "ventas" in c for c in candidatos)


def test_deteccion_reconoce_nombres_normalizados_existentes(data_tmp):
    modelo = servicio.cargar_modelo()
    nombres = [
        "GALLETERIA CAJA GALLETAS RODOLFO .",
        "GALLETERIA CAJA DE MINIALFAJORES X16 .",
    ]
    equivalencias = np.construir_equivalencias(modelo, nombres, paths.json_productos())
    assert equivalencias[nombres[0]] == "CAJA GALLETAS RODOLFO"
    assert equivalencias[nombres[1]] == "CAJA DE MINIALFAJORES X16"

    candidatos = np.detectar_candidatos(modelo, paths.resultado_file(), paths.json_productos())
    nombres_candidatos = {c["nombre_merge"] for c in candidatos}
    assert not (set(nombres) & nombres_candidatos)


def test_agregar_seleccionados_regenera_y_auto_encuentra(data_tmp):
    modelo = servicio.cargar_modelo()
    candidatos = np.detectar_candidatos(modelo, paths.resultado_file(), paths.json_productos())
    cand = candidatos[0]
    mapeo_antes = np.cargar_mapeo(paths.json_productos())

    secciones = operaciones.obtener_secciones(modelo)
    gall = next(s for s in secciones if s["nombre"] == "GALLETERIA")
    ref = gall["productos"][-1]["fila"]

    res = np.agregar_seleccionados(
        modelo,
        [
            {
                "nombre_merge": cand["nombre_merge"],
                "nombre_excel": "PRODUCTO NUEVO PRUEBA",
                "despues_de_fila": ref,
                "guardar_json": True,
            }
        ],
        paths.json_productos(),
    )
    assert res["json_actualizado"] is True
    assert operaciones.buscar_producto_por_nombre(modelo, "PRODUCTO NUEVO PRUEBA") is not None
    mapeo = np.cargar_mapeo(paths.json_productos())
    assert mapeo["PRODUCTO NUEVO PRUEBA"] == cand["nombre_merge"]
    assert len(mapeo) == len(mapeo_antes) + 1

    # el candidato ya no debe aparecer tras agregarlo
    restantes = np.detectar_candidatos(modelo, paths.resultado_file(), paths.json_productos())
    assert cand["nombre_merge"] not in {c["nombre_merge"] for c in restantes}

    # regenerar el Excel base (con respaldo)
    regen = servicio.regenerar_excel_base(modelo, log=None)
    assert regen["respaldo"] and paths.Path(regen["respaldo"]).exists()
    wb = load_workbook(paths.base_excel())
    ws = wb["base_0_navidad"]
    nombres_col_b = [str(ws.cell(r, 2).value).strip() for r in range(3, ws.max_row + 1)]
    assert "PRODUCTO NUEVO PRUEBA" in nombres_col_b

    # auto debe llenar el producto nuevo y ya no listarlo como sobrante
    salida = auto.run_auto(
        paths.plantilla_excel(), paths.resultado_file(), paths.json_productos(), paths.informes_dir()
    )
    assert "PRODUCTO NUEVO PRUEBA" not in salida["extra"]["sobrantes"]
    assert "CAJA GALLETAS RODOLFO" not in salida["extra"]["sobrantes"]
    wb2 = load_workbook(salida["salidas"][0])
    ws2 = wb2["modificado"]
    fila_nueva = next(
        r for r in range(3, ws2.max_row + 1) if str(ws2.cell(r, 2).value).strip() == "PRODUCTO NUEVO PRUEBA"
    )
    assert any(ws2.cell(fila_nueva, c).value not in (None, 0) for c in range(3, 25))


def test_agregar_transaccional_no_modifica_si_falla(data_tmp):
    modelo = servicio.cargar_modelo()
    respaldo_modelo = copy.deepcopy(modelo)
    mapeo_antes = paths.json_productos().read_bytes()
    secciones = operaciones.obtener_secciones(modelo)
    ref = secciones[0]["productos"][0]["fila"]

    with pytest.raises(ValueError):
        np.agregar_seleccionados(
            modelo,
            [
                {
                    "nombre_merge": "Merge Uno",
                    "nombre_excel": "PRODUCTO TEMPORAL",
                    "despues_de_fila": ref,
                    "guardar_json": True,
                },
                {
                    "nombre_merge": "Merge Dos",
                    "nombre_excel": secciones[0]["productos"][1]["nombre"],  # duplicado
                    "despues_de_fila": ref,
                    "guardar_json": True,
                },
            ],
            paths.json_productos(),
        )
    assert modelo == respaldo_modelo
    assert paths.json_productos().read_bytes() == mapeo_antes


def test_agregar_candidato_a_seccion_vacia(data_tmp):
    modelo = servicio.cargar_modelo()
    secs = operaciones.obtener_secciones(modelo)
    tortas = next(s for s in secs if s["nombre"] == "TORTAS")
    plantilla = next((s for s in secs if s["nombre"] == "GALLETERIA"), tortas)
    operaciones.agregar_seccion(
        modelo,
        "SECCION VACIA NP",
        None,
        despues_de_seccion_id=tortas["id"],
        plantilla_seccion_id=plantilla["id"],
    )
    nueva = next(s for s in operaciones.obtener_secciones(modelo) if s["nombre"] == "SECCION VACIA NP")
    assert nueva["productos"] == []

    mapeo_antes = paths.json_productos().read_bytes()
    res = np.agregar_seleccionados(
        modelo,
        [
            {
                "nombre_merge": "Merge Vacio",
                "nombre_excel": "PRODUCTO VACIO NP",
                "despues_de_fila": None,
                "seccion_id": nueva["id"],
                "guardar_json": False,
            }
        ],
        paths.json_productos(),
    )
    assert res["json_actualizado"] is False
    assert paths.json_productos().read_bytes() == mapeo_antes
    actualizada = next(s for s in operaciones.obtener_secciones(modelo) if s["nombre"] == "SECCION VACIA NP")
    assert [p["nombre"] for p in actualizada["productos"]] == ["PRODUCTO VACIO NP"]


def test_db_sqlite_se_crea_y_registra(data_tmp):
    assert paths.db_file().suffix == ".db"
    history.agregar_entrada("auto", "ok", "admin", [], ["x.xlsx"], "resumen", "log", 0.5)
    assert paths.db_file().exists()
    entradas = history.cargar_historial()
    assert len(entradas) == 1 and entradas[0]["proceso"] == "auto"
