"""Pruebas de importación de cambios desde base_0.xlsx hacia la plantilla JSON."""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from app.core import paths
from app.core.excel_base import servicio
from app.core.excel_base.generador import build_workbook, get_sheet, load_model


def test_importar_cambios_externos_desde_excel_base(data_tmp):
    excel = paths.base_excel()
    json_file = paths.plantilla_excel()
    hoja = "base_0_navidad"
    assert excel.exists() and json_file.exists()
    modelo_anterior = load_model(json_file)

    # primera consulta: toma el estado actual como línea base
    assert servicio.excel_modificado_externamente() is False

    # simular edición externa: agregar una fórmula de totales en NAVIDAD (Z177)
    wb = load_workbook(excel)
    wb[hoja]["Z177"] = "=SUM(C177:W177)"
    wb.save(excel)
    assert servicio.excel_modificado_externamente() is True

    res = servicio.importar_excel_base()
    assert "Plantilla importada" in res["resumen"]
    respaldo_excel = Path(res["respaldos"]["excel"])
    respaldo_plantilla = Path(res["respaldos"]["plantilla"])
    assert respaldo_excel.exists() and respaldo_plantilla.exists()

    # la plantilla nueva contiene la fórmula y conserva metadatos de productos agregados
    nuevo = load_model(json_file)
    assert get_sheet(nuevo, hoja)["filas"][176]["celdas"]["26"][0] == "=SUM(C177:W177)"
    assert (
        nuevo.get("meta", {}).get("productos_agregados", [])
        == modelo_anterior.get("meta", {}).get("productos_agregados", [])
    )
    assert len(nuevo.get("meta", {}).get("productos_agregados", [])) > 0

    # el libro generado desde la plantilla importada mantiene la fórmula
    wb_generado = build_workbook(nuevo)
    assert wb_generado[hoja]["Z177"].value == "=SUM(C177:W177)"

    # tras importar, ya no se reporta como cambio externo pendiente
    assert servicio.excel_modificado_externamente() is False

    # el respaldo de la plantilla permite recuperar la versión previa
    anterior_respaldo = load_model(respaldo_plantilla)
    celda_previa = get_sheet(anterior_respaldo, hoja)["filas"][176].get("celdas", {}).get("26")
    celda_original = get_sheet(modelo_anterior, hoja)["filas"][176].get("celdas", {}).get("26")
    assert celda_previa == celda_original


def test_importar_renombre_en_excel_actualiza_mapeo(data_tmp):
    from app.core import nuevos_productos as np

    excel = paths.base_excel()
    json_file = paths.json_productos()
    clave_vieja = "CAJA GALLETAS RODOLFO"
    clave_nueva = "CAJA GALLETAS RODOLFO IMPORTADA"
    mapeo_antes = np.cargar_mapeo(json_file)
    valor = mapeo_antes[clave_vieja]

    wb = load_workbook(excel)
    ws = wb["base_0_navidad"]
    fila = next(r for r in range(3, ws.max_row + 1) if str(ws.cell(r, 2).value).strip() == clave_vieja)
    ws.cell(fila, 2).value = clave_nueva
    wb.save(excel)

    res = servicio.importar_excel_base()
    assert res["extra"]["mapeo_actualizado"] is True
    assert res["extra"]["mapeo_renombrados"].get(clave_vieja) == clave_nueva
    assert res["respaldos"]["mapeo"] and Path(res["respaldos"]["mapeo"]).exists()

    mapeo = np.cargar_mapeo(json_file)
    assert clave_vieja not in mapeo
    assert mapeo[clave_nueva] == valor
    assert clave_vieja in np.cargar_mapeo(res["respaldos"]["mapeo"])


def test_deteccion_plantilla_pendiente_de_regenerar(data_tmp):
    excel = paths.base_excel()
    json_file = paths.plantilla_excel()
    assert excel.exists() and json_file.exists()
    assert servicio.excel_modificado_externamente() is False
    assert servicio.plantilla_pendiente_de_regenerar() is False

    # simular que la plantilla cambió (p. ej. tras un cierre inesperado) sin regenerar el Excel
    json_file.write_text(json_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert servicio.excel_modificado_externamente() is False
    assert servicio.plantilla_pendiente_de_regenerar() is True

    servicio.marcar_sincronizado()
    assert servicio.plantilla_pendiente_de_regenerar() is False


def test_importar_rechaza_excel_sin_hoja_base(data_tmp):
    excel = paths.base_excel()
    json_file = paths.plantilla_excel()
    antes = json_file.read_bytes()

    wb = Workbook()
    wb.active.title = "otra_hoja"
    wb.save(excel)

    with pytest.raises(ValueError, match="base_0_navidad"):
        servicio.importar_excel_base()

    assert json_file.read_bytes() == antes
