"""Find the Downloads folder and open paths in Windows File Explorer."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import subprocess
import sys
from uuid import UUID


FOLDERID_DOWNLOADS = UUID("374de290-123f-4565-9164-39c4925e467b")
KF_FLAG_DONT_VERIFY = 0x4000


def download_directory() -> Path:
    """Return Drop's folder under Downloads, including if Windows moved it."""
    if sys.platform == "win32":
        ole32 = ctypes.windll.ole32
        com_status = ole32.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
        result = ctypes.c_wchar_p()
        folder = (ctypes.c_ubyte * 16).from_buffer_copy(FOLDERID_DOWNLOADS.bytes_le)
        try:
            status = ctypes.windll.shell32.SHGetKnownFolderPath(
                ctypes.byref(folder), KF_FLAG_DONT_VERIFY, None, ctypes.byref(result),
            )
            if status == 0 and result.value:
                return Path(result.value) / "Drop"
        finally:
            if result:
                ole32.CoTaskMemFree(result)
            if com_status in (0, 1):
                ole32.CoUninitialize()
    return Path.home() / "Downloads" / "Drop"


def open_in_explorer(path: Path, *, select: bool = False) -> None:
    windows = Path(os.environ["SystemRoot"])
    # Launch Explorer explicitly. ShellExecute can resolve Downloads\Drop to
    # Downloads\Drop.exe when the portable executable shares the folder's name.
    argument = f"/select,{path}" if select else os.path.join(path, "")
    subprocess.Popen([os.fspath(windows / "explorer.exe"), argument], cwd=windows)
