"""主窗口：三页签（下载 / 搜索 / 设置）与菜单。"""

from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QMainWindow, QMessageBox, QTabWidget

from jmcomic import __version__ as jmcomic_version

from ..config import CONFIG_PATH, AppConfig
from ..constants import APP_DESC, APP_NAME, APP_VERSION, DISCLAIMER
from ..utils import open_path
from .download_page import DownloadPage
from .search_page import SearchPage
from .settings_page import SettingsPage
from .theme import make_icon


class MainWindow(QMainWindow):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.setWindowTitle(f"{APP_NAME}  v{APP_VERSION}")
        self.setWindowIcon(make_icon())
        self.resize(1440, 860)
        self.setMinimumSize(1180, 720)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.download_page = DownloadPage(cfg)
        self.search_page = SearchPage(cfg)
        self.settings_page = SettingsPage(cfg)

        self.tabs.addTab(self.download_page, "下载")
        self.tabs.addTab(self.search_page, "搜索")
        self.tabs.addTab(self.settings_page, "设置")

        self.search_page.add_requested.connect(self._on_search_add)
        self.search_page.preview_requested.connect(self._on_search_preview)
        self.settings_page.saved.connect(self._on_settings_saved)
        self.download_page.running_changed.connect(self._on_running_changed)

        self._build_menu()

        self.status_label = QLabel()
        self.statusBar().addPermanentWidget(self.status_label)
        self.statusBar().showMessage("就绪", 3000)
        self._update_status_label()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("文件")

        open_download = QAction("打开下载目录", self)
        open_download.triggered.connect(lambda: self._open_safe(self.cfg.download_dir))
        file_menu.addAction(open_download)

        open_config = QAction("打开配置目录", self)
        open_config.triggered.connect(lambda: self._open_safe(str(CONFIG_PATH.parent)))
        file_menu.addAction(open_config)

        file_menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        help_menu = self.menuBar().addMenu("帮助")
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _open_safe(self, path: str) -> None:
        try:
            open_path(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "打开失败", str(exc))

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            f"关于 {APP_NAME}",
            f"<b>{APP_NAME}</b> v{APP_VERSION}<br>{APP_DESC}<br><br>"
            f"底层库：<b>jmcomic {jmcomic_version}</b><br>"
            f"界面：PySide6 / Qt<br><br>"
            f"<span style='color:#9aa3b8;'>{DISCLAIMER.replace(chr(10), '<br>')}</span>",
        )

    def _on_search_add(self, entries) -> None:
        self.tabs.setCurrentWidget(self.download_page)
        self.download_page.add_entries(entries)

    def _on_search_preview(self, kind: str, jm_id: str) -> None:
        self.tabs.setCurrentWidget(self.download_page)
        self.download_page.preview_single(kind, jm_id)

    def _on_settings_saved(self, cfg) -> None:
        self.download_page.log_view.append(20, "设置已更新并保存")
        self.statusBar().showMessage("设置已保存", 3000)

    def _on_running_changed(self, running: bool) -> None:
        self.tabs.setTabEnabled(1, not running)
        self.tabs.setTabEnabled(2, not running)
        self.statusBar().showMessage("下载进行中…" if running else "就绪", 3000)
        self._update_status_label(running)

    def _update_status_label(self, running: bool = False) -> None:
        state = "下载中" if running else "空闲"
        self.status_label.setText(f"{state} · jmcomic {jmcomic_version} · v{APP_VERSION}")

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self.download_page.shutdown():
            event.ignore()
            return
        self.search_page.shutdown()
        event.accept()
