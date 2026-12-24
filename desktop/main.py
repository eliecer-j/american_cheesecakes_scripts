"""Punto de entrada de la app de escritorio Gestor de Ventas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox  # noqa: E402

from app.core import informes, licencia, paths  # noqa: E402
from app.ui.login_window import LoginWindow  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.styles import aplicar_estilos  # noqa: E402


def _licencia_valida() -> bool:
    estado_licencia = licencia.verificar_licencia()
    if estado_licencia == "ok":
        return True
    if estado_licencia == "sin_internet":
        QMessageBox.critical(None, "Sin conexión", "No hay internet. No se puede continuar.")
    else:
        QMessageBox.critical(
            None,
            "Licencia vencida",
            f"Licencia vencida. Contacta a {licencia.CORREO_CONTACTO}",
        )
    return False


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Gestor de Ventas")
    app.setOrganizationName("Eliecer")
    aplicar_estilos(app)

    if not _licencia_valida():
        return 0

    paths.ensure_data_layout()
    informes.migrar_datos_iniciales(usuario="sistema")

    while True:
        login = LoginWindow()
        if login.exec() != QDialog.Accepted or not login.usuario:
            break
        ventana = MainWindow(login.usuario)
        ventana.show()
        app.exec()
        if not ventana.logout:
            break
        if not _licencia_valida():
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
