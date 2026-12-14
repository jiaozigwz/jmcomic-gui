"""单元测试：空目录清理与章节目录顺序修复。"""

import os
import tempfile
import unittest

from pathlib import Path

from jmcomic import JmDownloader

from jmcomic_gui.utils import list_empty_dirs, remove_empty_dirs
from jmcomic_gui.config import AppConfig, install_album_dir_advice
from jmcomic_gui.worker import DownloadWorker, GuiDownloader


class EmptyDirTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def _mkdir(self, *parts):
        path = os.path.join(self.root, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def test_list_finds_only_really_empty_dirs(self):
        self._mkdir("empty")
        self._mkdir("outer", "inner_empty")
        with open(os.path.join(self._mkdir("full"), "00001.webp"), "wb") as fp:
            fp.write(b"x")
        with open(os.path.join(self._mkdir("hidden"), ".keep"), "wb") as fp:
            fp.write(b"x")

        found = {os.path.relpath(p, self.root) for p in list_empty_dirs(self.root)}
        self.assertEqual(found, {"empty", os.path.join("outer", "inner_empty")})

    def test_remove_reports_only_deleted(self):
        self._mkdir("empty")
        self._mkdir("outer", "inner_empty")
        keep = self._mkdir("full")
        with open(os.path.join(keep, "00001.webp"), "wb") as fp:
            fp.write(b"x")

        removed = remove_empty_dirs(self.root)
        # 内层删空后外层也变空，一并删除
        self.assertEqual(len(removed), 3)
        self.assertTrue(os.path.isdir(keep))
        self.assertEqual(os.listdir(self.root), ["full"])

    def test_missing_root_is_noop(self):
        missing = os.path.join(self.root, "nope")
        self.assertEqual(list_empty_dirs(missing), [])
        self.assertEqual(remove_empty_dirs(missing), [])


class PhotoDirOrderTest(unittest.TestCase):
    """上游先建目录再补详情，这里必须先 check_photo 再交给上游。"""

    def test_check_photo_runs_before_super(self):
        order = []

        class SimplePhoto:
            name = "11"

        class FakeClient:
            def check_photo(self, photo):
                order.append("check_photo")
                photo.name = "秘密教學 11"

        downloader = object.__new__(GuiDownloader)
        downloader.client = FakeClient()

        original = JmDownloader.download_by_photo_detail
        JmDownloader.download_by_photo_detail = lambda self, photo: order.append(
            ("super", photo.name)
        )
        try:
            downloader.download_by_photo_detail(SimplePhoto())
        finally:
            JmDownloader.download_by_photo_detail = original

        self.assertEqual(order[0], "check_photo")
        self.assertEqual(order[1], ("super", "秘密教學 11"))

    def test_super_still_handles_failed_check(self):
        order = []

        class FakeClient:
            def check_photo(self, photo):
                raise ValueError("章节详情接口挂了")

        downloader = object.__new__(GuiDownloader)
        downloader.client = FakeClient()

        original = JmDownloader.download_by_photo_detail
        JmDownloader.download_by_photo_detail = lambda self, photo: order.append("super")
        try:
            downloader.download_by_photo_detail(object())
        finally:
            JmDownloader.download_by_photo_detail = original

        # 详情失败不能让整本中断，仍要交给上游按原逻辑记录失败
        self.assertEqual(order, ["super"])


class PhotoNameFixTest(unittest.TestCase):
    """章节详情标题退化成漫画名时，必须补上序号，避免所有章节写进同一目录。"""

    class FakeAlbum:
        id = "1114751"
        name = "秘密教學 / 秘密の授業"

        def __iter__(self):
            return iter(
                [
                    type("P", (), {"id": "317333", "name": "113"})(),
                    type("P", (), {"id": "331441", "name": "121"})(),
                ]
            )

    class FakePhoto:
        def __init__(self, pid, name, index=113):
            self.id = pid
            self.name = name
            self.index = index
            self.from_album = PhotoNameFixTest.FakeAlbum()

    def setUp(self):
        install_album_dir_advice("")

    def test_degenerate_name_gets_position(self):
        photo = self.FakePhoto("317333", "秘密教學", 113)
        GuiDownloader._fix_photo_name(photo)
        self.assertEqual(photo.name, "秘密教学 1")

    def test_normal_name_is_kept(self):
        photo = self.FakePhoto("331441", "秘密教學 121", 121)
        GuiDownloader._fix_photo_name(photo)
        # 统一改成「漫画名 列表位置」，不再保留详情里的装饰性标题
        self.assertEqual(photo.name, "秘密教学 2")

    def test_listing_number_does_not_override_position(self):
        # 《复仇母女丼》：标题数字 134、photo.index 137，但它在列表里排第 3 位
        class Album:
            id = "1216038"
            name = "復仇母女丼"

            def __iter__(self):
                return iter(
                    [
                        type("P", (), {"id": "a", "name": "117"})(),
                        type("P", (), {"id": "b", "name": "休刊公告"})(),
                        type("P", (), {"id": "1252494", "name": "134"})(),
                    ]
                )

        class Photo:
            id = "1252494"
            index = 137
            name = "複仇母女丼第131話 可蕎的贖罪之路"
            from_album = Album()

        photo = Photo()
        GuiDownloader._fix_photo_name(photo)
        self.assertEqual(photo.name, "复仇母女丼 3")

    def test_non_numeric_listing_uses_position(self):
        class Album:
            id = "1216038"
            name = "復仇母女丼"

            def __iter__(self):
                return iter(
                    [
                        type("P", (), {"id": "1199330", "name": "第109话 - 下班后的电影约会"})(),
                    ]
                )

        class Photo:
            id = "1199330"
            index = 110
            name = "第109话 - 下班后的电影约会"
            from_album = Album()

        photo = Photo()
        GuiDownloader._fix_photo_name(photo)
        self.assertEqual(photo.name, "复仇母女丼 1")

    def test_no_album_is_noop(self):
        photo = self.FakePhoto("x", "秘密教學")
        photo.from_album = None
        GuiDownloader._fix_photo_name(photo)
        self.assertEqual(photo.name, "秘密教學")


class AlbumMissingTest(unittest.TestCase):
    """整本下完后应能报出缺了哪几话。"""

    class Photo:
        def __init__(self, pid, index, name):
            self.id = pid
            self.index = index
            self.name = name

    class Album:
        save_path = ""

        def __init__(self, path, photos):
            self.save_path = path
            self._photos = photos

        def __iter__(self):
            return iter(self._photos)

    def test_reports_missing_numbers(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            for name in ("秘密教学 1", "秘密教学 4-6", "秘密教学 7-9"):
                (Path(tmp) / name).mkdir()
            album = self.Album(
                tmp,
                [
                    self.Photo("a", 1, "秘密教学 1"),
                    self.Photo("b", 2, "4-6"),
                    self.Photo("c", 3, "7-9"),
                    self.Photo("d", 4, "秘密教学 10"),
                ],
            )
            self.assertEqual(DownloadWorker._missing_chapter_numbers(album), [10])

    def test_complete_album_returns_empty(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "秘密教学 10").mkdir()
            album = self.Album(tmp, [self.Photo("a", 1, "秘密教学 10")])
            self.assertEqual(DownloadWorker._missing_chapter_numbers(album), [])


if __name__ == "__main__":
    unittest.main()
