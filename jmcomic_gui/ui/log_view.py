"""日志面板。"""

from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QTime
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .theme import set_flat


class LogView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("运行日志")
        title.setProperty("role", "subtitle")
        header.addWidget(title)
        header.addStretch(1)

        self.auto_scroll = QCheckBox("自动滚动")
        self.auto_scroll.setChecked(True)
        header.addWidget(self.auto_scroll)

        clear_btn = QPushButton("清空")
        clear_btn.setProperty("flat", True)
        clear_btn.clicked.connect(self.clear)
        header.addWidget(clear_btn)

        save_btn = QPushButton("保存")
        save_btn.setProperty("flat", True)
        save_btn.clicked.connect(self.save)
        header.addWidget(save_btn)
        layout.addLayout(header)

        self.output = QPlainTextEdit()
        self.output.setObjectName("logOutput")
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(6000)
        self.output.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        font = QFont("Consolas")
        font.setStyleHint(QFont.Monospace)
        font.setPointSize(9)
        self.output.setFont(font)
        layout.addWidget(self.output, 1)

    def append(self, level: int, text: str) -> None:
        ts = QTime.currentTime().toString("HH:mm:ss")
        if level >= 40:
            color = "#f87171"
        elif level >= 30:
            color = "#fbbf24"
        elif level <= 10:
            color = "#6b7280"
        else:
            color = "#c9cfe0"
        safe = html.escape(str(text)).replace("\n", "<br/>")
        self.output.appendHtml(
            f'<span style="color:#5f6779;">[{ts}]</span> '
            f'<span style="color:{color};">{safe}</span>'
        )
        if self.auto_scroll.isChecked():
            bar = self.output.verticalScrollBar()
            bar.setValue(bar.maximum())

    def clear(self) -> None:
        self.output.clear()

    def save(self) -> None:
        default = f"jmcomic-log-{datetime.now():%Y%m%d-%H%M%S}.txt"
        path, _ = QFileDialog.getSaveFileName(self, "保存日志", str(Path.home() / default), "文本文件 (*.txt);;所有文件 (*)")
        if not path:
            return
        Path(path).write_text(self.output.toPlainText(), encoding="utf-8")
        self.append(20, f"日志已保存到 {path}")
