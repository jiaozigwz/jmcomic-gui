"""本子/章节详情预览卡片。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from ..constants import KIND_LABELS
from ..utils import join_tags, shorten
from .theme import set_accent, set_flat

COVER_W, COVER_H = 148, 208


def _placeholder_cover() -> QPixmap:
    pixmap = QPixmap(COVER_W, COVER_H)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    gradient = QLinearGradient(0, 0, COVER_W, COVER_H)
    gradient.setColorAt(0, QColor("#2a1f3a"))
    gradient.setColorAt(1, QColor("#1a1f2e"))
    path = QPainterPath()
    path.addRoundedRect(0, 0, COVER_W, COVER_H, 10, 10)
    painter.fillPath(path, gradient)
    painter.setPen(QColor("#6b7280"))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "暂无封面")
    painter.end()
    return pixmap


def _rounded_cover(source: QPixmap) -> QPixmap:
    if source.isNull():
        return _placeholder_cover()
    scaled = source.scaled(
        COVER_W, COVER_H, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
    )
    x = max(0, (scaled.width() - COVER_W) // 2)
    y = max(0, (scaled.height() - COVER_H) // 2)
    cropped = scaled.copy(x, y, COVER_W, COVER_H)

    result = QPixmap(COVER_W, COVER_H)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, COVER_W, COVER_H, 10, 10)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return result


class PreviewCard(QWidget):
    add_requested = Signal(str, str)  # kind, id
    chapters_add_requested = Signal(list)  # [photo_id, ...]
    check_missing_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: Optional[dict] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("previewCard")
        outer.addWidget(card)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 14, 14, 14)
        card_layout.setSpacing(10)

        self.stack = QStackedLayout()
        card_layout.addLayout(self.stack, 1)

        # 空状态
        empty = QLabel("粘贴车号后点击「预览」\n在这里查看本子详情")
        empty.setAlignment(Qt.AlignCenter)
        empty.setProperty("role", "muted")
        self.stack.addWidget(empty)

        # 内容
        content = QWidget()
        self.stack.addWidget(content)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(14)
        self.cover = QLabel()
        self.cover.setFixedSize(COVER_W, COVER_H)
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setPixmap(_placeholder_cover())
        top.addWidget(self.cover, 0, Qt.AlignTop)

        info = QVBoxLayout()
        info.setSpacing(6)

        badges = QHBoxLayout()
        badges.setSpacing(6)
        self.kind_badge = QLabel("本子")
        self.kind_badge.setProperty("badgeKind", True)
        self.id_badge = QLabel("JM---")
        self.id_badge.setProperty("badge", True)
        badges.addWidget(self.kind_badge)
        badges.addWidget(self.id_badge)
        badges.addStretch(1)
        info.addLayout(badges)

        self.title = QLabel("标题")
        self.title.setProperty("role", "title")
        self.title.setWordWrap(True)
        self.title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        info.addWidget(self.title)

        self.chapter_label = QLabel()
        self.chapter_label.setProperty("role", "accent")
        self.chapter_label.setWordWrap(True)
        self.chapter_label.hide()
        info.addWidget(self.chapter_label)

        self.author = QLabel()
        self.author.setProperty("role", "muted")
        self.author.setWordWrap(True)
        info.addWidget(self.author)

        self.stats = QLabel()
        self.stats.setProperty("role", "muted")
        self.stats.setWordWrap(True)
        info.addWidget(self.stats)

        self.tags = QLabel()
        self.tags.setProperty("role", "muted")
        self.tags.setWordWrap(True)
        info.addWidget(self.tags)

        info.addStretch(1)
        top.addLayout(info, 1)
        content_layout.addLayout(top)

        self.chapters = QListWidget()
        self.chapters.setMaximumHeight(150)
        self.chapters.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        content_layout.addWidget(self.chapters)

        self.chapter_bar_widget = QWidget()
        chapter_bar = QHBoxLayout(self.chapter_bar_widget)
        chapter_bar.setContentsMargins(0, 0, 0, 0)
        chapter_bar.setSpacing(6)
        self.select_all_btn = QPushButton("全选")
        set_flat(self.select_all_btn)
        self.select_all_btn.clicked.connect(lambda: self._check_all(True))
        chapter_bar.addWidget(self.select_all_btn)

        self.select_none_btn = QPushButton("全不选")
        set_flat(self.select_none_btn)
        self.select_none_btn.clicked.connect(lambda: self._check_all(False))
        chapter_bar.addWidget(self.select_none_btn)

        self.missing_btn = QPushButton("检查缺号")
        set_flat(self.missing_btn)
        self.missing_btn.clicked.connect(self.check_missing_requested.emit)
        chapter_bar.addWidget(self.missing_btn)

        chapter_bar.addStretch(1)
        self.add_chapters_btn = QPushButton("下载选中章节")
        self.add_chapters_btn.clicked.connect(self._on_add_chapters)
        chapter_bar.addWidget(self.add_chapters_btn)
        content_layout.addWidget(self.chapter_bar_widget)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.add_btn = QPushButton("加入下载队列")
        set_accent(self.add_btn)
        self.add_btn.clicked.connect(self._on_add)
        bottom.addWidget(self.add_btn)
        content_layout.addLayout(bottom)
        content_layout.addStretch(1)

    # ------------------------------------------------------------------

    def set_loading(self, text: str = "正在获取详情…") -> None:
        self._data = None
        empty = self.stack.widget(0)
        empty.setText(text)
        empty.setProperty("error", False)
        empty.style().unpolish(empty)
        empty.style().polish(empty)
        self.stack.setCurrentIndex(0)

    def show_error(self, message: str) -> None:
        self._data = None
        empty = self.stack.widget(0)
        empty.setText(f"获取失败\n{message}")
        empty.setProperty("error", True)
        empty.style().unpolish(empty)
        empty.style().polish(empty)
        self.stack.setCurrentIndex(0)

    def clear(self) -> None:
        self.set_loading("粘贴车号后点击「预览」\n在这里查看本子详情")

    def current_data(self) -> Optional[dict]:
        return self._data

    def set_data(self, data: dict) -> None:
        self._data = data
        kind = data.get("kind", "album")
        self.kind_badge.setText("章节" if kind == "photo" else "本子")
        self.id_badge.setText(f"JM{data.get('id', '')}")
        self.title.setText(data.get("title") or "（无标题）")

        if kind == "photo":
            photo_title = data.get("photo_title") or ""
            self.chapter_label.setText(
                f"章节：{photo_title}（{data.get('photo_index', 1)}/{data.get('photo_count', 1)}）"
            )
            self.chapter_label.show()
        else:
            self.chapter_label.hide()

        authors = data.get("authors") or ([data["author"]] if data.get("author") else [])
        self.author.setText("作者：" + ("、".join(authors) if authors else "未知"))

        parts = []
        if kind == "album":
            parts.append(f"{data.get('chapter_count', 0)} 章")
        parts.append(f"{data.get('page_count', 0)} 页")
        if data.get("pub_date"):
            parts.append(f"发布 {data['pub_date']}")
        if data.get("views"):
            parts.append(f"观看 {data['views']}")
        if data.get("likes"):
            parts.append(f"点赞 {data['likes']}")
        if data.get("comment_count"):
            parts.append(f"评论 {data['comment_count']}")
        self.stats.setText(" · ".join(parts))

        tag_parts = []
        if data.get("tags"):
            tag_parts.append("标签：" + join_tags(data["tags"]))
        if data.get("works"):
            tag_parts.append("作品：" + join_tags(data["works"], 100))
        if data.get("actors"):
            tag_parts.append("人物：" + join_tags(data["actors"], 100))
        self.tags.setText("\n".join(tag_parts))
        self.tags.setVisible(bool(tag_parts))

        self.chapters.clear()
        chapter_list = data.get("chapters") or []
        for item in chapter_list[:500]:
            index = item.get("index") or ""
            text = f"{index}. {shorten(item.get('title', ''), 60)}  ({item.get('id', '')})"
            row = QListWidgetItem(text)
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            row.setCheckState(Qt.CheckState.Unchecked)
            row.setData(Qt.ItemDataRole.UserRole, str(item.get("id", "")))
            row.setData(Qt.ItemDataRole.UserRole + 1, item.get("index"))
            self.chapters.addItem(row)
        visible = bool(chapter_list) and kind == "album"
        self.chapters.setVisible(visible)
        self.chapter_bar_widget.setVisible(visible)

        cover_path = data.get("cover") or ""
        pixmap = QPixmap(cover_path) if cover_path else QPixmap()
        self.cover.setPixmap(_rounded_cover(pixmap))

        self.add_btn.setEnabled(True)
        label = "章节" if kind == "photo" else "本子"
        self.add_btn.setText(f"加入队列（{label} JM{data.get('id', '')}）")
        self.stack.setCurrentIndex(1)

    def _on_add(self) -> None:
        if not self._data:
            return
        self.add_requested.emit(self._data.get("kind", "album"), str(self._data.get("id", "")))

    # ------------------------------------------------- 章节多选下载

    def _check_all(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.chapters.count()):
            self.chapters.item(i).setCheckState(state)

    def selected_chapter_ids(self) -> list:
        ids = []
        for i in range(self.chapters.count()):
            item = self.chapters.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                ids.append(str(item.data(Qt.ItemDataRole.UserRole)))
        return ids

    def _on_add_chapters(self) -> None:
        ids = self.selected_chapter_ids()
        if ids:
            self.chapters_add_requested.emit(ids)

    def check_chapter(self, chapter_id: str) -> bool:
        for i in range(self.chapters.count()):
            item = self.chapters.item(i)
            if str(item.data(Qt.ItemDataRole.UserRole)) == str(chapter_id):
                item.setCheckState(Qt.CheckState.Checked)
                return True
        return False

    def chapter_ids(self) -> dict:
        """返回 {章节序号: 章节 id}，用于缺号比对。"""
        result = {}
        for i in range(self.chapters.count()):
            item = self.chapters.item(i)
            index = item.data(Qt.ItemDataRole.UserRole + 1)
            if index is not None:
                result[int(index)] = str(item.data(Qt.ItemDataRole.UserRole))
        return result

    def chapter_entries(self) -> list:
        """返回 [{id, index, title}]，供缺号比对。"""
        data = self._data or {}
        chapters = data.get("chapters") or []
        return [
            {
                "id": str(item.get("id", "")),
                "index": int(item.get("index") or 0),
                "title": str(item.get("title", "")),
            }
            for item in chapters
        ]

    def check_by_ids(self, ids) -> int:
        wanted = {str(i) for i in ids}
        checked = 0
        for i in range(self.chapters.count()):
            item = self.chapters.item(i)
            if str(item.data(Qt.ItemDataRole.UserRole)) in wanted:
                item.setCheckState(Qt.CheckState.Checked)
                checked += 1
        return checked
