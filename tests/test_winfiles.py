from pathlib import Path

import winfiles


def test_open_downloads_passes_the_directory_to_explorer(monkeypatch):
    windows = Path("C:/Windows")
    downloads = Path("C:/Test Profile/Downloads/Drop")
    monkeypatch.setenv("SystemRoot", str(windows))
    calls = []
    monkeypatch.setattr(winfiles.subprocess, "Popen",
                        lambda argv, cwd: calls.append((argv, cwd)))

    winfiles.open_in_explorer(downloads)

    assert calls == [
        ([str(windows / "explorer.exe"), str(downloads) + winfiles.os.sep], windows)
    ]
