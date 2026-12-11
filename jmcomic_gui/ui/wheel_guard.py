"""滚轮防误操作：下拉框/数字框/滑块一律不响应滚轮，滚轮只用来滚页面。

Windows 上很常见的坑：鼠标划过「重试次数」这类数字框/下拉框时随手一滚，
值就被改掉了，而且没有任何提示。这里在应用级别拦一层：
无论控件有没有焦点，滚轮都转给外层滚动区域，设置页照常上下滚动。
（想改值请用鼠标点开下拉、或用键盘上下键/直接输入。）
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QAbstractScrollArea,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QSlider,
)

VALUE_WIDGETS = (QComboBox, QAbstractSpinBox, QSlider)


class WheelGuard(QObject):
    """安装在 QApplication 上的事件过滤器。"""

    def eventFilter(self, obj, event) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.Wheel or not isinstance(obj, VALUE_WIDGETS):
            return False

        area = obj.parent()
        while area is not None and not isinstance(area, QAbstractScrollArea):
            area = area.parent()
        if area is not None:
            QApplication.sendEvent(area.viewport(), QWheelEvent(event))
        return True  # 任何情况下都不让控件自己改值


def install_wheel_guard(app: QApplication) -> WheelGuard:
    guard = WheelGuard(app)
    app.installEventFilter(guard)
    return guard
