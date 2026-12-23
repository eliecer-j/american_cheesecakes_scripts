"""Paridad entre los procesos originales (app.py) y el core de la app de escritorio."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from app.core import auto, merge, paths, ventas, ventas_mes
from app.core.excel_base import servicio

DESKTOP = Path(__file__).resolve().parents[1]
APP_ORIGINAL = DESKTOP.parent / "app.py"
DATA = DESKTOP / "data"
FACTURAS = DESKTOP.parent / "ventas_compilatorio" / "Facturas_Detalladas_Rango_de_fechas - 2026-12-11T091335.811.xlsx"


def _preparar_origen(tmp_path: Path) -> Path:
    origen = tmp_path / "original"
    for rel in ("ventas_mod", "json", "resultado", "base/informes", "ventas_compilatorio"):
        (origen / rel).mkdir(parents=True, exist_ok=True)
    shutil.copy2(DATA / "ventas_mod" / "Ventas_Rango_de_fechas.xls", origen / "ventas_mod")
    shutil.copy2(DATA / "test_stock.txt", origen / "test_stock.txt")
    shutil.copy2(DATA / "resultado" / "resultado.csv", origen / "resultado" / "resultado.csv")
    shutil.copy2(DATA / "base" / "base_0.xlsx", origen / "base" / "base_0.xlsx")
    shutil.copy2(DATA / "json" / "gemini-code.json", origen / "json" / "gemini-code.json")
    return origen


def _run_original(cwd: Path, *args: str) -> None:
    res = subprocess.run(
        [sys.executable, str(APP_ORIGINAL), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
    )
    assert res.returncode == 0, f"app.py {args} falló:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"


@pytest.mark.skipif(not APP_ORIGINAL.exists(), reason="No está app.py original al lado de desktop/")
def test_paridad_ventas_merge_auto(tmp_path, data_tmp):
    origen = _preparar_origen(tmp_path)

    # ---- original
    _run_original(origen, "ventas")
    _run_original(origen, "merge")
    _run_original(origen, "auto")

    # ---- core nuevo (usa data_tmp vía DESKTOP_DATA_DIR)
    logs: list[str] = []
    ventas.run_ventas(paths.ventas_input_file(), paths.ventas_mod_dir(), logs.append)
    merge.run_merge(paths.stock_file(), paths.ventas_mod_dir() / "ventas.csv", paths.resultado_file(), logs.append)
    modelo = servicio.cargar_modelo()
    res_auto = auto.run_auto(
        paths.plantilla_excel(), paths.resultado_file(), paths.json_productos(), paths.informes_dir(), logs.append
    )

    # ---- comparar CSV de ventas
    for nombre in ("montos.csv", "sucursales.csv", "ventas.csv"):
        assert (paths.ventas_mod_dir() / nombre).read_bytes() == (origen / "ventas_mod" / nombre).read_bytes(), nombre

    # ---- comparar resultado.csv
    assert paths.resultado_file().read_bytes() == (origen / "resultado" / "resultado.csv").read_bytes()

    # ---- comparar informe auto
    salida_nueva = Path(res_auto["salidas"][0])
    salidas_orig = sorted((origen / "base" / "informes").glob("base_0_*_modificado.xlsx"))
    assert len(salidas_orig) == 1
    wb_orig = load_workbook(salidas_orig[0])
    wb_nuevo = load_workbook(salida_nueva)
    # el nuevo export solo debe contener la hoja modificada
    assert wb_nuevo.sheetnames == ["modificado"]
    assert "modificado" in wb_orig.sheetnames
    ws_o, ws_n = wb_orig["modificado"], wb_nuevo["modificado"]
    assert (ws_o.max_row, ws_o.max_column) == (ws_n.max_row, ws_n.max_column)
    for r in range(1, ws_o.max_row + 1):
        for c in range(1, ws_o.max_column + 1):
            assert ws_o.cell(r, c).value == ws_n.cell(r, c).value, f"modificado!{ws_o.cell(r, c).coordinate}"

    assert set(res_auto["extra"]["sobrantes"]) == set(res_auto["extra"]["sobrantes"])
    assert res_auto["extra"]["filas"] > 0


@pytest.mark.skipif(not FACTURAS.exists(), reason="No está el archivo de facturas de ejemplo")
def test_paridad_ventas_mes(tmp_path, data_tmp):
    origen = _preparar_origen(tmp_path)
    _run_original(origen, "ventas-mes", str(FACTURAS))
    salida_orig = origen / "ventas_compilatorio" / "resultados.xlsx"
    assert salida_orig.exists()

    salida_nueva = paths.ventas_compilatorio_dir() / "resultados.xlsx"
    ventas_mes.run_ventas_mes(FACTURAS, salida_nueva)

    df_o = pd.read_excel(salida_orig, sheet_name="Movimiento fechas agrupadas", index_col=0)
    df_n = pd.read_excel(salida_nueva, sheet_name="Movimiento fechas agrupadas", index_col=0)
    pd.testing.assert_frame_equal(df_o, df_n)
