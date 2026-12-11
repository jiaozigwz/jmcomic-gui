"""整理下载目录对话框：选目录 → 预览计划 → 执行/撤销。"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ..config import AppConfig
from ..organize import (
    AlbumInfo,
    apply_plan,
    build_plan,
    fetch_album_info,
    guess_album_id,
    latest_log,
    set_item_target,
    undo_log,
)

KIND_LABELS = {"chapter": "重命名", "file": "移动", "keep": "保持", "skip": "跳过"}


class AlbumFetchWorker(QThread):
    ok = Signal(object)
    failed = Signal(str)

    def __init__(self, cfg: AppConfig, album_id: str, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.album_id = album_id

    def run(self) -> None:  # noqa: D102
        try:
            self.ok.emit(fetch_album_info(self.album_id, self.cfg))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc) or exc.__class__.__name__)


class OrganizeDialog(QDialog):
    def __init__(self, cfg: AppConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.plan = None
        self._worker = None
        self._pending_dir = ""
        self._filling = False

        self.setWindowTitle("整理下载目录")
        self.resize(1080, 640)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # -- 目录 -----------------------------------------------------
        dir_row = QHBoxLayout()
        dir_row.addWidget(QLabel("目录"))
        self.dir_edit = QLineEdit(cfg.download_dir)
        dir_row.addWidget(self.dir_edit, 1)
        browse = QPushButton("浏览…")
        browse.clicked.connect(self._browse)
        dir_row.addWidget(browse)
        layout.addLayout(dir_row)

        # -- 本子 -----------------------------------------------------
        id_row = QHBoxLayout()
        id_row.addWidget(QLabel("本子 ID"))
        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("留空则从 [JMxxxx] 文件名推断；也可直接填写")
        id_row.addWidget(self.id_edit, 1)
        self.net_check = QCheckBox("联网获取标题与章节（推荐）")
        self.net_check.setChecked(True)
        id_row.addWidget(self.net_check)
        layout.addLayout(id_row)

        title_row = QHBoxLayout()
        title_row.addWidget(QLabel("本子标题"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("联网失败时可手填，例如：秘密教学（决定文件夹名）")
        title_row.addWidget(self.title_edit, 1)
        layout.addLayout(title_row)

        hint = QLabel(
            "模板：<本子标题>-<禁漫ID>/<本子标题> <序号>（例：秘密教学-1114751/秘密教学 1）。"
            "「整理后」列可双击直接改名；PDF、ZIP 一起收进本子目录。只重命名和移动，不删除内容。"
        )
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # -- 表格 -----------------------------------------------------
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["处理", "现在的位置", "整理后", "说明"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.SelectedClicked
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.table, 1)

        self.summary = QLabel("先选择目录，点击「扫描预览」。")
        self.summary.setProperty("role", "muted")
        layout.addWidget(self.summary)

        # -- 按钮 -----------------------------------------------------
        buttons = QHBoxLayout()
        self.scan_btn = QPushButton("扫描预览")
        self.scan_btn.clicked.connect(self.scan)
        buttons.addWidget(self.scan_btn)

        self.apply_btn = QPushButton("执行整理")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self.apply)
        buttons.addWidget(self.apply_btn)

        buttons.addStretch(1)

        self.undo_btn = QPushButton("撤销上次整理")
        self.undo_btn.clicked.connect(self.undo)
        buttons.addWidget(self.undo_btn)

        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.reject)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    # ------------------------------------------------------------ 交互

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择要整理的目录", self.dir_edit.text())
        if path:
            self.dir_edit.setText(os.path.normpath(path))

    def scan(self) -> None:
        root = self.dir_edit.text().strip()
        if not root or not os.path.isdir(root):
            QMessageBox.warning(self, "目录无效", "请选择一个存在的目录。")
            return

        self.plan = None
        self.apply_btn.setEnabled(False)
        self.table.setRowCount(0)
        self.summary.setText("正在扫描…")
        self.scan_btn.setEnabled(False)

        album_id = self.id_edit.text().strip()
        if not album_id:
            try:
                for entry in sorted(Path(root).iterdir(), key=lambda p: p.name):
                    album_id = guess_album_id(entry.name) or ""
                    if album_id:
                        break
            except OSError:
                pass
            if album_id:
                self.id_edit.setText(album_id)

        manual_title = self.title_edit.text().strip()
        if album_id and self.net_check.isChecked():
            self._pending_dir = root
            self._worker = AlbumFetchWorker(self.cfg, album_id, self)
            self._worker.ok.connect(
                lambda album: self._build(root, album_id, manual_title, album)
            )
            self._worker.failed.connect(
                lambda msg: self._on_fetch_failed(root, album_id, manual_title, msg)
            )
            self._worker.start()
            return

        self._build(root, album_id, manual_title, None)

    def _offline_album(self, album_id: str, title: str):
        if album_id and title:
            return AlbumInfo(album_id, title)
        return None

    def _on_fetch_failed(
        self, root: str, album_id: str, title: str, message: str
    ) -> None:
        self._build(root, album_id, title, self._offline_album(album_id, title))
        self.summary.setText(
            f"联网获取本子失败（{message}），"
            + ("已使用手填标题。" if title else "只能按目录名整理。")
        )

    def _build(self, root: str, album_id: str, title: str, album) -> None:
        self.scan_btn.setEnabled(True)
        if album is None:
            album = self._offline_album(album_id, title)
        if album is not None and not self.title_edit.text().strip():
            self.title_edit.setText(str(album.title).split("/")[0].strip())

        try:
            plan = build_plan(root, album_id or None, album)
        except Exception as exc:  # noqa: BLE001
            self.summary.setText("扫描失败")
            QMessageBox.warning(self, "扫描失败", str(exc))
            return

        self.plan = plan
        self._filling = True
        self.table.setRowCount(len(plan.items))
        for row, item in enumerate(plan.items):
            self._fill_row(row, item)
        self._filling = False
        self.table.resizeRowsToContents()

        todo = len(plan.todo)
        skipped = len(plan.skipped)
        text = f"待处理 {todo} 项，跳过 {skipped} 项（「整理后」列可双击改名）"
        if plan.notes:
            text += "；" + "；".join(plan.notes)
        self.summary.setText(text)
        self.apply_btn.setEnabled(todo > 0)

    def _fill_row(self, row: int, item) -> None:
        label = KIND_LABELS.get(item.kind, item.kind)
        dst_text = ""
        if item.dst and item.dst != item.src:
            dst = Path(item.dst)
            album = Path(self.plan.album_dir) if self.plan else None
            if album is not None and dst != album and dst.is_relative_to(album):
                dst_text = str(dst.relative_to(album))
            else:
                dst_text = str(dst)

        values = [label, Path(item.src).name, dst_text, item.reason]
        for column, text in enumerate(values):
            cell = QTableWidgetItem(text)
            cell.setToolTip(item.src if column == 1 else text)
            if column == 2:
                if item.kind in ("chapter", "file"):
                    cell.setFlags(
                        Qt.ItemFlag.ItemIsEnabled
                        | Qt.ItemFlag.ItemIsSelectable
                        | Qt.ItemFlag.ItemIsEditable
                    )
                    cell.setToolTip("双击可直接改名字，改完点「执行整理」按你的名字整理")
                else:
                    cell.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if item.kind == "skip":
                cell.setForeground(Qt.GlobalColor.gray)
            elif item.kind == "keep":
                cell.setForeground(Qt.GlobalColor.darkGray)
            self.table.setItem(row, column, cell)

    def _on_item_changed(self, cell) -> None:
        if getattr(self, "_filling", False) or self.plan is None:
            return
        row, column = cell.row(), cell.column()
        if column != 2 or row < 0 or row >= len(self.plan.items):
            return
        item = self.plan.items[row]
        if item.kind not in ("chapter", "file"):
            return

        old_name = Path(item.dst).name if item.dst else ""
        new_name = cell.text().strip()
        if new_name == old_name:
            return

        ok, message = set_item_target(self.plan, item, new_name)
        if not ok:
            QMessageBox.warning(self, "名字不可用", message)
            self._filling = True
            cell.setText(old_name)
            self._filling = False
            return

        self._filling = True
        cell.setText(Path(item.dst).name)
        self._filling = False
        cell.setToolTip(str(item.dst))
        reason_cell = self.table.item(row, 3)
        if reason_cell is not None:
            reason_cell.setText(item.reason)

    def apply(self) -> None:
        if self.plan is None or not self.plan.todo:
            return
        answer = QMessageBox.question(
            self,
            "执行整理",
            f"将重命名/移动 {len(self.plan.todo)} 项到：\n{self.plan.album_dir}\n\n"
            "不会删除任何内容，并会生成撤销清单。继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        done, log_path = apply_plan(self.plan)
        QMessageBox.information(
            self,
            "整理完成",
            f"已处理 {done} 项。\n\n撤销清单：{log_path}\n\n需要还原请点「撤销上次整理」。",
        )
        self.scan()

    def undo(self) -> None:
        log = latest_log()
        if log is None:
            QMessageBox.information(self, "撤销整理", "还没有整理记录。")
            return
        answer = QMessageBox.question(
            self,
            "撤销上次整理",
            f"将按清单还原：\n{log}\n\n继续吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        restored, errors = undo_log(log)
        text = f"已还原 {restored} 项。"
        if errors:
            text += "\n\n未还原：\n" + "\n".join(errors[:8])
        QMessageBox.information(self, "撤销整理", text)
        self.scan()

    def shutdown(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(3000)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.shutdown()
        super().closeEvent(event)
