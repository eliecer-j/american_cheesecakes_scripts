"""Extrae la plantilla JSON del Excel base actual.

Uso:
    python tools/extraer_plantilla.py [excel_entrada] [json_salida]

Por defecto: data/base/base_0.xlsx -> data/plantilla/base_0.json
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import paths  # noqa: E402
from app.core.excel_base.extractor import extraer_modelo  # noqa: E402


def main() -> None:
    entrada = Path(sys.argv[1]) if len(sys.argv) > 1 else paths.base_excel()
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else paths.plantilla_excel()
    if not entrada.exists():
        raise SystemExit(f"No existe el Excel de entrada: {entrada}")
    modelo = extraer_modelo(entrada, salida, origen="base/base_0.xlsx")
    celdas = sum(len(f.get("celdas", {})) for h in modelo["hojas"] for f in h["filas"])
    print(f"Plantilla generada: {salida}")
    print(f"  Hojas: {len(modelo['hojas'])} | Estilos: {len(modelo['estilos'])} | Celdas: {celdas}")


if __name__ == "__main__":
    main()
