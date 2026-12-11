"""单元测试：整理对话框里手动改「整理后」的名字。"""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from jmcomic_gui.config import AppConfig  # noqa: E402
from jmcomic_gui.organize import AlbumInfo  # noqa: E402
from jmcomic_gui.ui.organize_dialog import OrganizeDialog  # noqa: E402

APP = QApplication.instance() or QApplication([])


class OrganizeDialogTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        chapter = self.root / "秘密教学 10"
        chapter.mkdir()
        (chapter / "00001.jpg").write_bytes(b"x")
        self.dialog = OrganizeDialog(AppConfig(download_dir=str(self.root)))
        self.dialog._build(
            str(self.root),
            "1114751",
            "秘密教学",
            AlbumInfo("1114751", "秘密教学", [(10, "秘密教学 10")]),
        )

    def tearDown(self):
        self.dialog.close()
        self._tmp.cleanup()

    def _chapter_row(self) -> int:
        for row, item in enumerate(self.dialog.plan.items):
            if item.kind == "chapter":
                return row
        self.fail("没有找到可重命名的章节")

    def test_edit_target_name(self):
        row = self._chapter_row()
        cell = self.dialog.table.item(row, 2)
        cell.setText("秘密教学 特别篇")
        APP.processEvents()

        item = self.dialog.plan.items[row]
        self.assertEqual(Path(item.dst).name, "秘密教学 特别篇")
        self.assertEqual(item.reason, "手动指定")
        self.assertEqual(self.dialog.table.item(row, 2).text(), "秘密教学 特别篇")

    def test_illegal_name_is_sanitized(self):
        row = self._chapter_row()
        self.dialog.table.item(row, 2).setText("秘密教学/10:特别")
        APP.processEvents()
        item = self.dialog.plan.items[row]
        self.assertEqual(Path(item.dst).name, "秘密教学 10 特别")


if __name__ == "__main__":
    unittest.main()
