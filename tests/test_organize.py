"""单元测试：下载目录整理（扫描 / 执行 / 撤销）。"""

import tempfile
import unittest
from pathlib import Path

from jmcomic_gui.organize import (
    AlbumInfo,
    apply_plan,
    build_plan,
    chapter_folder_name,
    clean_chapter_title,
    first_number,
    guess_album_id,
    missing_chapters,
    safe_name,
    set_item_target,
    undo_log,
)


def make_chapter(root: Path, name: str, count: int = 2) -> Path:
    path = root / name
    path.mkdir(parents=True)
    for i in range(1, count + 1):
        (path / f"{i:05d}.jpg").write_bytes(b"x")
    return path


class TextTest(unittest.TestCase):
    def test_safe_name(self):
        self.assertEqual(safe_name('a/b:c*d?"e"<f>|g'), "a b c d e f g")
        self.assertEqual(safe_name("  空白   "), "空白")
        self.assertEqual(safe_name("a" * 200), "a" * 80)
        self.assertEqual(safe_name(""), "未命名")

    def test_first_number(self):
        self.assertEqual(first_number("秘密教学 11"), 11)
        self.assertEqual(first_number("第100話 - 爭風吃醋"), 100)
        self.assertEqual(first_number("106 - 老婆，我們來玩69"), 106)
        self.assertIsNone(first_number("休刊公告"))
        self.assertEqual(first_number("0005"), 5)

    def test_guess_album_id(self):
        self.assertEqual(guess_album_id("[JM1114751]秘密教學.pdf"), "1114751")
        self.assertEqual(guess_album_id("JM350234 标题"), "350234")
        self.assertIsNone(guess_album_id("秘密教学 11"))

    def test_clean_chapter_title(self):
        self.assertEqual(clean_chapter_title("秘密教学 11", 11), "秘密教学 11")
        # 「第N話」与序号重复，去掉
        self.assertEqual(
            clean_chapter_title("秘密教學_第100話_-_爭風吃醋", 100), "秘密教學 爭風吃醋"
        )
        # 纯数字目录补成「第N话」
        self.assertEqual(clean_chapter_title("10", 10), "第10话")
        self.assertEqual(clean_chapter_title("007", 7), "第7话")
        # 标题里带括号/数字正常保留
        self.assertEqual(
            clean_chapter_title("106 - 老婆，我們來玩69", 106), "106 老婆，我們來玩69"
        )

    def test_chapter_folder_name(self):
        # 有本子标题：统一成「本子标题 + 序号」
        self.assertEqual(chapter_folder_name("秘密教学", 11, "乱七八糟的名字"), "秘密教学 11")
        # 合章目录保留区间
        self.assertEqual(chapter_folder_name("秘密教学", 4, "秘密教学 4-6"), "秘密教学 4-6")
        self.assertEqual(chapter_folder_name("秘密教学", 7, "秘密教學_7-9"), "秘密教学 7-9")
        # 没有本子标题：退回清洗后的原名
        self.assertEqual(
            chapter_folder_name("", 11, "秘密教學_第11話 - 某标题"), "秘密教學 某标题"
        )


class PlanTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.album = AlbumInfo(
            "1114751",
            "秘密教学",
            [(1, "秘密教学"), (11, "秘密教学 11"), (100, "第100話 - 爭風吃醋")],
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_plan_renames_chapters_and_moves_archives(self):
        make_chapter(self.root, "秘密教学 11", 2)
        make_chapter(self.root, "秘密教學_第100話_-_爭風吃醋", 1)
        (self.root / "[JM1114751]秘密教學 _ 秘密の授業.pdf").write_bytes(b"pdf")

        plan = build_plan(str(self.root), album=self.album)

        album_dir = self.root / "秘密教学-1114751"
        chapter_targets = {Path(i.dst).name for i in plan.todo if i.kind == "chapter"}
        self.assertEqual(
            chapter_targets,
            {"秘密教学 11", "秘密教学 100"},
        )
        file_targets = [Path(i.dst) for i in plan.todo if i.kind == "file"]
        self.assertEqual(len(file_targets), 1)
        self.assertEqual(file_targets[0].parent, album_dir)

        done, log = apply_plan(plan)
        self.assertEqual(done, 3)
        self.assertTrue((album_dir / "秘密教学 11" / "00001.jpg").exists())
        self.assertTrue((album_dir / "[JM1114751]秘密教學 _ 秘密の授業.pdf").exists())

        restored, errors = undo_log(log)
        self.assertEqual(errors, [])
        self.assertEqual(restored, 3)
        self.assertTrue((self.root / "秘密教学 11" / "00001.jpg").exists())
        self.assertFalse(album_dir.exists())

    def test_empty_dir_is_only_reported(self):
        make_chapter(self.root, "秘密教学 11")
        (self.root / "107").mkdir()
        plan = build_plan(str(self.root), album=self.album)
        self.assertEqual([i.kind for i in plan.items].count("skip"), 1)
        self.assertEqual([i.kind for i in plan.items].count("chapter"), 1)

    def test_duplicate_number_keeps_one(self):
        make_chapter(self.root, "秘密教学 11")
        make_chapter(self.root, "秘密教学11 复本")
        plan = build_plan(str(self.root), album=self.album)
        kinds = [i.kind for i in plan.items]
        # 序号有歧义时两个都不动，交给人工确认
        self.assertEqual(kinds.count("chapter"), 0)
        self.assertEqual(kinds.count("skip"), 2)

    def test_existing_album_dir_is_normalized_in_place(self):
        album_dir = self.root / "秘密教学-1114751"
        make_chapter(album_dir, "秘密教学 11")
        (self.root / "[JM1114751]秘密教学.pdf").write_bytes(b"pdf")

        plan = build_plan(str(self.root), album=self.album)
        chapter = [i for i in plan.items if i.kind in ("chapter", "keep")]
        self.assertEqual(len(chapter), 1)
        self.assertEqual(Path(chapter[0].dst), album_dir / "秘密教学 11")
        file_item = [i for i in plan.items if i.kind == "file"]
        self.assertEqual(len(file_item), 1)

    def test_without_album_uses_numbers_only(self):
        make_chapter(self.root, "10")
        make_chapter(self.root, "休刊公告", 1)
        plan = build_plan(str(self.root), album_id="1114751")
        kinds = [i.kind for i in plan.items]
        self.assertEqual(kinds.count("chapter"), 1)
        self.assertEqual(kinds.count("skip"), 1)
        self.assertTrue(plan.notes)

    def test_chapter_named_like_album_is_nested(self):
        # 第 1 话目录叫「秘密教学」，本子目录叫「秘密教学-1114751」
        make_chapter(self.root, "秘密教学", 3)
        make_chapter(self.root, "秘密教学 10", 2)

        plan = build_plan(str(self.root), album=self.album)
        targets = {Path(i.src).name: Path(i.dst) for i in plan.todo if i.kind == "chapter"}
        album_dir = self.root / "秘密教学-1114751"
        self.assertEqual(targets["秘密教学"], album_dir / "秘密教学 1")
        self.assertEqual(targets["秘密教学 10"], album_dir / "秘密教学 10")

        done, log = apply_plan(plan)
        self.assertEqual(done, 2)
        self.assertTrue((album_dir / "秘密教学 1" / "00001.jpg").exists())
        self.assertTrue((album_dir / "秘密教学 10" / "00001.jpg").exists())

        restored, errors = undo_log(log)
        self.assertEqual(errors, [])
        self.assertEqual(restored, 2)
        self.assertTrue((self.root / "秘密教学" / "00001.jpg").exists())
        self.assertTrue((self.root / "秘密教学 10" / "00001.jpg").exists())

    def test_manual_rename_target(self):
        make_chapter(self.root, "秘密教学 11")
        make_chapter(self.root, "秘密教学 12")
        plan = build_plan(str(self.root), album=self.album)
        first = [i for i in plan.items if i.kind == "chapter"][0]

        ok, message = set_item_target(plan, first, "秘密教学 特别篇")
        self.assertTrue(ok, message)
        self.assertEqual(Path(first.dst).name, "秘密教学 特别篇")
        self.assertEqual(first.reason, "手动指定")

        # 非法字符会被清洗
        ok, _ = set_item_target(plan, first, 'a/b:c*d?')
        self.assertTrue(ok)
        self.assertEqual(Path(first.dst).name, "a b c d")

        # 与另一项重名要拒绝
        other = [i for i in plan.items if i.kind == "chapter" and i is not first][0]
        ok, message = set_item_target(plan, first, Path(other.dst).name)
        self.assertFalse(ok)
        self.assertIn("重名", message)

    def test_no_album_title_keeps_root(self):
        make_chapter(self.root, "10")
        plan = build_plan(str(self.root), album_id="1114751")
        self.assertEqual(Path(plan.album_dir), self.root)
        chapter = [i for i in plan.todo if i.kind == "chapter"][0]
        self.assertEqual(Path(chapter.dst).parent, self.root)

    def test_missing_chapters(self):
        album_dir = self.root / "秘密教学"
        for name in ("秘密教学 1", "秘密教学 4", "秘密教学 10", "秘密教学 12"):
            make_chapter(album_dir, name)
        chapters = [
            {"id": "a", "index": 1, "title": "秘密教学"},
            {"id": "b", "index": 2, "title": "4-6"},
            {"id": "c", "index": 3, "title": "秘密教学 10"},
            {"id": "d", "index": 4, "title": "秘密教学 11"},
            {"id": "e", "index": 5, "title": "秘密教学 12"},
        ]
        missing = missing_chapters(album_dir, chapters)
        self.assertEqual([c["id"] for c in missing], ["d"])

        # 目录不存在时全部算缺失
        self.assertEqual(len(missing_chapters(self.root / "nope", chapters)), 5)

    def test_missing_position_mode(self):
        from jmcomic_gui.organize import missing_chapters_with_mode

        album_dir = self.root / "复仇母女丼-1216038"
        for i in (1, 2, 4, 5):
            make_chapter(album_dir, f"复仇母女丼 {i}")
        # 标题数字与位置错开（标题 5 在第 2 位…）
        chapters = [
            {"id": "a", "index": 1, "title": "4"},
            {"id": "b", "index": 2, "title": "5"},
            {"id": "c", "index": 3, "title": "6"},
            {"id": "d", "index": 4, "title": "7"},
            {"id": "e", "index": 5, "title": "8"},
        ]
        missing, mode = missing_chapters_with_mode(album_dir, chapters)
        self.assertEqual(mode, "position")
        self.assertEqual([c["id"] for c in missing], ["c"])


if __name__ == "__main__":
    unittest.main()
