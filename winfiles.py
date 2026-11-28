"""Find the Downloads folder and open paths in Windows File Explorer."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
from uuid import UUID


FOLDERID_DOWNLOADS = UUID("374de290-123f-4565-9164-39c4925e467b")
KF_FLAG_DONT_VERIFY = 0x4000
COINIT_APARTMENTTHREADED = 2
SFGAO_FOLDER = 0x20000000
SEE_MASK_INVOKEIDLIST = 0x0000000C
SEE_MASK_NOASYNC = 0x00000100
SEE_MASK_FLAG_NO_UI = 0x00000400
SW_SHOWNORMAL = 1


class ShellExecuteInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD), ("fMask", wintypes.ULONG),
        ("hwnd", wintypes.HWND), ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD), ("hIconOrMonitor", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def download_directory() -> Path:
    """Return Drop's folder under Downloads, including if Windows moved it."""
    if sys.platform == "win32":
        ole32 = ctypes.windll.ole32
        com_status = ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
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


def open_in_explorer(path: Path, *, select: bool = False, owner: int | None = None) -> None:
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    com_status = ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED)
    item = ctypes.c_void_p()
    attributes = wintypes.ULONG()
    try:
        parse = shell32.SHParseDisplayName
        parse.argtypes = (wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                          wintypes.ULONG, ctypes.POINTER(wintypes.ULONG))
        status = parse(os.fspath(path), None, ctypes.byref(item), SFGAO_FOLDER, ctypes.byref(attributes))
        if status < 0:
            raise ctypes.WinError(status)

        if select:
            reveal = shell32.SHOpenFolderAndSelectItems
            reveal.argtypes = (ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, wintypes.DWORD)
            status = reveal(item, 0, None, 0)
            if status < 0:
                raise ctypes.WinError(status)
            return

        if not attributes.value & SFGAO_FOLDER:
            raise NotADirectoryError(os.fspath(path))
        # Open the resolved folder item even if Drop.exe is next to it.
        info = ShellExecuteInfo(cbSize=ctypes.sizeof(ShellExecuteInfo),
                                fMask=SEE_MASK_INVOKEIDLIST | SEE_MASK_NOASYNC | SEE_MASK_FLAG_NO_UI,
                                hwnd=owner, lpVerb="explore", nShow=SW_SHOWNORMAL, lpIDList=item.value)
        execute = shell32.ShellExecuteExW
        execute.argtypes = (ctypes.POINTER(ShellExecuteInfo),)
        if not execute(ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        if item:
            ole32.CoTaskMemFree(item)
        if com_status in (0, 1):
            ole32.CoUninitialize()
