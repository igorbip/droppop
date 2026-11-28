"""Assemble third-party notices for the portable Windows bundle."""
from importlib.metadata import distribution
from pathlib import Path
import shutil
import sys

RUNTIME_PACKAGES = (
    "aiohttp", "aiohappyeyeballs", "aiosignal", "attrs", "bottle", "cffi", "clr_loader",
    "colorama", "frozenlist", "idna", "multidict", "propcache", "psutil", "pycparser",
    "pyinstaller", "pyperclip", "pythonnet", "pywebview", "qrcode", "typing_extensions", "yarl",
)


def copy_notices(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", destination / "Python-LICENSE.txt")
    for package in RUNTIME_PACKAGES:
        dist = distribution(package)
        found = False
        for file in dist.files or ():
            if file.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
                target = destination / package / Path(*file.parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(dist.locate_file(file), target)
                found = True
        if not found:
            raise RuntimeError(f"No license file found for {package} {dist.version}")

    for file in (Path(__file__).resolve().parent / "licenses").glob("*.txt"):
        shutil.copyfile(file, destination / file.name)


if __name__ == "__main__":
    copy_notices(Path(sys.argv[1]))
