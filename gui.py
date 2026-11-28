"""Windows window and local sharing session."""
from __future__ import annotations

import asyncio
import ctypes
from ctypes.wintypes import DWORD, HWND
import html
import json
import locale
import os
from pathlib import Path
import secrets
import tempfile
import threading
from collections.abc import Callable
from urllib.parse import urlsplit

import pyperclip
import webview

from board import Board
from netutil import connected_wifi_name, pick_lan_ip
from server import start_server
from winfiles import download_directory, open_in_explorer

HERE = Path(__file__).resolve().parent
DOWNLOADS = download_directory()
THEMES = ("light", "dark")
SETTINGS = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "Drop" / "settings.json"


def system_language() -> str:
    selected = locale.getlocale()[0] or ""
    return "ru" if selected.lower().startswith(("ru", "russian")) else "en"


def load_settings() -> dict:
    try:
        saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    if not isinstance(saved, dict):
        saved = {}
    language = saved.get("language")
    theme = saved.get("theme")
    return {
        "language": language if language in ("en", "ru") else system_language(),
        "theme": theme if theme in THEMES else "light",
    }


class Drop:
    def __init__(self) -> None:
        self.board = Board()
        self.token = secrets.token_hex(16)
        self.settings = load_settings()
        self.state = {"desk": secrets.token_hex(16), "lan_url": ""}
        self.ready = threading.Event()
        self.stop_requested = threading.Event()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.port: int | None = None
        self.error = ""
        self._settings_lock = threading.Lock()

    def serve_forever(self) -> None:
        try:
            with tempfile.TemporaryDirectory(prefix="drop-session-") as outgoing:
                self.state["outgoing"] = outgoing
                asyncio.run(self._serve())
        except Exception as exc:
            self.error = str(exc)
        finally:
            self.ready.set()

    async def _serve(self) -> None:
        self._stop = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        ip = pick_lan_ip()
        runner, self.port = await start_server(
            self.board, self.token, os.fspath(DOWNLOADS), state=self.state, lan_host=ip,
        )
        if ip != "127.0.0.1":
            self.state["lan_url"] = f"http://{ip}:{self.port}/b/{self.token}"
        self.ready.set()
        try:
            if not self.stop_requested.is_set():
                await self._stop.wait()
        finally:
            await runner.cleanup()

    def set_preference(self, key: str, value) -> bool:
        valid = (
            (key == "language" and value in ("en", "ru"))
            or (key == "theme" and value in THEMES)
        )
        if not valid:
            return False
        with self._settings_lock:
            updated = {**self.settings, key: value}
            temporary = None
            try:
                SETTINGS.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=SETTINGS.parent, delete=False
                ) as file:
                    temporary = Path(file.name)
                    json.dump(updated, file)
                temporary.replace(SETTINGS)
            except OSError:
                return False
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            self.settings = updated
        return True

    def shutdown(self) -> None:
        self.stop_requested.set()
        if self.loop and not self.loop.is_closed():
            try:
                self.loop.call_soon_threadsafe(self._stop.set)
            except RuntimeError:
                pass  # The loop closed between the check and the call.


def copy_text(text: str) -> bool:
    try:
        pyperclip.copy(text)
        return True
    except pyperclip.PyperclipException:
        return False


DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36


def set_caption_theme(handle: int, theme: str) -> None:
    dark = theme == "dark"
    set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
    for attribute, value in (
        (DWMWA_USE_IMMERSIVE_DARK_MODE, int(dark)),
        (DWMWA_CAPTION_COLOR, 0x000000 if dark else 0xFFFFFF),
        (DWMWA_TEXT_COLOR, 0xFFFFFF if dark else 0x161616),
    ):
        color_or_flag = DWORD(value)
        set_attribute(HWND(handle), attribute, ctypes.byref(color_or_flag), ctypes.sizeof(color_or_flag))


class Api:
    def __init__(self, drop: Drop) -> None:
        self.drop = drop
        self._window_handle: int | None = None

    def _window_created(self, window: webview.Window) -> None:
        self._window_handle = window.native.Handle.ToInt64()
        set_caption_theme(self._window_handle, self.drop.settings["theme"])

    def pick_files(self) -> list[str]:
        paths = webview.windows[0].create_file_dialog(webview.FileDialog.OPEN, allow_multiple=True)
        return list(paths or ())

    def copy(self, text: str) -> bool:
        return copy_text(text)

    def get_settings(self) -> dict:
        with self.drop._settings_lock:
            return self.drop.settings.copy()

    def get_wifi_name(self) -> str:
        address = urlsplit(self.drop.state["lan_url"]).hostname or ""
        return connected_wifi_name(address)

    def set_preference(self, key: str, value) -> bool:
        if not self.drop.set_preference(key, value):
            return False
        if key == "theme" and self._window_handle is not None:
            set_caption_theme(self._window_handle, value)
        return True

    def open_downloads(self) -> bool:
        try:
            DOWNLOADS.mkdir(parents=True, exist_ok=True)
            open_in_explorer(DOWNLOADS, owner=self._window_handle)
            return True
        except OSError:
            return False

    def reveal_item(self, item_id: str) -> bool:
        item = self.drop.board.get(item_id)
        if item is None or not item.path or not os.path.isfile(item.path):
            return False
        try:
            open_in_explorer(Path(item.path), select=True)
            return True
        except OSError:
            return False

    def open_media(self, item_id: str) -> bool:
        item = self.drop.board.get(item_id)
        if item is None or not item.can_open_media() or not os.path.isfile(item.path):
            return False
        try:
            os.startfile(item.path)
            return True
        except OSError:
            return False


def webview_available() -> bool:
    loader_path = (
        Path(webview.__file__).resolve().parent
        / "lib" / "runtimes" / "win-x64" / "native" / "WebView2Loader.dll"
    )
    try:
        loader = ctypes.WinDLL(os.fspath(loader_path))
        get_version = loader.GetAvailableCoreWebView2BrowserVersionString
    except (OSError, AttributeError):
        return False
    get_version.argtypes = (ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p))
    get_version.restype = ctypes.c_long
    version = ctypes.c_void_p()
    status = get_version(webview.settings["WEBVIEW2_RUNTIME_PATH"], ctypes.byref(version))
    available = status == 0 and version.value is not None
    if version.value:
        ctypes.windll.ole32.CoTaskMemFree(version)
    return available


def offer_webview_download(language: str) -> None:
    message = (
        "Для запуска Drop нужен Microsoft Edge WebView2 Runtime. "
        "Открыть страницу загрузки Microsoft?"
        if language == "ru" else
        "Drop needs the Microsoft Edge WebView2 Runtime. Open the Microsoft download page?"
    )
    yes_no_prompt = 0x04 | 0x40 | 0x100  # Yes/No, information icon, No by default.
    if ctypes.windll.user32.MessageBoxW(None, message, "Drop", yes_no_prompt) == 6:
        os.startfile("https://developer.microsoft.com/microsoft-edge/webview2/#download-section")


def main(startup_finished: Callable[[], None] | None = None) -> None:
    drop = Drop()
    if not webview_available():
        if startup_finished:
            startup_finished()
        offer_webview_download(drop.settings["language"])
        return
    worker = threading.Thread(target=drop.serve_forever, daemon=True, name="server")
    worker.start()
    try:
        if not drop.ready.wait(15) or drop.port is None:
            message = (
                "Не удалось запустить Drop. Закройте другие экземпляры приложения и попробуйте снова."
                if drop.settings["language"] == "ru" else
                "Could not start Drop. Close any other Drop windows and try again."
            )
            details = html.escape(drop.error)
            window = webview.create_window("Drop", html=f"<h2>{message}</h2><p>{details}</p>", width=560, height=260)
            if startup_finished:
                window.events.shown += startup_finished
            webview.start(gui="edgechromium")
            return

        url = f"http://127.0.0.1:{drop.port}/desk/{drop.state['desk']}"
        api = Api(drop)
        window = webview.create_window(
            "Drop", url, js_api=api, width=960, height=690, min_size=(560, 500),
            text_select=True,
            background_color="#000000" if drop.settings["theme"] == "dark" else "#f4f6f8",
        )
        window.events.before_show += api._window_created
        window.events.closed += drop.shutdown
        if startup_finished:
            window.events.shown += startup_finished
        webview.start(gui="edgechromium", icon=os.fspath(HERE / "drop.ico"))
    finally:
        drop.shutdown()
        worker.join(timeout=7)


if __name__ == "__main__":
    main()
