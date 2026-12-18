"""Live Network Monitor Tool (PRD Section 6 - Module 2, Phase 1).

Tracks lightweight real-time upload/download throughput via psutil delta counters,
online/local/offline status across IPv4 and IPv6, Ethernet & Wi-Fi detection,
link speed, local IP, and Windows Wi-Fi SSID (cached for low CPU usage).
"""

from __future__ import annotations

from datetime import datetime
import ipaddress
import os
import re
import socket
import subprocess
import threading
import time
from typing import Any

import httpx
import psutil

from backend.database import get_cache_entry, set_cache

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_LOCK = threading.Lock()

_META_CACHE_TTL_SECONDS = 4.0
_WIFI_SSID_CACHE_TTL_SECONDS = 12.0

_initial_io = psutil.net_io_counters()
_NET_STATE: dict[str, Any] = {
    "ts": time.monotonic(),
    "bytes_sent": _initial_io.bytes_sent if _initial_io else 0,
    "bytes_recv": _initial_io.bytes_recv if _initial_io else 0,
    "last_down_bps": 0.0,
    "last_up_bps": 0.0,
}

_META_CACHE: dict[str, Any] = {
    "ts": 0.0,
    "ssid": None,
    "connection_type": "Unknown",
    "status": "offline",
    "local_ip": None,
    "ipv4": None,
    "ipv6": None,
    "ip_version": None,
    "interface_name": None,
    "link_speed_mbps": None,
    "link_speed_display": None,
    "is_online": False,
    "is_connected": False,
    "ethernet_connected": False,
}

_WIFI_SSID_CACHE: dict[str, Any] = {
    "ts": 0.0,
    "interface_name": None,
    "ssid": None,
}

_VPN_KEYWORDS = (
    "vpn",
    "wireguard",
    "tailscale",
    "zerotier",
    "wintun",
    "tap-",
    "tap0",
    "tun",
    "nordlynx",
    "cloudflare",
    "warp",
    "openvpn",
    "hamachi",
    "radmin",
    "cisco anyconnect",
    "fortinet",
)

_VIRTUAL_NON_PHYSICAL_KEYWORDS = (
    "loopback",
    "vethernet",
    "vmware",
    "virtualbox",
    "vbox",
    "hyper-v",
    "wsl",
    "docker",
    "container",
    "bluetooth",
    "teredo",
    "isatap",
    "6to4",
    "pseudo",
    "npcap",
    "virtual",
) + _VPN_KEYWORDS


def format_rate(bps: float) -> str:
    """Format bytes/second into human-readable B/s, KB/s, or MB/s."""
    value = max(0.0, float(bps))
    if value >= 1024 * 1024:
        return f"{value / (1024 * 1024):.2f} MB/s"
    if value >= 1024:
        return f"{value / 1024:.1f} KB/s"
    return f"{int(round(value))} B/s"


def format_link_speed(speed_mbps: int | None) -> str | None:
    """Format NIC link speed in Mbps into human-readable Mbps / Gbps."""
    if not speed_mbps or speed_mbps <= 0:
        return None
    if speed_mbps >= 1000:
        if speed_mbps % 1000 == 0:
            return f"{speed_mbps // 1000} Gbps"
        return f"{speed_mbps / 1000:.1f} Gbps"
    return f"{int(speed_mbps)} Mbps"


def _normalize_ip(raw: str | None) -> str | None:
    if not raw:
        return None
    clean = raw.split("%", 1)[0].strip()
    if not clean:
        return None
    try:
        return str(ipaddress.ip_address(clean))
    except ValueError:
        return clean.lower()


def _parse_ip(raw: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not raw:
        return None
    clean = raw.split("%", 1)[0].strip()
    if not clean:
        return None
    try:
        return ipaddress.ip_address(clean)
    except ValueError:
        return None


def _is_routable_ip(raw: str | None) -> bool:
    addr = _parse_ip(raw)
    if addr is None:
        return False
    if addr.is_loopback or addr.is_unspecified or addr.is_link_local or addr.is_multicast:
        return False
    return True


def _detect_routed_ip(family: int, targets: tuple[str, ...]) -> str | None:
    """Query the OS routing table via a zero-packet UDP connect for IPv4 or IPv6."""
    for host in targets:
        try:
            with socket.socket(family, socket.SOCK_DGRAM) as sock:
                sock.settimeout(0.5)
                sock.connect((host, 80))
                raw_ip = sock.getsockname()[0]
                clean = _normalize_ip(raw_ip)
                if clean and _is_routable_ip(clean):
                    return clean
        except OSError:
            continue
    return None


def _detect_local_ip() -> str | None:
    """Return routed IPv4 if available, else routed IPv6."""
    return (
        _detect_routed_ip(socket.AF_INET, ("1.1.1.1", "8.8.8.8"))
        or _detect_routed_ip(
            socket.AF_INET6,
            ("2606:4700:4700::1111", "2001:4860:4860::8888"),
        )
    )


def _is_virtual_or_non_physical(name: str) -> bool:
    low = (name or "").strip().lower()
    if not low or low == "lo":
        return True
    # Windows Microsoft Wi-Fi Direct Virtual Adapter uses "Local Area Connection* N"
    if "local area connection*" in low:
        return True
    return any(kw in low for kw in _VIRTUAL_NON_PHYSICAL_KEYWORDS)


def _classify_interface_name(name: str) -> str:
    """Classify an OS network adapter name into Ethernet, Wi-Fi, VPN, Cellular, Bluetooth, or Online."""
    low = (name or "").strip().lower()
    if not low:
        return "Online"
    if "wi-fi" in low or "wifi" in low or "wlan" in low or "wireless" in low:
        return "Wi-Fi"
    if any(kw in low for kw in _VPN_KEYWORDS):
        return "VPN"
    if "bluetooth" in low:
        return "Bluetooth"
    if "cellular" in low or "mobile" in low or "wwan" in low or "rmnet" in low:
        return "Cellular"
    if (
        "ethernet" in low
        or "ndis" in low
        or "usb" in low
        or re.match(r"^(eth|enp|eno|ens|enx|en)\d", low)
        or (low.startswith("local area connection") and "*" not in low)
        or ("lan" in low and "wlan" not in low and "*" not in low)
    ):
        return "Ethernet"
    return "Online"


def _find_interface_by_ip(
    target_ip: str | None,
    addrs_map: dict[str, list[Any]],
) -> str | None:
    norm_target = _normalize_ip(target_ip)
    if not norm_target:
        return None
    for iface_name, addr_list in addrs_map.items():
        for snic in addr_list:
            if snic.family not in (socket.AF_INET, socket.AF_INET6):
                continue
            if _normalize_ip(snic.address) == norm_target:
                return iface_name
    return None


def _pick_interface_ips(
    iface_name: str,
    addrs_map: dict[str, list[Any]],
) -> tuple[str | None, str | None, str | None]:
    """Return (best_display_ip, routable_ipv4, routable_ipv6) for a specific interface."""
    routable_v4: str | None = None
    link_local_v4: str | None = None
    routable_v6: str | None = None

    for snic in addrs_map.get(iface_name, ()):
        addr = _parse_ip(snic.address)
        if addr is None or addr.is_loopback or addr.is_unspecified or addr.is_multicast:
            continue
        if isinstance(addr, ipaddress.IPv4Address):
            if addr.is_link_local:
                if link_local_v4 is None:
                    link_local_v4 = str(addr)
            elif routable_v4 is None:
                routable_v4 = str(addr)
        elif isinstance(addr, ipaddress.IPv6Address):
            if not addr.is_link_local and routable_v6 is None:
                routable_v6 = str(addr)

    best_ip = routable_v4 or routable_v6 or link_local_v4
    return best_ip, routable_v4, routable_v6


def _detect_wifi_ssid_windows(interface_name: str | None = None) -> str | None:
    if os.name != "nt":
        return None
    now = time.monotonic()
    with _LOCK:
        if (
            now - _WIFI_SSID_CACHE["ts"] < _WIFI_SSID_CACHE_TTL_SECONDS
            and _WIFI_SSID_CACHE["interface_name"] == interface_name
        ):
            return _WIFI_SSID_CACHE["ssid"]

    detected_ssid: str | None = None
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            timeout=2.0,
            creationflags=_CREATE_NO_WINDOW,
        )
        if result.returncode == 0 and result.stdout:
            current_name: str | None = None
            current_connected = False
            fallback_ssid: str | None = None
            target_low = (interface_name or "").strip().lower()

            for line in result.stdout.splitlines():
                name_match = re.match(r"^\s*Name\s*:\s*(.+)$", line, flags=re.IGNORECASE)
                if name_match:
                    current_name = name_match.group(1).strip()
                    current_connected = False
                    continue

                state_match = re.match(r"^\s*State\s*:\s*(.+)$", line, flags=re.IGNORECASE)
                if state_match:
                    state_val = state_match.group(1).strip().lower()
                    current_connected = state_val == "connected" or "terhubung" in state_val
                    continue

                # Match "    SSID                   : MyWifi" but NOT "BSSID"
                ssid_match = re.match(r"^\s*SSID\s*:\s*(.+)$", line, flags=re.IGNORECASE)
                if ssid_match:
                    ssid = ssid_match.group(1).strip()
                    if ssid:
                        if target_low and current_name and current_name.lower() == target_low:
                            detected_ssid = ssid
                            break
                        if current_connected or fallback_ssid is None:
                            fallback_ssid = ssid

            if detected_ssid is None:
                detected_ssid = fallback_ssid
    except Exception:
        detected_ssid = None

    with _LOCK:
        _WIFI_SSID_CACHE["ts"] = now
        _WIFI_SSID_CACHE["interface_name"] = interface_name
        _WIFI_SSID_CACHE["ssid"] = detected_ssid
    return detected_ssid


def _find_active_physical_interfaces(
    stats_map: dict[str, Any],
    addrs_map: dict[str, list[Any]],
) -> list[tuple[str, str, int]]:
    """Return active non-virtual physical interfaces as (name, kind, speed_mbps)."""
    found: list[tuple[str, str, int]] = []
    for name, st in stats_map.items():
        if not st.isup:
            continue
        if _is_virtual_or_non_physical(name):
            continue
        kind = _classify_interface_name(name)
        if kind not in ("Ethernet", "Wi-Fi", "Cellular"):
            continue
        speed = int(st.speed) if getattr(st, "speed", 0) and st.speed > 0 else 0
        best_ip, _, _ = _pick_interface_ips(name, addrs_map)
        if speed > 0 or best_ip is not None:
            found.append((name, kind, speed))
    # Prioritize Ethernet over Wi-Fi, and higher link speeds first
    priority = {"Ethernet": 0, "Wi-Fi": 1, "Cellular": 2}
    found.sort(key=lambda item: (priority.get(item[1], 9), -item[2], item[0].lower()))
    return found


def _get_network_metadata() -> dict[str, Any]:
    now = time.monotonic()
    with _LOCK:
        if now - _META_CACHE["ts"] < _META_CACHE_TTL_SECONDS:
            return {k: v for k, v in _META_CACHE.items() if k != "ts"}

    try:
        stats_map = psutil.net_if_stats()
    except Exception:
        stats_map = {}
    try:
        addrs_map = psutil.net_if_addrs()
    except Exception:
        addrs_map = {}

    routed_v4 = _detect_routed_ip(socket.AF_INET, ("1.1.1.1", "8.8.8.8"))
    routed_v6 = _detect_routed_ip(
        socket.AF_INET6,
        ("2606:4700:4700::1111", "2001:4860:4860::8888"),
    )

    iface_v4 = _find_interface_by_ip(routed_v4, addrs_map)
    iface_v6 = _find_interface_by_ip(routed_v6, addrs_map)

    active_physical = _find_active_physical_interfaces(stats_map, addrs_map)
    active_ethernet = next((item for item in active_physical if item[1] == "Ethernet"), None)
    ethernet_connected = active_ethernet is not None

    is_online = bool(routed_v4 or routed_v6)
    is_connected = is_online
    status = "online" if is_online else "offline"

    primary_iface: str | None = None
    conn_type = "Offline"
    local_ip: str | None = None
    ipv4: str | None = routed_v4
    ipv6: str | None = routed_v6
    ssid: str | None = None
    link_speed_mbps: int | None = None

    if is_online:
        # Choose primary routed interface: prefer IPv4's interface unless Ethernet owns IPv6
        if iface_v4 and iface_v6 and iface_v4 != iface_v6:
            kind_v4 = _classify_interface_name(iface_v4)
            kind_v6 = _classify_interface_name(iface_v6)
            if kind_v6 == "Ethernet" and kind_v4 != "Ethernet":
                primary_iface = iface_v6
                local_ip = routed_v6
            else:
                primary_iface = iface_v4
                local_ip = routed_v4
        elif routed_v4:
            primary_iface = iface_v4 or iface_v6
            local_ip = routed_v4
        else:
            primary_iface = iface_v6
            local_ip = routed_v6

        if primary_iface:
            conn_type = _classify_interface_name(primary_iface)
            st = stats_map.get(primary_iface)
            if st and getattr(st, "speed", 0) and st.speed > 0:
                link_speed_mbps = int(st.speed)
            if conn_type == "Ethernet":
                ethernet_connected = True
            elif conn_type == "VPN" and active_ethernet is not None and link_speed_mbps is None:
                link_speed_mbps = active_ethernet[2] or None
        elif active_physical:
            primary_iface, conn_type, speed = active_physical[0]
            link_speed_mbps = speed or None
        else:
            conn_type = "Online"

        if conn_type == "Wi-Fi":
            ssid = _detect_wifi_ssid_windows(primary_iface)
        elif conn_type == "Online":
            # Fallback check if OS adapter naming was non-standard
            detected_ssid = _detect_wifi_ssid_windows(primary_iface)
            if detected_ssid:
                ssid = detected_ssid
                conn_type = "Wi-Fi"
    elif active_physical:
        # Cable or Wi-Fi link is physically connected, but no internet default route yet (LAN/local)
        primary_iface, conn_type, speed = active_physical[0]
        is_connected = True
        status = "local"
        link_speed_mbps = speed or None
        best_ip, iface_routable_v4, iface_routable_v6 = _pick_interface_ips(primary_iface, addrs_map)
        local_ip = best_ip
        ipv4 = iface_routable_v4
        ipv6 = iface_routable_v6
        if conn_type == "Wi-Fi":
            ssid = _detect_wifi_ssid_windows(primary_iface)

    if ipv4 and ipv6:
        ip_version: str | None = "IPv4/IPv6"
    elif ipv4:
        ip_version = "IPv4"
    elif ipv6:
        ip_version = "IPv6"
    else:
        ip_version = None

    meta: dict[str, Any] = {
        "ssid": ssid,
        "connection_type": conn_type,
        "status": status,
        "local_ip": local_ip,
        "ipv4": ipv4,
        "ipv6": ipv6,
        "ip_version": ip_version,
        "interface_name": primary_iface,
        "link_speed_mbps": link_speed_mbps,
        "link_speed_display": format_link_speed(link_speed_mbps),
        "is_online": is_online,
        "is_connected": is_connected,
        "ethernet_connected": ethernet_connected,
    }
    with _LOCK:
        _META_CACHE["ts"] = now
        _META_CACHE.update(meta)
    return meta


def get_network_status() -> dict[str, Any]:
    """Return live upload/download speed, online/local state, Ethernet/Wi-Fi info, and local IP."""
    now = time.monotonic()
    counters = psutil.net_io_counters()

    with _LOCK:
        if counters is None:
            down_bps = 0.0
            up_bps = 0.0
        else:
            elapsed = now - _NET_STATE["ts"]
            if elapsed >= 0.4:
                delta_recv = max(0, counters.bytes_recv - _NET_STATE["bytes_recv"])
                delta_sent = max(0, counters.bytes_sent - _NET_STATE["bytes_sent"])
                down_bps = delta_recv / elapsed
                up_bps = delta_sent / elapsed
                _NET_STATE["ts"] = now
                _NET_STATE["bytes_recv"] = counters.bytes_recv
                _NET_STATE["bytes_sent"] = counters.bytes_sent
                _NET_STATE["last_down_bps"] = down_bps
                _NET_STATE["last_up_bps"] = up_bps
            else:
                down_bps = _NET_STATE["last_down_bps"]
                up_bps = _NET_STATE["last_up_bps"]

    meta = _get_network_metadata()
    return {
        "is_online": meta["is_online"],
        "is_connected": meta["is_connected"],
        "status": meta["status"],
        "connection_type": meta["connection_type"],
        "ethernet_connected": meta["ethernet_connected"],
        "interface_name": meta["interface_name"],
        "link_speed_mbps": meta["link_speed_mbps"],
        "link_speed_display": meta["link_speed_display"],
        "ssid": meta["ssid"],
        "local_ip": meta["local_ip"],
        "ipv4": meta["ipv4"],
        "ipv6": meta["ipv6"],
        "ip_version": meta["ip_version"],
        "download_bps": round(down_bps, 1),
        "upload_bps": round(up_bps, 1),
        "download_display": format_rate(down_bps),
        "upload_display": format_rate(up_bps),
    }


_SPEEDTEST_LOCK = threading.Lock()
_SPEEDTEST_CANCEL = threading.Event()
_LAST_SPEEDTEST: dict[str, Any] | None = None
_SPEEDTEST_CACHE_KEY = "speedtest:v1:last"
_SPEEDTEST_TTL_SECONDS = 3600


def cancel_cloudflare_speedtest() -> bool:
    """Signal any in-flight Cloudflare speedtest to stop cleanly."""
    _SPEEDTEST_CANCEL.set()
    return True


def get_last_speedtest() -> dict[str, Any] | None:
    """Return the most recent on-demand Cloudflare speedtest result, if any."""
    global _LAST_SPEEDTEST
    if _LAST_SPEEDTEST is not None:
        return dict(_LAST_SPEEDTEST)
    cached, is_fresh, _ = get_cache_entry(_SPEEDTEST_CACHE_KEY)
    if cached and is_fresh:
        _LAST_SPEEDTEST = dict(cached)
        return dict(cached)
    return None


def run_cloudflare_speedtest() -> dict[str, Any]:
    """Run an on-demand internet speedtest via Cloudflare Speed endpoints.

    Strictly on-demand (never polled automatically) to protect bandwidth & CPU.
    Supports cooperative cancellation via `cancel_cloudflare_speedtest()`.
    """
    global _LAST_SPEEDTEST

    if not _SPEEDTEST_LOCK.acquire(blocking=False):
        return {
            "ok": False,
            "busy": True,
            "error": "Speedtest sedang berjalan, tunggu sebentar...",
        }

    _SPEEDTEST_CANCEL.clear()
    try:
        headers = {
            "User-Agent": "RainyDesktopCompanion/0.1-beta",
            "Cache-Control": "no-cache",
        }

        with httpx.Client(timeout=httpx.Timeout(9.0, connect=4.5), follow_redirects=True, headers=headers) as client:
            # 1. Ping & Jitter (1 warm-up + 3 measured samples)
            rtts_ms: list[float] = []
            for idx in range(4):
                if _SPEEDTEST_CANCEL.is_set():
                    return {"ok": False, "cancelled": True, "provider": "Cloudflare", "error": "Speedtest dibatalkan."}
                t0 = time.perf_counter()
                r = client.get(f"https://speed.cloudflare.com/__down?bytes=0&r={idx}_{time.time_ns()}")
                r.raise_for_status()
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                if idx > 0:  # drop TLS/connection warm-up sample
                    rtts_ms.append(elapsed_ms)

            ping_ms = round(min(rtts_ms), 1) if rtts_ms else 0.0
            if len(rtts_ms) >= 2:
                diffs = [abs(rtts_ms[i] - rtts_ms[i - 1]) for i in range(1, len(rtts_ms))]
                jitter_ms = round(sum(diffs) / len(diffs), 1)
            else:
                jitter_ms = 0.0

            if _SPEEDTEST_CANCEL.is_set():
                return {"ok": False, "cancelled": True, "provider": "Cloudflare", "error": "Speedtest dibatalkan."}

            # 2. Download test (up to 10 MB, capped at 5.5 seconds)
            dl_bytes = 0
            dl_budget_s = 5.5
            dl_t0 = time.perf_counter()
            with client.stream(
                "GET",
                f"https://speed.cloudflare.com/__down?bytes=10000000&r={time.time_ns()}",
            ) as resp:
                resp.raise_for_status()
                for chunk in resp.iter_bytes(chunk_size=65536):
                    if _SPEEDTEST_CANCEL.is_set():
                        return {"ok": False, "cancelled": True, "provider": "Cloudflare", "error": "Speedtest dibatalkan."}
                    if not chunk:
                        continue
                    dl_bytes += len(chunk)
                    if (time.perf_counter() - dl_t0) >= dl_budget_s:
                        break
            dl_elapsed = max(0.05, time.perf_counter() - dl_t0)
            download_mbps = round((dl_bytes * 8.0) / (dl_elapsed * 1_000_000.0), 2)

            if _SPEEDTEST_CANCEL.is_set():
                return {"ok": False, "cancelled": True, "provider": "Cloudflare", "error": "Speedtest dibatalkan."}

            # 3. Upload test (2 MB payload)
            ul_size = 2_000_000
            ul_payload = b"\x00" * ul_size
            ul_t0 = time.perf_counter()
            ul_resp = client.post(
                "https://speed.cloudflare.com/__up",
                content=ul_payload,
                headers={**headers, "Content-Type": "application/octet-stream"},
                timeout=httpx.Timeout(9.0, connect=4.5),
            )
            ul_resp.raise_for_status()
            if _SPEEDTEST_CANCEL.is_set():
                return {"ok": False, "cancelled": True, "provider": "Cloudflare", "error": "Speedtest dibatalkan."}
            ul_elapsed = max(0.05, time.perf_counter() - ul_t0)
            upload_mbps = round((ul_size * 8.0) / (ul_elapsed * 1_000_000.0), 2)

        result: dict[str, Any] = {
            "ok": True,
            "provider": "Cloudflare",
            "ping_ms": ping_ms,
            "jitter_ms": jitter_ms,
            "download_mbps": download_mbps,
            "upload_mbps": upload_mbps,
            "download_bytes": dl_bytes,
            "upload_bytes": ul_size,
            "tested_at": datetime.now().strftime("%H:%M:%S"),
        }
        _LAST_SPEEDTEST = result
        set_cache(_SPEEDTEST_CACHE_KEY, result, _SPEEDTEST_TTL_SECONDS)
        return dict(result)
    except Exception as exc:
        if _SPEEDTEST_CANCEL.is_set():
            return {"ok": False, "cancelled": True, "provider": "Cloudflare", "error": "Speedtest dibatalkan."}
        return {
            "ok": False,
            "provider": "Cloudflare",
            "error": f"Speedtest gagal: {type(exc).__name__}",
        }
    finally:
        _SPEEDTEST_CANCEL.clear()
        _SPEEDTEST_LOCK.release()
