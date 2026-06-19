# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build spec for the IBW Reconciliation App (spec §8).

Produces a single windowed .exe (no console) named IBWReconApp.exe that runs on
Windows without Python installed.  Invoke from the repository root:

    pyinstaller packaging/IBWReconApp.spec

The resulting executable is written to dist/IBWReconApp.exe and is then wrapped
by the Inno Setup installer (packaging/installer.iss).
"""

import os

block_cipher = None

# Resolve the repository root from the spec's own location so the build works
# regardless of the current working directory.
ROOT = os.path.abspath(os.path.join(SPECPATH, os.pardir))
ICON = os.path.join(ROOT, "packaging", "app.ico")

# Pull in dependencies whose imports PyInstaller's static analysis can miss.
hidden_imports = [
    "openpyxl",
    "xlrd",
    "rapidfuzz",
    "rapidfuzz.fuzz",
    "pandas",
]

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Trim large optional libs we never import to keep the .exe smaller.
    excludes=["matplotlib", "scipy", "tkinter", "PyQt5", "PySide6", "notebook"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="IBWReconApp",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # --windowed: no terminal window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON if os.path.exists(ICON) else None,
)
