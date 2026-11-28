"""Optional terminal interface for local sharing."""
from __future__ import annotations

import os
import secrets
import time

import pyperclip
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import Input, Label, ListItem, ListView, Static

from board import Board, Item
from netutil import pick_lan_ip, qr_unicode
from server import start_server
from winfiles import download_directory

DOWNLOADS = os.fspath(download_directory())


def fmt_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024
    return f"{n} B"


def fmt_item(item: Item) -> str:
    icon = "💻" if item.source == "pc" else "📱"
    hhmm = time.strftime("%H:%M", time.localtime(item.ts))
    if item.kind == "file":
        return f"{icon} {hhmm}  📎 {item.name} ({fmt_size(item.size)})"
    text = item.text.replace("\n", " ⏎ ")
    if len(text) > 120:
        text = text[:120] + "…"
    return f"{icon} {hhmm}  {text}"


def _paths_from_paste(text: str) -> list[str]:
    """Пути файлов из вставки/перетаскивания в терминал ("a.mp4" "b.mp4")."""
    stripped = text.strip()
    unquoted = stripped.strip('"').strip("'")
    if os.path.isfile(unquoted):
        return [unquoted]
    import shlex
    try:
        parts = [p.strip('"').strip("'") for p in shlex.split(stripped, posix=False)]
    except ValueError:
        return []
    if parts and all(os.path.isfile(p) for p in parts):
        return parts
    return []


class DropInput(Input):
    """Input: понимает многострочную вставку и файлы, перетащенные в окно.

    Штатный Input берёт из вставки только первую строку — многострочный текст
    отправляем на доску целиком, минуя поле ввода.
    """

    def _on_paste(self, event: events.Paste) -> None:
        app: DropApp = self.app  # type: ignore[assignment]
        paths = _paths_from_paste(event.text)
        if paths:
            event.stop()
            event.prevent_default()
            for p in paths:
                app.board.add_file(p, source="pc")
            app.notify(f"Files shared: {len(paths)}", timeout=4)
        # Windows Terminal при вставке заменяет переводы строк на \r,
        # поэтому проверяем через splitlines, а не поиском "\n"
        elif len(event.text.strip().splitlines()) > 1:
            event.stop()
            event.prevent_default()
            app.board.add_text(event.text, source="pc")
            app.notify("Text shared", timeout=4)
        # иначе ничего не делаем: Textual сам вызовет штатный Input._on_paste
        # следующим по MRO (явный вызов super() привёл бы к двойной вставке)


class DropApp(App):
    TITLE = "Drop"
    CSS = """
    #qr { width: 100%; content-align: center middle; text-align: center;
          padding: 1 0; background: $panel; }
    #url { width: 100%; text-align: center; color: $accent; padding-bottom: 1;
           background: $panel; }
    #feed { height: 1fr; }
    #feed ListItem { padding: 0 1; }
    Input { dock: bottom; }
    """
    BINDINGS = [
        Binding("ctrl+q", "toggle_qr", "Toggle QR"),
        Binding("c", "copy_item", "Copy"),
        Binding("d", "delete_item", "Remove"),
        Binding("ctrl+c", "quit", "Quit", priority=True),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.board = Board()
        self.token = secrets.token_hex(16)
        self.runner = None
        self.port = None
        self.url = ""

    def compose(self) -> ComposeResult:
        yield Vertical(
            Static("", id="qr"),
            Static("Starting…", id="url"),
            ListView(id="feed"),
            DropInput(placeholder="Enter text or drop files to share",
                      id="inp"),
        )

    async def on_mount(self) -> None:
        self.board.on_change = self.refresh_feed
        ip = pick_lan_ip()
        try:
            self.runner, self.port = await start_server(self.board, self.token, DOWNLOADS, lan_host=ip)
        except RuntimeError:
            self.query_one("#url", Static).update("Could not start the local server.")
            return

        if ip == "127.0.0.1":
            self.query_one("#url", Static).update("Connect to a local network and restart Drop.")
        else:
            self.url = f"http://{ip}:{self.port}/b/{self.token}"
            self.query_one("#qr", Static).update(qr_unicode(self.url))
            self.query_one("#url", Static).update(self.url)
        self.query_one("#inp", Input).focus()

    def refresh_feed(self) -> None:
        feed = self.query_one("#feed", ListView)
        feed.clear()
        for item in self.board.items:
            li = ListItem(Label(fmt_item(item), markup=False))
            li.item_id = item.id
            feed.append(li)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        value = event.value.strip().strip('"').strip("'")
        if not value:
            return
        if os.path.isfile(value):
            self.board.add_file(value, source="pc")
        else:
            self.board.add_text(event.value, source="pc")
        event.input.value = ""

    def _selected(self) -> Item | None:
        feed = self.query_one("#feed", ListView)
        child = feed.highlighted_child
        if child is None:
            return None
        return self.board.get(getattr(child, "item_id", ""))

    def action_toggle_qr(self) -> None:
        qr = self.query_one("#qr", Static)
        qr.display = not qr.display

    def action_copy_item(self) -> None:
        item = self._selected()
        if item is None:
            return
        pyperclip.copy(item.text if item.kind == "text" else item.path)
        self.notify("Copied", timeout=3)

    def action_delete_item(self) -> None:
        item = self._selected()
        if item is not None:
            self.board.remove(item.id)

    async def on_unmount(self) -> None:
        if self.runner is not None:
            await self.runner.cleanup()


if __name__ == "__main__":
    DropApp().run()
