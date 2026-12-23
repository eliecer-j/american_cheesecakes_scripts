"""Estado del recorrido guiado de un informe.

El recorrido se calcula a partir de los archivos realmente generados en la carpeta
del informe, de modo que al reabrirlo se pueda retomar en el primer paso pendiente
sin necesidad de guardar estado adicional en la base de datos.
"""

from __future__ import annotations

from pathlib import Path

from . import informes

# claves de los pasos del asistente (en orden)
PASOS = ("datos", "ventas", "stock", "productos", "excel", "listo")

ETIQUETAS = {
    "datos": "Datos del informe",
    "ventas": "Ventas",
    "stock": "Unir stock",
    "productos": "Productos nuevos",
    "excel": "Informe Excel",
    "listo": "Listo",
}


def estado_pasos(informe: dict, path: str | Path | None = None) -> dict:
    """Devuelve qué pasos principales ya están completos según los archivos del informe."""
    ctx = informes.contexto(informe, path)
    ventas_ok = all(
        (ctx.ventas_mod_dir / nombre).exists()
        for nombre in ("montos.csv", "sucursales.csv", "ventas.csv")
    )
    stock_ok = ctx.resultado_file.exists()
    excel_ok = False
    if ctx.informes_dir.is_dir():
        excel_ok = any(
            archivo.suffix.lower() == ".xlsx" and archivo.is_file()
            for archivo in ctx.informes_dir.iterdir()
        )
    completo = ventas_ok and stock_ok and excel_ok
    return {
        "ventas": ventas_ok,
        "stock": stock_ok,
        "excel": excel_ok,
        "completo": completo,
    }


def primer_paso_pendiente(informe: dict, path: str | Path | None = None) -> str:
    """Primer paso del asistente que falta por completar (o 'listo')."""
    estado = estado_pasos(informe, path)
    if not estado["ventas"]:
        return "ventas"
    if not estado["stock"]:
        return "stock"
    if not estado["excel"]:
        return "productos"
    return "listo"


def resumen_estado(informe: dict, path: str | Path | None = None) -> tuple[str, str]:
    """Texto y clave de estado para mostrar en el listado de informes."""
    estado = estado_pasos(informe, path)
    if estado["completo"]:
        return "Completo", "completo"
    if not estado["ventas"] and not estado["stock"] and not estado["excel"]:
        return "Sin iniciar", "pendiente"
    if not estado["stock"]:
        return "Falta Unir Stock", "en_curso"
    if not estado["excel"]:
        return "Falta Informe Excel", "en_curso"
    return "Falta Ventas", "en_curso"
