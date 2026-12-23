"""Widgets reutilizables de la interfaz."""

from __future__ import annotations

import os
import subprocess
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


# --------------------------------------------------------------------------- abrir rutas
def abrir_archivo(path: str | Path) -> None:
    path = Path(path)
    if not path.exists():
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def abrir_en_bloc_de_notas(path: str | Path) -> bool:
    """Abre un archivo de texto en el Bloc de notas (o editor por defecto) sin bloquear la app."""
    path = Path(path)
    if not path.exists():
        return False
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["notepad.exe", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-t", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        return True
    except Exception:
        abrir_archivo(path)
        return True


def abrir_carpeta(path: str | Path) -> None:
    path = Path(path)
    carpeta = path if path.is_dir() else path.parent
    if not carpeta.exists():
        return
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(carpeta))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(carpeta)])
        else:
            subprocess.Popen(["xdg-open", str(carpeta)])
    except Exception:
        pass


# --------------------------------------------------------------------------- worker
class Worker(QThread):
    log_signal = Signal(str)
    done = Signal(dict)
    failed = Signal(str, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self) -> None:
        try:
            resultado = self.fn(self.log_signal.emit)
            self.done.emit(resultado if isinstance(resultado, dict) else {})
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc), traceback.format_exc())


# --------------------------------------------------------------------------- widgets básicos
class Card(QFrame):
    def __init__(self, titulo: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.layout_v = QVBoxLayout(self)
        self.layout_v.setContentsMargins(18, 16, 18, 16)
        self.layout_v.setSpacing(12)
        if titulo:
            lbl = QLabel(titulo)
            lbl.setObjectName("cardTitle")
            self.layout_v.addWidget(lbl)


class DropLineEdit(QLineEdit):
    dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event):  # noqa: N802
        urls = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.dropped.emit(urls[0])
            event.acceptProposedAction()


class FilePicker(QWidget):
    """Campo de ruta con botón Examinar (archivo, carpeta o guardar)."""

    def __init__(
        self,
        valor: str | Path | None = None,
        modo: str = "open",
        filtro: str = "Todos los archivos (*)",
        directorio: bool = False,
        placeholder: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.modo = modo
        self.filtro = filtro
        self.directorio = directorio
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.edit = DropLineEdit()
        self.edit.setMinimumWidth(80)
        self.edit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.edit.setPlaceholderText(placeholder)
        if valor:
            self.edit.setText(str(valor))
        self.edit.dropped.connect(self._on_drop)
        self.btn = QPushButton("Examinar…")
        self.btn.setProperty("variant", "secondary")
        self.btn.clicked.connect(self._examinar)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.btn)

    def _on_drop(self, ruta: str) -> None:
        if self.directorio and Path(ruta).is_file():
            ruta = str(Path(ruta).parent)
        self.edit.setText(ruta)

    def _examinar(self) -> None:
        actual = self.edit.text().strip()
        inicio = str(Path(actual).parent) if actual and Path(actual).suffix else (actual or str(Path.home()))
        if self.directorio:
            ruta = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta", inicio)
        elif self.modo == "save":
            ruta, _ = QFileDialog.getSaveFileName(self, "Guardar como", actual or inicio, self.filtro)
        else:
            ruta, _ = QFileDialog.getOpenFileName(self, "Seleccionar archivo", inicio, self.filtro)
        if ruta:
            self.edit.setText(ruta)

    def texto(self) -> str:
        return self.edit.text().strip()

    def ruta(self) -> Path:
        return Path(self.texto())

    def set_ruta(self, ruta: str | Path | None) -> None:
        self.edit.setText(str(ruta) if ruta else "")


class OutputList(QWidget):
    """Lista de archivos generados con botones Abrir / Carpeta."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(8)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setVisible(False)

    def set_salidas(self, salidas: list[str] | None) -> None:
        while self._lay.count():
            item = self._lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        salidas = salidas or []
        self.setVisible(bool(salidas))
        for ruta_s in salidas:
            ruta = Path(ruta_s)
            fila = QWidget()
            h = QHBoxLayout(fila)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(8)
            existe = ruta.exists()
            lbl = QLabel(("📄 " if existe else "⚠ ") + ruta.name)
            lbl.setToolTip(str(ruta))
            lbl.setProperty("fieldLabel", True)
            sub = QLabel(str(ruta) if existe else f"{ruta}  (ya no existe)")
            sub.setObjectName("hint")
            sub.setWordWrap(True)
            sub.setMinimumWidth(0)
            sub.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            btn_abrir = QPushButton("Abrir")
            btn_abrir.setProperty("variant", "secondary")
            btn_abrir.setEnabled(existe and ruta.is_file())
            btn_abrir.clicked.connect(lambda _=False, p=str(ruta): abrir_archivo(p))
            btn_carpeta = QPushButton("Carpeta")
            btn_carpeta.setProperty("variant", "secondary")
            btn_carpeta.setEnabled(ruta.parent.exists())
            btn_carpeta.clicked.connect(lambda _=False, p=str(ruta): abrir_carpeta(p))
            h.addWidget(lbl)
            h.addWidget(sub, 1)
            h.addWidget(btn_abrir)
            h.addWidget(btn_carpeta)
            self._lay.addWidget(fila)


class LogConsole(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("console")
        self.setReadOnly(True)
        self.setMinimumHeight(160)
        self.setPlaceholderText("Aquí se mostrará el registro de la ejecución…")
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)

    def agregar(self, texto: str) -> None:
        self.appendPlainText(texto)
        barra = self.verticalScrollBar()
        barra.setValue(barra.maximum())
