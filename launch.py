"""Show startup progress before importing the Windows app and local server."""

import ctypes
from ctypes import wintypes
from threading import Event, Thread


class StartupWindow:
    def __init__(self) -> None:
        self._shown = Event()
        self._closed = Event()
        self._thread = Thread(target=self._show, daemon=True, name="startup-window")
        self._thread.start()
        self._shown.wait(timeout=1)

    def close(self) -> None:
        self._closed.set()
        self._thread.join(timeout=1)

    def _show(self) -> None:
        user = ctypes.windll.user32
        create = user.CreateWindowExW
        create.argtypes = (
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        )
        create.restype = wintypes.HWND
        user.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
        user.UpdateWindow.argtypes = (wintypes.HWND,)
        user.DestroyWindow.argtypes = (wintypes.HWND,)
        user.SendMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        system = ctypes.windll.kernel32
        system.GetModuleHandleW.restype = wintypes.HINSTANCE
        instance = system.GetModuleHandleW(None)
        russian = (system.GetUserDefaultUILanguage() & 0x3FF) == 0x19
        message = "Запускаем локальный обмен…" if russian else "Starting local sharing…"
        width, height = 350, 116
        x = (user.GetSystemMetrics(0) - width) // 2
        y = (user.GetSystemMetrics(1) - height) // 2
        window = create(0x80, "Static", "Drop", 0x80C00000,  # Tool window, popup with caption
                        x, y, width, height, None, None, instance, None)
        try:
            if not window:
                return
            label = create(0, "Static", message, 0x50000201,
                           8, 4, width - 32, 34, window, None, instance, None)
            font = ctypes.windll.gdi32.GetStockObject
            font.restype = wintypes.HANDLE
            user.SendMessageW(label, 0x30, font(17), 1)  # WM_SETFONT, DEFAULT_GUI_FONT
            ctypes.windll.comctl32.InitCommonControls()
            bar = create(0, "msctls_progress32", None, 0x50000008,
                         26, 45, width - 68, 8, window, None, instance, None)
            if bar:
                user.SendMessageW(bar, 0x040A, 1, 33)  # PBM_SETMARQUEE
            user.ShowWindow(window, 4)  # SW_SHOWNOACTIVATE
            user.UpdateWindow(window)
            self._shown.set()
            pending = wintypes.MSG()
            while not self._closed.wait(0.02):
                while user.PeekMessageW(ctypes.byref(pending), None, 0, 0, 1):
                    user.TranslateMessage(ctypes.byref(pending))
                    user.DispatchMessageW(ctypes.byref(pending))
        finally:
            if window:
                user.DestroyWindow(window)
            self._shown.set()


def launch() -> None:
    startup = StartupWindow()
    try:
        from gui import main

        main(startup.close)
    finally:
        startup.close()


if __name__ == "__main__":
    launch()
