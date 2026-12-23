"""Estilos QSS de la aplicación."""

from __future__ import annotations

QSS = """
* {
    font-family: "Segoe UI", "Inter", Arial, sans-serif;
    font-size: 10pt;
    color: #1f2937;
}
QMainWindow, QDialog {
    background: #f3f5fa;
}
QWidget#loginRoot {
    background: #f3f5fa;
}
QFrame#loginBrand {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1d4ed8, stop:1 #0f172a);
    border-top-left-radius: 18px;
    border-bottom-left-radius: 18px;
}
QFrame#loginBrand QLabel {
    color: #ffffff;
}
QLabel#brandTitle {
    font-size: 26pt;
    font-weight: 800;
    color: #ffffff;
}
QLabel#brandSubtitle {
    font-size: 11pt;
    color: #dbeafe;
}
QLabel#brandFeature {
    font-size: 10.5pt;
    color: #e0ecff;
}

/* ---------------- Sidebar ---------------- */
QFrame#sidebar {
    background: #0f172a;
    border: none;
}
QScrollArea#sidebarScroll {
    background: #0f172a;
    border: none;
}
QWidget#sidebarContent {
    background: #0f172a;
}
QScrollArea#sidebarScroll QScrollBar:vertical {
    background: #0f172a;
    width: 7px;
    margin: 2px 1px;
}
QScrollArea#sidebarScroll QScrollBar::handle:vertical {
    background: #334155;
    border-radius: 3px;
    min-height: 30px;
}
QScrollArea#sidebarScroll QScrollBar::add-line:vertical,
QScrollArea#sidebarScroll QScrollBar::sub-line:vertical {
    height: 0;
}
QFrame#sidebar QLabel {
    color: #e2e8f0;
}
QLabel#sidebarTitle {
    font-size: 14pt;
    font-weight: 800;
    color: #ffffff;
}
QLabel#sidebarSub {
    color: #94a3b8;
    font-size: 8.5pt;
}
QPushButton#navButton {
    background: transparent;
    border: none;
    border-radius: 9px;
    color: #cbd5e1;
    text-align: left;
    padding: 9px 12px;
    font-size: 10pt;
    font-weight: 600;
}
QPushButton#navButton:hover {
    background: #1e293b;
    color: #ffffff;
}
QPushButton#navButton:checked {
    background: #2563eb;
    color: #ffffff;
}
QPushButton#navButton:disabled {
    color: #475569;
}
QFrame#reportBox {
    background: #172554;
    border: 1px solid #1d4ed8;
    border-radius: 10px;
}
QFrame#reportBox QLabel#reportBoxTitle {
    color: #93c5fd;
    font-size: 7.5pt;
    font-weight: 700;
}
QFrame#reportBox QLabel#reportBoxName {
    color: #ffffff;
    font-weight: 700;
    font-size: 9.5pt;
}
QLabel#reportBadge {
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    border-radius: 8px;
    padding: 5px 12px;
    font-weight: 700;
    font-size: 9.5pt;
}
QPushButton#sideAction {
    background: #1e293b;
    border: none;
    border-radius: 8px;
    color: #cbd5e1;
    text-align: left;
    padding: 7px 10px;
    font-weight: 500;
}
QPushButton#sideAction:hover {
    background: #334155;
    color: #ffffff;
}
QFrame#userBox {
    background: #1e293b;
    border-radius: 12px;
    border: none;
}
QLabel#userAvatar {
    background: #2563eb;
    color: white;
    font-weight: 800;
    border-radius: 18px;
    min-width: 36px;
    max-width: 36px;
    min-height: 36px;
    max-height: 36px;
    qproperty-alignment: AlignCenter;
}
QLabel#userName {
    color: #ffffff;
    font-weight: 700;
}
QLabel#userRole {
    color: #94a3b8;
    font-size: 8.5pt;
}

/* ---------------- Barra superior ---------------- */
QFrame#topBar {
    background: #ffffff;
    border: none;
    border-bottom: 1px solid #e2e8f0;
}
QLabel#topBrand {
    font-size: 12pt;
    font-weight: 800;
    color: #0f172a;
}
QPushButton#topButton {
    background: transparent;
    color: #334155;
    border: none;
    border-radius: 8px;
    padding: 8px 12px;
    font-weight: 600;
}
QPushButton#topButton:hover {
    background: #f1f5f9;
    color: #0f172a;
}
QPushButton#topButton:pressed {
    background: #e2e8f0;
}
QPushButton#topButton::menu-indicator {
    image: none;
    width: 0px;
}
QLabel#topReportBadge {
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    border-radius: 9px;
    padding: 6px 12px;
    font-size: 9pt;
    font-weight: 700;
}
QMenu#topMenu {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 6px;
}
QMenu#topMenu::item {
    padding: 8px 26px 8px 12px;
    border-radius: 6px;
    color: #334155;
}
QMenu#topMenu::item:selected {
    background: #eff6ff;
    color: #1d4ed8;
}
QMenu#topMenu::separator {
    height: 1px;
    background: #e2e8f0;
    margin: 6px 8px;
}

/* ---------------- Asistente guiado ---------------- */
QWidget#wizardRoot {
    background: #f8fafc;
}
QWidget#wizardHeader {
    background: transparent;
}
QLabel#wizardStepCount {
    color: #64748b;
    font-size: 9.5pt;
    font-weight: 600;
}
QProgressBar#wizardProgress {
    background: #e2e8f0;
    border: none;
    border-radius: 3px;
}
QProgressBar#wizardProgress::chunk {
    background: #2563eb;
    border-radius: 3px;
}
QLabel#wizardKicker {
    color: #2563eb;
    font-size: 9pt;
    font-weight: 800;
}
QLabel#wizardTitle {
    font-size: 23pt;
    font-weight: 800;
    color: #0f172a;
}
QLabel#wizardSubtitle {
    color: #64748b;
    font-size: 10.5pt;
}
QFrame#wizardCard {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
}
QFrame#wizardSubcard {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
QLineEdit#wizardInput, QComboBox#wizardInput, QDateEdit#wizardInput {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 9px 12px;
    font-size: 10.5pt;
}
QLineEdit#wizardInput:focus, QComboBox#wizardInput:focus, QDateEdit#wizardInput:focus {
    border: 1px solid #2563eb;
}
QPushButton#wizardPrimary {
    background: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 12px;
    padding: 12px 24px;
    font-size: 11pt;
    font-weight: 700;
}
QPushButton#wizardPrimary:hover {
    background: #1d4ed8;
}
QPushButton#wizardPrimary:disabled {
    background: #bfdbfe;
    color: #eff6ff;
}
QPushButton#wizardBack {
    background: transparent;
    color: #475569;
    border: none;
    border-radius: 10px;
    padding: 10px 14px;
    font-weight: 600;
}
QPushButton#wizardBack:hover {
    background: #e2e8f0;
    color: #0f172a;
}
QPushButton#wizardBack:disabled {
    color: #94a3b8;
}
QLabel#wizardPath {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 10px 12px;
    color: #334155;
    font-family: Consolas, "Cascadia Mono", monospace;
    font-size: 9.5pt;
}
QLabel#wizardInfo {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 14px 16px;
    color: #334155;
}
QLabel#wizardWarning {
    background: #fffbeb;
    color: #92400e;
    border: 1px solid #fde68a;
    border-radius: 10px;
    padding: 12px 14px;
    font-weight: 600;
}
QLabel#wizardMetric {
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    border-radius: 12px;
    padding: 10px 18px;
    font-weight: 700;
    min-width: 84px;
}

/* ---------------- Contenido ---------------- */
QStackedWidget#pages {
    background: #f3f5fa;
}
QLabel#pageTitle {
    font-size: 20pt;
    font-weight: 800;
    color: #0f172a;
}
QLabel#pageSubtitle {
    color: #64748b;
    font-size: 10.5pt;
}
QFrame#card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
}
QLabel#cardTitle {
    font-size: 11.5pt;
    font-weight: 700;
    color: #0f172a;
}
QLabel#hint {
    color: #64748b;
    font-size: 9.5pt;
}
QLabel#fieldLabel {
    color: #334155;
    font-weight: 600;
}
QLineEdit, QComboBox, QSpinBox, QDateEdit, QPlainTextEdit, QTextEdit {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    padding: 7px 10px;
    selection-background-color: #bfdbfe;
    selection-color: #0f172a;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #2563eb;
}
QLineEdit:read-only {
    background: #f8fafc;
    color: #475569;
}
QComboBox::drop-down {
    border: none;
    width: 26px;
}
QPushButton {
    background: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 9px;
    padding: 9px 18px;
    font-weight: 700;
}
QPushButton:hover {
    background: #1d4ed8;
}
QPushButton:pressed {
    background: #1e40af;
}
QPushButton:disabled {
    background: #93c5fd;
    color: #eff6ff;
}
QPushButton[variant="secondary"] {
    background: #ffffff;
    color: #1e293b;
    border: 1px solid #cbd5e1;
}
QPushButton[variant="secondary"]:hover {
    background: #f1f5f9;
    border-color: #94a3b8;
}
QPushButton[variant="secondary"]:disabled {
    color: #94a3b8;
    background: #f8fafc;
}
QPushButton[variant="danger"] {
    background: #ffffff;
    color: #b91c1c;
    border: 1px solid #fecaca;
}
QPushButton[variant="danger"]:hover {
    background: #fef2f2;
    border-color: #f87171;
}
QPushButton[variant="ghost"] {
    background: transparent;
    color: #2563eb;
    padding: 6px 10px;
}
QPushButton[variant="ghost"]:hover {
    background: #eff6ff;
}
QPushButton[variant="small"] {
    padding: 5px 12px;
    font-size: 9pt;
}
QTableWidget, QTreeWidget, QListWidget {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    gridline-color: #eef2f7;
    alternate-background-color: #f8fafc;
    outline: none;
}
QTableWidget::item, QTreeWidget::item {
    padding: 5px 6px;
}
QTableWidget::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {
    background: #dbeafe;
    color: #0f172a;
}
QHeaderView::section {
    background: #f1f5f9;
    color: #475569;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 8px 6px;
    font-weight: 700;
    font-size: 9pt;
}
QPlainTextEdit#console {
    background: #0b1220;
    color: #d3e3fd;
    border: 1px solid #1e293b;
    border-radius: 10px;
    font-family: Consolas, "Cascadia Mono", monospace;
    font-size: 9.5pt;
    padding: 10px;
}
QLabel#statusBanner {
    border-radius: 10px;
    padding: 10px 14px;
    font-weight: 600;
}
QLabel#statusBanner[estado="ok"] {
    background: #ecfdf5;
    color: #047857;
    border: 1px solid #a7f3d0;
}
QLabel#statusBanner[estado="error"] {
    background: #fef2f2;
    color: #b91c1c;
    border: 1px solid #fecaca;
}
QLabel#statusBanner[estado="info"] {
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
}
QLabel#statusBanner[estado="warn"] {
    background: #fffbeb;
    color: #92400e;
    border: 1px solid #fde68a;
}
QCheckBox {
    spacing: 8px;
    color: #334155;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 5px;
    min-height: 28px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QToolTip {
    background: #0f172a;
    color: #ffffff;
    border: none;
    padding: 6px;
}
"""


def aplicar_estilos(app) -> None:
    app.setStyleSheet(QSS)
