# PixelMate.spec — PyInstaller build configuration.
#
# Run this with:  pyinstaller PixelMate.spec
# (run it from inside desktop_runtime/, with your venv activated and
#  pyinstaller installed: pip install pyinstaller)
#
# This must be run on Windows — PyInstaller is not a cross-compiler, so a
# Windows .exe can only be produced by running PyInstaller on Windows.
#
# Output: dist/PixelMate.exe — a single file with the Python interpreter
# and every dependency (PyQt6, psutil, pynput) bundled inside it. End
# users do not need Python installed to run it.

# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ["companion.py"],
    pathex=[],
    binaries=[],
    datas=[],
    # pynput's Windows backend and PyQt6's plugin-loading machinery are
    # sometimes missed by PyInstaller's automatic dependency scan since
    # they're imported dynamically rather than with a plain `import` at
    # the top of the file — listing them explicitly here guarantees
    # they're bundled rather than silently missing at runtime on a
    # machine that doesn't have them already cached from a previous
    # build.
    hiddenimports=[
        "pynput.keyboard._win32",
        "pynput.mouse._win32",
        "win32timezone",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name="PixelMate",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    # --onefile + --windowed: a single .exe, no console window (the
    # companion is a borderless overlay widget — a console window would
    # be a visible, unwanted artifact sitting behind it).
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/pixelmate.ico",
)
