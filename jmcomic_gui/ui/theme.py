"""深色主题与通用控件样式。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPalette, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton

ACCENT = "#e5487a"
ACCENT_HOVER = "#f05d8b"
BG = "#12141c"
PANEL = "#171a24"
CARD = "#1b1f2b"
BORDER = "#262b3c"
TEXT = "#e7e9f3"
MUTED = "#9aa3b8"

STYLESHEET = """
QWidget {
    color: #e7e9f3;
    font-size: 13px;
}
QMainWindow, QDialog {
    background: #12141c;
}
QMenuBar {
    background: #12141c;
    color: #c3c9db;
    border-bottom: 1px solid #1f2433;
}
QMenuBar::item { padding: 5px 10px; background: transparent; border-radius: 5px; }
QMenuBar::item:selected { background: #232839; }
QMenu {
    background: #1b1f2b;
    border: 1px solid #2b3145;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item { padding: 6px 26px 6px 12px; border-radius: 5px; }
QMenu::item:selected { background: #2a3042; }

QTabWidget::pane {
    border: 1px solid #262b3c;
    border-radius: 12px;
    background: #171a24;
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    color: #9aa3b8;
    padding: 9px 22px;
    margin-right: 4px;
    border-radius: 8px;
    font-weight: 600;
}
QTabBar::tab:selected { background: #232839; color: #ffffff; }
QTabBar::tab:hover { color: #ffffff; background: #1e2331; }
QTabBar::tab:disabled { color: #4d5466; }

QGroupBox {
    border: 1px solid #262b3c;
    border-radius: 10px;
    margin-top: 16px;
    padding: 14px 12px 12px 12px;
    background: #171a24;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #b9c0d4;
}

QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background: #10121a;
    border: 1px solid #2b3145;
    border-radius: 7px;
    padding: 6px 9px;
    selection-background-color: #e5487a;
    selection-color: #ffffff;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #e5487a;
}
QLineEdit:disabled, QPlainTextEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    color: #5c6478;
    background: #151821;
}
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background: #1b1f2b;
    border: 1px solid #2b3145;
    selection-background-color: #2b3145;
    outline: none;
}
QSpinBox::up-button, QSpinBox::down-button { width: 16px; border: none; background: transparent; }

QPushButton {
    background: #232839;
    border: 1px solid #2f3548;
    border-radius: 7px;
    padding: 6px 15px;
    font-weight: 600;
}
QPushButton:hover { background: #2a3042; }
QPushButton:pressed { background: #1e2331; }
QPushButton:disabled { color: #5c6478; background: #1b1f2a; border-color: #232839; }
QPushButton[accent="true"] {
    background: #e5487a;
    border-color: #e5487a;
    color: #ffffff;
}
QPushButton[accent="true"]:hover { background: #f05d8b; border-color: #f05d8b; }
QPushButton[accent="true"]:disabled { background: #5a2a3c; border-color: #5a2a3c; color: #b58b9a; }
QPushButton[danger="true"] { color: #ff8098; border-color: #7a2a3d; background: transparent; }
QPushButton[danger="true"]:hover { background: #341a22; }
QPushButton[danger="true"]:disabled { color: #5c6478; border-color: #232839; background: transparent; }
QPushButton[flat="true"] { background: transparent; border-color: transparent; color: #9aa3b8; }
QPushButton[flat="true"]:hover { background: #232839; color: #ffffff; }

QTableWidget {
    background: #10121a;
    border: 1px solid #262b3c;
    border-radius: 8px;
    gridline-color: #202536;
    alternate-background-color: #131621;
    selection-background-color: #33244a;
    selection-color: #ffffff;
}
QTableWidget::item { padding: 4px 6px; }
QHeaderView::section {
    background: #1b1f2b;
    color: #9aa3b8;
    border: none;
    border-bottom: 1px solid #262b3c;
    padding: 7px 8px;
    font-weight: 600;
}
QTableCornerButton::section { background: #1b1f2b; border: none; }

QListWidget {
    background: #10121a;
    border: 1px solid #262b3c;
    border-radius: 8px;
    outline: none;
}
QListWidget::item { padding: 4px 6px; border-radius: 5px; }
QListWidget::item:selected { background: #33244a; }
QListWidget::item:hover { background: #1e2331; }

QProgressBar {
    background: #10121a;
    border: 1px solid #262b3c;
    border-radius: 6px;
    text-align: center;
    color: #dfe3f0;
    height: 13px;
    font-size: 11px;
}
QProgressBar::chunk { background: #e5487a; border-radius: 5px; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #3a4158;
    background: #10121a;
}
QCheckBox::indicator:checked { background: #e5487a; border-color: #e5487a; }
QCheckBox::indicator:disabled { border-color: #2b3145; }

QRadioButton { spacing: 8px; }
QRadioButton::indicator { width: 15px; height: 15px; }

QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #343b52; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #414a66; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #343b52; border-radius: 4px; min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QSplitter::handle { background: transparent; }
QSplitter::handle:horizontal { width: 8px; }
QSplitter::handle:vertical { height: 8px; }

QLabel[role="title"] { font-size: 17px; font-weight: 700; color: #ffffff; }
QLabel[role="subtitle"] { font-size: 12px; color: #9aa3b8; }
QLabel[role="muted"] { color: #9aa3b8; }
QLabel[role="accent"] { color: #ff9bb8; }
QLabel[badge="true"] {
    background: #2a1f33;
    color: #ff9bb8;
    border-radius: 6px;
    padding: 2px 9px;
    font-weight: 600;
}
QLabel[badgeKind="true"] {
    background: #271f3f;
    color: #c4b5fd;
    border-radius: 6px;
    padding: 2px 9px;
    font-weight: 600;
}
QLabel[error="true"] { color: #f87171; }
QLabel[ok="true"] { color: #4ade80; }
QLabel[warn="true"] { color: #fbbf24; }

QFrame#previewCard {
    background: #171a24;
    border: 1px solid #262b3c;
    border-radius: 12px;
}
QFrame#coverFrame {
    background: #0f1118;
    border: 1px solid #2b3145;
    border-radius: 10px;
}
QPlainTextEdit#logOutput {
    background: #0d0f16;
    border: 1px solid #232838;
    border-radius: 8px;
    padding: 8px;
}
QStatusBar { background: #12141c; color: #7d869c; border-top: 1px solid #1f2433; }
QToolTip {
    background: #1b1f2b;
    color: #e7e9f3;
    border: 1px solid #2b3145;
    padding: 4px 6px;
}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(BG))
    palette.setColor(QPalette.WindowText, QColor(TEXT))
    palette.setColor(QPalette.Base, QColor("#10121a"))
    palette.setColor(QPalette.AlternateBase, QColor(PANEL))
    palette.setColor(QPalette.Text, QColor(TEXT))
    palette.setColor(QPalette.Button, QColor("#232839"))
    palette.setColor(QPalette.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.BrightText, QColor("#ffffff"))
    palette.setColor(QPalette.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ToolTipBase, QColor(CARD))
    palette.setColor(QPalette.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.PlaceholderText, QColor("#5c6478"))
    palette.setColor(QPalette.Link, QColor("#ff9bb8"))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor("#5c6478"))
    app.setPalette(palette)

    font = QFont("Microsoft YaHei UI", 9)
    if not font.exactMatch():
        font = QFont("Microsoft YaHei", 9)
    app.setFont(font)
    app.setStyleSheet(STYLESHEET)


def set_accent(button: QPushButton) -> None:
    button.setProperty("accent", True)


def set_danger(button: QPushButton) -> None:
    button.setProperty("danger", True)


def set_flat(button: QPushButton) -> None:
    button.setProperty("flat", True)


def make_icon() -> QIcon:
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    gradient = QLinearGradient(0, 0, 256, 256)
    gradient.setColorAt(0.0, QColor("#e5487a"))
    gradient.setColorAt(1.0, QColor("#7c5cff"))
    painter.setPen(Qt.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(10, 10, 236, 236, 58, 58)
    painter.setPen(QColor("#ffffff"))
    font = QFont("Arial Black")
    font.setPixelSize(104)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "JM")
    painter.end()
    return QIcon(pixmap)
