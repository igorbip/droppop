import ctypes
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import winfiles


@pytest.mark.parametrize("is_folder", [True, False])
def test_open_downloads_requires_a_resolved_shell_folder(monkeypatch, is_folder):
    downloads = Path("C:/Test Profile/Downloads/Drop")
    ole32 = Mock()
    ole32.CoInitializeEx.return_value = 0
    item_id = 1234

    def parse(path, bind_context, item, wanted, attributes):
        assert path == str(downloads) and wanted == winfiles.SFGAO_FOLDER
        ctypes.cast(item, ctypes.POINTER(ctypes.c_void_p)).contents.value = item_id
        if is_folder:
            ctypes.cast(attributes, ctypes.POINTER(ctypes.wintypes.ULONG)).contents.value = wanted
        return 0

    def execute(request):
        info = ctypes.cast(request, ctypes.POINTER(winfiles.ShellExecuteInfo)).contents
        assert (info.lpVerb, info.hwnd, info.lpIDList) == ("explore", 42, item_id)
        assert info.lpFile is None
        return True

    shell32 = SimpleNamespace(SHParseDisplayName=parse, ShellExecuteExW=Mock(side_effect=execute))
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(ole32=ole32), raising=False)
    monkeypatch.setattr(ctypes, "WinDLL", lambda *args, **kwargs: shell32, raising=False)

    if is_folder:
        winfiles.open_in_explorer(downloads, owner=42)
        shell32.ShellExecuteExW.assert_called_once()
    else:
        with pytest.raises(NotADirectoryError):
            winfiles.open_in_explorer(downloads, owner=42)
        shell32.ShellExecuteExW.assert_not_called()

    assert ole32.CoTaskMemFree.call_args.args[0].value == item_id
    ole32.CoUninitialize.assert_called_once()
