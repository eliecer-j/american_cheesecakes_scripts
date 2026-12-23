import shutil
import sys
from pathlib import Path

import pytest

DESKTOP = Path(__file__).resolve().parents[1]
if str(DESKTOP) not in sys.path:
    sys.path.insert(0, str(DESKTOP))


@pytest.fixture()
def data_tmp(tmp_path, monkeypatch):
    """Copia los datos de desktop/data a una carpeta temporal y apunta DESKTOP_DATA_DIR allí."""
    origen = DESKTOP / "data"
    destino = tmp_path / "data"
    # no copiar datos de ejecución del usuario (base SQLite ni informes creados)
    shutil.copytree(
        origen,
        destino,
        ignore=shutil.ignore_patterns("app.db*", "reportes", "__pycache__"),
    )
    monkeypatch.setenv("DESKTOP_DATA_DIR", str(destino))
    return destino
