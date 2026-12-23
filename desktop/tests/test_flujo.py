"""Pruebas del estado del recorrido guiado (pasos completos y reanudación)."""

from __future__ import annotations

from app.core import flujo, informes


def test_estado_pasos_y_reanudacion(data_tmp):
    inf = informes.crear_informe(fecha_reporte="2026-12-22", usuario="admin")
    ctx = informes.contexto(inf)

    estado = flujo.estado_pasos(inf)
    assert estado == {"ventas": False, "stock": False, "excel": False, "completo": False}
    assert flujo.primer_paso_pendiente(inf) == "ventas"
    assert flujo.resumen_estado(inf) == ("Sin iniciar", "pendiente")

    # paso 1: ventas
    for nombre in ("montos.csv", "sucursales.csv", "ventas.csv"):
        (ctx.ventas_mod_dir / nombre).write_text("a|b\n", encoding="utf-8")
    estado = flujo.estado_pasos(inf)
    assert estado["ventas"] and not estado["stock"]
    assert flujo.primer_paso_pendiente(inf) == "stock"
    assert flujo.resumen_estado(inf) == ("Falta Unir Stock", "en_curso")

    # paso 2: stock
    ctx.resultado_file.write_text("nombre|salitre\n", encoding="utf-8")
    assert flujo.primer_paso_pendiente(inf) == "productos"
    assert flujo.resumen_estado(inf) == ("Falta Informe Excel", "en_curso")

    # paso 3: informe Excel
    (ctx.informes_dir / "base_0_2026-12-22-10-00-00_modificado.xlsx").write_bytes(b"xlsx")
    estado = flujo.estado_pasos(inf)
    assert estado["excel"] and estado["completo"]
    assert flujo.primer_paso_pendiente(inf) == "listo"
    assert flujo.resumen_estado(inf) == ("Completo", "completo")

    # si se borra una salida, el recorrido vuelve a pedir ese paso
    ctx.resultado_file.unlink()
    assert flujo.primer_paso_pendiente(inf) == "stock"
    assert flujo.estado_pasos(inf)["completo"] is False
