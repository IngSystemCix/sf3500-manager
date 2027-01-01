
# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []

# Textual: recursos y módulos dinámicos.
textual_data, textual_binaries, textual_hidden = collect_all("textual")

datas += textual_data
binaries += textual_binaries
hiddenimports += textual_hidden

# Textual Image: recursos y módulos dinámicos.
image_data, image_binaries, image_hidden = collect_all("textual_image")

datas += image_data
binaries += image_binaries
hiddenimports += image_hidden


a = Analysis(
    ["packaging/entrypoint.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "pytest",
        "_pytest",
        "IPython",
        "ipykernel",
        "jupyter",
        "notebook",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SF3500-Manager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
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
    name="SF3500-Manager",
)
