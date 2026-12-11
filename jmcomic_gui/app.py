"""应用入口。"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from PySide6.QtWidgets import QApplication

from .config import LOG_DIR, AppConfig
from .constants import APP_ID, APP_NAME, APP_VERSION
from .ui.main_window import MainWindow
from .ui.theme import apply_theme, make_icon


def _setup_logging() -> None:
    logger = logging.getLogger("jmcomic")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(logging.NullHandler())

    handler = RotatingFileHandler(
        LOG_DIR / "jmcomic.log", maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
    logger.addHandler(handler)


def main() -> None:
    _setup_logging()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("jiaozigwz")
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(make_icon())
    apply_theme(app)

    cfg = AppConfig.load()
    window = MainWindow(cfg)
    window.show()

    raise SystemExit(app.exec())


if __name__ == "__main__":
    main()
