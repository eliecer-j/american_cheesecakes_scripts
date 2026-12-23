"""Punto de entrada de la app de escritorio Gestor de Ventas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app.core import informes, paths  # noqa: E402
from app.ui.login_window import LoginWindow  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.styles import aplicar_estilos  # noqa: E402


def main() -> int:
    paths.ensure_data_layout()
    informes.migrar_datos_iniciales(usuario="sistema")
    app = QApplication(sys.argv)
    app.setApplicationName("Gestor de Ventas")
    app.setOrganizationName("Eliecer")
    aplicar_estilos(app)

    while True:
        login = LoginWindow()
        if login.exec() != QDialog.Accepted or not login.usuario:
            break
        ventana = MainWindow(login.usuario)
        ventana.show()
        app.exec()
        if not ventana.logout:
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
