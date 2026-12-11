"""单元测试：版本比较、PyPI 查询解析、上游接口兼容自检。"""

import io
import json
import sys
import unittest
from unittest import mock

from jmcomic_gui import compat, updater


class VersionTest(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(updater.parse_version("2.7.14"), (2, 7, 14))
        self.assertEqual(updater.parse_version("v2.7.14"), (2, 7, 14))
        self.assertEqual(updater.parse_version("2.7.14a1"), (2, 7, 14))
        self.assertEqual(updater.parse_version(""), (0,))

    def test_is_newer(self):
        self.assertTrue(updater.is_newer("2.7.15", "2.7.14"))
        self.assertTrue(updater.is_newer("2.8.0", "2.7.14"))
        self.assertFalse(updater.is_newer("2.7.14", "2.7.14"))
        self.assertFalse(updater.is_newer("2.7.9", "2.7.14"))

    def test_upgrade_command_uses_current_interpreter(self):
        cmd = updater.upgrade_command()
        self.assertEqual(cmd[0], sys.executable)
        self.assertIn("-m", cmd)
        self.assertIn("pip", cmd)
        self.assertIn("--upgrade", cmd)
        self.assertEqual(cmd[-1], "jmcomic")


class FetchLatestTest(unittest.TestCase):
    def _fake_response(self, payload):
        class Response(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        return Response(json.dumps(payload).encode("utf-8"))

    def test_fetch_parses_version(self):
        with mock.patch.object(
            updater.urllib.request,
            "urlopen",
            return_value=self._fake_response({"info": {"version": "2.8.1"}}),
        ):
            self.assertEqual(updater.fetch_latest_version(), "2.8.1")

    def test_fetch_rejects_empty_version(self):
        with mock.patch.object(
            updater.urllib.request,
            "urlopen",
            return_value=self._fake_response({"info": {}}),
        ):
            with self.assertRaises(RuntimeError):
                updater.fetch_latest_version()


class CompatTest(unittest.TestCase):
    def test_current_jmcomic_is_compatible(self):
        """上游改接口时这条会先红，提示需要同步修改客户端。"""
        issues = compat.check_compat()
        self.assertEqual([str(i) for i in issues], [])

    def test_version_detected(self):
        self.assertNotEqual(compat.installed_version(), "unknown")
        self.assertTrue(compat.version_summary().startswith("jmcomic "))

    def test_missing_attr_reported(self):
        issues = []
        compat._check_attrs(object(), ("nope",), "测试区", issues)
        self.assertEqual(len(issues), 1)
        self.assertIn("nope", issues[0].detail)


if __name__ == "__main__":
    unittest.main()
