"""Pruebas del módulo de Ajustes y su efecto en informes, exportación, respaldos e historial."""

from __future__ import annotations

import shutil
from pathlib import Path

from openpyxl import load_workbook

from app.core import ajustes, auto, history, informes, paths
from app.core.excel_base import servicio


def test_ajustes_defaults_guardar_y_restablecer(data_tmp):
    valores = ajustes.obtener_todo()
    assert valores["informe_prefijo"] == "informe_"
    assert valores["auto_hoja_salida"] == "modificado"
    assert valores["historial_max"] == "200"

    ajustes.guardar({"informe_prefijo": "reporte_", "historial_max": "50", "base_respaldo_auto": False})
    assert ajustes.obtener("informe_prefijo") == "reporte_"
    assert ajustes.historial_maximo() == 50
    assert ajustes.obtener_bool("base_respaldo_auto") is False

    ajustes.restablecer()
    assert ajustes.obtener("informe_prefijo") == "informe_"
    assert ajustes.obtener_bool("base_respaldo_auto") is True


def test_prefijo_y_stock_semilla_en_informes(data_tmp):
    semilla = data_tmp / "stock_custom.txt"
    shutil.copy2(data_tmp / "test_stock.txt", semilla)
    semilla.write_text(semilla.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    original = semilla.read_text(encoding="utf-8")
    semilla.write_text(original, encoding="utf-8")

    ajustes.guardar({"informe_prefijo": "reporte_", "stock_semilla": str(semilla)})
    assert informes.sugerir_nombre("2026-12-22") == "reporte_2026-12-22"
    inf = informes.crear_informe(fecha_reporte="2026-12-22", usuario="admin")
    assert inf["nombre"] == "reporte_2026-12-22"
    ctx = informes.contexto(inf)
    assert ctx.stock_file.exists()
    assert ctx.stock_file.read_text(encoding="utf-8") == original


def test_auto_exporta_solo_hoja_configurada(data_tmp):
    ajustes.guardar(
        {
            "auto_prefijo_archivo": "mi_",
            "auto_sufijo_archivo": "_datos",
            "auto_hoja_salida": "datos_informe",
            "auto_hoja_base": "base_0_navidad",
        }
    )
    salida_dir = data_tmp / "salida_auto"
    res = auto.run_auto(
        paths.plantilla_excel(),
        paths.resultado_file(),
        paths.json_productos(),
        salida_dir,
    )
    archivo = Path(res["salidas"][0])
    assert archivo.parent == salida_dir
    assert archivo.exists()
    assert archivo.name.startswith("mi_") and archivo.name.endswith("_datos.xlsx")
    wb = load_workbook(archivo)
    assert wb.sheetnames == ["datos_informe"]
    assert res["extra"]["hoja_exportada"] == "datos_informe"


def test_respaldo_automatico_configurable(data_tmp):
    modelo = servicio.cargar_modelo()
    ajustes.establecer("base_respaldo_auto", False)
    res = servicio.regenerar_excel_base(modelo)
    assert res["respaldo"] is None
    ajustes.establecer("base_respaldo_auto", True)
    res2 = servicio.regenerar_excel_base(modelo)
    assert res2["respaldo"] is not None and paths.Path(res2["respaldo"]).exists()


def test_historial_maximo_configurable(data_tmp):
    ajustes.establecer("historial_max", "25")
    for i in range(30):
        history.agregar_entrada("merge", "ok", "admin", [], [], str(i), "", 0.1)
    entradas = history.cargar_historial()
    assert len(entradas) == 25
    assert entradas[0]["resumen"] == "29"
    assert entradas[-1]["resumen"] == "5"


def test_ventas_mes_salida_configurable(data_tmp):
    default = ajustes.ventas_mes_salida_path()
    assert default == data_tmp / "ventas_compilatorio" / "resultados.xlsx"
    personalizada = data_tmp / "otra_carpeta" / "ventas_mes.xlsx"
    ajustes.establecer("ventas_mes_salida", str(personalizada))
    assert ajustes.ventas_mes_salida_path() == personalizada
    ajustes.establecer("ventas_mes_salida", "relativa/salida.xlsx")
    assert ajustes.ventas_mes_salida_path() == data_tmp / "relativa" / "salida.xlsx"
