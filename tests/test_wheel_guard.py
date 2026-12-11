"""单元测试：滚轮不误改下拉框/数字框（且仍能滚页面）。"""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QComboBox,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from jmcomic_gui.ui.wheel_guard import install_wheel_guard  # noqa: E402

APP = QApplication.instance() or QApplication([])


def wheel(widget, delta=-120):
    pos = QPointF(widget.rect().center())
    event = QWheelEvent(
        pos,
        widget.mapToGlobal(widget.rect().center()).toPointF(),
        QPoint(0, 0),
        QPoint(0, delta),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(widget, event)


class WheelGuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guard = install_wheel_guard(APP)

    def _page_with_spin(self):
        scroll = QScrollArea()
        scroll.resize(300, 120)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(10)
        spin = QSpinBox()
        spin.setRange(0, 30)
        spin.setValue(5)
        layout.addWidget(spin)
        for _ in range(20):
            layout.addWidget(QWidget())
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.show()
        content.show()
        APP.processEvents()
        return scroll, spin

    def test_wheel_does_not_change_unfocused_spinbox(self):
        scroll, spin = self._page_with_spin()
        scroll.setFocus()
        before = spin.value()
        wheel(spin, -120)
        self.assertEqual(spin.value(), before)

    def test_wheel_still_scrolls_page(self):
        scroll, spin = self._page_with_spin()
        scroll.setFocus()
        bar = scroll.verticalScrollBar()
        self.assertEqual(bar.value(), bar.minimum())
        wheel(spin, -120)
        self.assertGreater(bar.value(), bar.minimum())

    def test_wheel_does_not_change_focused_spinbox(self):
        scroll, spin = self._page_with_spin()
        spin.setFocus()
        before = spin.value()
        wheel(spin, -120)
        # 聚焦后也不允许滚轮改值，避免误操作
        self.assertEqual(spin.value(), before)

    def test_keyboard_still_changes_value(self):
        scroll, spin = self._page_with_spin()
        spin.setFocus()
        before = spin.value()
        spin.stepUp()  # 键盘/点击箭头仍可正常改值
        self.assertNotEqual(spin.value(), before)


    def test_wheel_does_not_change_combo(self):
        scroll = QScrollArea()
        scroll.resize(300, 120)
        content = QWidget()
        layout = QVBoxLayout(content)
        combo = QComboBox()
        combo.addItems(["全部", "同人", "单本", "韩漫"])
        combo.setCurrentIndex(1)
        layout.addWidget(combo)
        for _ in range(20):
            layout.addWidget(QWidget())
        scroll.setWidget(content)
        scroll.setWidgetResizable(True)
        scroll.show()
        content.show()
        APP.processEvents()

        combo.setFocus()
        before = combo.currentIndex()
        wheel(combo, -120)
        self.assertEqual(combo.currentIndex(), before)


if __name__ == "__main__":
    unittest.main()
