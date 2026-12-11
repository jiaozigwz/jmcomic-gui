"""搜索页：关键词搜索、结果列表、加入下载队列。"""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig
from ..constants import CATEGORIES, ORDERS, TIME_RANGES
from ..utils import join_tags, shorten
from ..worker import SearchWorker
from .theme import set_accent, set_flat


class SearchPage(QWidget):
    add_requested = Signal(object)  # list[(kind, id, title)]
    preview_requested = Signal(str, str)  # kind, id

    def __init__(self, cfg: AppConfig, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._worker: Optional[SearchWorker] = None
        self._page_count = 1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        group = QGroupBox("搜索本子")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("关键词：作者 / 作品 / 标签 / 车号，留空则按分类浏览")
        self.keyword.returnPressed.connect(lambda: self.search(1))
        row.addWidget(self.keyword, 1)

        self.category = QComboBox()
        for label, value in CATEGORIES:
            self.category.addItem(label, value)
        row.addWidget(self.category)

        self.order = QComboBox()
        for label, value in ORDERS:
            self.order.addItem(label, value)
        row.addWidget(self.order)

        self.time_range = QComboBox()
        for label, value in TIME_RANGES:
            self.time_range.addItem(label, value)
        row.addWidget(self.time_range)

        self.page_spin = QSpinBox()
        self.page_spin.setRange(1, 9999)
        row.addWidget(self.page_spin)

        self.search_btn = QPushButton("搜索")
        set_accent(self.search_btn)
        self.search_btn.clicked.connect(lambda: self.search(self.page_spin.value()))
        row.addWidget(self.search_btn)
        group_layout.addLayout(row)

        hint = QLabel("注：移动端 API 搜索仅支持关键词/排序；分类筛选需在设置中切换为「网页端 HTML」。")
        hint.setProperty("role", "muted")
        hint.setWordWrap(True)
        group_layout.addWidget(hint)
        layout.addWidget(group)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["车号", "标题", "标签"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.doubleClicked.connect(self._on_double_click)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(34)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.status = QLabel("输入关键词开始搜索")
        self.status.setProperty("role", "muted")
        bottom.addWidget(self.status)
        bottom.addStretch(1)

        self.prev_btn = QPushButton("上一页")
        set_flat(self.prev_btn)
        self.prev_btn.setEnabled(False)
        self.prev_btn.clicked.connect(lambda: self.search(max(1, self.page_spin.value() - 1)))
        bottom.addWidget(self.prev_btn)

        self.next_btn = QPushButton("下一页")
        set_flat(self.next_btn)
        self.next_btn.setEnabled(False)
        self.next_btn.clicked.connect(lambda: self.search(self.page_spin.value() + 1))
        bottom.addWidget(self.next_btn)

        self.preview_btn = QPushButton("预览选中")
        self.preview_btn.clicked.connect(self._preview_selected)
        bottom.addWidget(self.preview_btn)

        self.add_btn = QPushButton("加入队列")
        set_accent(self.add_btn)
        self.add_btn.clicked.connect(self._add_selected)
        bottom.addWidget(self.add_btn)
        layout.addLayout(bottom)

    # ------------------------------------------------------------------

    def set_status(self, message: str, error: bool = False) -> None:
        self.status.setText(message)
        self.status.setProperty("error", error)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def search(self, page: int = 1) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        page = max(1, int(page))
        self.page_spin.setValue(page)
        self.search_btn.setEnabled(False)
        self.search_btn.setText("搜索中…")
        self.set_status("正在搜索…")

        worker = SearchWorker(
            self.cfg,
            self.keyword.text().strip(),
            page,
            self.category.currentData(),
            self.order.currentData(),
            self.time_range.currentData(),
            self,
        )
        worker.ok.connect(self._on_results)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_finished)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_results(self, result: dict) -> None:
        items = result.get("items") or []
        self._page_count = int(result.get("page_count") or 1)
        page = int(result.get("page") or self.page_spin.value())
        total = int(result.get("total") or 0)

        self.table.setRowCount(0)
        for item in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            id_item = QTableWidgetItem(str(item.get("id", "")))
            id_item.setTextAlignment(Qt.AlignCenter)
            title_item = QTableWidgetItem(shorten(item.get("title", ""), 200))
            title_item.setToolTip(item.get("title", ""))
            tags_item = QTableWidgetItem(join_tags(item.get("tags") or [], 160))
            tags_item.setToolTip("、".join(item.get("tags") or []))
            self.table.setItem(row, 0, id_item)
            self.table.setItem(row, 1, title_item)
            self.table.setItem(row, 2, tags_item)

        self.set_status(f"第 {page}/{self._page_count} 页 · 本页 {len(items)} 条 · 共 {total} 条")
        self.prev_btn.setEnabled(page > 1)
        self.next_btn.setEnabled(page < self._page_count)

    def _on_failed(self, message: str) -> None:
        self.set_status(f"搜索失败：{message}", error=True)

    def _on_finished(self) -> None:
        self._worker = None
        self.search_btn.setEnabled(True)
        self.search_btn.setText("搜索")

    # ------------------------------------------------------------------

    def _selected_rows(self) -> List[int]:
        return sorted({index.row() for index in self.table.selectedIndexes()})

    def _row_info(self, row: int) -> dict:
        id_item = self.table.item(row, 0)
        title_item = self.table.item(row, 1)
        return {
            "id": id_item.text() if id_item else "",
            "title": title_item.text() if title_item else "",
        }

    def _preview_selected(self) -> None:
        rows = self._selected_rows()
        if not rows:
            self.set_status("请先选择一条搜索结果")
            return
        info = self._row_info(rows[0])
        self.preview_requested.emit("auto", info["id"])

    def _add_selected(self) -> None:
        rows = self._selected_rows()
        if not rows:
            self.set_status("请先选择搜索结果")
            return
        entries = [("auto", self._row_info(row)["id"], self._row_info(row)["title"]) for row in rows]
        self.add_requested.emit(entries)
        self.set_status(f"已加入 {len(entries)} 个任务")

    def _on_double_click(self, index) -> None:
        info = self._row_info(index.row())
        self.preview_requested.emit("auto", info["id"])

    def shutdown(self) -> None:
        worker = self._worker
        if worker is None or not worker.isRunning():
            return
        worker.requestInterruption()
        if not worker.wait(3000):
            worker.terminate()
            worker.wait(1000)
