"""Active LAN interface selection and QR rendering."""
from __future__ import annotations

import ipaddress
import os
from pathlib import Path
import socket
import subprocess
import sys

import psutil
import qrcode


_LOCAL_NETWORKS = tuple(ipaddress.IPv4Network(subnet) for subnet in (
    "192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12", "169.254.0.0/16",
))
_VIRTUAL_HINTS = (
    "vpn", "tun", "tap", "wireguard", "tailscale", "zerotier", "hyper-v",
    "vethernet", "vmware", "virtualbox", "vbox", "loopback", "docker",
)


def _interface_pairs() -> list[tuple[str, str]]:
    stats = psutil.net_if_stats()
    return [
        (address.address, name)
        for name, addresses in psutil.net_if_addrs().items()
        if name in stats and stats[name].isup
        for address in addresses
        if address.family == socket.AF_INET
    ]


def _is_virtual(name: str) -> bool:
    return any(hint in name.casefold() for hint in _VIRTUAL_HINTS)


def _rank(address: str) -> int:
    ip = ipaddress.IPv4Address(address)
    return next((rank for rank, network in enumerate(_LOCAL_NETWORKS) if ip in network), len(_LOCAL_NETWORKS))


def pick_best_ip(ips: list[str]) -> str:
    best = min(ips, key=_rank, default="127.0.0.1")
    return best if _rank(best) < len(_LOCAL_NETWORKS) else "127.0.0.1"


def pick_lan_ip() -> str:
    try:
        pairs = _interface_pairs()
    except OSError:
        return "127.0.0.1"
    return pick_best_ip([ip for ip, name in pairs if not _is_virtual(name)])


def connected_wifi_name(address: str) -> str:
    """Look up the SSID of the adapter serving this Drop session."""
    if sys.platform != "win32" or not address:
        return ""
    try:
        address = str(ipaddress.IPv4Address(address))
        powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        # GetConnectedSsid reads the active connection without scanning for Wi-Fi.
        script = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$info = [Windows.Networking.Connectivity.NetworkInformation,Windows,ContentType=WindowsRuntime]
$hostAddress = $info::GetHostNames() | Where-Object { $_.CanonicalName -eq '%s' } | Select-Object -First 1
$adapter = $hostAddress.IPInformation.NetworkAdapter
if ($null -eq $adapter) { return }
foreach ($profile in $info::GetConnectionProfiles()) {
    if ($profile.IsWlanConnectionProfile -and
        $profile.NetworkAdapter.NetworkAdapterId -eq $adapter.NetworkAdapterId -and
        $profile.GetNetworkConnectivityLevel() -ne 'None') {
        [Console]::Write($profile.WlanConnectionProfileDetails.GetConnectedSsid())
        return
    }
}
""" % address
        result = subprocess.run(
            [os.fspath(powershell), "-NoProfile", "-NonInteractive", "-Command", script],
            cwd=powershell.parent, creationflags=subprocess.CREATE_NO_WINDOW,
            capture_output=True, encoding="utf-8", errors="replace", check=True, timeout=4,
        )
        return result.stdout if result.stdout.strip() else ""
    except (KeyError, ValueError, OSError, subprocess.SubprocessError):
        return ""


def qr_svg(url: str) -> str:
    qr = qrcode.QRCode(border=4, box_size=1)
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    parts = [
        f"M{x} {y}h1v1h-1z"
        for y, row in enumerate(matrix)
        for x, dark in enumerate(row)
        if dark
    ]
    size = len(matrix)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'shape-rendering="crispEdges" aria-hidden="true">'
        f'<path d="{"".join(parts)}" fill="currentColor"/></svg>'
    )


def qr_unicode(url: str) -> str:
    qr = qrcode.QRCode(border=2, box_size=1)
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    if len(matrix) % 2:
        matrix.append([False] * len(matrix[0]))
    return "\n".join(
        "".join("█" if top and bottom else "▀" if top else "▄" if bottom else " "
                for top, bottom in zip(upper, lower))
        for upper, lower in zip(matrix[::2], matrix[1::2])
    )
