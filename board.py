"""In-memory board shared between the TUI and the phone web page."""
from __future__ import annotations

import asyncio
import os
import re
import secrets
import time
from dataclasses import dataclass, field

_URI_RE = re.compile(r"[a-zA-Z][\w+.-]*://")
_PREVIEW_TYPES = {
    ".avif": "image/avif",
    ".gif": "image/gif",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
_OTHER_MEDIA_EXTENSIONS = {".bmp", ".tif", ".tiff", ".mp4", ".m4v", ".mov", ".avi", ".mkv", ".webm", ".wmv", ".3gp"}


def _unwrap_uri(text: str) -> str:
    """Склеивает URI, разорванный переносами при копировании из терминала/чата.

    Терминалы и чаты ломают длинные ссылки (https://…) на несколько
    строк с отступами. Если первая строка начинается со схемы, а продолжения —
    обрывки без пробелов и без своей схемы, это один URI: склеиваем.
    """
    lines = [line.strip() for line in text.splitlines()]
    if len(lines) < 2 or not _URI_RE.match(lines[0]):
        return text
    if any(not line or re.search(r"\s", line) or _URI_RE.match(line)
           for line in lines[1:]):
        return text
    return "".join(lines)


@dataclass
class Item:
    id: str
    kind: str  # "text" | "file"
    source: str  # "pc" | "phone"
    ts: float
    text: str = ""
    path: str = ""
    name: str = ""
    size: int = 0

    def preview_type(self) -> str | None:
        if self.kind == "file":
            return _PREVIEW_TYPES.get(os.path.splitext(self.name)[1].lower())
        return None

    def can_open_media(self) -> bool:
        suffix = os.path.splitext(self.name)[1].lower()
        return self.kind == "file" and (suffix in _PREVIEW_TYPES or suffix in _OTHER_MEDIA_EXTENSIONS)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "kind": self.kind,
            "source": self.source,
            "ts": self.ts,
            "text": self.text,
            "name": self.name,
            "size": self.size,
            "preview": self.preview_type() is not None,
            "open_media": self.can_open_media(),
        }


@dataclass
class Board:
    items: list[Item] = field(default_factory=list)  # newest first
    on_change: object = None  # sync callback for the TUI
    _subs: list[asyncio.Queue] = field(default_factory=list)

    def add_text(self, text: str, *, source: str) -> Item:
        # внешние пробелы/переводы строк ломают вставку кодов и команд — режем,
        # внутренние переводы строк сохраняем (кроме разорванных ссылок);
        # \r из вставки в Windows Terminal приводим к \n
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        item = Item(id=secrets.token_hex(4), kind="text", source=source,
                    ts=time.time(), text=_unwrap_uri(text))
        self._insert(item)
        return item

    def add_file(self, path: str, *, source: str) -> Item:
        item = Item(id=secrets.token_hex(4), kind="file", source=source,
                    ts=time.time(), path=path,
                    name=os.path.basename(path), size=os.path.getsize(path))
        self._insert(item)
        return item

    def get(self, item_id: str) -> Item | None:
        return next((i for i in self.items if i.id == item_id), None)

    def remove(self, item_id: str) -> bool:
        item = self.get(item_id)
        if item is None:
            return False
        self.items.remove(item)
        self._emit({"op": "remove", "id": item_id})
        return True

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subs.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        if q in self._subs:
            self._subs.remove(q)

    def _insert(self, item: Item) -> None:
        self.items.insert(0, item)
        self._emit({"op": "add", "item": item.to_dict()})

    def _emit(self, event: dict) -> None:
        for q in self._subs:
            q.put_nowait(event)
        if self.on_change is not None:
            self.on_change()
