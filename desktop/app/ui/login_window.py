"""Ventana de inicio de sesión."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core import auth


class LoginWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Iniciar sesión · Gestor de Ventas")
        self.setFixedSize(900, 580)
        self.usuario: dict | None = None
        auth.ensure_default_admin()
        self._construir()
        self.input_usuario.setFocus()

    def _construir(self) -> None:
        root = QWidget()
        root.setObjectName("loginRoot")
        contenedor = QVBoxLayout(self)
        contenedor.setContentsMargins(0, 0, 0, 0)
        contenedor.addWidget(root)

        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # ---------------- panel de marca
        marca = QFrame()
        marca.setObjectName("loginBrand")
        marca.setFixedWidth(370)
        vm = QVBoxLayout(marca)
        vm.setContentsMargins(36, 44, 36, 36)
        vm.setSpacing(14)

        logo = QLabel("📊")
        logo.setStyleSheet("font-size: 34pt;")
        vm.addWidget(logo)

        titulo = QLabel("Gestor de\nVentas")
        titulo.setObjectName("brandTitle")
        vm.addWidget(titulo)

        sub = QLabel("Ventas · Stock · Informes · Ventas del mes")
        sub.setObjectName("brandSubtitle")
        sub.setWordWrap(True)
        vm.addWidget(sub)
        vm.addSpacing(18)

        for texto in (
            "🧾  Genera montos, sucursales y ventas",
            "🔗  Une ventas con stock en un clic",
            "📊  Crea el informe Excel automáticamente",
            "🆕  Agrega productos nuevos al Excel base",
            "🕘  Historial de todo lo generado",
        ):
            f = QLabel(texto)
            f.setObjectName("brandFeature")
            f.setWordWrap(True)
            vm.addWidget(f)
        vm.addStretch(1)
        pie = QLabel("Datos locales · SQLite")
        pie.setStyleSheet("color:#bfdbfe; font-size:9pt;")
        vm.addWidget(pie)

        lay.addWidget(marca)

        # ---------------- formulario
        panel = QWidget()
        vp = QVBoxLayout(panel)
        vp.setContentsMargins(56, 48, 56, 36)
        vp.setSpacing(10)

        hola = QLabel("Iniciar sesión")
        hola.setStyleSheet("font-size: 21pt; font-weight: 800; color:#0f172a;")
        vp.addWidget(hola)
        desc = QLabel("Ingresa tus credenciales para acceder a la aplicación.")
        desc.setObjectName("hint")
        desc.setWordWrap(True)
        vp.addWidget(desc)
        vp.addSpacing(18)

        lbl_u = QLabel("Usuario")
        lbl_u.setObjectName("fieldLabel")
        vp.addWidget(lbl_u)
        self.input_usuario = QLineEdit()
        self.input_usuario.setPlaceholderText("Ej. admin")
        self.input_usuario.setMinimumHeight(40)
        self.input_usuario.returnPressed.connect(self._login)
        vp.addWidget(self.input_usuario)

        lbl_p = QLabel("Contraseña")
        lbl_p.setObjectName("fieldLabel")
        vp.addWidget(lbl_p)
        self.input_password = QLineEdit()
        self.input_password.setPlaceholderText("••••••••")
        self.input_password.setEchoMode(QLineEdit.Password)
        self.input_password.setMinimumHeight(40)
        self.input_password.returnPressed.connect(self._login)
        vp.addWidget(self.input_password)

        self.chk_ver = QCheckBox("Mostrar contraseña")
        self.chk_ver.toggled.connect(
            lambda v: self.input_password.setEchoMode(QLineEdit.Normal if v else QLineEdit.Password)
        )
        vp.addWidget(self.chk_ver)

        self.lbl_error = QLabel("")
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet(
            "background:#fef2f2; color:#b91c1c; border:1px solid #fecaca; border-radius:8px; padding:8px 10px;"
        )
        self.lbl_error.setVisible(False)
        vp.addWidget(self.lbl_error)

        self.btn_login = QPushButton("Entrar")
        self.btn_login.setMinimumHeight(42)
        self.btn_login.setDefault(True)
        self.btn_login.setCursor(Qt.PointingHandCursor)
        self.btn_login.clicked.connect(self._login)
        vp.addWidget(self.btn_login)

        vp.addStretch(1)

        lay.addWidget(panel, 1)

    def _login(self) -> None:
        usuario = self.input_usuario.text().strip()
        password = self.input_password.text()
        if not usuario or not password:
            self._mostrar_error("Ingresa tu usuario y tu contraseña.")
            return
        user = auth.autenticar(usuario, password)
        if user is None:
            self._mostrar_error("Usuario o contraseña incorrectos.")
            self.input_password.selectAll()
            self.input_password.setFocus()
            return
        self.usuario = user
        self.accept()

    def _mostrar_error(self, texto: str) -> None:
        self.lbl_error.setText(texto)
        self.lbl_error.setVisible(True)
