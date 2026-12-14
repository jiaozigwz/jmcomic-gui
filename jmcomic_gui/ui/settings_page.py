"""设置页：下载、网络、账号与导出配置。"""

from __future__ import annotations

import json
import os
from dataclasses import fields
from typing import Any, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..compat import check_compat, installed_version, version_summary
from ..config import AppConfig
from ..constants import CLIENT_IMPLS, IMAGE_SUFFIXES, ZH_NORMALIZATIONS
from ..updater import UpgradeWorker, UpdateCheckWorker, is_frozen, is_newer
from ..utils import zhconv_available
from .theme import set_accent, set_flat

PLUGIN_KEYS = {"img2pdf": "pdf", "zip": "zip", "long_img": "long_img"}


class SettingsPage(QWidget):
    saved = Signal(object)
    log_message = Signal(int, str)  # level, message
    update_available = Signal(str, str)  # latest, installed

    def __init__(self, cfg: AppConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._checker = None
        self._upgrader = None
        self._latest = ""
        self._frozen = is_frozen()
        self._build_ui()
        self._load_from_config()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 2, 8, 2)
        layout.setSpacing(12)

        # -- 下载位置 -------------------------------------------------
        self.dir_edit = QLineEdit()
        dir_row = self._dir_row(self.dir_edit)
        self.rule_edit = QLineEdit()
        self.rule_edit.setPlaceholderText("Bd / Pname")
        self.zh_combo = QComboBox()
        for label, value in ZH_NORMALIZATIONS:
            self.zh_combo.addItem(label, value)
        if not zhconv_available():
            # 没装 zhconv 时选了也没用，直接禁用并说明原因，避免下载后才在日志里报错。
            self.zh_combo.setEnabled(False)
            self.zh_combo.setToolTip(
                "繁简转换需要 zhconv：pip install zhconv（本项目打包版已内置）"
            )

        layout.addWidget(
            self._group(
                "下载位置",
                [
                    ("保存目录", dir_row),
                    ("目录规则", self.rule_edit),
                    ("繁简转换", self.zh_combo),
                ],
            )
        )
        rule_hint = QLabel("目录规则示例：Bd / Pname → 下载目录/本子名/章节名；可用字段见 jmcomic 文档。")
        rule_hint.setProperty("role", "muted")
        rule_hint.setWordWrap(True)
        layout.addWidget(rule_hint)
        if not zhconv_available():
            zh_hint = QLabel(
                "繁简转换不可用：当前环境没有 zhconv。源码运行请执行 "
                ".\\venv\\Scripts\\python.exe -m pip install zhconv；打包版已内置，无需处理。"
            )
            zh_hint.setProperty("role", "muted")
            zh_hint.setWordWrap(True)
            layout.addWidget(zh_hint)

        # -- 网络与性能 -----------------------------------------------
        self.impl_combo = QComboBox()
        for label, value in CLIENT_IMPLS:
            self.impl_combo.addItem(label, value)
        self.image_threads = QSpinBox()
        self.image_threads.setRange(1, 64)
        self.photo_threads = QSpinBox()
        self.photo_threads.setRange(1, 32)
        self.retry_spin = QSpinBox()
        self.retry_spin.setRange(0, 30)
        self.proxy_edit = QLineEdit()
        self.proxy_edit.setPlaceholderText("例如 http://127.0.0.1:7890；留空自动使用系统代理")
        self.domains_edit = QLineEdit()
        self.domains_edit.setPlaceholderText("可选，多个域名用逗号分隔；留空使用默认域名池")

        layout.addWidget(
            self._group(
                "网络与性能",
                [
                    ("客户端实现", self.impl_combo),
                    ("图片线程数", self.image_threads),
                    ("章节线程数", self.photo_threads),
                    ("重试次数", self.retry_spin),
                    ("HTTP 代理", self.proxy_edit),
                    ("自定义域名", self.domains_edit),
                ],
            )
        )

        # -- 账号 ------------------------------------------------------
        self.username_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.cookies_edit = QPlainTextEdit()
        self.cookies_edit.setPlaceholderText('可选，JSON 对象，例如 {"AVS": "..."}')
        self.cookies_edit.setFixedHeight(56)
        self.user_id_edit = QLineEdit()

        layout.addWidget(
            self._group(
                "账号（可选）",
                [
                    ("用户名", self.username_edit),
                    ("密码", self.password_edit),
                    ("Cookies", self.cookies_edit),
                    ("用户 ID", self.user_id_edit),
                ],
            )
        )
        account_hint = QLabel("账号信息仅保存在本机 config.json，不会上传到任何服务器。")
        account_hint.setProperty("role", "muted")
        account_hint.setWordWrap(True)
        layout.addWidget(account_hint)

        # -- 图片 ------------------------------------------------------
        self.suffix_combo = QComboBox()
        for label, value in IMAGE_SUFFIXES:
            self.suffix_combo.addItem(label, value)
        self.cache_check = QCheckBox("启用磁盘缓存（已下载的图片自动跳过）")
        self.open_dir_check = QCheckBox("全部任务完成后自动打开下载目录")

        layout.addWidget(
            self._group(
                "图片与行为",
                [
                    ("图片格式", self.suffix_combo),
                    ("", self.cache_check),
                    ("", self.open_dir_check),
                ],
            )
        )

        # -- 导出 ------------------------------------------------------
        self.pdf_check = QCheckBox("下载完成后合并为 PDF")
        self.pdf_edit = QLineEdit()
        self.pdf_edit.setPlaceholderText("留空则导出到下载目录")
        self.pdf_btn = self._browse_button(self.pdf_edit)
        self.zip_check = QCheckBox("下载完成后打包 ZIP")
        self.zip_edit = QLineEdit()
        self.zip_edit.setPlaceholderText("留空则导出到下载目录")
        self.zip_btn = self._browse_button(self.zip_edit)
        self.long_check = QCheckBox("下载完成后拼接长图")
        self.long_edit = QLineEdit()
        self.long_edit.setPlaceholderText("留空则导出到下载目录")
        self.long_btn = self._browse_button(self.long_edit)
        self.delete_check = QCheckBox("导出后删除原始图片（仅启用一种导出时生效）")

        export_group = QGroupBox("导出")
        export_layout = QVBoxLayout(export_group)
        export_layout.setSpacing(8)
        export_layout.addWidget(self.pdf_check)
        export_layout.addWidget(self._path_row(self.pdf_edit, self.pdf_btn))
        export_layout.addWidget(self.zip_check)
        export_layout.addWidget(self._path_row(self.zip_edit, self.zip_btn))
        export_layout.addWidget(self.long_check)
        export_layout.addWidget(self._path_row(self.long_edit, self.long_btn))
        export_layout.addWidget(self.delete_check)
        layout.addWidget(export_group)

        export_hint = QLabel(
            "PDF 需要 img2pdf，ZIP 使用标准库，长图需要 Pillow；同时启用多种导出时不会删除原图。\n"
            "长图只对「章节」任务生效：整本几百章、上万张图拼成一张会耗尽内存，整本下载时会自动跳过长图。"
        )
        export_hint.setProperty("role", "muted")
        export_hint.setWordWrap(True)
        layout.addWidget(export_hint)

        # -- 关于与更新 -------------------------------------------------
        self.version_label = QLabel(version_summary())
        self.version_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self.auto_update_check = QCheckBox("启动时自动检查 jmcomic 新版本（每天一次）")

        self.check_btn = QPushButton("检查更新")
        set_flat(self.check_btn)
        self.check_btn.clicked.connect(lambda: self.check_updates(manual=True))

        self.upgrade_btn = QPushButton("获取新版" if self._frozen else "升级 jmcomic")
        set_accent(self.upgrade_btn)
        self.upgrade_btn.setEnabled(False)
        self.upgrade_btn.clicked.connect(self._upgrade)

        self.update_status = QLabel("尚未检查更新")
        self.update_status.setProperty("role", "muted")
        self.update_status.setWordWrap(True)

        self.compat_label = QLabel("")
        self.compat_label.setWordWrap(True)
        self.compat_label.setProperty("error", True)
        self.compat_label.hide()

        update_group = QGroupBox("关于与更新")
        update_layout = QVBoxLayout(update_group)
        update_layout.setSpacing(8)
        update_layout.addWidget(self.version_label)
        update_layout.addWidget(self.auto_update_check)
        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        button_row.addWidget(self.check_btn)
        button_row.addWidget(self.upgrade_btn)
        button_row.addStretch(1)
        update_layout.addLayout(button_row)
        update_layout.addWidget(self.update_status)
        update_layout.addWidget(self.compat_label)
        layout.addWidget(update_group)

        if self._frozen:
            hint_text = (
                "当前是打包版：遇到 jmcomic 新版本时，请下载新的客户端压缩包替换整个程序文件夹。"
                "「检查更新」仍可查看最新版本号。"
            )
        else:
            hint_text = (
                "本客户端封装的是 jmcomic 的下载能力：上游发布新版本时，先点「检查更新」，"
                "有新版再点「升级 jmcomic」，重启后生效。升级后可运行 update.bat 做兼容自检与测试。"
            )
        update_hint = QLabel(hint_text)
        update_hint.setProperty("role", "muted")
        update_hint.setWordWrap(True)
        layout.addWidget(update_hint)

        layout.addStretch(1)

        # -- 底部按钮 ---------------------------------------------------
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.status = QLabel("")
        self.status.setProperty("role", "muted")
        bottom.addWidget(self.status)
        bottom.addStretch(1)

        self.reset_btn = QPushButton("恢复默认")
        set_flat(self.reset_btn)
        self.reset_btn.clicked.connect(self._reset)
        bottom.addWidget(self.reset_btn)

        self.import_btn = QPushButton("导入 option.yml")
        self.import_btn.clicked.connect(self._import_option)
        bottom.addWidget(self.import_btn)

        self.export_btn = QPushButton("导出 option.yml")
        self.export_btn.clicked.connect(self._export_option)
        bottom.addWidget(self.export_btn)

        self.save_btn = QPushButton("保存设置")
        set_accent(self.save_btn)
        self.save_btn.clicked.connect(self._save)
        bottom.addWidget(self.save_btn)
        root.addLayout(bottom)

        self.pdf_check.toggled.connect(
            lambda on: self._toggle_export(on, self.pdf_edit, self.pdf_btn)
        )
        self.zip_check.toggled.connect(
            lambda on: self._toggle_export(on, self.zip_edit, self.zip_btn)
        )
        self.long_check.toggled.connect(
            lambda on: self._toggle_export(on, self.long_edit, self.long_btn)
        )

    def _group(self, title: str, rows) -> QGroupBox:
        box = QGroupBox(title)
        form = QFormLayout(box)
        form.setContentsMargins(14, 18, 14, 12)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(9)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        for label, widget in rows:
            form.addRow(label, widget)
        return box

    def _dir_row(self, line_edit: QLineEdit) -> QWidget:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(line_edit, 1)
        button = self._browse_button(line_edit)
        layout.addWidget(button)
        return container

    def _browse_button(self, line_edit: QLineEdit) -> QPushButton:
        button = QPushButton("浏览")
        button.setProperty("flat", True)

        def choose() -> None:
            start = line_edit.text().strip() or self.cfg.download_dir
            path = QFileDialog.getExistingDirectory(self, "选择目录", start)
            if path:
                line_edit.setText(os.path.normpath(path))

        button.clicked.connect(choose)
        return button

    def _path_row(self, line_edit: QLineEdit, button: QPushButton) -> QWidget:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        line_edit.setEnabled(False)
        button.setEnabled(False)
        layout.addWidget(line_edit, 1)
        layout.addWidget(button)
        return container

    def _toggle_export(self, enabled: bool, line_edit: QLineEdit, button: QPushButton) -> None:
        line_edit.setEnabled(enabled)
        button.setEnabled(enabled)

    # ------------------------------------------------------------- 数据同步

    @staticmethod
    def _select_data(combo: QComboBox, value: Any) -> None:
        index = combo.findData(value)
        combo.setCurrentIndex(index if index >= 0 else 0)

    def _load_from_config(self) -> None:
        cfg = self.cfg
        self.dir_edit.setText(cfg.download_dir)
        self.rule_edit.setText(cfg.dir_rule)
        self._select_data(self.zh_combo, cfg.normalize_zh)
        self._select_data(self.impl_combo, cfg.client_impl)
        self.image_threads.setValue(int(cfg.image_threads))
        self.photo_threads.setValue(int(cfg.photo_threads))
        self.retry_spin.setValue(int(cfg.retry_times))
        self.proxy_edit.setText(cfg.proxy)
        self.domains_edit.setText(cfg.domains)
        self.username_edit.setText(cfg.username)
        self.password_edit.setText(cfg.password)
        self.cookies_edit.setPlainText(cfg.cookies)
        self.user_id_edit.setText(cfg.user_id)
        self._select_data(self.suffix_combo, cfg.image_suffix)
        self.cache_check.setChecked(bool(cfg.cache))
        self.open_dir_check.setChecked(bool(cfg.open_dir_after_done))
        self.auto_update_check.setChecked(bool(cfg.auto_check_update))
        self.pdf_check.setChecked(bool(cfg.export_pdf))
        self.pdf_edit.setText(cfg.pdf_dir)
        self.zip_check.setChecked(bool(cfg.export_zip))
        self.zip_edit.setText(cfg.zip_dir)
        self.long_check.setChecked(bool(cfg.export_long_img))
        self.long_edit.setText(cfg.long_img_dir)
        self.delete_check.setChecked(bool(cfg.delete_after_export))
        for check, edit, button in (
            (self.pdf_check, self.pdf_edit, self.pdf_btn),
            (self.zip_check, self.zip_edit, self.zip_btn),
            (self.long_check, self.long_edit, self.long_btn),
        ):
            self._toggle_export(check.isChecked(), edit, button)

    def _collect(self) -> Dict[str, Any]:
        return {
            "download_dir": self.dir_edit.text().strip(),
            "dir_rule": self.rule_edit.text().strip() or "Bd / Pname",
            "normalize_zh": self.zh_combo.currentData(),
            "client_impl": self.impl_combo.currentData(),
            "image_threads": self.image_threads.value(),
            "photo_threads": self.photo_threads.value(),
            "retry_times": self.retry_spin.value(),
            "proxy": self.proxy_edit.text().strip(),
            "domains": self.domains_edit.text().strip(),
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text(),
            "cookies": self.cookies_edit.toPlainText().strip(),
            "user_id": self.user_id_edit.text().strip(),
            "image_suffix": self.suffix_combo.currentData(),
            "cache": self.cache_check.isChecked(),
            "open_dir_after_done": self.open_dir_check.isChecked(),
            "auto_check_update": self.auto_update_check.isChecked(),
            "export_pdf": self.pdf_check.isChecked(),
            "pdf_dir": self.pdf_edit.text().strip(),
            "export_zip": self.zip_check.isChecked(),
            "zip_dir": self.zip_edit.text().strip(),
            "export_long_img": self.long_check.isChecked(),
            "long_img_dir": self.long_edit.text().strip(),
            "delete_after_export": self.delete_check.isChecked(),
        }

    def _read_widgets_into(self, target: AppConfig) -> None:
        for key, value in self._collect().items():
            setattr(target, key, value)

    # ---------------------------------------------------------------- 操作

    def _save(self) -> None:
        data = self._collect()
        if not data["download_dir"]:
            QMessageBox.warning(self, "设置无效", "请填写下载目录")
            return
        data["download_dir"] = os.path.abspath(os.path.expanduser(data["download_dir"]))
        try:
            os.makedirs(data["download_dir"], exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, "目录不可用", f"无法创建下载目录：\n{exc}")
            return

        cookies = data.get("cookies", "")
        if cookies:
            try:
                parsed = json.loads(cookies)
                if not isinstance(parsed, dict):
                    raise ValueError("cookies 必须是 JSON 对象")
            except ValueError as exc:
                QMessageBox.warning(self, "Cookies 格式错误", f"Cookies 需要是 JSON 对象：\n{exc}")
                return

        if data.get("normalize_zh") and not zhconv_available():
            QMessageBox.warning(
                self,
                "繁简转换不可用",
                "当前环境没有安装 zhconv，繁简转换会被关闭（下载内容不受影响）。\n\n"
                "需要该功能请执行：\n.\\venv\\Scripts\\python.exe -m pip install zhconv\n\n"
                "打包版已内置 zhconv。",
            )
            data["normalize_zh"] = ""

        for key, value in data.items():
            setattr(self.cfg, key, value)
        self.cfg.save()
        self._load_from_config()
        self.status.setText("设置已保存")
        self.saved.emit(self.cfg)

    def _reset(self) -> None:
        reply = QMessageBox.question(
            self,
            "恢复默认",
            "确定要恢复所有设置为默认值吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        fresh = AppConfig()
        for item in fields(AppConfig):
            setattr(self.cfg, item.name, getattr(fresh, item.name))
        self.cfg.save()
        self._load_from_config()
        self.status.setText("已恢复默认设置")
        self.saved.emit(self.cfg)

    def _import_option(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入 option.yml", "", "YAML 文件 (*.yml *.yaml);;所有文件 (*)"
        )
        if not path:
            return
        try:
            from jmcomic import JmOption

            option = JmOption.from_file(path)
            self._apply_option(option.deconstruct())
            self.status.setText("已载入配置，点击「保存设置」生效")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "导入失败", f"无法解析配置文件：\n{exc}")

    def _apply_option(self, data: Dict[str, Any]) -> None:
        dir_rule = data.get("dir_rule") or {}
        if dir_rule.get("base_dir"):
            self.dir_edit.setText(str(dir_rule["base_dir"]))
        if dir_rule.get("rule"):
            self.rule_edit.setText(str(dir_rule["rule"]))
        self._select_data(self.zh_combo, dir_rule.get("normalize_zh") or "")

        download = data.get("download") or {}
        threading = download.get("threading") or {}
        if threading.get("image"):
            self.image_threads.setValue(int(threading["image"]))
        if threading.get("photo"):
            self.photo_threads.setValue(int(threading["photo"]))
        image = download.get("image") or {}
        self._select_data(self.suffix_combo, image.get("suffix") or "")
        self.cache_check.setChecked(bool(download.get("cache", True)))

        client = data.get("client") or {}
        self._select_data(self.impl_combo, client.get("impl") or "api")
        if client.get("retry_times") is not None:
            self.retry_spin.setValue(int(client["retry_times"]))
        domains = client.get("domain") or []
        if domains:
            self.domains_edit.setText(", ".join(str(d) for d in domains))
        meta = ((client.get("postman") or {}).get("meta_data") or {})
        proxies = meta.get("proxies")
        if isinstance(proxies, str):
            self.proxy_edit.setText(proxies)
        elif isinstance(proxies, dict):
            self.proxy_edit.setText(str(proxies.get("https") or proxies.get("http") or ""))

        auth = data.get("auth") or {}
        self.username_edit.setText(str(auth.get("username") or ""))
        self.password_edit.setText(str(auth.get("password") or ""))
        cookies = auth.get("cookies")
        if isinstance(cookies, dict):
            self.cookies_edit.setPlainText(json.dumps(cookies, ensure_ascii=False, indent=2))
        self.user_id_edit.setText(str(auth.get("user_id") or ""))

        plugins = data.get("plugins") or {}
        found = {}
        for group in ("after_album", "after_photo"):
            for pinfo in plugins.get(group) or []:
                if not isinstance(pinfo, dict):
                    continue
                key = PLUGIN_KEYS.get(pinfo.get("plugin"))
                if key:
                    found[key] = pinfo.get("kwargs") or {}
        self.pdf_check.setChecked("pdf" in found)
        self.zip_check.setChecked("zip" in found)
        self.long_check.setChecked("long_img" in found)
        if "pdf" in found and found["pdf"].get("pdf_dir"):
            self.pdf_edit.setText(str(found["pdf"]["pdf_dir"]))
        if "zip" in found and found["zip"].get("zip_dir"):
            self.zip_edit.setText(str(found["zip"]["zip_dir"]))
        if "long_img" in found and found["long_img"].get("img_dir"):
            self.long_edit.setText(str(found["long_img"]["img_dir"]))
        if found:
            self.delete_check.setChecked(
                any(bool(kwargs.get("delete_original_file")) for kwargs in found.values())
            )

    # ------------------------------------------------------------ 更新相关

    def set_compat_issues(self, issues) -> None:
        """启动时由主窗口注入兼容自检结果。"""
        if not issues:
            self.compat_label.hide()
            return
        text = "、".join(f"{issue.area}（{issue.detail}）" for issue in issues)
        self.compat_label.setText(
            "兼容自检发现问题："
            + text
            + "\n当前 jmcomic 与本客户端适配的接口不一致，下载可能失败；"
            "建议先「检查更新」升级到最新版，仍不行请反馈该提示。"
        )
        self.compat_label.show()

    def check_updates(self, manual: bool = False) -> None:
        if self._checker is not None and self._checker.isRunning():
            return
        if self._upgrader is not None and self._upgrader.isRunning():
            self.update_status.setText("正在升级，请稍候…")
            return

        self.check_btn.setEnabled(False)
        self.update_status.setText("正在检查 PyPI 上的最新版本…")
        worker = UpdateCheckWorker(parent=self)
        worker.checked.connect(lambda latest, cur: self._on_check_ok(latest, cur, manual))
        worker.failed.connect(lambda msg: self._on_check_failed(msg, manual))
        worker.finished.connect(self._on_checker_finished)
        worker.finished.connect(worker.deleteLater)
        self._checker = worker
        worker.start()

    def _on_check_ok(self, latest: str, current: str, manual: bool) -> None:
        self._latest = latest
        installed = current or installed_version()
        if is_newer(latest, installed):
            self.update_status.setText(
                f"发现新版本：jmcomic {latest}（当前 {installed}）。点「升级 jmcomic」更新。"
            )
            self.upgrade_btn.setEnabled(True)
            self.log_message.emit(30, f"jmcomic 有新版本 {latest}（当前 {installed}）")
            self.update_available.emit(latest, installed)
        else:
            self.update_status.setText(f"已是最新版本：jmcomic {installed}")
            self.upgrade_btn.setEnabled(False)
            if manual:
                self.log_message.emit(20, f"jmcomic 已是最新版本 {installed}")

    def _on_check_failed(self, message: str, manual: bool) -> None:
        self.update_status.setText(f"检查更新失败：{message}")
        if manual:
            self.log_message.emit(30, f"检查更新失败：{message}")

    def _on_checker_finished(self) -> None:
        self._checker = None
        self.check_btn.setEnabled(True)

    def _upgrade(self) -> None:
        if self._frozen:
            QMessageBox.information(
                self,
                "打包版",
                "打包版无法在程序内升级 jmcomic（程序内没有 pip 环境）。\n\n"
                "请下载新版客户端压缩包，替换整个程序文件夹即可；\n"
                "你的设置、下载目录与已下载内容都不受影响。",
            )
            return
        if self._upgrader is not None and self._upgrader.isRunning():
            return

        target = f"jmcomic {self._latest}" if self._latest else "jmcomic 最新版"
        reply = QMessageBox.question(
            self,
            "升级 jmcomic",
            f"将把 {target} 安装到当前虚拟环境。\n\n"
            "升级期间请勿关闭客户端；完成后需要重启客户端才会生效。\n\n"
            "要继续吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        self.upgrade_btn.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.update_status.setText("正在升级 jmcomic，请稍候…")

        worker = UpgradeWorker(parent=self)
        worker.log.connect(self.log_message.emit)
        worker.done.connect(self._on_upgrade_done)
        worker.finished.connect(self._on_upgrader_finished)
        worker.finished.connect(worker.deleteLater)
        self._upgrader = worker
        worker.start()

    def _on_upgrade_done(self, message: str, success: bool) -> None:
        self.update_status.setText(message)
        self.log_message.emit(20 if success else 40, message)
        if success:
            self.version_label.setText(version_summary())
            issues = check_compat()
            self.set_compat_issues(issues)
            QMessageBox.information(
                self,
                "升级完成",
                f"{message}\n\n兼容自检：{'通过' if not issues else '发现问题，见设置页提示'}",
            )

    def _on_upgrader_finished(self) -> None:
        self._upgrader = None
        self.check_btn.setEnabled(True)
        if self._latest and is_newer(self._latest, installed_version()):
            self.upgrade_btn.setEnabled(True)

    def shutdown(self) -> None:
        """关闭客户端前收尾，避免 QThread 仍在运行时被销毁。"""
        for worker in (self._checker, self._upgrader):
            if worker is None or not worker.isRunning():
                continue
            if isinstance(worker, UpgradeWorker):
                worker.stop()
            else:
                worker.requestInterruption()
            if not worker.wait(15000):
                worker.terminate()
                worker.wait(1000)
        self._checker = None
        self._upgrader = None

    def _export_option(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "导出 option.yml", "option.yml", "YAML 文件 (*.yml *.yaml);;所有文件 (*)"
        )
        if not path:
            return
        try:
            from jmcomic import JmOption

            temp = AppConfig()
            self._read_widgets_into(temp)
            option = JmOption.construct(temp.option_dict("album"))
            option.to_file(path)
            self.status.setText(f"已导出到 {path}")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "导出失败", f"无法导出配置：\n{exc}")
