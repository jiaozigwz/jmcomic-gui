"""应用入口。"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .compat import check_compat
from .config import LOG_DIR, AppConfig
from .constants import APP_ID, APP_NAME, APP_VERSION
from .ui.main_window import MainWindow
from .ui.theme import apply_theme, make_icon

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


def main() -> None:
    logger = _setup_logging()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("jiaozigwz")
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(make_icon())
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
