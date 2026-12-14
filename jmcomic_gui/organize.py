"""下载目录整理：把杂乱的章节目录统一成模板甲。

模板甲（漫画名-禁漫ID / 漫画名 序号）：
    秘密教学-1114751/
        秘密教学 1/
            00001.jpg ...
        秘密教学 2/
        ...
        [JM1114751]秘密教學 _ 秘密の授業.pdf
        [JM1114751]秘密教學 _ 秘密の授業.zip

设计原则：
- 只重命名/移动，不删除任何内容；空目录只报告不处理。
- 先扫描出计划（Plan），预览确认后再执行；执行写撤销清单，可一键还原。
- 优先用「目录名里的第一个数字」当章节序号（和标题里的编号一致，最直观）；
  取不到时再用本子详情里的相册列表名补；仍然没有就跳过并提示人工处理。
- 核心逻辑不依赖 Qt，可单测，也可用 `python -m jmcomic_gui.organize` 跑。
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .config import APP_DIR

LOG_DIR = APP_DIR / "rename-logs"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif"}
ARCHIVE_EXTS = {".pdf", ".zip"}

_ID_PATTERNS = (
    re.compile(r"\[\s*JM\s*(\d{3,9})\s*\]", re.IGNORECASE),
    re.compile(r"\bJM\s*(\d{3,9})\b", re.IGNORECASE),
)

_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_SPACES = re.compile(r"\s+")


# ---------------------------------------------------------------- 文本处理


def safe_name(name: str, limit: int = 80) -> str:
    """去掉 Windows 非法字符与多余空白，限制长度。"""
    text = _ILLEGAL.sub(" ", str(name or ""))
    text = _SPACES.sub(" ", text).strip().strip(".")
    text = text.strip()
    if len(text) > limit:
        text = text[:limit].rstrip()
    return text or "未命名"


def norm_key(name: str) -> str:
    """用于匹配的归一化键：去空白/下划线/标点，有 zhconv 时统一简体。"""
    text = str(name or "").strip()
    try:  # 繁简不同写法也要能对上
        import zhconv

        text = zhconv.convert(text, "zh-cn")
    except Exception:  # noqa: BLE001
        pass
    text = re.sub(r"[\s_\-—–·,，。.!！?？:：;；'\"“”‘’()（）\[\]【】]+", "", text)
    return text.lower()


def first_number(name: str) -> Optional[int]:
    match = re.search(r"(\d{1,4})", str(name or ""))
    if not match:
        return None
    value = int(match.group(1))
    return value if 1 <= value <= 9999 else None


def chapter_folder_name(album_title: str, number: int, original: str) -> str:
    """章节目录名：<本子标题> <序号>，例：秘密教学 11。

    合章目录（如「4-6」「7-9」）保留区间，避免把两话的内容标成一话。
    """
    if album_title:
        span = re.search(r"(\d{1,4})\s*[-–~]\s*(\d{1,4})", original)
        if span:
            return f"{safe_name(album_title)} {int(span.group(1))}-{int(span.group(2))}"
        return f"{safe_name(album_title)} {number}"
    return clean_chapter_title(original, number)


def guess_album_id(name: str) -> Optional[str]:
    for pattern in _ID_PATTERNS:
        match = pattern.search(str(name or ""))
        if match:
            return match.group(1)
    return None


_CN_NUM_MARK = re.compile(r"第\s*\d{1,4}\s*(?:[話话集章]|[-—_ ])\s*[-—_]*")
_NUM_ONLY = re.compile(r"^\d{1,4}$")


def clean_chapter_title(name: str, number: Optional[int] = None) -> str:
    """把章节目录名整理成干净的标题（去掉与序号重复的「第N話」等）。"""
    text = safe_name(name).replace("_", " ")
    text = _CN_NUM_MARK.sub(" ", text)
    text = re.sub(r"\s+[-—–]\s+", " ", text)
    text = _SPACES.sub(" ", text).strip(" -—_")
    if not text:
        return f"第{number}话" if number is not None else "未命名"
    if _NUM_ONLY.match(text):
        return f"第{number or text.lstrip('0')}话"
    return text



# ---------------------------------------------------------------- 数据结构


@dataclass
class PlanItem:
    kind: str  # chapter / file / keep / skip
    src: str
    dst: str
    reason: str = ""
    exists: bool = False
    files: int = 0


@dataclass
class Plan:
    root: str
    album_id: str
    album_title: str
    album_dir: str
    items: List[PlanItem] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    @property
    def todo(self) -> List[PlanItem]:
        return [item for item in self.items if item.kind in ("chapter", "file")]

    @property
    def skipped(self) -> List[PlanItem]:
        return [item for item in self.items if item.kind in ("keep", "skip")]

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "album_id": self.album_id,
            "album_title": self.album_title,
            "album_dir": self.album_dir,
            "items": [dict(item.__dict__) for item in self.items],
            "notes": list(self.notes),
        }


# ---------------------------------------------------------------- 相册信息


class AlbumInfo:
    """从 jmcomic 的 album 实体抽出整理需要的信息。"""

    def __init__(self, album_id: str, title: str, chapters: Sequence[tuple] = ()):
        self.id = str(album_id)
        self.title = str(title or "")
        # [(index, name), ...]
        self.chapters = [(int(index), str(name)) for index, name in chapters]

    @classmethod
    def from_album(cls, album) -> "AlbumInfo":
        chapters = []
        for photo in album:
            chapters.append(
                (getattr(photo, "index", len(chapters) + 1), getattr(photo, "name", ""))
            )
        return cls(str(album.id), str(album.name), chapters)


def fetch_album_info(album_id: str, cfg=None) -> AlbumInfo:
    """联网读取本子标题与章节列表；失败抛异常由调用方处理。"""
    from jmcomic import JmOption

    option = JmOption.construct(cfg.client_dict() if cfg is not None else {})
    client = option.new_jm_client()
    album = client.get_album_detail(album_id)
    return AlbumInfo.from_album(album)


# ---------------------------------------------------------------- 扫描


def _image_files(path: Path) -> int:
    try:
        return sum(1 for p in path.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
    except OSError:
        return 0


def _chapter_number(
    name: str, index_by_name: Dict[str, int], album_title: str = ""
) -> tuple[Optional[int], str]:
    """返回 (序号, 依据说明)。"""
    number = first_number(name)
    if number is not None:
        return number, "标题序号"
    key = norm_key(name)
    if key in index_by_name:
        return index_by_name[key], "相册列表名"
    if album_title and key == norm_key(album_title):
        return 1, "与漫画同名（第 1 话）"
    return None, "无法识别序号"


def build_plan(
    root: str,
    album_id: Optional[str] = None,
    album: Optional[AlbumInfo] = None,
) -> Plan:
    """扫描目录，生成整理计划（不改动磁盘上的任何东西）。"""
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise NotADirectoryError(str(root_path))

    entries = sorted(root_path.iterdir(), key=lambda p: p.name)

    inferred = album_id or ""
    if not inferred:
        for entry in entries:
            inferred = guess_album_id(entry.name) or ""
            if inferred:
                break
    if album is not None:
        inferred = album.id

    title = album.title if album is not None else ""
    # 本子名里常带「A / B」双语标题，目录名只取第一段
    album_title = safe_name(title.split("/")[0]) if title else ""
    # 下载与整理统一：本子目录 = 「漫画名-禁漫编号」，例如「秘密教学-1114751」
    if album_title and inferred:
        album_dir_name = f"{album_title}-{inferred}"
    else:
        album_dir_name = album_title
    album_dir = root_path / album_dir_name if album_dir_name else root_path

    index_by_name: Dict[str, int] = {}
    if album is not None:
        for index, name in album.chapters:
            index_by_name.setdefault(norm_key(name), index)

    plan = Plan(
        root=str(root_path),
        album_id=inferred,
        album_title=title,
        album_dir=str(album_dir),
    )
    if album is None:
        plan.notes.append("未获取本子信息：只按标题里的数字编号，且不新建本子目录。")
    elif not title:
        plan.notes.append("本子标题为空，无法生成目标目录名。")

    # 已存在的本子目录：必须真的有章节目录（子文件夹），否则它自己就是一个章节
    existing_album: Optional[Path] = None
    if album_dir_name:
        candidate = root_path / album_dir_name
        if candidate.is_dir() and any(p.is_dir() for p in candidate.iterdir()):
            existing_album = candidate

    target_parent = existing_album or album_dir
    chapter_dirs: List[Path] = []
    for entry in entries:
        if not entry.is_dir():
            continue
        if existing_album is not None and entry == existing_album:
            continue
        chapter_dirs.append(entry)
    if existing_album is not None:
        chapter_dirs += sorted(p for p in existing_album.iterdir() if p.is_dir())
    chapter_dirs.sort(key=lambda p: p.name)

    file_items: List[Path] = []
    if album_dir_name:
        file_items = [
            p
            for p in entries
            if p.is_file() and p.suffix.lower() in ARCHIVE_EXTS and p.parent != album_dir
        ]

    numbered: List[tuple] = []
    for path in chapter_dirs:
        images = _image_files(path)
        if images == 0:
            plan.items.append(
                PlanItem("skip", str(path), "", "空目录（没有图片），未处理", files=0)
            )
            continue

        number, basis = _chapter_number(path.name, index_by_name, album_title)
        if number is None:
            plan.items.append(
                PlanItem("skip", str(path), "", "无法识别章节序号，请手动处理", files=images)
            )
            continue
        numbered.append((path, images, number, basis))

    counts = Counter(item[2] for item in numbered)
    for path, images, number, basis in numbered:
        if counts[number] > 1:
            plan.items.append(
                PlanItem(
                    "skip",
                    str(path),
                    "",
                    f"序号 {number} 有 {counts[number]} 个目录，请手动确认后再整理",
                    files=images,
                )
            )
            continue

        chapter_title = chapter_folder_name(album_title, number, path.name)
        target_name = chapter_title
        target = target_parent / target_name

        if path == target:
            plan.items.append(
                PlanItem("keep", str(path), str(target), f"已符合模板（{basis}）", files=images)
            )
            continue
        if target.exists():
            plan.items.append(
                PlanItem(
                    "skip",
                    str(path),
                    str(target),
                    "目标目录已存在，为避免冲突未移动",
                    exists=True,
                    files=images,
                )
            )
            continue
        plan.items.append(
            PlanItem("chapter", str(path), str(target), f"按{basis}重命名", files=images)
        )

    for path in file_items:
        target = album_dir / safe_name(path.name, limit=120)
        if target == path:
            plan.items.append(PlanItem("keep", str(path), str(target), "已在目标位置", files=1))
        elif target.exists():
            plan.items.append(
                PlanItem("skip", str(path), str(target), "目标文件已存在，未移动", exists=True, files=1)
            )
        else:
            plan.items.append(PlanItem("file", str(path), str(target), "收进本子目录", files=1))

    return plan


def set_item_target(plan: Plan, item: PlanItem, new_name: str) -> tuple[bool, str]:
    """按用户手改的名字更新目标路径；返回 (是否成功, 错误说明)。"""
    name = safe_name(new_name)
    if not name:
        return False, "名称不能为空"
    parent = Path(item.dst).parent
    target = parent / name
    for other in plan.items:
        if other is item or not other.dst:
            continue
        if Path(other.dst) == target:
            return False, f"与「{Path(other.src).name}」重名"
    item.dst = str(target)
    item.reason = "手动指定"
    return True, ""


# ---------------------------------------------------------------- 缺号检查


def folder_numbers(folder: str | Path) -> set:
    """目录下各个章节目录的序号集合。"""
    root = Path(folder)
    numbers = set()
    if not root.is_dir():
        return numbers
    for path in root.iterdir():
        if path.is_dir():
            number = first_number(path.name)
            if number is not None:
                numbers.add(number)
    return numbers


def missing_chapters_with_mode(folder: str | Path, chapters: Sequence[dict]):
    """对比本地目录与章节列表，返回 (缺失章节, 编号方式)。

    本地目录可能是两种编号习惯：
    - "position"：按章节在列表里的位置（1、2、3…，网站第N話）；
    - "title"：按标题里的数字（旧版《秘密教学》目录的命名）。
    用命中最多的方式判定，避免把另一种命名误报成大量缺失。
    """
    local = folder_numbers(folder)
    keys = []
    for chapter in chapters:
        index = int(chapter.get("index") or 0)
        number = first_number(chapter.get("title", "")) or 0
        keys.append((index, number))

    pos_hits = sum(1 for index, _ in keys if index and index in local)
    title_hits = sum(1 for _, number in keys if number and number in local)
    mode = "position" if pos_hits >= title_hits and pos_hits > 0 else "title"

    missing = []
    for chapter, (index, number) in zip(chapters, keys):
        if mode == "position":
            ok = bool(index) and index in local
        else:
            ok = bool(number or index) and (number or index) in local
        if not ok:
            missing.append(chapter)
    return missing, mode


def missing_chapters(folder: str | Path, chapters: Sequence[dict]) -> List[dict]:
    """对比本地目录与章节列表，返回缺失的章节。"""
    return missing_chapters_with_mode(folder, chapters)[0]


# ---------------------------------------------------------------- 执行/撤销


def _log_path() -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    return LOG_DIR / f"rename-{time.strftime('%Y%m%d-%H%M%S')}.json"


def _within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def apply_plan(plan: Plan) -> tuple[int, Path]:
    """执行计划，返回 (完成数量, 撤销清单路径)。"""
    album_path = Path(plan.album_dir)
    created_album = False
    if plan.album_dir and not album_path.exists():
        album_path.mkdir(parents=True, exist_ok=True)
        created_album = True

    records = []
    for item in plan.todo:
        src = Path(item.src)
        dst = Path(item.dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            if dst != src and _within(dst, src):
                # 章节目录本身就顶替了本子目录的位置（例如第 1 话叫「秘密教学」），
                # 先挪到临时名，再建本子目录，最后放回目标位置。
                tmp = src.with_name(src.name + ".jmgui-tmp")
                if tmp.exists():
                    shutil.rmtree(tmp, ignore_errors=True)
                shutil.move(str(src), str(tmp))
                src.mkdir(parents=True, exist_ok=True)
                shutil.move(str(tmp), str(dst))
            else:
                shutil.move(str(src), str(dst))
        except OSError:
            continue
        records.append({"src": str(src), "dst": str(dst)})

    log_path = _log_path()
    log_path.write_text(
        json.dumps(
            {
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "root": plan.root,
                "album_id": plan.album_id,
                "album_title": plan.album_title,
                "album_dir": plan.album_dir if created_album else "",
                "moves": records,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return len(records), log_path


def latest_log() -> Optional[Path]:
    if not LOG_DIR.is_dir():
        return None
    logs = sorted(LOG_DIR.glob("rename-*.json"))
    return logs[-1] if logs else None


def undo_log(log_path: str | Path) -> tuple[int, List[str]]:
    """按撤销清单把文件挪回原位，返回 (还原数量, 失败说明)。"""
    data = json.loads(Path(log_path).read_text(encoding="utf-8"))
    restored = 0
    errors: List[str] = []
    for record in reversed(data.get("moves", [])):
        src = Path(record["src"])
        dst = Path(record["dst"])
        if not dst.exists():
            errors.append(f"找不到：{dst}")
            continue
        nested = dst != src and _within(dst, src)
        if src.exists() and not nested:
            errors.append(f"原位置已被占用：{src}")
            continue
        try:
            src.parent.mkdir(parents=True, exist_ok=True)
            if nested:
                tmp = src.with_name(src.name + ".jmgui-tmp")
                shutil.move(str(dst), str(tmp))
                try:
                    src.rmdir()
                except OSError:
                    shutil.move(str(tmp), str(dst))
                    errors.append(f"本子目录里还有其它内容，未还原：{src}")
                    continue
                shutil.move(str(tmp), str(src))
            else:
                shutil.move(str(dst), str(src))
            restored += 1
        except OSError as exc:
            errors.append(f"{dst} → {src}：{exc}")

    album_dir = Path(data.get("album_dir") or "")
    if str(album_dir) and album_dir.is_dir():
        try:
            if not any(album_dir.iterdir()):
                album_dir.rmdir()
        except OSError:
            pass
    return restored, errors


# ---------------------------------------------------------------- 命令行


def _main(argv: List[str]) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="按模板甲整理下载目录")
    parser.add_argument("root", help="要整理的目录")
    parser.add_argument("--id", dest="album_id", default="", help="本子 id（可从 [JMxxx] 文件名推断）")
    parser.add_argument("--title", default="", help="本子标题（联网失败时手动指定）")
    parser.add_argument("--apply", action="store_true", help="真正执行（默认只预览）")
    parser.add_argument("--undo", default="", help="撤销指定清单，或 latest 撤销最近一次")
    args = parser.parse_args(argv)

    if args.undo:
        log = latest_log() if args.undo == "latest" else Path(args.undo)
        if log is None or not log.exists():
            print("找不到撤销清单")
            return 2
        restored, errors = undo_log(log)
        print(f"已还原 {restored} 项")
        for error in errors:
            print("  !", error)
        return 0 if not errors else 1

    album = AlbumInfo(args.album_id, args.title) if args.title else None
    if album is None and args.album_id:
        try:
            album = fetch_album_info(args.album_id)
        except Exception as exc:  # noqa: BLE001
            print(f"联网获取本子失败：{exc}", file=sys.stderr)
    try:
        plan = build_plan(args.root, args.album_id or None, album)
    except Exception as exc:  # noqa: BLE001
        print(f"扫描失败：{exc}", file=sys.stderr)
        return 2

    for item in plan.items:
        mark = {"chapter": "重命名", "file": "移动", "keep": "保持", "skip": "跳过"}[item.kind]
        print(f"[{mark}] {Path(item.src).name}")
        if item.dst and item.dst != item.src:
            print(f"        → {Path(item.dst).name}   ({item.reason})")
        else:
            print(f"        {item.reason}")
    for note in plan.notes:
        print("提示：", note)
    print(f"小结：{len(plan.todo)} 项待处理，{len(plan.skipped)} 项跳过")

    if not args.apply or not plan.todo:
        return 0
    done, log = apply_plan(plan)
    print(f"完成 {done} 项，撤销清单：{log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
