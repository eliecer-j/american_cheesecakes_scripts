"""Ventana principal: inicio de informes, asistente guiado y herramientas secundarias."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core import auth, informes
from .guided_flow import GuidedFlow
from .pages.ajustes_page import AjustesPage
from .pages.archivos_page import ArchivosPage
from .pages.base_excel_page import BaseExcelPage
from .pages.base_page import configurar_tabla
from .pages.historial_page import HistorialPage
from .pages.informes_page import InformesPage
from .pages.nuevos_productos_page import NuevosProductosPage
from .pages.ventas_mes_page import VentasMesPage


class ChangePasswordDialog(QDialog):
    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.setWindowTitle("Cambiar contraseña")
        self.setFixedWidth(430)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(10)
        titulo = QLabel("Cambiar contraseña")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel(f"Usuario: {usuario.get('usuario')}")
        desc.setObjectName("hint")
        lay.addWidget(desc)

        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.actual = QLineEdit()
        self.actual.setEchoMode(QLineEdit.Password)
        self.nueva = QLineEdit()
        self.nueva.setEchoMode(QLineEdit.Password)
        self.confirmar = QLineEdit()
        self.confirmar.setEchoMode(QLineEdit.Password)
        for etiqueta, widget in (("Contraseña actual", self.actual), ("Nueva contraseña", self.nueva), ("Confirmar nueva", self.confirmar)):
            lbl = QLabel(etiqueta)
            lbl.setObjectName("fieldLabel")
            form.addRow(lbl, widget)
        lay.addLayout(form)

        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color:#b91c1c;")
        self.error.setVisible(False)
        lay.addWidget(self.error)

        fila = QHBoxLayout()
        fila.addStretch(1)
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setProperty("variant", "secondary")
        btn_cancelar.clicked.connect(self.reject)
        btn_guardar = QPushButton("Guardar")
        btn_guardar.setDefault(True)
        btn_guardar.clicked.connect(self._guardar)
        fila.addWidget(btn_cancelar)
        fila.addWidget(btn_guardar)
        lay.addLayout(fila)

    def _guardar(self) -> None:
        if self.nueva.text() != self.confirmar.text():
            self._error("La nueva contraseña y la confirmación no coinciden.")
            return
        try:
            auth.cambiar_password(self.usuario["usuario"], self.actual.text(), self.nueva.text())
        except Exception as exc:  # noqa: BLE001
            self._error(str(exc))
            return
        QMessageBox.information(self, "Contraseña actualizada", "Tu contraseña se cambió correctamente.")
        self.accept()

    def _error(self, texto: str) -> None:
        self.error.setText(texto)
        self.error.setVisible(True)


class NuevoUsuarioDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nuevo usuario")
        self.setFixedWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(10)
        titulo = QLabel("Crear usuario")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.usuario = QLineEdit()
        self.usuario.setPlaceholderText("Mínimo 3 caracteres, sin espacios")
        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("Nombre visible (opcional)")
        self.rol = QComboBox()
        self.rol.addItem("Usuario", "usuario")
        self.rol.addItem("Administrador", "admin")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Mínimo 4 caracteres")
        for etiqueta, widget in (("Usuario", self.usuario), ("Nombre", self.nombre), ("Rol", self.rol), ("Contraseña", self.password)):
            lbl = QLabel(etiqueta)
            lbl.setObjectName("fieldLabel")
            form.addRow(lbl, widget)
        lay.addLayout(form)
        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color:#b91c1c;")
        self.error.setVisible(False)
        lay.addWidget(self.error)
        fila = QHBoxLayout()
        fila.addStretch(1)
        btn_c = QPushButton("Cancelar")
        btn_c.setProperty("variant", "secondary")
        btn_c.clicked.connect(self.reject)
        btn_ok = QPushButton("Crear usuario")
        btn_ok.setDefault(True)
        btn_ok.clicked.connect(self._crear)
        fila.addWidget(btn_c)
        fila.addWidget(btn_ok)
        lay.addLayout(fila)

    def _crear(self) -> None:
        try:
            auth.crear_usuario(
                self.usuario.text(),
                self.password.text(),
                nombre=self.nombre.text(),
                rol=self.rol.currentData(),
            )
        except Exception as exc:  # noqa: BLE001
            self.error.setText(str(exc))
            self.error.setVisible(True)
            return
        self.accept()


class UsuariosDialog(QDialog):
    def __init__(self, usuario_actual: dict, parent=None):
        super().__init__(parent)
        self.usuario_actual = usuario_actual
        self.setWindowTitle("Usuarios")
        self.resize(690, 440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)
        titulo = QLabel("Usuarios de la aplicación")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel("Los usuarios y contraseñas se guardan en la base de datos SQLite local (data/app.db).")
        desc.setObjectName("hint")
        lay.addWidget(desc)

        self.tabla = QTableWidget()
        configurar_tabla(self.tabla, ["Usuario", "Nombre", "Rol", "Creado"], stretch_col=1)
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        lay.addWidget(self.tabla, 1)

        fila = QHBoxLayout()
        btn_nuevo = QPushButton("➕  Nuevo usuario")
        btn_nuevo.clicked.connect(self._nuevo)
        btn_pass = QPushButton("🔑  Restablecer contraseña")
        btn_pass.setProperty("variant", "secondary")
        btn_pass.clicked.connect(self._restablecer)
        btn_del = QPushButton("🗑  Eliminar")
        btn_del.setProperty("variant", "danger")
        btn_del.clicked.connect(self._eliminar)
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setProperty("variant", "secondary")
        btn_cerrar.clicked.connect(self.accept)
        fila.addWidget(btn_nuevo)
        fila.addWidget(btn_pass)
        fila.addWidget(btn_del)
        fila.addStretch(1)
        fila.addWidget(btn_cerrar)
        lay.addLayout(fila)
        self._cargar()

    def _cargar(self) -> None:
        self._usuarios = auth.listar_usuarios()
        self.tabla.setRowCount(len(self._usuarios))
        for i, u in enumerate(self._usuarios):
            valores = [u["usuario"], u.get("nombre", ""), "Administrador" if u.get("rol") == "admin" else "Usuario", str(u.get("creado", ""))[:19].replace("T", " ")]
            for j, v in enumerate(valores):
                self.tabla.setItem(i, j, QTableWidgetItem(v))
        if self._usuarios:
            self.tabla.selectRow(0)

    def _seleccionado(self) -> dict | None:
        fila = self.tabla.currentRow()
        if 0 <= fila < len(self._usuarios):
            return self._usuarios[fila]
        QMessageBox.information(self, "Selecciona un usuario", "Elige un usuario de la tabla.")
        return None

    def _nuevo(self) -> None:
        dlg = NuevoUsuarioDialog(self)
        if dlg.exec() == QDialog.Accepted:
            self._cargar()

    def _restablecer(self) -> None:
        u = self._seleccionado()
        if not u:
            return
        from PySide6.QtWidgets import QInputDialog

        nueva, ok = QInputDialog.getText(
            self,
            "Restablecer contraseña",
            f"Nueva contraseña para '{u['usuario']}':",
            QLineEdit.Password,
        )
        if not ok:
            return
        try:
            auth.restablecer_password(u["usuario"], nueva)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo cambiar", str(exc))
            return
        QMessageBox.information(self, "Contraseña restablecida", f"Se actualizó la contraseña de '{u['usuario']}'.")

    def _eliminar(self) -> None:
        u = self._seleccionado()
        if not u:
            return
        resp = QMessageBox.question(
            self,
            "Eliminar usuario",
            f"¿Eliminar al usuario '{u['usuario']}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp != QMessageBox.Yes:
            return
        try:
            auth.eliminar_usuario(u["usuario"], solicitante=self.usuario_actual.get("usuario"))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo eliminar", str(exc))
            return
        self._cargar()


class MainWindow(QMainWindow):
    def __init__(self, usuario: dict):
        super().__init__()
        self.usuario = usuario
        self.logout = False
        self.informe_activo: dict | None = None
        self._origen_herramienta = "inicio"
        self.setWindowTitle("Gestor de Ventas · App de escritorio")
        self.resize(1280, 820)
        self.setMinimumSize(1060, 680)
        self._construir()
        self._actualizar_barra()
        self._mostrar_inicio()

    # ------------------------------------------------------------------ construcción
    def _construir(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        raiz = QVBoxLayout(central)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        # ---------------- barra superior mínima
        topbar = QFrame()
        topbar.setObjectName("topBar")
        topbar.setFixedHeight(60)
        hb = QHBoxLayout(topbar)
        hb.setContentsMargins(20, 0, 14, 0)
        hb.setSpacing(10)

        marca = QLabel("📊  Gestor de Ventas")
        marca.setObjectName("topBrand")
        hb.addWidget(marca)

        self.btn_nav = QPushButton("←  Todos los informes")
        self.btn_nav.setObjectName("topButton")
        self.btn_nav.setCursor(Qt.PointingHandCursor)
        self.btn_nav.clicked.connect(self._nav_click)
        self.btn_nav.setVisible(False)
        hb.addWidget(self.btn_nav)

        self.lbl_informe_activo = QLabel("")
        self.lbl_informe_activo.setObjectName("topReportBadge")
        self.lbl_informe_activo.setVisible(False)
        hb.addWidget(self.lbl_informe_activo)

        hb.addStretch(1)

        self.btn_herramientas = QPushButton("Herramientas  ▾")
        self.btn_herramientas.setObjectName("topButton")
        self.btn_herramientas.setCursor(Qt.PointingHandCursor)
        self.btn_herramientas.setMenu(self._menu_herramientas())
        hb.addWidget(self.btn_herramientas)

        nombre_usuario = self.usuario.get("nombre") or self.usuario.get("usuario") or "?"
        self.btn_usuario = QPushButton(f"👤  {nombre_usuario}  ▾")
        self.btn_usuario.setObjectName("topButton")
        self.btn_usuario.setCursor(Qt.PointingHandCursor)
        self.btn_usuario.setMenu(self._menu_usuario())
        hb.addWidget(self.btn_usuario)

        # ---------------- páginas
        self.inicio_page = InformesPage(self.usuario)
        self.inicio_page.nuevo_informe.connect(self._nuevo_informe)
        self.inicio_page.abrir_informe.connect(self._abrir_informe)
        self.inicio_page.ver_historial_informe.connect(self._abrir_historial_de_informe)
        self.inicio_page.informe_eliminado.connect(self._informe_eliminado)

        self.guided = GuidedFlow(self.usuario)
        self.guided.salir_a_inicio.connect(self._mostrar_inicio)
        self.guided.informe_cambiado.connect(self._on_informe_cambiado)
        self.guided.abrir_herramienta.connect(self._abrir_herramienta)

        self.ventas_mes_page = VentasMesPage(self.usuario)
        self.ventas_mes_page.ver_historial.connect(self._abrir_historial_global)
        self.ajustes_page = AjustesPage(self.usuario)
        self.base_excel_page = BaseExcelPage(self.usuario)
        self.nuevos_productos_page = NuevosProductosPage(self.usuario)
        self.archivos_page = ArchivosPage(self.usuario)
        self.historial_page = HistorialPage(self.usuario)

        self.root_stack = QStackedWidget()
        self._indices: dict[str, int] = {}

        def agregar(clave: str, widget: QWidget) -> None:
            self._indices[clave] = self.root_stack.count()
            self.root_stack.addWidget(widget)

        agregar("inicio", self.inicio_page)
        agregar("guided", self.guided)
        agregar("ventas_mes", self.ventas_mes_page)
        agregar("ajustes", self.ajustes_page)
        agregar("base_excel", self.base_excel_page)
        agregar("nuevos_productos", self.nuevos_productos_page)
        agregar("archivos", self.archivos_page)
        agregar("historial", self.historial_page)

        raiz.addWidget(topbar)
        raiz.addWidget(self.root_stack, 1)

    def _menu_herramientas(self) -> QMenu:
        menu = QMenu(self)
        menu.setObjectName("topMenu")
        for clave, texto in (
            ("archivos", "Archivos del informe"),
            ("historial", "Historial"),
            ("nuevos_productos", "Productos nuevos"),
            ("base_excel", "Base Excel"),
        ):
            accion = menu.addAction(texto)
            accion.triggered.connect(lambda _=False, k=clave: self._abrir_herramienta(k))
        menu.addSeparator()
        accion = menu.addAction("Ventas del Mes")
        accion.triggered.connect(self._mostrar_ventas_mes)
        accion = menu.addAction("Ajustes")
        accion.triggered.connect(self._mostrar_ajustes)
        return menu

    def _menu_usuario(self) -> QMenu:
        menu = QMenu(self)
        menu.setObjectName("topMenu")
        accion = menu.addAction("Cambiar contraseña")
        accion.triggered.connect(self._cambiar_password)
        if self.usuario.get("rol") == "admin":
            accion = menu.addAction("Usuarios")
            accion.triggered.connect(self._abrir_usuarios)
        menu.addSeparator()
        accion = menu.addAction("Cerrar sesión")
        accion.triggered.connect(self._cerrar_sesion)
        return menu

    # ------------------------------------------------------------------ barra superior
    def _actualizar_barra(self) -> None:
        idx = self.root_stack.currentIndex()
        if idx == self._indices["inicio"]:
            self.btn_nav.setVisible(False)
        else:
            self.btn_nav.setVisible(True)
            self.btn_nav.setText(
                "←  Todos los informes" if idx == self._indices["guided"] else "←  Volver"
            )
        if self.informe_activo:
            self.lbl_informe_activo.setText(
                f"Informe: {self.informe_activo['nombre']}  ·  {self.informe_activo.get('fecha_reporte', '')}"
            )
            self.lbl_informe_activo.setVisible(True)
        else:
            self.lbl_informe_activo.setVisible(False)

    def _recordar_origen(self) -> None:
        idx = self.root_stack.currentIndex()
        if idx == self._indices["guided"]:
            self._origen_herramienta = "guided"
        elif idx == self._indices["inicio"]:
            self._origen_herramienta = "inicio"

    def _puede_navegar(self) -> bool:
        if self._hay_tareas():
            QMessageBox.information(
                self,
                "Tarea en curso",
                "Hay un proceso ejecutándose. Espera a que termine antes de cambiar de pantalla.",
            )
            return False
        return True

    def _nav_click(self) -> None:
        if not self._puede_navegar():
            return
        idx = self.root_stack.currentIndex()
        if idx == self._indices["guided"]:
            self._mostrar_inicio()
            return
        if self._origen_herramienta == "guided" and self.informe_activo and self.guided.informe:
            self.root_stack.setCurrentIndex(self._indices["guided"])
            paso = self.guided.paso_actual()
            if paso is not None:
                paso.al_entrar()
            self._actualizar_barra()
            return
        self._mostrar_inicio()

    # ------------------------------------------------------------------ informe activo
    def _marcar_informe_en_paginas(self) -> None:
        for pagina in (
            self.base_excel_page,
            self.nuevos_productos_page,
            self.archivos_page,
            self.historial_page,
        ):
            if hasattr(pagina, "set_informe"):
                pagina.set_informe(self.informe_activo)

    def _on_informe_cambiado(self, informe) -> None:
        if isinstance(informe, dict):
            self.informe_activo = informes.obtener_informe(informe["id"]) or informe
        else:
            self.informe_activo = None
        self._marcar_informe_en_paginas()
        self._actualizar_barra()

    def _informe_eliminado(self, informe_id: int) -> None:
        if not self.informe_activo or self.informe_activo.get("id") != informe_id:
            return
        self.informe_activo = None
        self.guided.limpiar()
        self._marcar_informe_en_paginas()
        if self.root_stack.currentIndex() == self._indices["guided"]:
            self.root_stack.setCurrentIndex(self._indices["inicio"])
            self.inicio_page.refresh()
        self._actualizar_barra()

    # ------------------------------------------------------------------ navegación principal
    def _mostrar_inicio(self) -> None:
        if not self._puede_navegar():
            return
        if self.informe_activo and informes.obtener_informe(self.informe_activo["id"]) is None:
            self._informe_eliminado(self.informe_activo["id"])
        self.root_stack.setCurrentIndex(self._indices["inicio"])
        self._origen_herramienta = "inicio"
        self.inicio_page.refresh()
        self._actualizar_barra()

    def _nuevo_informe(self) -> None:
        if not self._puede_navegar():
            return
        self.informe_activo = None
        self._marcar_informe_en_paginas()
        self.guided.iniciar_nuevo()
        self.root_stack.setCurrentIndex(self._indices["guided"])
        self._actualizar_barra()

    def _abrir_informe(self, informe: dict) -> None:
        if not self._puede_navegar():
            return
        actualizado = informes.obtener_informe(informe["id"]) or informe
        self.informe_activo = actualizado
        self._marcar_informe_en_paginas()
        self.guided.abrir_informe(actualizado)
        self.root_stack.setCurrentIndex(self._indices["guided"])
        self._actualizar_barra()

    # ------------------------------------------------------------------ herramientas secundarias
    def _abrir_herramienta(self, clave: str) -> None:
        if not self._puede_navegar():
            return
        if clave in ("archivos", "historial", "nuevos_productos") and not self.informe_activo:
            QMessageBox.information(
                self,
                "Abre un informe",
                "Primero abre o crea un informe para usar esta herramienta.",
            )
            return
        self._recordar_origen()
        if clave == "base_excel":
            self.base_excel_page.set_informe(self.informe_activo)
            self.base_excel_page.refresh()
        elif clave == "nuevos_productos":
            self.nuevos_productos_page.set_informe(self.informe_activo)
        elif clave == "archivos":
            self.archivos_page.set_informe(self.informe_activo)
        elif clave == "historial":
            self.historial_page.set_informe(self.informe_activo)
            self.historial_page.combo_ambito.setCurrentIndex(0)
            self.historial_page.refresh()
        self.root_stack.setCurrentIndex(self._indices[clave])
        self._actualizar_barra()

    def _mostrar_ventas_mes(self) -> None:
        if not self._puede_navegar():
            return
        self._recordar_origen()
        self.root_stack.setCurrentIndex(self._indices["ventas_mes"])
        self.ventas_mes_page.aplicar_ajustes()
        self.ventas_mes_page.refrescar_recientes()
        self._actualizar_barra()

    def _mostrar_ajustes(self) -> None:
        if not self._puede_navegar():
            return
        self._recordar_origen()
        self.root_stack.setCurrentIndex(self._indices["ajustes"])
        self.ajustes_page.refresh()
        self._actualizar_barra()

    def _abrir_historial_de_informe(self, informe: dict) -> None:
        if not self._puede_navegar():
            return
        actualizado = informes.obtener_informe(informe["id"]) or informe
        self.informe_activo = actualizado
        self._marcar_informe_en_paginas()
        self._origen_herramienta = "inicio"
        pagina = self.historial_page
        pagina.set_informe(actualizado)
        pagina.combo_ambito.setCurrentIndex(0)
        pagina.refresh()
        self.root_stack.setCurrentIndex(self._indices["historial"])
        self._actualizar_barra()

    def _abrir_historial_global(self, proceso: str | None = None) -> None:
        if not self._puede_navegar():
            return
        self._recordar_origen()
        pagina = self.historial_page
        pagina.set_informe(self.informe_activo)
        self.root_stack.setCurrentIndex(self._indices["historial"])
        pagina.refresh()
        idx_amb = pagina.combo_ambito.findData("todos")
        if idx_amb >= 0:
            pagina.combo_ambito.blockSignals(True)
            pagina.combo_ambito.setCurrentIndex(idx_amb)
            pagina.combo_ambito.blockSignals(False)
        if proceso:
            idxp = pagina.combo_proceso.findData(proceso)
            if idxp >= 0:
                pagina.combo_proceso.blockSignals(True)
                pagina.combo_proceso.setCurrentIndex(idxp)
                pagina.combo_proceso.blockSignals(False)
        pagina._aplicar_filtros()
        self._actualizar_barra()

    # ------------------------------------------------------------------ sesión
    def _abrir_usuarios(self) -> None:
        UsuariosDialog(self.usuario, self).exec()

    def _cambiar_password(self) -> None:
        ChangePasswordDialog(self.usuario, self).exec()

    def _cerrar_sesion(self) -> None:
        if self._hay_tareas():
            QMessageBox.information(self, "Tarea en curso", "Espera a que termine la tarea que está en ejecución.")
            return
        resp = QMessageBox.question(
            self,
            "Cerrar sesión",
            f"¿Cerrar la sesión de {self.usuario.get('usuario')}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if resp == QMessageBox.Yes:
            self.logout = True
            self.close()

    def _hay_tareas(self) -> bool:
        paginas = (
            self.guided,
            self.ventas_mes_page,
            self.base_excel_page,
            self.nuevos_productos_page,
        )
        return any(getattr(p, "tiene_tarea", lambda: False)() for p in paginas)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._hay_tareas():
            QMessageBox.information(
                self, "Tarea en ejecución", "Hay un proceso ejecutándose. Espera a que termine antes de cerrar."
            )
            event.ignore()
            return
        event.accept()
