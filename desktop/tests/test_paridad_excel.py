"""Paridad round-trip: base_0.xlsx original vs. generado desde la plantilla JSON."""

from __future__ import annotations

import copy
import re

import pytest
from openpyxl import load_workbook

from app.core.excel_base import operaciones
from app.core.excel_base.estilos import estilo_celda_a_dict
from app.core.excel_base.generador import build_workbook, get_sheet, load_model

DESKTOP_DATA = __import__("pathlib").Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def model():
    return load_model(DESKTOP_DATA / "plantilla" / "base_0.json")


@pytest.fixture(scope="module")
def generated(tmp_path_factory, model):
    ruta = tmp_path_factory.mktemp("generado") / "base_0.xlsx"
    build_workbook(model).save(ruta)
    return load_workbook(ruta)


def test_paridad_roundtrip_completa(model, generated):
    original = load_workbook(DESKTOP_DATA / "base" / "base_0.xlsx")
    assert original.sheetnames == generated.sheetnames

    for nombre in original.sheetnames:
        a, b = original[nombre], generated[nombre]
        assert (a.max_row, a.max_column) == (b.max_row, b.max_column), nombre

        for r in range(1, a.max_row + 1):
            for c in range(1, a.max_column + 1):
                ca, cb = a.cell(r, c), b.cell(r, c)
                assert ca.value == cb.value, f"{nombre}!{ca.coordinate}: {ca.value!r} != {cb.value!r}"
                assert estilo_celda_a_dict(ca) == estilo_celda_a_dict(cb), f"estilo {nombre}!{ca.coordinate}"

        assert {str(x) for x in a.merged_cells.ranges} == {str(x) for x in b.merged_cells.ranges}

        anchos_a = {k: (v.width, v.hidden, v.bestFit) for k, v in a.column_dimensions.items()}
        anchos_b = {k: (v.width, v.hidden, v.bestFit) for k, v in b.column_dimensions.items()}
        assert anchos_a == anchos_b

        altos_a = {k: (v.height, v.hidden) for k, v in a.row_dimensions.items() if v.height is not None or v.hidden}
        altos_b = {k: (v.height, v.hidden) for k, v in b.row_dimensions.items() if v.height is not None or v.hidden}
        assert altos_a == altos_b

        assert str(a.print_area) == str(b.print_area)
        assert (a.page_setup.orientation, a.page_setup.paperSize) == (
            b.page_setup.orientation,
            b.page_setup.paperSize,
        )
        for campo in ("left", "right", "top", "bottom", "header", "footer"):
            assert getattr(a.page_margins, campo) == pytest.approx(getattr(b.page_margins, campo))


def _buscar_bloque_con_subtotal(m, hoja):
    """Encuentra un bloque de productos seguido de una fórmula =SUM(Ca:Cb) en la misma columna."""
    sheet = get_sheet(m, hoja)
    filas_producto = {p["fila"] for p in operaciones.listar_productos(m, hoja)}
    for r, fila in enumerate(sheet["filas"], start=1):
        for col_str, celda in fila.get("celdas", {}).items():
            valor = celda[0]
            if isinstance(valor, str):
                msum = re.fullmatch(r"=SUM\(C(\d+):C(\d+)\)", valor)
                if msum:
                    a, b = int(msum.group(1)), int(msum.group(2))
                    if a < b and all(x in filas_producto for x in range(a, b + 1)):
                        return a, b, r, col_str
    raise AssertionError("No se encontró un bloque de productos con subtotal SUM(C..:C..)")


def test_agregar_producto_expande_subtotales_y_formulas(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    a, b, fila_subtotal, col_subtotal = _buscar_bloque_con_subtotal(m, hoja)
    res = operaciones.agregar_producto(m, "PRODUCTO TEST SUBTOTAL", b, nombre_merge="MERGE TEST", nombre_hoja=hoja)
    nueva = res["fila"]
    assert nueva == b + 1
    sheet = get_sheet(m, hoja)

    # fila nueva con nombre y datos en cero
    assert sheet["filas"][nueva - 1]["celdas"]["2"][0] == "PRODUCTO TEST SUBTOTAL"
    assert sheet["filas"][nueva - 1]["celdas"]["3"][0] == 0
    # fórmula propia adaptada a la nueva fila
    assert f"C{nueva}" in sheet["filas"][nueva - 1]["celdas"]["25"][0]
    # subtotal del bloque (antes fila_subtotal -> +1) ampliado
    assert sheet["filas"][fila_subtotal]["celdas"][col_subtotal][0] == f"=SUM(C{a}:C{b + 1})"

    # al eliminar debe volver exactamente al modelo original
    operaciones.eliminar_producto(m, nueva, nombre_hoja=hoja)
    assert get_sheet(m, hoja)["filas"] == get_sheet(model, hoja)["filas"]
    assert get_sheet(m, hoja)["combinadas"] == get_sheet(model, hoja)["combinadas"]


def test_insertar_y_eliminar_roundtrip_en_tortas(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    secciones = operaciones.obtener_secciones(m, hoja)
    tortas = next(s for s in secciones if s["nombre"] == "TORTAS")
    ultima = tortas["productos"][-1]["fila"]
    res = operaciones.agregar_producto(m, "TORTA NUEVA TEST", ultima, nombre_hoja=hoja)
    assert operaciones.buscar_producto_por_nombre(m, "TORTA NUEVA TEST", hoja) is not None
    operaciones.eliminar_producto(m, res["fila"], nombre_hoja=hoja)
    assert get_sheet(m, hoja)["filas"] == get_sheet(model, hoja)["filas"]
    assert get_sheet(m, hoja)["combinadas"] == get_sheet(model, hoja)["combinadas"]


def test_renombrar_y_validaciones(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    prod = operaciones.listar_productos(m, hoja)[0]
    operaciones.renombrar_producto(m, prod["fila"], "NOMBRE RENOMBRADO TEST", hoja)
    assert operaciones.buscar_producto_por_nombre(m, "NOMBRE RENOMBRADO TEST", hoja)["fila"] == prod["fila"]
    with pytest.raises(ValueError):
        operaciones.renombrar_producto(m, prod["fila"], "   ", hoja)
    with pytest.raises(ValueError):
        operaciones.agregar_producto(m, operaciones.listar_productos(m, hoja)[1]["nombre"], 50, nombre_hoja=hoja)


def test_secciones_detectadas(model):
    secciones = operaciones.obtener_secciones(model)
    nombres = [s["nombre"] for s in secciones]
    assert "TORTAS" in nombres
    assert "PRODUCTOS DE SAL" in nombres
    assert "GALLETERIA" in nombres
    assert sum(len(s["productos"]) for s in secciones) > 100
    assert all(s["productos"] is not None for s in secciones)


def test_agregar_seccion_vacia_y_luego_productos(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    secs = operaciones.obtener_secciones(m, hoja)
    tortas = next(s for s in secs if s["nombre"] == "TORTAS")
    plantilla = next((s for s in secs if s["nombre"] == "GALLETERIA"), None)
    if plantilla is None:
        plantilla = next(s for s in secs if s["productos"])
    res = operaciones.agregar_seccion(
        m,
        "SECCION VACIA TEST",
        None,
        despues_de_seccion_id=tortas["id"],
        plantilla_seccion_id=plantilla["id"],
        nombre_hoja=hoja,
    )
    assert res["fila_producto"] is None and res["producto"] is None
    nueva = next(s for s in operaciones.obtener_secciones(m, hoja) if s["nombre"] == "SECCION VACIA TEST")
    assert nueva["productos"] == []

    r2 = operaciones.agregar_producto_en_seccion(m, "PRIMER PRODUCTO VACIA", nueva["id"], nombre_hoja=hoja)
    nueva2 = next(s for s in operaciones.obtener_secciones(m, hoja) if s["nombre"] == "SECCION VACIA TEST")
    assert [p["nombre"] for p in nueva2["productos"]] == ["PRIMER PRODUCTO VACIA"]
    assert r2["fila"] == nueva2["productos"][0]["fila"]

    operaciones.agregar_producto_en_seccion(m, "SEGUNDO PRODUCTO VACIA", nueva2["id"], nombre_hoja=hoja)
    nueva3 = next(s for s in operaciones.obtener_secciones(m, hoja) if s["nombre"] == "SECCION VACIA TEST")
    assert [p["nombre"] for p in nueva3["productos"]] == ["PRIMER PRODUCTO VACIA", "SEGUNDO PRODUCTO VACIA"]

    wb = build_workbook(m)
    ws = wb[hoja]
    assert any(str(ws.cell(r, 2).value).strip() == "SEGUNDO PRODUCTO VACIA" for r in range(1, ws.max_row + 1))
    # la sección de totales sigue siendo la última
    assert operaciones.obtener_secciones(m, hoja)[-1]["nombre"].upper().startswith("VENTAS DE")


def test_eliminar_seccion_roundtrip_con_producto_agregado(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    secs = operaciones.obtener_secciones(m, hoja)
    tortas = next(s for s in secs if s["nombre"] == "TORTAS")
    operaciones.agregar_seccion(
        m, "SECCION TEMPORAL", None, despues_de_seccion_id=tortas["id"], nombre_hoja=hoja
    )
    nueva = next(s for s in operaciones.obtener_secciones(m, hoja) if s["nombre"] == "SECCION TEMPORAL")
    operaciones.agregar_producto_en_seccion(m, "PRODUCTO TEMPORAL", nueva["id"], nombre_hoja=hoja)
    nueva = next(s for s in operaciones.obtener_secciones(m, hoja) if s["nombre"] == "SECCION TEMPORAL")
    assert [p["nombre"] for p in nueva["productos"]] == ["PRODUCTO TEMPORAL"]
    assert operaciones.es_agregado(m, "PRODUCTO TEMPORAL")

    res = operaciones.eliminar_seccion(m, nueva["id"], nombre_hoja=hoja)
    assert res["productos"] == ["PRODUCTO TEMPORAL"]
    assert res["filas_eliminadas"] == 2
    assert get_sheet(m, hoja)["filas"] == get_sheet(model, hoja)["filas"]
    assert get_sheet(m, hoja)["combinadas"] == get_sheet(model, hoja)["combinadas"]
    assert not operaciones.es_agregado(m, "PRODUCTO TEMPORAL")
    assert build_workbook(m).sheetnames == build_workbook(model).sheetnames


def test_eliminar_seccion_existente_ajusta_formulas_y_protege_totales(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    secs = operaciones.obtener_secciones(m, hoja)
    tortas = next(s for s in secs if s["nombre"] == "TORTAS")
    filas_antes = len(get_sheet(m, hoja)["filas"])

    res = operaciones.eliminar_seccion(m, tortas["id"], nombre_hoja=hoja)
    assert res["filas_eliminadas"] == 40
    assert len(get_sheet(m, hoja)["filas"]) == filas_antes - 40
    assert "TORTAS" not in [s["nombre"] for s in operaciones.obtener_secciones(m, hoja)]
    # la fórmula externa que abarcaba la sección eliminada se recortó
    assert get_sheet(m, hoja)["filas"][99]["celdas"]["37"][0] == "=SUM(AD101:AD117)"
    assert build_workbook(m)[hoja].max_row == filas_antes - 40

    with pytest.raises(ValueError):
        operaciones.eliminar_seccion(
            m, operaciones.obtener_secciones(m, hoja)[-1]["id"], nombre_hoja=hoja
        )
    with pytest.raises(ValueError):
        operaciones.eliminar_seccion(m, 9999, nombre_hoja=hoja)


def test_ajustar_formula_eliminacion_bloque():
    assert operaciones.ajustar_formula_eliminacion_bloque("=SUM(AD4:AD71)", 44, 71) == "=SUM(AD4:AD43)"
    assert operaciones.ajustar_formula_eliminacion_bloque("=SUM(C160:C170)", 118, 157) == "=SUM(C120:C130)"
    assert operaciones.ajustar_formula_eliminacion_bloque("=C170+D5", 118, 157) == "=C130+D5"
    assert operaciones.ajustar_formula_eliminacion_bloque("=SUM(C10:C20)", 118, 157) == "=SUM(C10:C20)"
    assert operaciones.ajustar_formula_eliminacion_bloque("=SUM(B110:B200)", 118, 157) == "=SUM(B110:B160)"
    assert operaciones.ajustar_formula_eliminacion_bloque("=SUM(B120:B200)", 118, 157) == "=SUM(B118:B160)"
    with pytest.raises(operaciones.EliminacionNoPermitida):
        operaciones.ajustar_formula_eliminacion_bloque("=SUM(C118:C157)", 118, 157)
    with pytest.raises(operaciones.EliminacionNoPermitida):
        operaciones.ajustar_formula_eliminacion_bloque("=C130", 118, 157)


def test_agregar_seccion_nueva(model):
    m = copy.deepcopy(model)
    hoja = "base_0_navidad"
    secs = operaciones.obtener_secciones(m, hoja)
    tortas = next(s for s in secs if s["nombre"] == "TORTAS")
    plantilla = next((s for s in secs if s["nombre"] == "GALLETERIA"), None)
    if plantilla is None:
        plantilla = next(s for s in secs if s["productos"])
    filas_antes = len(get_sheet(m, hoja)["filas"])
    merges_antes = len(get_sheet(m, hoja)["combinadas"])

    res = operaciones.agregar_seccion(
        m,
        "SECCION TEST NUEVA",
        "PRODUCTO SECCION TEST",
        despues_de_seccion_id=tortas["id"],
        plantilla_seccion_id=plantilla["id"],
        nombre_hoja=hoja,
    )
    secs2 = operaciones.obtener_secciones(m, hoja)
    nueva = next(s for s in secs2 if s["nombre"] == "SECCION TEST NUEVA")
    assert nueva["fila_encabezado"] == res["fila_encabezado"]
    assert [p["nombre"] for p in nueva["productos"]] == ["PRODUCTO SECCION TEST"]
    assert nueva["productos"][0]["fila"] == res["fila_producto"]

    sheet = get_sheet(m, hoja)
    assert sheet["filas"][res["fila_encabezado"] - 1]["celdas"]["3"][0] == "SALITRE"
    assert sheet["filas"][res["fila_producto"] - 1]["celdas"]["2"][0] == "PRODUCTO SECCION TEST"
    assert sheet["filas"][res["fila_producto"] - 1]["celdas"]["3"][0] == 0
    assert f"C{res['fila_producto']}" in sheet["filas"][res["fila_producto"] - 1]["celdas"]["25"][0]
    assert len(sheet["filas"]) > filas_antes
    assert len(sheet["combinadas"]) >= merges_antes

    # el libro se puede generar e incluye el producto nuevo
    wb = build_workbook(m)
    ws = wb[hoja]
    assert any(str(ws.cell(r, 2).value).strip() == "PRODUCTO SECCION TEST" for r in range(1, ws.max_row + 1))

    # validaciones
    with pytest.raises(ValueError):
        operaciones.agregar_seccion(
            m, "SECCION TEST NUEVA", "OTRO PRODUCTO", despues_de_seccion_id=tortas["id"], nombre_hoja=hoja
        )
    with pytest.raises(ValueError):
        operaciones.agregar_seccion(
            m, "OTRA SECCION", "PRODUCTO SECCION TEST", despues_de_seccion_id=tortas["id"], nombre_hoja=hoja
        )
    # el primer producto es opcional: se puede crear la sección vacía
    res_vacia = operaciones.agregar_seccion(
        m, "OTRA SECCION VACIA", "", despues_de_seccion_id=tortas["id"], nombre_hoja=hoja
    )
    assert res_vacia["fila_producto"] is None and res_vacia["producto"] is None
    assert next(s for s in operaciones.obtener_secciones(m, hoja) if s["nombre"] == "OTRA SECCION VACIA")["productos"] == []
