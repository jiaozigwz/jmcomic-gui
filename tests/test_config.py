"""单元测试：配置到 option 字典的转换。"""

import json
import tempfile
import unittest
from pathlib import Path

from jmcomic_gui.config import AppConfig


class ConfigTest(unittest.TestCase):
    def test_default_option(self):
        cfg = AppConfig()
        option = cfg.option_dict("album")
        self.assertEqual(option["client"]["impl"], "api")
        self.assertEqual(option["dir_rule"]["base_dir"], cfg.download_dir)
        self.assertEqual(option["dir_rule"]["rule"], "Bd / Atitle / Pname")
        self.assertNotIn("plugins", option)

    def test_old_default_dir_rule_is_migrated(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"dir_rule": "Bd / Pname"}), encoding="utf-8")
            cfg = AppConfig.load(path)
        self.assertEqual(cfg.dir_rule, "Bd / Atitle / Pname")

        # 用户自己改过的规则不能动
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps({"dir_rule": "Bd / [Aid] Pname"}), encoding="utf-8")
            cfg = AppConfig.load(path)
        self.assertEqual(cfg.dir_rule, "Bd / [Aid] Pname")

    def test_album_dir_advice_uses_comic_name(self):
        from jmcomic import JmModuleConfig

        from jmcomic_gui.config import install_album_dir_advice

        class FakeAlbum:
            id = "1114751"
            name = "秘密教學 / 秘密の授業"

        install_album_dir_advice("")
        advice = JmModuleConfig.AFIELD_ADVICE["title"]
        # 默认转简体、只取斜杠前第一段，并拼上本子 id
        self.assertEqual(advice(FakeAlbum()), "秘密教学-1114751")

        install_album_dir_advice("zh-tw")
        advice = JmModuleConfig.AFIELD_ADVICE["title"]
        self.assertEqual(advice(FakeAlbum()), "秘密教學-1114751")

    def test_album_dir_advice_reuses_existing_folder(self):
        from jmcomic import JmModuleConfig

        from jmcomic_gui.config import install_album_dir_advice

        class FakeAlbum:
            id = "1114751"
            name = "秘密教學 / 秘密の授業"

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "秘密教學").mkdir()
            install_album_dir_advice("", tmp)
            advice = JmModuleConfig.AFIELD_ADVICE["title"]
            # 已有旧命名文件夹时不再新建
            self.assertEqual(advice(FakeAlbum()), "秘密教學")

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "秘密教學-1114751").mkdir()
            install_album_dir_advice("", tmp)
            advice = JmModuleConfig.AFIELD_ADVICE["title"]
            # 新命名文件夹优先复用
            self.assertEqual(advice(FakeAlbum()), "秘密教學-1114751")

    def test_album_plugins_use_album_hook(self):
        cfg = AppConfig()
        cfg.export_pdf = True
        cfg.pdf_dir = str(Path(tempfile.gettempdir()) / "pdf-test")
        option = cfg.option_dict("album")
        self.assertIn("after_album", option["plugins"])
        self.assertEqual(option["plugins"]["after_album"][0]["plugin"], "img2pdf")

    def test_photo_plugins_use_photo_hook(self):
        cfg = AppConfig()
        cfg.export_zip = True
        option = cfg.option_dict("photo")
        self.assertIn("after_photo", option["plugins"])
        self.assertEqual(option["plugins"]["after_photo"][0]["plugin"], "zip")

    def test_delete_only_when_single_export(self):
        cfg = AppConfig()
        cfg.export_pdf = True
        cfg.export_zip = True
        cfg.delete_after_export = True
        kwargs = cfg.option_dict("album")["plugins"]["after_album"][0]["kwargs"]
        self.assertFalse(kwargs["delete_original_file"])

        cfg.export_zip = False
        kwargs = cfg.option_dict("album")["plugins"]["after_album"][0]["kwargs"]
        self.assertTrue(kwargs["delete_original_file"])

    def test_long_img_skipped_for_album(self):
        cfg = AppConfig()
        cfg.export_long_img = True
        album_plugins = cfg.option_dict("album").get("plugins", {}).get("after_album", [])
        self.assertEqual([p["plugin"] for p in album_plugins], [])
        photo_plugins = cfg.option_dict("photo")["plugins"]["after_photo"]
        self.assertEqual([p["plugin"] for p in photo_plugins], ["long_img"])
        self.assertTrue(cfg.export_warnings("album"))
        self.assertEqual(cfg.export_warnings("photo"), [])

    def test_auth_and_proxy(self):
        cfg = AppConfig()
        cfg.username = "user"
        cfg.password = "pass"
        cfg.proxy = "http://127.0.0.1:7890"
        cfg.domains = "a.com, b.com"
        cfg.cookies = json.dumps({"AVS": "x"})
        option = cfg.option_dict()
        self.assertEqual(option["auth"]["username"], "user")
        self.assertEqual(option["auth"]["cookies"], {"AVS": "x"})
        self.assertEqual(option["client"]["domain"], ["a.com", "b.com"])
        self.assertEqual(
            option["client"]["postman"]["meta_data"]["proxies"]["http"],
            "http://127.0.0.1:7890",
        )

    def test_explicit_proxy_overrides_system(self):
        cfg = AppConfig()
        cfg.proxy = "http://127.0.0.1:7890"
        option = cfg.option_dict()
        self.assertEqual(
            option["client"]["postman"]["meta_data"]["proxies"]["http"],
            "http://127.0.0.1:7890",
        )

    def test_empty_proxy_follows_system_proxy(self):
        import jmcomic_gui.config as config_mod

        original = config_mod.system_proxies
        config_mod.system_proxies = lambda: {
            "http": "http://127.0.0.1:7897",
            "https": "http://127.0.0.1:7897",
        }
        try:
            proxies = AppConfig().option_dict()["client"]["postman"]["meta_data"]["proxies"]
        finally:
            config_mod.system_proxies = original
        self.assertEqual(proxies["https"], "http://127.0.0.1:7897")

    def test_save_and_load(self):
        cfg = AppConfig()
        cfg.image_threads = 7
        cfg.client_impl = "html"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg.save(path)
            loaded = AppConfig.load(path)
        self.assertEqual(loaded.image_threads, 7)
        self.assertEqual(loaded.client_impl, "html")


if __name__ == "__main__":
    unittest.main()
