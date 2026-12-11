"""单元测试：预览卡的章节多选与缺号勾选。"""

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from jmcomic_gui.ui.preview_card import PreviewCard  # noqa: E402

APP = QApplication.instance() or QApplication([])

DATA = {
    "kind": "album",
    "id": "1114751",
    "title": "秘密教学 / 秘密の授业",
    "chapters": [
        {"id": "101", "index": 1, "title": "秘密教学"},
        {"id": "102", "index": 2, "title": "4-6"},
        {"id": "103", "index": 3, "title": "秘密教学 10"},
    ],
}


class PreviewCardTest(unittest.TestCase):
    def setUp(self):
        self.card = PreviewCard()
        self.card.set_data(dict(DATA))

    def tearDown(self):
        self.card.deleteLater()

    def test_chapters_are_checkable(self):
        self.assertEqual(self.card.chapters.count(), 3)
        self.assertEqual(self.card.selected_chapter_ids(), [])

        self.card._check_all(True)
        self.assertEqual(self.card.selected_chapter_ids(), ["101", "102", "103"])

        self.card._check_all(False)
        self.assertEqual(self.card.selected_chapter_ids(), [])

    def test_check_by_ids(self):
        checked = self.card.check_by_ids(["102", "103", "999"])
        self.assertEqual(checked, 2)
        self.assertEqual(self.card.selected_chapter_ids(), ["102", "103"])

    def test_chapter_entries(self):
        entries = self.card.chapter_entries()
        self.assertEqual(entries[1]["id"], "102")
        self.assertEqual(entries[1]["index"], 2)
        self.assertEqual(entries[1]["title"], "4-6")


class FindAlbumFolderTest(unittest.TestCase):
    def test_traditional_and_simplified_match(self):
        from jmcomic_gui.ui.download_page import DownloadPage

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "秘密教學").mkdir()
            from jmcomic_gui.config import AppConfig

            page = DownloadPage(AppConfig(download_dir=tmp))

            found = page._find_album_folder("秘密教学 / 秘密の授业")
            self.assertIsNotNone(found)
            self.assertEqual(found.name, "秘密教學")
            page.deleteLater()

    def test_id_suffix_match(self):
        from jmcomic_gui.ui.download_page import DownloadPage
        from jmcomic_gui.config import AppConfig

        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "秘密教学-1114751").mkdir()
            page = DownloadPage(AppConfig(download_dir=tmp))
            found = page._find_album_folder("秘密教学 / 秘密の授业")
            self.assertIsNotNone(found)
            self.assertEqual(found.name, "秘密教学-1114751")
            page.deleteLater()


if __name__ == "__main__":
    unittest.main()
