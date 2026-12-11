"""应用入口。"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .compat import check_compat, version_summary
from .config import LOG_DIR, AppConfig
from .constants import APP_ID, APP_NAME, APP_VERSION
from .ui.main_window import MainWindow
from .ui.theme import apply_theme, make_icon
from .ui.wheel_guard import install_wheel_guard

AUTO_CHECK_DELAY_MS = 2500


def _setup_logging() -> logging.Logger:
    logger = logging.getLogger("jmcomic")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(logging.NullHandler())

    handler = RotatingFileHandler(
        LOG_DIR / "jmcomic.log", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    return logger


def _self_test() -> int:
    """打包验证用：无窗口跑一遍依赖 + 界面构建检查，结果写入 logs/selftest.txt。

    由 `JMComicGUI.exe --self-test` 触发，方便在目标机器上确认包是否完好。
    """
    lines = [
        f"{APP_NAME} v{APP_VERSION}",
        version_summary(),
        f"frozen={bool(getattr(sys, 'frozen', False))}",
        f"python={sys.version.split()[0]}",
        "",
    ]
    exit_code = 0

    issues = check_compat()
    if issues:
        exit_code = 2
        lines.append("[FAIL] 兼容自检")
        lines += [f"       {issue}" for issue in issues]
    else:
        lines.append("[OK] 兼容自检通过")

    try:
        import zhconv

        sample = zhconv.convert("秘密教學", "zh-cn")
        if sample == "秘密教学":
            lines.append("[OK] 繁简转换 zhconv 可用（秘密教學 → 秘密教学）")
        else:
            exit_code = exit_code or 4
            lines.append(f"[FAIL] 繁简转换结果异常：{sample}")
    except Exception as exc:  # noqa: BLE001
        lines.append(f"[WARN] 繁简转换不可用：缺少 zhconv（{exc}）")

    try:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        install_wheel_guard(app)
        apply_theme(app)
        window = MainWindow(AppConfig())
        window.show()
        window.report_compat(issues)
        app.processEvents()
        window.settings_page.shutdown()
        window.close()
        lines.append("[OK] 界面构建成功（下载 / 搜索 / 设置三页）")

        from .ui.organize_dialog import OrganizeDialog

        dialog = OrganizeDialog(AppConfig())
        dialog.show()
        app.processEvents()
        dialog.close()
        lines.append("[OK] 整理下载目录对话框构建成功")
    except Exception as exc:  # noqa: BLE001 - 自检要把原因写清楚
        exit_code = exit_code or 3
        lines.append(f"[FAIL] 界面构建：{exc.__class__.__name__}: {exc}")

    text = "\n".join(lines)
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / "selftest.txt").write_text(text, encoding="utf-8")
    except OSError:
        pass
    print(text)
    return exit_code


def main() -> None:
    if "--self-test" in sys.argv:
        raise SystemExit(_self_test())

    logger = _setup_logging()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("jiaozigwz")
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(make_icon())
    install_wheel_guard(app)
    apply_theme(app)

    cfg = AppConfig.load()
    window = MainWindow(cfg)
    window.show()

    # 启动时做一次接口兼容自检：上游改了 API 就明确提示，而不是下载到一半才报错。
    issues = check_compat()
    for issue in issues:
        logger.warning("jmcomic 兼容自检：%s：%s", issue.area, issue.detail)
    window.report_compat(issues)

    # 静默检查上游新版本（每天最多一次），有新版在状态栏提示。
    QTimer.singleShot(AUTO_CHECK_DELAY_MS, window.maybe_check_updates)

    raise SystemExit(app.exec())


if __name__ == "__main__":
    main()
