# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

mp_datas, mp_binaries, mp_hidden = collect_all("mediapipe")
ctk_datas, ctk_binaries, ctk_hidden = collect_all("customtkinter")

datas = [("assets", "assets")] + mp_datas + ctk_datas
binaries = mp_binaries + ctk_binaries
hiddenimports = (
    mp_hidden
    + ctk_hidden
    + [
        "pystray._win32",
        "PIL._tkinter_finder",
        "winsound",
        "matplotlib",
        "matplotlib.pyplot",
        "pynput.mouse._win32",
        "pynput.keyboard._win32",
    ]
)

icon_file = "assets/icon.ico" if Path("assets/icon.ico").exists() else None

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "ruff"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AirFlick-v1.0.0-win64",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=False,
    icon=icon_file,
)