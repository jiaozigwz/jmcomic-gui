"""jmcomic 版本检查与一键升级。

设计要点：
- 只用标准库（urllib + subprocess），不引入新依赖；
- 版本比较容忍 "2.7.14"、"2.7.14a1"、"v2.7.14" 这类写法；
- 升级用当前解释器执行 `pip install -U jmcomic`，升级后重启客户端生效。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from typing import List, Optional, Tuple

from PySide6.QtCore import QThread, Signal

PYPI_URL = "https://pypi.org/pypi/{package}/json"
PACKAGE = "jmcomic"


def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包后的 exe 里。"""
    return bool(getattr(sys, "frozen", False))


# ---------------------------------------------------------------- 版本工具

def parse_version(text: str) -> Tuple[int, ...]:
    """把版本字符串切成数字元组，非数字后缀忽略：'v2.7.14a1' -> (2, 7, 14)。"""
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(n) for n in nums[:3]) or (0,)


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def installed_version(package: str = PACKAGE) -> str:
    try:
        from importlib.metadata import version

        return version(package)
    except Exception:  # noqa: BLE001 - 包不存在或元数据异常
        return ""


def fetch_latest_version(package: str = PACKAGE, timeout: float = 12.0) -> str:
    request = urllib.request.Request(
        PYPI_URL.format(package=package),
        headers={"User-Agent": "jmcomic-gui-update-check"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:  # noqa: S310 - 固定 https
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RuntimeError(f"PyPI 上没有找到 {package}") from exc
        raise RuntimeError(f"PyPI 返回 HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"无法连接 PyPI：{exc.reason}") from exc
    except TimeoutError as exc:  # pragma: no cover - 网络超时
        raise RuntimeError("检查更新超时") from exc

    version = str((data.get("info") or {}).get("version") or "").strip()
    if not version:
        raise RuntimeError("PyPI 返回的版本号为空")
    return version


def upgrade_command(package: str = PACKAGE) -> List[str]:
    return [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--upgrade",
        "--disable-pip-version-check",
        package,
    ]


# ---------------------------------------------------------------- 后台线程

class UpdateCheckWorker(QThread):
    """查询 PyPI 最新版本。"""

    checked = Signal(str, str)  # latest, installed
    failed = Signal(str)

    def __init__(self, package: str = PACKAGE, parent=None):
        super().__init__(parent)
        self.package = package

    def run(self) -> None:  # noqa: D102
        try:
            latest = fetch_latest_version(self.package)
            self.checked.emit(latest, installed_version(self.package))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc) or exc.__class__.__name__)


class UpgradeWorker(QThread):
    """执行 pip install -U jmcomic，并把 pip 输出回传给界面。"""

    log = Signal(int, str)
    done = Signal(str, bool)  # message, success

    def __init__(self, package: str = PACKAGE, parent=None):
        super().__init__(parent)
        self.package = package
        self._process: Optional[subprocess.Popen] = None

    def run(self) -> None:  # noqa: D102
        if is_frozen():
            # 打包版没有可用的 pip 环境，sys.executable 指向 exe 自己。
            self.done.emit(
                "打包版无法在程序内升级：请下载新版压缩包替换整个程序文件夹（配置不受影响）", False
            )
            return

        cmd = upgrade_command(self.package)
        self.log.emit(20, "执行：" + " ".join(cmd))
        creationflags = 0
        if sys.platform == "win32":  # pragma: no cover - 仅 Windows
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        try:
            self._process = subprocess.Popen(  # noqa: S603 - 命令由本模块拼装
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except Exception as exc:  # noqa: BLE001
            self.done.emit(f"无法启动 pip：{exc}", False)
            return

        assert self._process.stdout is not None
        for line in self._process.stdout:
            line = line.rstrip()
            if line:
                self.log.emit(20, line)

        code = self._process.wait()
        if self.isInterruptionRequested():
            self.done.emit("升级被中断，依赖可能处于半更新状态，请重跑一次", False)
            return

        if code == 0:
            version = installed_version(self.package) or "未知"
            self.done.emit(f"升级完成，当前 jmcomic {version}；重启客户端后生效", True)
        else:
            self.done.emit(f"pip 退出码 {code}，升级失败（详情见上方输出）", False)

    def stop(self) -> None:
        self.requestInterruption()
        process = self._process
        if process is not None and process.poll() is None:
            process.terminate()
