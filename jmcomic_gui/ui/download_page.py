"""下载页：任务输入、详情预览、下载队列与实时日志。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from ..config import AppConfig
from ..constants import (
    KIND_LABELS,
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_RUNNING,
    STATUS_WAITING,
)
from ..organize import first_number, missing_chapters, norm_key
from ..utils import open_path, parse_id_entries, shorten
from ..worker import DownloadTask, DownloadWorker, PreviewWorker
from .log_view import LogView
from .preview_card import PreviewCard
from .theme import set_accent, set_danger, set_flat

COL_KIND, COL_ID, COL_TITLE, COL_STATUS, COL_PROGRESS = range(5)


class DownloadPage(QWidget):
    running_changed = Signal(bool)

    def __init__(self, cfg: AppConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.rows: List[dict] = []
        self._worker: Optional[DownloadWorker] = None
        self._preview: Optional[PreviewWorker] = None

        self._build_ui()
        self._log(20, "就绪。粘贴车号后点击「预览」或「加入队列」。")

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter)

        splitter.addWidget(self._build_left())
        splitter.addWidget(self._build_middle())
        splitter.addWidget(self._build_right())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([430, 620, 440])

    def _build_left(self) -> QWidget:
        left = QWidget()
        left.setMinimumWidth(360)
        layout = QVBoxLayout(left)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)

        input_group = QGroupBox("任务输入")
        input_layout = QVBoxLayout(input_group)
        input_layout.setSpacing(8)

        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(
            "支持 JM123456、/album/123456、p654321、混合文本…\n多个车号用换行、空格或逗号分隔"
        )
        self.input.setFixedHeight(78)
        input_layout.addWidget(self.input)

        hint = QLabel("提示：自动识别会在下载时判断本子/章节；也可手动指定类型。")
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)
        input_layout.addWidget(hint)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.kind_combo = QComboBox()
        self.kind_combo.addItem("自动识别", "auto")
        self.kind_combo.addItem("本子", "album")
        self.kind_combo.addItem("按章节", "photo")
        actions.addWidget(self.kind_combo, 1)

        self.preview_btn = QPushButton("预览")
        self.preview_btn.clicked.connect(self._on_preview_input)
        actions.addWidget(self.preview_btn)

        self.add_btn = QPushButton("加入队列")
        set_accent(self.add_btn)
        self.add_btn.clicked.connect(self._on_add_input)
        actions.addWidget(self.add_btn)
        input_layout.addLayout(actions)

        layout.addWidget(input_group)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.card = PreviewCard()
        self.card.add_requested.connect(self._on_card_add)
        self.card.chapters_add_requested.connect(self._on_card_chapters_add)
        self.card.check_missing_requested.connect(self._on_check_missing)
        scroll.setWidget(self.card)
        layout.addWidget(scroll, 1)

        return left

    def _build_middle(self) -> QWidget:
        middle = QWidget()
        layout = QVBoxLayout(middle)
        layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("下载队列")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.queue_hint = QLabel("双击任务可预览详情")
        self.queue_hint.setProperty("role", "muted")
        toolbar.addWidget(self.queue_hint)
        toolbar.addStretch(1)

        self.remove_btn = QPushButton("移除选中")
        set_flat(self.remove_btn)
        self.remove_btn.clicked.connect(self._remove_selected)
        toolbar.addWidget(self.remove_btn)

        self.clear_btn = QPushButton("清空")
        set_flat(self.clear_btn)
        self.clear_btn.clicked.connect(self._clear_queue)
        toolbar.addWidget(self.clear_btn)
        group_layout.addLayout(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["类型", "车号", "标题", "状态", "进度"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.doubleClicked.connect(self._on_row_double_clicked)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_KIND, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_ID, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_TITLE, QHeaderView.Stretch)
        header.setSectionResizeMode(COL_STATUS, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_PROGRESS, QHeaderView.Fixed)
        self.table.setColumnWidth(COL_PROGRESS, 120)
        self.table.verticalHeader().setDefaultSectionSize(36)
        group_layout.addWidget(self.table, 1)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.start_btn = QPushButton("开始下载")
        set_accent(self.start_btn)
        self.start_btn.clicked.connect(self.start_download)
        controls.addWidget(self.start_btn)

        self.stop_btn = QPushButton("停止")
        set_danger(self.stop_btn)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_download)
        controls.addWidget(self.stop_btn)

        controls.addStretch(1)
        self.open_dir_btn = QPushButton("打开下载目录")
        set_flat(self.open_dir_btn)
        self.open_dir_btn.clicked.connect(self._open_download_dir)
        controls.addWidget(self.open_dir_btn)
        group_layout.addLayout(controls)

        self.overall = QProgressBar()
        self.overall.setRange(0, 100)
        self.overall.setValue(0)
        self.overall.setFormat("总进度 %p%")
        group_layout.addWidget(self.overall)

        self.current_label = QLabel("等待任务")
        self.current_label.setProperty("role", "muted")
        self.current_label.setWordWrap(True)
        group_layout.addWidget(self.current_label)

        layout.addWidget(group)
        return middle

    def _build_right(self) -> QWidget:
        right = QWidget()
        right.setMinimumWidth(340)
        layout = QVBoxLayout(right)
        layout.setContentsMargins(8, 0, 0, 0)
        self.log_view = LogView()
        layout.addWidget(self.log_view)
        return right

    # -------------------------------------------------------------- helpers

    def _log(self, level: int, message: str) -> None:
        self.log_view.append(level, message)

    def _bar_for_row(self) -> Tuple[QWidget, QProgressBar]:
        wrapper = QWidget()
        box = QHBoxLayout(wrapper)
        box.setContentsMargins(4, 4, 6, 4)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(0)
        bar.setTextVisible(True)
        bar.setFormat("%p%")
        box.addWidget(bar)
        return wrapper, bar

    def _add_row(self, kind: str, jm_id: str, title: str = "") -> bool:
        jm_id = str(jm_id)
        if any(row["id"] == jm_id for row in self.rows):
            return False

        row = self.table.rowCount()
        self.table.insertRow(row)

        kind_item = QTableWidgetItem(KIND_LABELS.get(kind, kind))
        id_item = QTableWidgetItem(jm_id)
        title_item = QTableWidgetItem(title or "待获取")
        status_item = QTableWidgetItem(STATUS_WAITING)
        for item in (kind_item, id_item, status_item):
            item.setTextAlignment(Qt.AlignCenter)
        title_item.setToolTip(title or "")
        status_item.setToolTip("")

        self.table.setItem(row, COL_KIND, kind_item)
        self.table.setItem(row, COL_ID, id_item)
        self.table.setItem(row, COL_TITLE, title_item)
        self.table.setItem(row, COL_STATUS, status_item)
        wrapper, bar = self._bar_for_row()
        self.table.setCellWidget(row, COL_PROGRESS, wrapper)

        self.rows.append(
            {
                "kind": kind,
                "id": jm_id,
                "title": title or "",
                "status": STATUS_WAITING,
                "progress": 0.0,
                "bar": bar,
            }
        )
        self._refresh_buttons()
        return True

    def _set_status(self, row: int, status: str) -> None:
        if 0 <= row < len(self.rows):
            self.rows[row]["status"] = status
            item = self.table.item(row, COL_STATUS)
            if item is not None:
                item.setText(status)
                item.setToolTip(status)

    def _set_progress(self, row: int, percent: float) -> None:
        if 0 <= row < len(self.rows):
            self.rows[row]["progress"] = max(0.0, min(100.0, percent))
            bar = self.rows[row]["bar"]
            bar.setValue(int(self.rows[row]["progress"]))

    def _update_overall(self) -> None:
        total = len(self.rows)
        if total == 0:
            self.overall.setValue(0)
            return
        finished = sum(
            1
            for row in self.rows
            if row["status"] in (STATUS_DONE, STATUS_FAILED, STATUS_CANCELLED)
        )
        running = [row["progress"] for row in self.rows if row["status"] == STATUS_RUNNING]
        current = max(running) / 100.0 if running else 0.0
        self.overall.setValue(int(min(1.0, (finished + current) / total) * 100))

    def _refresh_buttons(self) -> None:
        running = self._worker is not None and self._worker.isRunning()
        self.start_btn.setEnabled(bool(self.rows) and not running)
        self.stop_btn.setEnabled(running)

    def _set_running(self, running: bool) -> None:
        for widget in (
            self.input,
            self.kind_combo,
            self.preview_btn,
            self.add_btn,
            self.remove_btn,
            self.clear_btn,
        ):
            widget.setEnabled(not running)
        self.start_btn.setEnabled(not running and bool(self.rows))
        self.stop_btn.setEnabled(running)
        self.running_changed.emit(running)

    # ---------------------------------------------------------------- actions

    def add_entries(self, entries: Sequence[Sequence[str]]) -> int:
        added = 0
        for entry in entries:
            if not entry:
                continue
            kind = entry[0] if len(entry) > 0 else "auto"
            jm_id = str(entry[1]) if len(entry) > 1 else ""
            title = entry[2] if len(entry) > 2 else ""
            if not jm_id:
                continue
            if self._add_row(kind, jm_id, title):
                added += 1
        if added:
            self._log(20, f"已加入 {added} 个任务")
        else:
            self._log(30, "没有新增任务（可能已在队列中）")
        return added

    def _on_add_input(self) -> None:
        entries = parse_id_entries(self.input.toPlainText())
        override = self.kind_combo.currentData()
        if override != "auto":
            entries = [(override, jm_id) for _, jm_id in entries]
        if not entries and self.card.current_data():
            data = self.card.current_data()
            entries = [(data.get("kind", "album"), str(data.get("id", "")))]
        if not entries:
            self._log(30, "没有识别到车号，请检查输入内容")
            return
        self.add_entries(entries)
        self.input.clear()

    def _on_preview_input(self) -> None:
        entries = parse_id_entries(self.input.toPlainText())
        override = self.kind_combo.currentData()
        if override != "auto":
            entries = [(override, jm_id) for _, jm_id in entries]
        if not entries and self.card.current_data():
            data = self.card.current_data()
            self.preview_single(data.get("kind", "auto"), str(data.get("id", "")))
            return
        if not entries:
            self._log(30, "没有识别到车号，请检查输入内容")
            return
        kind, jm_id = entries[0]
        self.preview_single(kind, jm_id)

    def preview_single(self, kind: str, jm_id: str) -> None:
        if self._preview is not None and self._preview.isRunning():
            self._log(30, "正在获取另一个预览，请稍候")
            return
        if not jm_id:
            return
        self.card.set_loading("正在获取详情…")
        self.preview_btn.setEnabled(False)
        worker = PreviewWorker(self.cfg, jm_id, kind or "auto", self)
        worker.ok.connect(self._on_preview_ok)
        worker.failed.connect(self._on_preview_failed)
        worker.finished.connect(self._on_preview_finished)
        worker.finished.connect(worker.deleteLater)
        self._preview = worker
        worker.start()

    def _on_preview_ok(self, data: dict) -> None:
        self.card.set_data(data)
        self._log(20, f"已获取详情：{data.get('title')} (JM{data.get('id')})")

    def _on_preview_failed(self, message: str) -> None:
        self.card.show_error(message)
        self._log(40, f"获取详情失败：{message}")

    def _on_preview_finished(self) -> None:
        self._preview = None
        self.preview_btn.setEnabled(True)

    def _on_card_add(self, kind: str, jm_id: str) -> None:
        data = self.card.current_data() or {}
        self.add_entries([(kind, jm_id, data.get("title", ""))])

    def _on_card_chapters_add(self, ids) -> None:
        data = self.card.current_data() or {}
        album_title = str(data.get("title", "")).split("/")[0].strip()
        entries = [("photo", str(i), album_title) for i in ids]
        self.add_entries(entries)

    def _on_check_missing(self) -> None:
        data = self.card.current_data() or {}
        if data.get("kind") != "album":
            QMessageBox.information(self, "检查缺号", "请先预览一个本子（不是单个章节）。")
            return

        album_title = str(data.get("title", "")).split("/")[0].strip()
        folder = self._find_album_folder(album_title)
        if folder is None:
            QMessageBox.information(
                self,
                "检查缺号",
                f"下载目录里还没有「{album_title or '该本子'}」的文件夹。\n"
                "可以先下载，或确认「保存目录」是否正确。",
            )
            return

        local = set()
        for path in folder.iterdir():
            if not path.is_dir():
                continue
            number = first_number(path.name)
            if number is not None:
                local.add(number)

        missing = missing_chapters(folder, self.card.chapter_entries())

        if not missing:
            self._log(20, f"「{album_title}」本地章节连续，没有缺号")
            QMessageBox.information(self, "检查缺号", "本地章节序号连续，没有缺号。")
            return

        checked = self.card.check_by_ids([c["id"] for c in missing])
        self._log(
            30,
            f"「{album_title}」缺 {checked} 话："
            + "、".join(str(first_number(c["title"]) or c["index"]) for c in missing[:40])
            + ("…" if len(missing) > 40 else ""),
        )
        QMessageBox.information(
            self,
            "检查缺号",
            f"发现 {checked} 话缺失，已在章节列表中勾选。\n"
            "确认后点「下载选中章节」即可只补这些章节。",
        )

    def _find_album_folder(self, album_title: str):
        album_title = str(album_title or "").split("/")[0].strip()
        if not album_title:
            return None
        root = Path(self.cfg.download_dir)
        if not root.is_dir():
            return None
        want = norm_key(album_title)
        for entry in root.iterdir():
            if not entry.is_dir():
                continue
            # 兼容「秘密教学」「秘密教学-1114751」两种命名
            base = re.sub(r"-\d{3,9}$", "", entry.name)
            if norm_key(entry.name) == want or norm_key(base) == want:
                return entry
        return None

    def _remove_selected(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        selected = sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True)
        if not selected:
            return
        for row in selected:
            self.table.removeRow(row)
            if 0 <= row < len(self.rows):
                self.rows.pop(row)
        self._update_overall()
        self._refresh_buttons()

    def _clear_queue(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.table.setRowCount(0)
        self.rows.clear()
        self.overall.setValue(0)
        self.current_label.setText("等待任务")
        self._refresh_buttons()

    def _on_row_double_clicked(self, index) -> None:
        row = index.row()
        if 0 <= row < len(self.rows):
            self.preview_single(self.rows[row]["kind"], self.rows[row]["id"])

    def _open_download_dir(self) -> None:
        try:
            open_path(self.cfg.download_dir)
        except Exception as exc:  # noqa: BLE001
            self._log(40, f"打开目录失败：{exc}")

    # ----------------------------------------------------------------- 下载

    def start_download(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        if not self.rows:
            self._log(30, "下载队列为空")
            return

        tasks = [
            DownloadTask(kind=row["kind"], jm_id=row["id"], title=row["title"])
            for row in self.rows
        ]
        for row_index in range(len(self.rows)):
            self._set_status(row_index, STATUS_WAITING)
            self._set_progress(row_index, 0)
        self.overall.setValue(0)
        self.current_label.setText("准备开始…")

        worker = DownloadWorker(self.cfg, tasks, self)
        worker.log.connect(self._log)
        worker.task_started.connect(self._on_task_started)
        worker.task_kind.connect(self._on_task_kind)
        worker.task_progress.connect(self._on_task_progress)
        worker.task_finished.connect(self._on_task_finished)
        worker.all_finished.connect(self._on_all_finished)
        worker.finished.connect(self._on_worker_finished)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker

        self._set_running(True)
        worker.start()
        self._log(20, f"开始下载，共 {len(tasks)} 个任务（图片级日志已折叠，进度见队列进度条）")

    def stop_download(self) -> None:
        if self._worker is None:
            return
        self._worker.cancel()
        self.stop_btn.setEnabled(False)
        self.current_label.setText("正在停止…等待当前图片结束")
        self._log(30, "已发送停止信号")

    def _on_task_started(self, row: int) -> None:
        self._set_status(row, STATUS_RUNNING)
        if 0 <= row < len(self.rows):
            self.current_label.setText(f"JM{self.rows[row]['id']} · 准备下载…")
        self._update_overall()

    def _on_task_kind(self, row: int, kind: str, title: str) -> None:
        if not (0 <= row < len(self.rows)):
            return
        kind = "photo" if kind == "photo" else "album"
        self.rows[row]["kind"] = kind
        self.rows[row]["title"] = title or self.rows[row]["title"]
        kind_item = self.table.item(row, COL_KIND)
        if kind_item is not None:
            kind_item.setText(KIND_LABELS.get(kind, kind))
        title_item = self.table.item(row, COL_TITLE)
        if title_item is not None and title:
            title_item.setText(title)
            title_item.setToolTip(title)

    def _on_task_progress(self, row: int, percent: float, text: str) -> None:
        self._set_progress(row, percent)
        if 0 <= row < len(self.rows):
            self.current_label.setText(f"JM{self.rows[row]['id']} · {text}")
        self._update_overall()

    def _on_task_finished(self, row: int, ok: bool, message: str) -> None:
        if 0 <= row < len(self.rows):
            self.rows[row]["message"] = message
        if ok:
            self._set_status(row, STATUS_DONE)
            self._set_progress(row, 100)
            if 0 <= row < len(self.rows) and message and message != "已完成":
                item = self.table.item(row, COL_STATUS)
                if item is not None:
                    item.setText(message)
                    item.setToolTip(message)
                self._log(30, f"JM{self.rows[row]['id']}：{message}")
            else:
                self._log(20, f"JM{self.rows[row]['id'] if 0 <= row < len(self.rows) else ''} 下载完成")
        elif message == "已取消":
            self._set_status(row, STATUS_CANCELLED)
            self._log(30, f"JM{self.rows[row]['id'] if 0 <= row < len(self.rows) else ''} 已取消")
        else:
            self._set_status(row, STATUS_FAILED)
            if 0 <= row < len(self.rows):
                item = self.table.item(row, COL_STATUS)
                if item is not None:
                    item.setToolTip(message)
            self._log(40, f"JM{self.rows[row]['id'] if 0 <= row < len(self.rows) else ''} 下载失败：{message}")
        self._update_overall()

    def _on_all_finished(self, cancelled: bool) -> None:
        if cancelled:
            for row_index, row in enumerate(self.rows):
                if row["status"] in (STATUS_WAITING, STATUS_RUNNING):
                    self._set_status(row_index, STATUS_CANCELLED)

        done = sum(1 for row in self.rows if row["status"] == STATUS_DONE)
        failed = sum(1 for row in self.rows if row["status"] == STATUS_FAILED)
        cancelled_count = sum(1 for row in self.rows if row["status"] == STATUS_CANCELLED)

        self.current_label.setText("全部任务结束")
        self._update_overall()
        self._set_running(False)
        self._refresh_buttons()

        if cancelled:
            self._log(30, f"下载已停止：成功 {done}，失败 {failed}，取消 {cancelled_count}")
        else:
            level = 20 if failed == 0 else 40
            self._log(level, f"下载结束：成功 {done}，失败 {failed}")
            missing = [
                row
                for row in self.rows
                if row.get("message", "").startswith("已完成（缺")
            ]
            if missing:
                detail = "\n".join(
                    f"· JM{row['id']} {row.get('title', '')}：{row['message']}"
                    for row in missing
                )
                QMessageBox.information(
                    self,
                    "下载完成，但有缺话",
                    "以下本子下载完成，但存在缺话：\n\n"
                    + detail
                    + "\n\n具体缺哪几话见右侧日志；可用「预览 → 检查缺号」单独补下。",
                )
            if self.cfg.open_dir_after_done and done > 0:
                try:
                    open_path(self.cfg.download_dir)
                except Exception:
                    pass

    def _on_worker_finished(self) -> None:
        self._worker = None
        self._refresh_buttons()

    def is_running(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def shutdown(self) -> bool:
        if not self.is_running():
            self._stop_preview()
            return True
        reply = QMessageBox.question(
            self,
            "正在下载",
            "还有任务正在下载，确定要退出吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return False
        self._worker.cancel()
        self._worker.wait(8000)
        self._stop_preview()
        return True

    def _stop_preview(self) -> None:
        worker = self._preview
        if worker is None or not worker.isRunning():
            return
        worker.requestInterruption()
        if not worker.wait(3000):
            worker.terminate()
            worker.wait(1000)
