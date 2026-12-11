"""主窗口：三页签（下载 / 搜索 / 设置）与菜单。"""

from __future__ import annotations

import os
from datetime import date

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QMainWindow, QMessageBox, QTabWidget

from ..compat import TESTED_JMCOMIC, check_compat, installed_version, version_summary
from ..config import CONFIG_PATH, AppConfig
from ..constants import APP_DESC, APP_NAME, APP_VERSION, DISCLAIMER
from ..utils import list_empty_dirs, open_path, remove_empty_dirs
from .download_page import DownloadPage
from .organize_dialog import OrganizeDialog
from .search_page import SearchPage
from .settings_page import SettingsPage
from .theme import make_icon


class MainWindow(QMainWindow):
    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self._compat_issues = []
        self._update_hint = None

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
        self.settings_page.log_message.connect(self.download_page.log_view.append)
        self.settings_page.update_available.connect(self._on_update_available)
        self.download_page.running_changed.connect(self._on_running_changed)

        self._build_menu()

        self.status_label = QLabel()
        self.statusBar().addPermanentWidget(self.status_label)
        self.statusBar().showMessage("就绪", 3000)
        self._update_status_label()

    # ------------------------------------------------------------------ 菜单

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("文件")

        open_download = QAction("打开下载目录", self)
        open_download.triggered.connect(lambda: self._open_safe(self.cfg.download_dir))
        file_menu.addAction(open_download)

        open_config = QAction("打开配置目录", self)
        open_config.triggered.connect(lambda: self._open_safe(str(CONFIG_PATH.parent)))
        file_menu.addAction(open_config)

        file_menu.addSeparator()
        clean_empty = QAction("清理空文件夹…", self)
        clean_empty.triggered.connect(self.clean_empty_dirs)
        file_menu.addAction(clean_empty)

        organize = QAction("整理下载目录…", self)
        organize.triggered.connect(self.organize_downloads)
        file_menu.addAction(organize)

        file_menu.addSeparator()
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        help_menu = self.menuBar().addMenu("帮助")

        check_update = QAction("检查 jmcomic 更新", self)
        check_update.triggered.connect(self.check_updates)
        help_menu.addAction(check_update)

        self_check = QAction("兼容自检", self)
        self_check.triggered.connect(self.run_compat_check)
        help_menu.addAction(self_check)

        help_menu.addSeparator()
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _open_safe(self, path: str) -> None:
        try:
            open_path(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "打开失败", str(exc))

    def clean_empty_dirs(self) -> None:
        """删除下载目录里没有任何文件的空文件夹（旧版本建目录顺序问题留下的）。"""
        if self.download_page.is_running():
            QMessageBox.information(self, "清理空文件夹", "下载进行中，完成后才能清理。")
            return

        root = self.cfg.download_dir
        try:
            empties = list_empty_dirs(root)
        except OSError as exc:
            QMessageBox.warning(self, "清理空文件夹", f"扫描失败：{exc}")
            return

        if not empties:
            QMessageBox.information(self, "清理空文件夹", f"{root}\n\n没有发现空文件夹。")
            return

        import os

        preview = "\n".join(name for name in (os.path.basename(p) for p in empties[:8]) if name)
        extra = f"\n… 共 {len(empties)} 个文件夹" if len(empties) > 8 else ""
        answer = QMessageBox.question(
            self,
            "清理空文件夹",
            f"在下载目录中发现 {len(empties)} 个空文件夹：\n\n{preview}{extra}\n\n"
            "只会删除没有任何文件的文件夹，有图片的目录不受影响。确定删除吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        removed = remove_empty_dirs(root)
        self.download_page.log_view.append(20, f"清理空文件夹：删除 {len(removed)} 个")
        self.statusBar().showMessage(f"已删除 {len(removed)} 个空文件夹", 8000)
        QMessageBox.information(self, "清理空文件夹", f"已删除 {len(removed)} 个空文件夹。")

    def organize_downloads(self) -> None:
        """打开「整理下载目录」对话框（模板甲）。"""
        if self.download_page.is_running():
            QMessageBox.information(self, "整理下载目录", "下载进行中，完成后才能整理。")
            return
        dialog = OrganizeDialog(self.cfg, self)
        dialog.exec()
        self.download_page.log_view.append(20, "整理下载目录：已关闭对话框")

    def _show_about(self) -> None:
        version = installed_version()
        tested = "" if version == TESTED_JMCOMIC else f"（验证于 {TESTED_JMCOMIC}）"
        QMessageBox.about(
            self,
            f"关于 {APP_NAME}",
            f"<b>{APP_NAME}</b> v{APP_VERSION}<br>{APP_DESC}<br><br>"
            f"底层库：<b>jmcomic {version}</b>{tested}<br>"
            f"界面：PySide6 / Qt<br><br>"
            f"<span style='color:#9aa3b8;'>{DISCLAIMER.replace(chr(10), '<br>')}</span>",
        )

    # -------------------------------------------------------------- 更新相关

    def maybe_check_updates(self) -> None:
        """启动后静默检查一次（每天最多一次）。"""
        if not self.cfg.auto_check_update:
            return
        today = date.today().isoformat()
        if self.cfg.last_update_check == today:
            return
        self.cfg.last_update_check = today
        try:
            self.cfg.save()
        except OSError:
            pass
        self.settings_page.check_updates(manual=False)

    def check_updates(self) -> None:
        self.tabs.setCurrentWidget(self.settings_page)
        self.settings_page.check_updates(manual=True)

    def run_compat_check(self) -> None:
        issues = check_compat()
        self._compat_issues = issues
        self.settings_page.set_compat_issues(issues)
        if not issues:
            self.download_page.log_view.append(20, "兼容自检通过，" + version_summary())
            QMessageBox.information(
                self,
                "兼容自检",
                f"通过。{version_summary()}\n\n客户端依赖的 option / 下载器回调 / 插件 / 客户端接口均可用。",
            )
            return

        self.download_page.log_view.append(40, "兼容自检发现问题：")
        for issue in issues:
            self.download_page.log_view.append(40, f"  · {issue.area}：{issue.detail}")
        QMessageBox.warning(
            self,
            "兼容自检",
            "发现不兼容项：\n\n"
            + "\n".join(f"· {issue.area}：{issue.detail}" for issue in issues)
            + "\n\n建议先升级 jmcomic；若已是最新版，请反馈此提示。",
        )

    def report_compat(self, issues) -> None:
        """启动时由应用入口调用，把自检结果写进日志面板。"""
        self._compat_issues = list(issues or [])
        self.settings_page.set_compat_issues(self._compat_issues)
        if not self._compat_issues:
            self.download_page.log_view.append(20, "兼容自检通过，" + version_summary())
            return

        self.download_page.log_view.append(40, "兼容自检发现问题（当前 jmcomic 与本客户端不匹配）：")
        for issue in self._compat_issues:
            self.download_page.log_view.append(40, f"  · {issue.area}：{issue.detail}")
        self.statusBar().showMessage("jmcomic 接口不匹配，请在「设置 → 关于与更新」升级", 15000)

    def _on_update_available(self, latest: str, current: str) -> None:
        self._update_hint = (latest, current)
        self.statusBar().showMessage(
            f"jmcomic {latest} 可升级（当前 {current}），见「设置 → 关于与更新」", 20000
        )
        self._update_status_label()

    # ------------------------------------------------------------ 页面信号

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
        suffix = ""
        if self._update_hint:
            suffix = f" · 可升级 {self._update_hint[0]}"
        self.status_label.setText(
            f"{state} · jmcomic {installed_version()} · v{APP_VERSION}{suffix}"
        )

    # ------------------------------------------------------------------ 关闭

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self.download_page.shutdown():
            event.ignore()
            return
        self.search_page.shutdown()
        self.settings_page.shutdown()
        event.accept()
