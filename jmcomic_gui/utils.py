"""无界面依赖的小工具：车号解析、打开目录等。"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

# 依次匹配：链接中的 /album/123 或 /photo/123、带前缀的 JM123 / P123、裸数字
_URL_RE = re.compile(r"(?i)/(album|photo)/(\d{3,9})")
_PREFIX_RE = re.compile(r"(?i)\b(jm|p)[\s:_-]*(\d{3,9})\b")
_NUM_RE = re.compile(r"(?<!\d)(\d{3,9})(?!\d)")


def parse_id_entries(text: str) -> List[Tuple[str, str]]:
    """从任意文本中提取车号，返回 [(kind, id)]，kind 为 auto/album/photo。

    保持文本中出现顺序，并按 id 去重（链接中的类型优先于裸数字）。
    """
    text = text or ""
    found = []  # (start, kind, id)
    for m in _URL_RE.finditer(text):
        found.append((m.start(), m.group(1).lower(), m.group(2)))
    for m in _PREFIX_RE.finditer(text):
        kind = "album" if m.group(1).lower() == "jm" else "photo"
        found.append((m.start(), kind, m.group(2)))
    for m in _NUM_RE.finditer(text):
        found.append((m.start(), "auto", m.group(1)))

    found.sort(key=lambda x: (x[0], 0 if x[1] != "auto" else 1))

    entries: List[Tuple[str, str]] = []
    seen = set()
    for _, kind, jm_id in found:
        if jm_id in seen:
            continue
        seen.add(jm_id)
        entries.append((kind, jm_id))
    return entries


def open_path(path: str) -> None:
    """在系统文件管理器中打开目录/文件。"""
    p = str(Path(path).expanduser())
    if not os.path.exists(p):
        os.makedirs(p, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(p)  # noqa: S606 - Windows 打开资源管理器
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])


def split_domains(text: str) -> List[str]:
    return [d for d in re.split(r"[,\s;]+", text or "") if d]


def shorten(text: str, limit: int = 80) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def join_tags(tags: Iterable[str], limit: int = 260) -> str:
    s = "、".join(str(t) for t in tags if t)
    return shorten(s, limit)
