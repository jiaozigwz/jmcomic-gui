"""对 jmcomic 上游 API 的运行时兼容自检。

本 GUI 依赖 jmcomic 的一批接口（option 构造、下载器回调、插件注册表、客户端方法）。
上游升级可能改名、改签名或移除接口，与其让用户看到莫名其妙的报错，
不如在启动时做一次轻量检查，把「哪个接口变了」直接说出来。

只做属性存在性检查，不联网、不下载。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

# 本项目开发时验证过的 jmcomic 版本
TESTED_JMCOMIC = "2.7.14"


@dataclass(frozen=True)
class CompatIssue:
    area: str
    detail: str

    def __str__(self) -> str:
        return f"{self.area}：{self.detail}"


def _check_attrs(obj, names: Iterable[str], area: str, issues: List[CompatIssue]) -> None:
    missing = [name for name in names if not hasattr(obj, name)]
    if missing:
        issues.append(CompatIssue(area, "缺少 " + "、".join(missing)))


def check_compat() -> List[CompatIssue]:
    """返回不兼容项列表；空列表表示当前 jmcomic 可用。"""
    issues: List[CompatIssue] = []

    try:
        import jmcomic
    except Exception as exc:  # noqa: BLE001 - 导入失败本身就是最严重的不兼容
        return [CompatIssue("导入 jmcomic", f"失败：{exc}")]

    exported = (
        "JmOption",
        "JmDownloader",
        "DownloadControl",
        "JmModuleConfig",
        "DownloadCancelledException",
        "PartialDownloadFailedException",
    )
    _check_attrs(jmcomic, exported, "顶层导出", issues)

    option_cls = getattr(jmcomic, "JmOption", None)
    if option_cls is not None:
        _check_attrs(
            option_cls,
            (
                "construct",
                "from_file",
                "deconstruct",
                "to_file",
                "new_jm_client",
                "download_album",
                "download_photo",
                "decide_image_save_dir",
                "decide_image_batch_count",
            ),
            "JmOption",
            issues,
        )

    downloader_cls = getattr(jmcomic, "JmDownloader", None)
    if downloader_cls is not None:
        _check_attrs(
            downloader_cls,
            (
                "before_album",
                "after_album",
                "before_photo",
                "after_photo",
                "before_image",
                "after_image",
                "download_by_photo_detail",
                "download_by_image_detail",
                "execute_on_condition",
            ),
            "JmDownloader 回调",
            issues,
        )

    try:
        from jmcomic.jm_downloader import catch_exception, record_download_duration  # noqa: F401
        from jmcomic.jm_runtime import JmRuntime

        if not hasattr(JmRuntime, "LEVEL_PHOTO"):
            issues.append(CompatIssue("下载器运行时", "缺少 JmRuntime.LEVEL_PHOTO"))
    except Exception as exc:  # noqa: BLE001
        issues.append(CompatIssue("下载器运行时", f"导入失败：{exc}"))

    control_cls = getattr(jmcomic, "DownloadControl", None)
    if control_cls is not None:
        _check_attrs(control_cls, ("cancel", "is_cancelled"), "DownloadControl", issues)

    detail_cls = getattr(jmcomic, "JmDetailClient", None)
    if detail_cls is not None:
        _check_attrs(
            detail_cls,
            ("get_album_detail", "get_photo_detail", "check_photo"),
            "详情接口",
            issues,
        )

    image_cls = getattr(jmcomic, "JmImageClient", None)
    if image_cls is not None:
        _check_attrs(image_cls, ("download_album_cover",), "封面接口", issues)

    search_cls = getattr(jmcomic, "JmSearchAlbumClient", None)
    if search_cls is not None:
        _check_attrs(search_cls, ("search",), "搜索接口", issues)

    page_cls = getattr(jmcomic, "JmSearchPage", None)
    if page_cls is not None:
        _check_attrs(page_cls, ("iter_id_title_tag",), "搜索结果", issues)

    config_cls = getattr(jmcomic, "JmModuleConfig", None)
    registry = getattr(config_cls, "REGISTRY_PLUGIN", None) if config_cls else None
    if isinstance(registry, dict):
        expected = ("img2pdf", "zip", "long_img")
        missing = [name for name in expected if name not in registry]
        if missing:
            issues.append(CompatIssue("导出插件", "缺少 " + "、".join(missing)))
    else:
        issues.append(CompatIssue("导出插件", "JmModuleConfig.REGISTRY_PLUGIN 不可用"))

    return issues


def installed_version() -> str:
    try:
        import jmcomic

        return str(getattr(jmcomic, "__version__", "unknown"))
    except Exception:  # noqa: BLE001
        return "unknown"


def version_summary() -> str:
    """一行描述当前环境，便于日志与反馈。"""
    version = installed_version()
    if version == TESTED_JMCOMIC:
        return f"jmcomic {version}（已验证版本）"
    return f"jmcomic {version}（本客户端验证于 {TESTED_JMCOMIC}，如遇异常请先自检）"
