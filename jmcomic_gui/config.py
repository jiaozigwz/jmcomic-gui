"""应用配置：持久化到 JSON，并转换为 jmcomic 的 option 字典。"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Dict, List

from .utils import split_domains, system_proxies

APP_DIR = Path(os.getenv("APPDATA") or str(Path.home() / ".config")) / "jmcomic-gui"
CONFIG_PATH = APP_DIR / "config.json"
LOG_DIR = APP_DIR / "logs"

APP_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)


def default_download_dir() -> str:
    downloads = Path.home() / "Downloads"
    if not downloads.exists():
        downloads = Path.home()
    return str(downloads / "JMComic")


@dataclass
class AppConfig:
    download_dir: str = field(default_factory=default_download_dir)
    # 默认按「本子标题/章节标题」两层存放，下载内容自动集中到漫画名文件夹
    dir_rule: str = "Bd / Atitle / Pname"
    normalize_zh: str = ""

    image_threads: int = 20
    photo_threads: int = 8
    image_suffix: str = ""
    cache: bool = True

    client_impl: str = "api"
    retry_times: int = 5
    proxy: str = ""
    domains: str = ""

    username: str = ""
    password: str = ""
    cookies: str = ""
    user_id: str = ""

    export_pdf: bool = False
    pdf_dir: str = ""
    export_zip: bool = False
    zip_dir: str = ""
    export_long_img: bool = False
    long_img_dir: str = ""
    delete_after_export: bool = False

    open_dir_after_done: bool = False

    auto_check_update: bool = True
    last_update_check: str = ""

    # ---------- 持久化 ----------

    @classmethod
    def load(cls, path: Path = CONFIG_PATH) -> "AppConfig":
        cfg = cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cfg

        valid = {f.name: f.type for f in fields(cls)}
        for key, value in raw.items():
            if key in valid:
                try:
                    setattr(cfg, key, value)
                except Exception:
                    pass
        # 旧默认值是「Bd / Pname」，会让所有章节散落在下载根目录；
        # 用户没改过时自动升级成「本子标题/章节标题」两层。
        if cfg.dir_rule.strip() == "Bd / Pname":
            cfg.dir_rule = "Bd / Atitle / Pname"
        return cfg

    def save(self, path: Path = CONFIG_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- option 构造 ----------

    def _abs_dir(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            value = self.download_dir
        return os.path.abspath(os.path.expanduser(value))

    def _auth_dict(self) -> Dict[str, Any]:
        auth: Dict[str, Any] = {
            "username": None,
            "password": None,
            "cookies": None,
            "user_id": None,
        }
        if self.username.strip():
            auth["username"] = self.username.strip()
            auth["password"] = self.password
        if self.cookies.strip():
            try:
                cookies = json.loads(self.cookies)
                if isinstance(cookies, dict):
                    auth["cookies"] = cookies
            except ValueError:
                pass
        if self.user_id.strip():
            auth["user_id"] = self.user_id.strip()
        return auth

    def client_dict(self) -> Dict[str, Any]:
        """与下载内容无关的网络/客户端配置，用于预览、搜索。"""
        proxy = self.proxy.strip()
        proxies: Dict[str, str] = {}
        if proxy:
            proxies = {"http": proxy, "https": proxy}
        else:
            # 手动留空时自动跟随系统代理（Windows「设置 → 网络和 Internet → 代理」）
            proxies = system_proxies()

        return {
            "log": True,
            "auth": self._auth_dict(),
            "dir_rule": {
                "rule": self.dir_rule.strip() or "Bd / Pname",
                "base_dir": self._abs_dir(self.download_dir),
                "normalize_zh": self.normalize_zh or None,
            },
            "download": {
                "cache": bool(self.cache),
                "image": {
                    "decode": True,
                    "suffix": self.image_suffix or None,
                },
                "threading": {
                    "image": max(1, int(self.image_threads)),
                    "photo": max(1, int(self.photo_threads)),
                },
            },
            "client": {
                "impl": self.client_impl or "api",
                "retry_times": max(0, int(self.retry_times)),
                "domain": split_domains(self.domains),
                "postman": {
                    "type": "curl_cffi",
                    "meta_data": {
                        "headers": None,
                        "proxies": proxies,
                    },
                },
            },
        }

    def _export_plugins(self, kind: str) -> Dict[str, Any]:
        plugins: List[Dict[str, Any]] = []
        export_count = sum(
            bool(x) for x in (self.export_pdf, self.export_zip, self.export_long_img)
        )
        # 同时启用多种导出时不删除原图，避免后一个插件拿不到图片。
        delete = bool(self.delete_after_export and export_count == 1)

        if self.export_pdf:
            plugins.append(
                {
                    "plugin": "img2pdf",
                    "kwargs": {
                        "pdf_dir": self._abs_dir(self.pdf_dir),
                        "delete_original_file": delete,
                    },
                }
            )
        if self.export_zip:
            plugins.append(
                {
                    "plugin": "zip",
                    "kwargs": {
                        "zip_dir": self._abs_dir(self.zip_dir),
                        "delete_original_file": delete,
                    },
                }
            )
        if self.export_long_img and kind != "album":
            # 整本任务不拼长图：几百章、上万张图同时打开会吃光内存（实测 5GB+ 后卡在导出阶段），
            # 拼成一张也没有阅读价值。长图只在章节任务里导出。
            plugins.append(
                {
                    "plugin": "long_img",
                    "kwargs": {
                        "img_dir": self._abs_dir(self.long_img_dir),
                        "delete_original_file": delete,
                    },
                }
            )

        if not plugins:
            return {}
        # 本子任务在本子下载完后导出，章节任务在章节下载完后导出。
        hook = "after_album" if kind == "album" else "after_photo"
        return {hook: plugins}

    def export_warnings(self, kind: str) -> List[str]:
        """返回当前配置下需要提醒用户的导出限制。"""
        warnings: List[str] = []
        if self.export_long_img and kind == "album":
            warnings.append(
                "整本下载不导出长图：上万张图拼成一张会耗尽内存，已自动跳过；"
                "需要长图请按章节下载。"
            )
        return warnings

    def option_dict(self, kind: str = "album") -> Dict[str, Any]:
        dic = self.client_dict()
        plugins = self._export_plugins(kind)
        if plugins:
            dic["plugins"] = plugins
        return dic


def install_album_dir_advice(normalize_zh: str = "", download_dir: str = "") -> None:
    """让本子目录名 = 「漫画名-禁漫编号」，例如「秘密教学-1114751」。

    jmcomic 的 `Atitle` 直接取 album.name，长连载常是「秘密教學 / 秘密の授業」，
    斜杠会被替换成下划线；这里通过 AFIELD_ADVICE 覆写 title 字段：
    只取第一段、统一繁简、拼上本子 id。

    如果下载目录里已经有同一本子的文件夹（例如旧版命名的「秘密教学」），
    优先复用它的名字，避免同一部漫画出现多个文件夹。
    """
    from pathlib import Path

    from jmcomic import JmModuleConfig

    from .organize import norm_key, safe_name

    existing: Dict[str, str] = {}
    try:
        root = Path(download_dir)
        if str(download_dir) and root.is_dir():
            for entry in root.iterdir():
                if entry.is_dir():
                    existing.setdefault(norm_key(entry.name), entry.name)
    except OSError:
        existing = {}

    def album_title(album) -> str:
        title = str(getattr(album, "name", "") or "")
        head = title.split("/")[0].strip() or title.strip()
        album_id = str(getattr(album, "id", "") or "").strip()
        raw = safe_name(head)
        converted = raw
        try:  # 默认统一简体，和章节详情标题的写法保持一致
            import zhconv

            converted = safe_name(zhconv.convert(head, normalize_zh or "zh-cn"))
        except Exception:  # noqa: BLE001
            pass

        with_id = [f"{converted}-{album_id}", f"{raw}-{album_id}"] if album_id else []
        # 已有文件夹优先：先找「名字-id」，再兼容旧的不带 id 的命名
        for candidate in (*with_id, raw, converted):
            hit = existing.get(norm_key(candidate))
            if hit:
                return hit
        if album_id:
            return with_id[0]
        return converted or raw

    JmModuleConfig.AFIELD_ADVICE["title"] = album_title
