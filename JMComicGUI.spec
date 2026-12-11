# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置。

默认产出「文件夹版」（dist/JMComicGUI/JMComicGUI.exe，启动快）:
    .\\.venv\\Scripts\\python.exe -m PyInstaller --noconfirm --clean JMComicGUI.spec

单文件版（体积一个 exe，启动稍慢，每次要解包到临时目录）:
    $env:JMCOMIC_ONEFILE="1"; .\\.venv\\Scripts\\python.exe -m PyInstaller --noconfirm --clean JMComicGUI.spec

推荐直接用 build_exe.py（会处理图标、zip 与体积报告）。
"""

import os

from PyInstaller.utils.hooks import collect_all

ONEFILE = os.environ.get("JMCOMIC_ONEFILE") == "1"
ICON = os.path.join("assets", "app.ico")
VERSION_FILE = os.path.join("assets", "version_info.txt")

datas = []
binaries = []
hiddenimports = []

# jmcomic 的插件/客户端按名字动态加载，curl_cffi 带 libcurl 动态库，
# zhconv 带 545KB 词表（繁简转换 normalize_zh 需要），都必须整体收集。
for package in ("jmcomic", "curl_cffi", "img2pdf", "PIL", "yaml", "certifi", "zhconv"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    except Exception:  # 可选依赖缺失时跳过，不阻断打包
        continue
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

hiddenimports += [
    "jmcomic_gui",
    "jmcomic_gui.app",
    "jmcomic_gui.compat",
    "jmcomic_gui.config",
    "jmcomic_gui.constants",
    "jmcomic_gui.organize",
    "jmcomic_gui.updater",
    "jmcomic_gui.utils",
    "jmcomic_gui.worker",
    "jmcomic_gui.ui.download_page",
    "jmcomic_gui.ui.log_view",
    "jmcomic_gui.ui.main_window",
    "jmcomic_gui.ui.organize_dialog",
    "jmcomic_gui.ui.preview_card",
    "jmcomic_gui.ui.search_page",
    "jmcomic_gui.ui.settings_page",
    "jmcomic_gui.ui.theme",
]

# 用不到的大块头：WebEngine / Quick / 3D / 多媒体 / 数据科学栈，排除后体积能少一半。
excludes = [
    "tkinter",
    "unittest",
    "pydoc_data",
    "matplotlib",
    "numpy",
    "pandas",
    "scipy",
    "notebook",
    "IPython",
    "pytest",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQml",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtSql",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtUiTools",
    "PySide6.QtTest",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtSerialPort",
    "PySide6.QtSensors",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSpatialAudio",
    "PySide6.QtStateMachine",
    "PySide6.QtWebSockets",
    "PySide6.QtNetworkAuth",
]

block_cipher = None

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe_kwargs = dict(
    name="JMComicGUI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON,
    version=VERSION_FILE,
)

if ONEFILE:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        runtime_tmpdir=None,
        **exe_kwargs,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        **exe_kwargs,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        name="JMComicGUI",
    )
