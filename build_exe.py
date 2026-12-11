"""一键打包 Windows exe。

用法（项目根目录）：

    .\\.venv\\Scripts\\python.exe build_exe.py              # 文件夹版，并打 zip
    .\\.venv\\Scripts\\python.exe build_exe.py --onefile    # 单文件 exe
    .\\.venv\\Scripts\\python.exe build_exe.py --no-zip     # 不打压缩包

产物：
    文件夹版  dist\\JMComicGUI\\JMComicGUI.exe   +   dist\\JMComicGUI-<ver>-windows-x64.zip
    单文件版  dist\\JMComicGUI.exe
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SPEC = ROOT / "JMComicGUI.spec"
ICON = ROOT / "assets" / "app.ico"

sys.path.insert(0, str(ROOT))
from jmcomic_gui.constants import APP_VERSION  # noqa: E402


def human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def dir_size(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def ensure_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("[1/4] 安装 PyInstaller ...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "pyinstaller"],
            check=True,
        )
    else:
        print("[1/4] PyInstaller 已安装")


def ensure_icon() -> None:
    if ICON.exists():
        print(f"[2/4] 图标已存在：{ICON.relative_to(ROOT)}")
        return
    print("[2/4] 生成图标 ...")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_icon.py")], check=True)


def run_pyinstaller(onefile: bool) -> None:
    mode = "单文件版" if onefile else "文件夹版"
    print(f"[3/4] 打包中（{mode}）... 首次构建约 1~3 分钟")
    env = dict(os.environ)
    if onefile:
        env["JMCOMIC_ONEFILE"] = "1"
    else:
        env.pop("JMCOMIC_ONEFILE", None)

    result = subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)],
        cwd=str(ROOT),
        env=env,
    )
    if result.returncode != 0:
        raise SystemExit(f"PyInstaller 失败，退出码 {result.returncode}")


def package(onefile: bool, make_zip: bool) -> None:
    print("[4/4] 整理产物 ...")
    if onefile:
        exe = DIST / "JMComicGUI.exe"
        if not exe.exists():
            raise SystemExit("未找到 dist\\JMComicGUI.exe")
        print(f"      {exe}  {human(exe.stat().st_size)}")
        print("      提示：单文件版每次启动会解包到临时目录，首次启动约 5~15 秒。")
        return

    folder = DIST / "JMComicGUI"
    exe = folder / "JMComicGUI.exe"
    if not exe.exists():
        raise SystemExit("未找到 dist\\JMComicGUI\\JMComicGUI.exe")
    print(f"      {exe}  {human(exe.stat().st_size)}")
    print(f"      整个文件夹 {human(dir_size(folder))}")

    if not make_zip:
        return

    archive = DIST / f"JMComicGUI-{APP_VERSION}-windows-x64"
    if archive.with_suffix(".zip").exists():
        archive.with_suffix(".zip").unlink()
    zip_path = shutil.make_archive(str(archive), "zip", root_dir=str(DIST), base_dir="JMComicGUI")
    print(f"      压缩包 {zip_path}  {human(Path(zip_path).stat().st_size)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="打包 JMComic GUI 为 exe")
    parser.add_argument("--onefile", action="store_true", help="打包成单个 exe（体积更大、启动更慢）")
    parser.add_argument("--no-zip", action="store_true", help="文件夹版不生成 zip")
    args = parser.parse_args()

    ensure_pyinstaller()
    ensure_icon()
    run_pyinstaller(args.onefile)
    package(args.onefile, not args.no_zip)
    print("\n完成。把 dist 里的产物拷到其他电脑即可直接运行（无需安装 Python）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
