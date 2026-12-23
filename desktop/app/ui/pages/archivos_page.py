"""Página: Archivos del informe activo, agrupados por proceso."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core import informes
from ..widgets import Card, abrir_archivo, abrir_carpeta
from .historial_page import PROCESOS

ROL_DATOS = Qt.UserRole


class ArchivosPage(QWidget):
    def __init__(self, usuario: dict, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.informe: dict | None = None
        self._construir()
        self.refresh()

    def _construir(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        cont = QWidget()
        cont.setObjectName("pageContent")
        cont.setStyleSheet("QWidget#pageContent { background: transparent; }")
        scroll.setWidget(cont)
        raiz.addWidget(scroll)

        lay = QVBoxLayout(cont)
        lay.setContentsMargins(30, 24, 30, 28)
        lay.setSpacing(16)

        titulo = QLabel("Archivos del informe")
        titulo.setObjectName("pageTitle")
        lay.addWidget(titulo)
        desc = QLabel(
            "Todos los archivos generados dentro del informe activo, agrupados por proceso. "
            "Cada informe guarda sus salidas en su propia carpeta, separadas de los demás informes."
        )
        desc.setObjectName("pageSubtitle")
        desc.setWordWrap(True)
        lay.addWidget(desc)

        self.lbl_informe = QLabel("")
        self.lbl_informe.setObjectName("reportBadge")
        self.lbl_informe.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.lbl_informe.setVisible(False)
        lay.addWidget(self.lbl_informe, 0, Qt.AlignLeft)

        card = Card("Archivos generados")
        fila = QHBoxLayout()
        fila.setSpacing(10)
        lbl = QLabel("Proceso")
        lbl.setObjectName("fieldLabel")
        self.combo_proceso = QComboBox()
        self.combo_proceso.addItem("Todos los procesos", None)
        for clave, etiqueta in PROCESOS.items():
            self.combo_proceso.addItem(etiqueta, clave)
        self.combo_proceso.setMinimumWidth(190)
        self.combo_proceso.currentIndexChanged.connect(self.refresh)
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("hint")
        self.lbl_info.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.lbl_info.setMinimumWidth(0)
        self.btn_abrir = QPushButton("Abrir")
        self.btn_abrir.setProperty("variant", "secondary")
        self.btn_abrir.setEnabled(False)
        self.btn_abrir.clicked.connect(self._abrir_seleccionado)
        self.btn_carpeta = QPushButton("Abrir carpeta")
        self.btn_carpeta.setProperty("variant", "secondary")
        self.btn_carpeta.setEnabled(False)
        self.btn_carpeta.clicked.connect(self._abrir_carpeta_seleccionado)
        self.btn_actualizar = QPushButton("🔄  Actualizar")
        self.btn_actualizar.clicked.connect(self.refresh)
        fila.addWidget(lbl)
        fila.addWidget(self.combo_proceso)
        fila.addWidget(self.lbl_info, 1)
        fila.addWidget(self.btn_abrir)
        fila.addWidget(self.btn_carpeta)
        fila.addWidget(self.btn_actualizar)
        card.layout_v.addLayout(fila)

        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels(["Archivo", "Fecha", "Ruta"])
        self.arbol.setAlternatingRowColors(True)
        self.arbol.setMinimumHeight(340)
        self.arbol.setMinimumWidth(0)
        self.arbol.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.arbol.setColumnWidth(0, 340)
        self.arbol.setColumnWidth(1, 150)
        self.arbol.itemSelectionChanged.connect(self._on_seleccion)
        self.arbol.itemDoubleClicked.connect(lambda *_: self._abrir_seleccionado())
        card.layout_v.addWidget(self.arbol)

        self.lbl_vacio = QLabel("")
        self.lbl_vacio.setObjectName("hint")
        self.lbl_vacio.setAlignment(Qt.AlignCenter)
        self.lbl_vacio.setVisible(False)
        card.layout_v.addWidget(self.lbl_vacio)
        lay.addWidget(card)
        lay.addStretch(1)

    def set_informe(self, informe: dict | None) -> None:
        self.informe = informe
        if informe:
            self.lbl_informe.setText(f"📁  Informe: {informe['nombre']}  ·  {informe['fecha_reporte']}")
            self.lbl_informe.setVisible(True)
        else:
            self.lbl_informe.setVisible(False)
        self.refresh()

    def refresh(self) -> None:
        self.arbol.clear()
        self.btn_abrir.setEnabled(False)
        self.btn_carpeta.setEnabled(False)
        if not self.informe:
            self.lbl_info.setText("")
            self.lbl_vacio.setText("Abre o crea un informe para ver sus archivos.")
            self.lbl_vacio.setVisible(True)
            self.arbol.setVisible(False)
            self.btn_actualizar.setEnabled(False)
            return
        self.btn_actualizar.setEnabled(True)
        proceso = self.combo_proceso.currentData()
        archivos = informes.listar_archivos(self.informe["id"], proceso=proceso)
        self.lbl_info.setText(f"{len(archivos)} archivo(s) en '{self.informe['nombre']}'")
        self.lbl_vacio.setVisible(not archivos)
        self.arbol.setVisible(bool(archivos))
        if not archivos:
            self.lbl_vacio.setText(
                "Este informe aún no tiene archivos generados. Ejecuta un proceso para verlos aquí."
            )
            return

        grupos: dict[str, list[dict]] = {}
        for a in archivos:
            grupos.setdefault(a["proceso"], []).append(a)
        orden = list(PROCESOS.keys())
        for clave in orden + [k for k in grupos if k not in orden]:
            if clave not in grupos:
                continue
            lista = sorted(grupos[clave], key=lambda x: x["fecha"], reverse=True)
            top = QTreeWidgetItem([f"{PROCESOS.get(clave, clave)}  ({len(lista)})", "", ""])
            fuente = top.font(0)
            fuente.setBold(True)
            top.setFont(0, fuente)
            top.setData(0, ROL_DATOS, None)
            for a in lista:
                ruta = Path(a["ruta"])
                fecha = str(a["fecha"]).replace("T", " ")[:19]
                etiqueta = a["nombre"] if ruta.exists() else f"⚠ {a['nombre']} (no existe)"
                hijo = QTreeWidgetItem([etiqueta, fecha, str(ruta.parent)])
                hijo.setToolTip(2, str(ruta))
                hijo.setData(0, ROL_DATOS, a)
                top.addChild(hijo)
            self.arbol.addTopLevelItem(top)
        self.arbol.expandAll()

    def _archivo_actual(self) -> dict | None:
        item = self.arbol.currentItem()
        return item.data(0, ROL_DATOS) if item else None

    def _on_seleccion(self) -> None:
        a = self._archivo_actual()
        existe = bool(a and Path(a["ruta"]).exists())
        self.btn_abrir.setEnabled(existe)
        self.btn_carpeta.setEnabled(bool(a))

    def _abrir_seleccionado(self) -> None:
        a = self._archivo_actual()
        if not a:
            return
        if not Path(a["ruta"]).exists():
            QMessageBox.warning(self, "Archivo no encontrado", f"El archivo ya no existe:\n{a['ruta']}")
            self.refresh()
            return
        abrir_archivo(a["ruta"])

    def _abrir_carpeta_seleccionado(self) -> None:
        a = self._archivo_actual()
        if a:
            abrir_carpeta(a["ruta"])
