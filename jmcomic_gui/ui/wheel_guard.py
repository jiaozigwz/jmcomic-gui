"""滚轮防误操作：鼠标滚轮只在控件获得焦点时才改值，否则用来滚动页面。

Windows 上很常见的坑：鼠标划过「重试次数」这类数字框/下拉框时随手一滚，
值就被改掉了，而且没有任何提示。这里在应用级别拦一层：
没焦点时把滚轮事件转给外层滚动区域，设置页照常上下滚动。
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
        if obj.hasFocus():
            return False  # 已聚焦：用户明确在操作该控件，保留原有滚轮行为

        area = obj.parent()
        while area is not None and not isinstance(area, QAbstractScrollArea):
            area = area.parent()
        if area is not None:
            QApplication.sendEvent(area.viewport(), QWheelEvent(event))
        return True  # 无论如何都不让控件自己改值


def install_wheel_guard(app: QApplication) -> WheelGuard:
    guard = WheelGuard(app)
    app.installEventFilter(guard)
    return guard
