"""单元测试：车号解析。"""

import unittest

from jmcomic_gui.utils import parse_id_entries


class ParseIdTest(unittest.TestCase):
    def test_plain_ids(self):
        self.assertEqual(
            parse_id_entries("123 456789"),
            [("auto", "123"), ("auto", "456789")],
        )

    def test_prefixes(self):
        self.assertEqual(
            parse_id_entries("JM123456 p654321"),
            [("album", "123456"), ("photo", "654321")],
        )

    def test_urls(self):
        self.assertEqual(
            parse_id_entries(
                "https://18comic.vip/album/350234/ https://18comic.vip/photo/654321"
            ),
            [("album", "350234"), ("photo", "654321")],
        )

    def test_mixed_text_and_dedupe(self):
        text = "车号 JM123456，另外 https://x/album/123456/ 还有 777 和 123456"
        self.assertEqual(
            parse_id_entries(text),
            [("album", "123456"), ("auto", "777")],
        )

    def test_ignore_short_numbers(self):
        self.assertEqual(parse_id_entries("版本 v2 id 12 序号 9"), [])


if __name__ == "__main__":
    unittest.main()
