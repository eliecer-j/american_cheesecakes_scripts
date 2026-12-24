# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec para Gestor de Ventas
# Uso (desde desktop/):
#   pyinstaller desktop.spec
# Luego copia la carpeta "data" al lado del .exe generado en dist/GestorDeVentas/data
# El instalador oficial se crea con build_installer.ps1 / installer.iss.

from pathlib import Path

project = Path(SPECPATH)

a = Analysis(
    [str(project / "main.py")],
    pathex=[str(project)],
    binaries=[],
    datas=[],
    hiddenimports=[
        "xlrd",
        "openpyxl",
        "openpyxl.cell._writer",
        "pandas",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="GestorDeVentas",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    icon=str(project / "assets" / "gestor_ventas.ico"),
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="GestorDeVentas",
)
