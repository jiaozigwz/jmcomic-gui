"""后台任务：下载、详情预览、搜索。"""

from __future__ import annotations

import logging
import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QThread, Signal

from jmcomic import (
    DownloadCancelledException,
    DownloadControl,
    JmDownloader,
    JmOption,
    PartialDownloadFailedException,
)

from .config import AppConfig, install_album_dir_advice
from .organize import first_number, missing_chapters_with_mode
from .utils import list_empty_dirs, shorten

# 上游下载器是否具备「先建目录、后补详情」这一行为所需的接口。
# 缺少任一接口时退回上游原行为（只是可能留下空文件夹，不会崩）。
_PHOTO_DIR_FIX = all(
    hasattr(JmDownloader, name) for name in ("download_by_photo_detail", "create_client")
) and hasattr(JmOption, "decide_image_save_dir")

jm_logger = logging.getLogger("jmcomic")


class LogSignalHandler(logging.Handler):
    """把 jmcomic 的日志转发到 Qt 信号（可在任意线程安全 emit）。"""

    def __init__(self, emit: Callable[[int, str], None]):
        super().__init__(level=logging.INFO)
        self._emit = emit

    def emit(self, record: logging.LogRecord) -> None:  # noqa: D102
        try:
            topic = getattr(record, "topic", "") or ""
            # 图片级日志过于密集，进度条已能体现实时进度；错误/重试仍然保留。
            if topic in ("image.before", "image.after") and record.levelno < logging.WARNING:
                return
            message = record.getMessage()
            if len(message) > 2000:
                message = message[:1997] + "…"
            text = f"[{topic}] {message}" if topic else message
            self._emit(record.levelno, text)
        except Exception:  # pragma: no cover - 日志本身不允许再抛错
            pass


class GuiDownloader(JmDownloader):
    """带进度回调的下载器，供 GUI 显示章节/图片进度。"""

    def __init__(self, option, on_event: Callable[[dict], None], on_progress: Callable[[float, str], None]):
        super().__init__(option)
        self._on_event = on_event
        self._on_progress = on_progress
        self._lock = Lock()
        self._done = 0
        self._total = 1
        self._chapter_index = 1
        self._chapter_count = 1
        self._last_emit = 0.0
        self._album_mode = False

    if _PHOTO_DIR_FIX:
        # 上游 download_by_photo_detail 的顺序是：
        #   photo.save_path = decide_image_save_dir(photo)   ← 此时用的是「相册列表里的章节名」
        #   client.check_photo(photo)                        ← 详情标题覆盖 photo.name
        # 之后每张图按新标题算路径，于是旧目录被建出来却永远空着。
        # 长连载特别明显：列表里叫「10」，详情里叫「秘密教學 10」，
        # 结果下载目录里一半是空文件夹。
        # 这里先补全详情再交给上游，目录只会按最终标题建一次。
        def download_by_photo_detail(self, photo):
            try:
                self.client.check_photo(photo)
            except DownloadCancelledException:
                raise
            except Exception:  # noqa: BLE001 - 失败仍交给上游原逻辑记录
                pass
            self._fix_photo_name(photo)
            try:
                return super().download_by_photo_detail(photo)
            finally:
                # 章节没下成（详情失败/取消/图片全失败）时，别留下空目录
                self._drop_empty_photo_dir(photo)

    @staticmethod
    def _fix_photo_name(photo) -> None:
        """统一章节目录名：`<漫画名> <序号>`，序号 = 章节在网站章节列表里的位置（1、2、3…）。

        jmcomic 的 photo.index 偶发跳号（例如《复仇母女丼》从 118 直接跳到 120，
        没有 119，导致它和网站「第119話 休刊公告」对不上）。
        这里改用相册里的枚举位置：按列表从上到下数，第一话是 1，不会跳号也不会错位。
        """
        album = getattr(photo, "from_album", None)
        if album is None:
            return

        position = None
        try:
            for i, item in enumerate(album, start=1):
                if str(getattr(item, "id", "")) == str(getattr(photo, "id", "")):
                    position = i
                    break
        except Exception:  # noqa: BLE001
            position = None
        if position is None:
            position = getattr(photo, "index", None)
        if position is None:
            return

        from jmcomic import JmModuleConfig

        from .organize import safe_name

        advice = JmModuleConfig.AFIELD_ADVICE.get("title")
        if advice is not None:
            album_name = str(advice(album))
        else:
            album_name = safe_name(str(getattr(album, "name", "")).split("/")[0])

        # 去掉「-1114751」这类编号后缀，得到章节名前缀
        base_name = re.sub(r"-\d{3,9}$", "", album_name) or album_name
        photo.name = f"{base_name} {int(position)}"

    def _drop_empty_photo_dir(self, photo) -> None:
        """章节下载结束后，删除该章节残留的空目录（只删空的）。"""
        try:
            path = self.option.decide_image_save_dir(photo, ensure_exists=False)
        except Exception:  # noqa: BLE001
            return
        if not path:
            return
        try:
            if os.path.isdir(path) and not os.listdir(path):
                os.rmdir(path)
        except OSError:
            pass


    # -- 内部工具 -------------------------------------------------

    @staticmethod
    def _safe(func, *args) -> None:
        try:
            func(*args)
        except Exception:  # pragma: no cover - UI 回调不应影响下载
            pass

    def _reset(self, total: int, chapter_index: int = 1, chapter_count: int = 1) -> None:
        with self._lock:
            self._done = 0
            self._total = max(int(total or 0), 1)
            self._chapter_index = max(int(chapter_index or 1), 1)
            self._chapter_count = max(int(chapter_count or 1), 1)

    def _push(self, force: bool = False) -> None:
        with self._lock:
            now = time.monotonic()
            if not force and now - self._last_emit < 0.08:
                return
            self._last_emit = now
            done, total = self._done, self._total
            percent = min(100.0, done / total * 100.0) if total else 0.0
            text = f"第 {self._chapter_index}/{self._chapter_count} 章 · {done}/{total} 页"
        self._safe(self._on_progress, percent, text)

    # -- 下载回调 -------------------------------------------------

    def before_album(self, album):
        self._safe(super().before_album, album)
        self._album_mode = True
        self._reset(album.page_count, 1, max(len(album), 1))
        self._safe(
            self._on_event,
            {
                "type": "album",
                "id": str(album.id),
                "title": album.name,
                "page_count": album.page_count,
                "chapter_count": len(album),
            },
        )
        self._push(force=True)

    def after_album(self, album):
        # 先把进度推到 100%，再提示导出中：整本导出（PDF/ZIP）可能要几分钟，
        # 否则进度条会卡在 99% 看起来像死掉。
        with self._lock:
            self._done = self._total
        self._safe(self._on_progress, 100.0, "下载完成，正在导出/打包…")
        self._safe(super().after_album, album)
        self._push(force=True)

    def before_photo(self, photo):
        self._safe(super().before_photo, photo)
        album = getattr(photo, "from_album", None)
        chapter_count = len(album) if album is not None else 1
        chapter_index = getattr(photo, "index", 1) or 1

        if self._album_mode:
            with self._lock:
                self._chapter_index = max(int(chapter_index), 1)
                self._chapter_count = max(int(chapter_count), 1)
            self._push(force=True)
            return

        self._reset(len(photo), chapter_index, chapter_count)
        self._safe(
            self._on_event,
            {
                "type": "photo",
                "id": str(photo.id),
                "title": photo.name,
                "page_count": len(photo),
                "chapter_index": chapter_index,
                "chapter_count": chapter_count,
            },
        )
        self._push(force=True)

    def after_photo(self, photo):
        self._safe(super().after_photo, photo)
        self._push(force=True)

    def after_image(self, image, img_save_path):
        self._safe(super().after_image, image, img_save_path)
        with self._lock:
            self._done += 1
        self._push()


@dataclass
class DownloadTask:
    kind: str  # auto / album / photo
    jm_id: str
    title: str = ""


class DownloadWorker(QThread):
    """顺序执行下载队列。"""

    log = Signal(int, str)  # level, message
    task_started = Signal(int)  # row index
    task_kind = Signal(int, str, str)  # row, kind, title
    task_progress = Signal(int, float, str)  # row, percent, text
    task_finished = Signal(int, bool, str)  # row, ok, message
    all_finished = Signal(bool)  # cancelled

    def __init__(self, cfg: AppConfig, tasks: List[DownloadTask], parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.tasks = tasks
        self.control = DownloadControl()

    # -- 工具 -----------------------------------------------------

    def _log(self, level: int, message: str) -> None:
        self.log.emit(level, message)

    def _build_option(self, kind: str) -> JmOption:
        # 生成 option 前先装好「本子目录只用漫画标题」的规则
        install_album_dir_advice(self.cfg.normalize_zh, self.cfg.download_dir)
        return JmOption.construct(self.cfg.option_dict(kind))

    def _resolve_kind(self, jm_id: str) -> tuple[str, str]:
        """自动判断是本子还是章节，返回 (kind, title)。"""
        option = JmOption.construct(self.cfg.client_dict())
        client = option.new_jm_client()
        try:
            album = client.get_album_detail(jm_id)
            return "album", album.name
        except Exception:
            photo = client.get_photo_detail(jm_id)
            return "photo", photo.name

    # -- 主流程 ---------------------------------------------------

    def run(self) -> None:  # noqa: D102
        handler = LogSignalHandler(self._log)
        jm_logger.addHandler(handler)
        cancelled = False

        try:
            for index, task in enumerate(self.tasks):
                if self.control.is_cancelled:
                    cancelled = True
                    break

                self.task_started.emit(index)
                kind, title = task.kind, task.title
                try:
                    if kind == "auto":
                        kind, title = self._resolve_kind(task.jm_id)
                    self.task_kind.emit(index, kind, title)
                    self._log(20, f"开始下载 {'本子' if kind == 'album' else '章节'} {task.jm_id}")
                    for warning in self.cfg.export_warnings(kind):
                        self._log(30, warning)

                    option = self._build_option(kind)

                    def factory(opt, _index=index):
                        return GuiDownloader(
                            opt,
                            lambda event: self.task_kind.emit(
                                _index,
                                event.get("type", "album"),
                                event.get("title", ""),
                            ),
                            lambda pct, text: self.task_progress.emit(_index, pct, text),
                        )

                    if kind == "album":
                        album = option.download_album(
                            task.jm_id,
                            downloader=factory,
                            control=self.control,
                            check_exception=True,
                        )
                        self._report_empty_dirs(index, album)
                        missing = self._missing_chapter_numbers(album)
                        if missing:
                            self._log(
                                30,
                                f"本子 {task.jm_id} 下载完成，但缺 {len(missing)} 话："
                                + "、".join(str(n) for n in missing[:40])
                                + ("…" if len(missing) > 40 else "")
                                + "。可在「下载 → 预览 → 检查缺号」里单独补下。",
                            )
                            self.task_progress.emit(
                                index, 100.0, f"已完成（缺 {len(missing)} 话）"
                            )
                            self.task_finished.emit(
                                index, True, f"已完成（缺 {len(missing)} 话，见日志）"
                            )
                            continue
                    else:
                        option.download_photo(
                            task.jm_id,
                            downloader=factory,
                            control=self.control,
                            check_exception=True,
                        )

                    self.task_progress.emit(index, 100.0, "已完成")
                    self.task_finished.emit(index, True, "已完成")

                except DownloadCancelledException:
                    self._log(30, f"任务 {task.jm_id} 已取消")
                    self.task_finished.emit(index, False, "已取消")
                    cancelled = True
                    break
                except PartialDownloadFailedException as exc:
                    self._log(40, f"任务 {task.jm_id} 部分图片失败：{exc}")
                    self.task_finished.emit(index, False, "部分失败（详情见日志）")
                except Exception as exc:  # noqa: BLE001 - 展示给用户
                    message = shorten(str(exc), 300) or exc.__class__.__name__
                    self._log(40, f"任务 {task.jm_id} 下载失败：{message}")
                    self.task_finished.emit(index, False, message)
        finally:
            jm_logger.removeHandler(handler)
            self.all_finished.emit(cancelled)

    @staticmethod
    def _missing_chapter_numbers(album) -> List[int]:
        """整本下载完后，对比本地目录列出缺失的话号（用于提示用户）。"""
        root = getattr(album, "save_path", "") or ""
        if not root or not os.path.isdir(root):
            return []
        chapters = []
        try:
            for position, photo in enumerate(album, start=1):
                chapters.append(
                    {
                        "id": str(getattr(photo, "id", "")),
                        "index": position,
                        "title": str(getattr(photo, "name", "") or ""),
                    }
                )
        except Exception:  # noqa: BLE001
            return []

        missing, mode = missing_chapters_with_mode(root, chapters)
        numbers = []
        for chapter in missing:
            if mode == "position":
                number = chapter["index"]
            else:
                number = first_number(chapter["title"]) or chapter["index"]
            if number:
                numbers.append(int(number))
        return sorted(set(numbers))

    def _report_empty_dirs(self, index: int, album) -> None:
        """本子下载完后检查有没有章节目录是空的，直接提示用户。"""
        root = getattr(album, "save_path", "") or ""
        if not root:
            return
        try:
            empties = list_empty_dirs(root)
        except OSError:
            return
        if not empties:
            return
        self._log(
            30,
            f"本子 {getattr(album, 'id', '')} 下有 {len(empties)} 个空文件夹"
            "（章节未下成或上次中断留下的），可在「文件 → 清理空文件夹」一键删除。",
        )
        self.task_progress.emit(index, 100.0, f"已完成（{len(empties)} 个空文件夹）")

    def cancel(self) -> None:
        self.control.cancel("用户取消下载")


class PreviewWorker(QThread):
    """获取本子/章节详情与封面。"""

    ok = Signal(object)
    failed = Signal(str)

    COVER_DIR = Path(tempfile.gettempdir()) / "jmcomic-gui" / "covers"

    def __init__(self, cfg: AppConfig, jm_id: str, kind: str = "auto", parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.jm_id = jm_id
        self.kind = kind

    @staticmethod
    def _chapters(album) -> List[dict]:
        chapters = []
        try:
            # 用列表位置当序号（1、2、3…），与网站「第N話」一致；photo.index 会跳号
            for position, photo in enumerate(album, start=1):
                chapters.append(
                    {
                        "id": str(photo.id),
                        "title": photo.name,
                        "index": position,
                    }
                )
                if len(chapters) >= 500:
                    break
        except Exception:
            pass
        return chapters

    def _cover(self, client, album_id: str) -> str:
        try:
            self.COVER_DIR.mkdir(parents=True, exist_ok=True)
            cover_path = self.COVER_DIR / f"{album_id}.jpg"
            if not cover_path.exists() or cover_path.stat().st_size == 0:
                client.download_album_cover(album_id, str(cover_path))
            return str(cover_path) if cover_path.exists() else ""
        except Exception:
            return ""

    def _album_data(self, client, album, kind: str = "album", photo=None) -> dict:
        data = {
            "kind": kind,
            "id": str(album.id),
            "title": album.name,
            "author": album.author,
            "authors": list(album.authors or []),
            "tags": list(album.tags or []),
            "works": list(album.works or []),
            "actors": list(album.actors or []),
            "page_count": int(album.page_count),
            "chapter_count": len(album),
            "pub_date": album.pub_date,
            "update_date": album.update_date,
            "views": album.views,
            "likes": album.likes,
            "comment_count": album.comment_count,
            "description": album.description,
            "chapters": self._chapters(album),
            "cover": self._cover(client, str(album.id)),
            "series_id": str(album.series_id),
        }
        if photo is not None:
            position = getattr(photo, "index", 1)
            try:
                for i, item in enumerate(album, start=1):
                    if str(getattr(item, "id", "")) == str(photo.id):
                        position = i
                        break
            except Exception:  # noqa: BLE001
                pass
            data.update(
                {
                    "id": str(photo.id),
                    "photo_title": photo.name,
                    "photo_index": position,
                    "photo_count": len(photo.from_album) if photo.from_album else 1,
                    "page_count": len(photo),
                    "chapters": [
                        {
                            "id": str(photo.id),
                            "title": photo.name,
                            "index": position,
                        }
                    ],
                }
            )
        return data

    def run(self) -> None:  # noqa: D102
        try:
            option = JmOption.construct(self.cfg.client_dict())
            client = option.new_jm_client()

            if self.kind == "photo":
                photo = client.get_photo_detail(self.jm_id)
                album = photo.from_album or client.get_album_detail(photo.album_id)
                self.ok.emit(self._album_data(client, album, "photo", photo))
                return

            try:
                album = client.get_album_detail(self.jm_id)
                self.ok.emit(self._album_data(client, album, "album"))
            except Exception:
                if self.kind == "album":
                    raise
                photo = client.get_photo_detail(self.jm_id)
                album = photo.from_album or client.get_album_detail(photo.album_id)
                self.ok.emit(self._album_data(client, album, "photo", photo))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(shorten(str(exc), 300) or exc.__class__.__name__)


class SearchWorker(QThread):
    """关键词搜索。"""

    ok = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        cfg: AppConfig,
        query: str,
        page: int,
        category: str,
        order_by: str,
        time_range: str,
        parent=None,
    ):
        super().__init__(parent)
        self.cfg = cfg
        self.query = query
        self.page = page
        self.category = category
        self.order_by = order_by
        self.time_range = time_range

    def run(self) -> None:  # noqa: D102
        try:
            option = JmOption.construct(self.cfg.client_dict())
            client = option.new_jm_client()
            result = client.search(
                self.query,
                page=self.page,
                main_tag=0,
                order_by=self.order_by,
                time=self.time_range,
                category=self.category,
                sub_category=None,
            )
            items = [
                {"id": str(aid), "title": title, "tags": list(tags or [])}
                for aid, title, tags in result.iter_id_title_tag()
            ]
            self.ok.emit(
                {
                    "items": items,
                    "total": int(getattr(result, "total", 0) or 0),
                    "page_count": int(getattr(result, "page_count", 1) or 1),
                    "page": int(getattr(result, "page_number", self.page) or self.page),
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(shorten(str(exc), 300) or exc.__class__.__name__)
