# Drop

Share text and files between a Windows PC and a phone over your local Wi-Fi.

**[Download Drop.exe for Windows x64](https://github.com/igorbip/droppop/releases/latest/download/Drop.exe)** · [Русский](README.ru.md) · [Releases](https://github.com/igorbip/droppop/releases)

## Get started

1. Download **Drop.exe** and double-click it. It runs as a single file.
2. Connect your iPhone or Android phone to the same Wi-Fi as your PC, then scan the QR code in Drop. If Windows provides the Wi-Fi name, Drop shows it above the QR code.
3. Send text or choose files from either device. On Windows you can also drag files into the window.

Drop opens in the phone’s browser. If Windows Firewall asks for access, allow Drop on private networks.

![Drop on Windows and in a phone browser with a sample conversation and photo](docs/drop-preview.png)

## Text, files, and photos

- Select part of a message or tap **Copy** to copy the whole message.
- Files you receive on Windows go to **Drop** inside your Windows **Downloads** folder. Use **Downloads folder** to open it in File Explorer. On your phone, tap a file to download it or choose **Download ZIP** for a batch.
- On Windows, use **Open** to view a photo or video, or **Show in folder** to select a file in Explorer. **Remove from list** removes the shared entry and keeps the file on disk.
- On an iPhone, tap **Open photo**, hold the image, and choose **Save to Photos** from Safari’s menu.
- Use **Theme** to switch between Light and Black. Use **EN / RU** to change the language.

## Connection and startup

- An Ethernet-connected PC works too when the phone is on the same local network. Guest Wi-Fi may block device-to-device connections.
- The QR code is for the current session. Reopen Drop after switching networks and scan the new code. Anyone on the same network with the session link can use it until you close Drop.
- The Windows x64 executable is unsigned, so Windows may show a SmartScreen warning. Drop uses Microsoft Edge WebView2, which comes with Windows 11. If WebView2 is missing, Drop offers to open Microsoft’s download page.

## Build from source

Use 64-bit Python 3.13 and PowerShell on Windows.

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe launch.py
~~~

For tests and the optional terminal interface:

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe drop.py
~~~

Build the single-file release in a fresh environment:

~~~powershell
py -3.13 -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r requirements-build.txt
.\build.ps1 -Python .\.venv-build\Scripts\python.exe
~~~

The executable is written to **dist/Drop.exe**.

[MIT License](LICENSE)
