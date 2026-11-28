from types import SimpleNamespace

import pytest

import netutil
from netutil import pick_best_ip, pick_lan_ip, qr_unicode


def test_prefers_physical_over_virtual(monkeypatch):
    monkeypatch.setattr(netutil, "_interface_pairs", lambda: [
        ("192.168.24.7", "VPN adapter"),
        ("10.12.3.5", "Ethernet"),
        ("169.254.1.7", "Local adapter"),
    ])
    assert pick_lan_ip() == "10.12.3.5"


def test_virtual_only_gives_localhost(monkeypatch):
    monkeypatch.setattr(netutil, "_interface_pairs", lambda: [("10.12.3.5", "VPN")])
    assert pick_lan_ip() == "127.0.0.1"


def test_skips_disconnected_interfaces(monkeypatch):
    up = SimpleNamespace(isup=True)
    down = SimpleNamespace(isup=False)
    monkeypatch.setattr(netutil.psutil, "net_if_stats", lambda: {"Ethernet": down, "Wi-Fi": up})
    monkeypatch.setattr(netutil.psutil, "net_if_addrs", lambda: {
        "Ethernet": [SimpleNamespace(family=netutil.socket.AF_INET, address="192.168.1.8")],
        "Wi-Fi": [SimpleNamespace(family=netutil.socket.AF_INET, address="10.1.0.4")],
    })
    assert pick_lan_ip() == "10.1.0.4"


def test_prefers_192_168_over_other_ranges():
    assert pick_best_ip(["10.1.0.4", "192.168.1.42", "100.64.0.5"]) == "192.168.1.42"


def test_accepts_link_local_if_needed():
    assert pick_best_ip(["169.254.1.1", "100.64.0.5"]) == "169.254.1.1"


def test_172_private_range_only():
    assert pick_best_ip(["172.32.0.1", "172.20.0.1"]) == "172.20.0.1"


def test_public_addresses_are_ignored():
    assert pick_best_ip(["198.51.100.7", "203.0.113.42"]) == "127.0.0.1"


def test_skips_loopback():
    assert pick_best_ip(["127.0.0.1", "192.168.0.3"]) == "192.168.0.3"


def test_empty_gives_localhost():
    assert pick_best_ip([]) == "127.0.0.1"


@pytest.mark.parametrize("name", ["Домашняя сеть <5G> ", ""])
def test_connected_wifi_returns_the_reported_name(monkeypatch, name):
    monkeypatch.setattr(netutil.sys, "platform", "win32")
    monkeypatch.setenv("SystemRoot", "C:/Windows")
    monkeypatch.setattr(netutil.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)

    def query(command, **options):
        assert "192.168.1.42" in command[-1]
        assert options["encoding"] == "utf-8" and options["timeout"] > 0
        return SimpleNamespace(stdout=name)

    monkeypatch.setattr(netutil.subprocess, "run", query)
    assert netutil.connected_wifi_name("192.168.1.42") == name


def test_wifi_lookup_failure_keeps_the_generic_hint(monkeypatch):
    monkeypatch.setattr(netutil.sys, "platform", "win32")
    monkeypatch.setenv("SystemRoot", "C:/Windows")
    monkeypatch.setattr(netutil.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)

    def query(command, **options):
        raise netutil.subprocess.TimeoutExpired(command, options["timeout"])

    monkeypatch.setattr(netutil.subprocess, "run", query)
    assert netutil.connected_wifi_name("192.168.1.42") == ""


def test_qr_unicode_renders_halfblocks():
    art = qr_unicode("http://192.168.1.42:8765/b/abcd")
    lines = art.splitlines()
    assert len(lines) > 10
    assert len({len(line) for line in lines}) == 1
    assert set("".join(lines)) <= set("▀▄█ ")
