"""System Telemetry Tool (PRD Section 6 - Module 1).

Collects Windows-safe real-time hardware metrics with low overhead:
- CPU usage, core count, frequency, optional top processes, safe CPU temp check
- RAM used/total/percent
- SSD / disk partitions (cached for low I/O)
- Battery percent, charging status, remaining time (desktop graceful fallback)
- NVIDIA GPU utilization, VRAM, temperature via nvidia-smi (graceful fallback)
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from typing import Any

import psutil

# Prime psutil CPU delta counter on import so first poll is non-blocking
psutil.cpu_percent(interval=None)

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_LOCK = threading.Lock()
_GPU_CACHE: dict[str, Any] = {"ts": 0.0, "data": None, "unavailable_until": 0.0}
_ADAPTER_PROBE: dict[str, Any] = {"checked": False, "name": None, "vendor": "integrated"}
_DISK_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_CPU_TEMP_STATE: dict[str, Any] = {"ts": 0.0, "value": None, "disabled": False}
_PROC_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}


def _round_gb(num_bytes: float) -> float:
    return round(num_bytes / (1024 ** 3), 2)


def _format_duration(seconds: int | None) -> str | None:
    if seconds is None or seconds < 0:
        return None
    hours, rem = divmod(int(seconds), 3600)
    minutes = rem // 60
    if hours > 0:
        return f"{hours}j {minutes}m"
    return f"{minutes}m"


def _get_cpu_temp_safe() -> float | None:
    """Attempt Windows WMI thermal zone read once; disable cleanly if denied."""
    now = time.monotonic()
    with _LOCK:
        if _CPU_TEMP_STATE["disabled"]:
            return None
        if now - _CPU_TEMP_STATE["ts"] < 20.0:
            return _CPU_TEMP_STATE["value"]

    temp_c: float | None = None
    # Non-Windows fallback (in case tested outside Windows)
    if os.name != "nt" and hasattr(psutil, "sensors_temperatures"):
        try:
            temps = psutil.sensors_temperatures()
            for entries in (temps or {}).values():
                if entries:
                    temp_c = round(float(entries[0].current), 1)
                    break
        except Exception:
            temp_c = None
        with _LOCK:
            _CPU_TEMP_STATE["ts"] = now
            _CPU_TEMP_STATE["value"] = temp_c
        return temp_c

    # Windows: MSAcpi_ThermalZoneTemperature usually requires elevation.
    # Try once with a strict timeout; if blocked/empty, stop retrying to keep CPU ~0%.
    try:
        cmd = [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "(Get-CimInstance -Namespace root/WMI -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop | Select-Object -First 1 -ExpandProperty CurrentTemperature)",
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=2.0,
            creationflags=_CREATE_NO_WINDOW,
        )
        raw = (result.stdout or "").strip()
        if result.returncode == 0 and raw:
            # Value is in tenths of Kelvin
            match = re.search(r"\d+", raw)
            if match:
                kelvin_tenths = int(match.group(0))
                celsius = (kelvin_tenths / 10.0) - 273.15
                if 10.0 <= celsius <= 125.0:
                    temp_c = round(celsius, 1)
    except Exception:
        temp_c = None

    with _LOCK:
        _CPU_TEMP_STATE["ts"] = now
        _CPU_TEMP_STATE["value"] = temp_c
        if temp_c is None:
            _CPU_TEMP_STATE["disabled"] = True
    return temp_c


def _detect_windows_video_adapter() -> tuple[str, str]:
    """Detect non-NVIDIA GPU adapter name (AMD/Intel/Integrated) once per process."""
    with _LOCK:
        if _ADAPTER_PROBE["checked"]:
            return (
                str(_ADAPTER_PROBE["name"] or "GPU Terintegrasi"),
                str(_ADAPTER_PROBE["vendor"] or "integrated"),
            )

    adapter_name = "GPU Terintegrasi"
    vendor = "integrated"
    if os.name == "nt":
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name)",
            ]
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=2.5,
                creationflags=_CREATE_NO_WINDOW,
            )
            if res.returncode == 0 and res.stdout:
                names = [
                    line.strip()
                    for line in res.stdout.splitlines()
                    if line.strip() and "microsoft basic" not in line.lower() and "virtual" not in line.lower()
                ]
                if names:
                    # Prefer discrete AMD/NVIDIA/Intel Arc adapter if multiple controllers exist
                    preferred = next(
                        (n for n in names if any(k in n.lower() for k in ("radeon", "rx ", "arc", "geforce", "rtx", "gtx"))),
                        names[0],
                    )
                    adapter_name = preferred
                    low = preferred.lower()
                    if "nvidia" in low or "geforce" in low:
                        vendor = "nvidia"
                    elif "amd" in low or "radeon" in low:
                        vendor = "amd"
                    elif "intel" in low:
                        vendor = "intel"
        except Exception:
            pass

    with _LOCK:
        _ADAPTER_PROBE["checked"] = True
        _ADAPTER_PROBE["name"] = adapter_name
        _ADAPTER_PROBE["vendor"] = vendor
    return adapter_name, vendor


def _build_gpu_fallback() -> dict[str, Any]:
    adapter_name, vendor = _detect_windows_video_adapter()
    return {
        "available": True,
        "metrics_available": False,
        "vendor": vendor,
        "name": adapter_name,
        "utilization_percent": None,
        "memory_used_mb": None,
        "memory_total_mb": None,
        "memory_used_gb": None,
        "memory_total_gb": None,
        "memory_percent": None,
        "temp_c": None,
    }


def _get_gpu_info() -> dict[str, Any]:
    """Query NVIDIA GPU stats via nvidia-smi with cross-vendor AMD/Intel fallback & caching."""
    now = time.monotonic()
    with _LOCK:
        if _GPU_CACHE["data"] is not None and (now - _GPU_CACHE["ts"]) < 1.8:
            return dict(_GPU_CACHE["data"])
        if now < _GPU_CACHE["unavailable_until"] and _GPU_CACHE["data"] is not None:
            return dict(_GPU_CACHE["data"])

    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=2.5,
            creationflags=_CREATE_NO_WINDOW,
        )
        if result.returncode != 0 or not result.stdout.strip():
            fallback = _build_gpu_fallback()
            with _LOCK:
                _GPU_CACHE["ts"] = now
                _GPU_CACHE["data"] = fallback
                _GPU_CACHE["unavailable_until"] = now + 60.0
            return fallback

        first_line = result.stdout.strip().splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        if len(parts) < 5:
            raise ValueError("Unexpected nvidia-smi CSV output")

        name = parts[0]
        util = _parse_float(parts[1])
        mem_used = _parse_float(parts[2])
        mem_total = _parse_float(parts[3])
        temp_c = _parse_float(parts[4])

        mem_pct = (
            round((mem_used / mem_total) * 100.0, 1)
            if (mem_used is not None and mem_total and mem_total > 0)
            else None
        )

        data = {
            "available": True,
            "metrics_available": True,
            "vendor": "nvidia",
            "name": name,
            "utilization_percent": round(util, 1) if util is not None else None,
            "memory_used_mb": round(mem_used, 0) if mem_used is not None else None,
            "memory_total_mb": round(mem_total, 0) if mem_total is not None else None,
            "memory_used_gb": round(mem_used / 1024.0, 2) if mem_used is not None else None,
            "memory_total_gb": round(mem_total / 1024.0, 2) if mem_total is not None else None,
            "memory_percent": mem_pct,
            "temp_c": round(temp_c, 1) if temp_c is not None else None,
        }
        with _LOCK:
            _GPU_CACHE["ts"] = now
            _GPU_CACHE["data"] = data
            _GPU_CACHE["unavailable_until"] = 0.0
        return data
    except Exception:
        fallback = _build_gpu_fallback()
        with _LOCK:
            _GPU_CACHE["ts"] = now
            _GPU_CACHE["data"] = fallback
            _GPU_CACHE["unavailable_until"] = now + 60.0
        return fallback


def _parse_float(val: str) -> float | None:
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _get_disks() -> list[dict[str, Any]]:
    """List mounted local drives (cached 10s to minimize disk I/O)."""
    now = time.monotonic()
    with _LOCK:
        if _DISK_CACHE["data"] is not None and (now - _DISK_CACHE["ts"]) < 10.0:
            return list(_DISK_CACHE["data"])

    disks: list[dict[str, Any]] = []
    seen_mounts: set[str] = set()
    for part in psutil.disk_partitions(all=False):
        opts = (part.opts or "").lower()
        if "cdrom" in opts or not part.fstype:
            continue
        mount = part.mountpoint
        if mount in seen_mounts:
            continue
        try:
            usage = psutil.disk_usage(mount)
        except (PermissionError, OSError):
            continue
        seen_mounts.add(mount)
        disks.append(
            {
                "device": part.device,
                "mountpoint": mount,
                "label": mount.rstrip("\\") or mount,
                "fstype": part.fstype,
                "used_gb": _round_gb(usage.used),
                "free_gb": _round_gb(usage.free),
                "total_gb": _round_gb(usage.total),
                "percent": round(usage.percent, 1),
            }
        )

    with _LOCK:
        _DISK_CACHE["ts"] = now
        _DISK_CACHE["data"] = disks
    return disks


def _get_battery() -> dict[str, Any]:
    try:
        batt = psutil.sensors_battery()
    except Exception:
        batt = None

    if batt is None:
        return {
            "available": False,
            "percent": None,
            "is_charging": False,
            "time_left": None,
            "status_label": "AC / Desktop",
        }

    pct = round(float(batt.percent), 1)
    is_charging = bool(batt.power_plugged)
    secs = batt.secsleft

    if is_charging:
        time_left = None
        status_label = "Penuh" if pct >= 99 else "Mengisi daya"
    else:
        if secs in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN, None) or secs < 0:
            time_left = None
            status_label = "Baterai"
        else:
            time_left = _format_duration(secs)
            status_label = f"Sisa {time_left}" if time_left else "Baterai"

    return {
        "available": True,
        "percent": pct,
        "is_charging": is_charging,
        "time_left": time_left,
        "status_label": status_label,
    }


def _get_top_processes(limit: int = 3) -> dict[str, list[dict[str, Any]]]:
    """Return top CPU and top RAM processes (cached 5s)."""
    now = time.monotonic()
    with _LOCK:
        if _PROC_CACHE["data"] is not None and (now - _PROC_CACHE["ts"]) < 5.0:
            return _PROC_CACHE["data"]

    procs: list[dict[str, Any]] = []
    cpu_count = psutil.cpu_count(logical=True) or 1
    for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
        try:
            info = proc.info
            pid = info.get("pid")
            name = (info.get("name") or "").strip()
            if not name or pid == 0 or name.lower() in ("system idle process", "idle"):
                continue
            raw_cpu = float(info.get("cpu_percent") or 0.0)
            norm_cpu = round(min(100.0, raw_cpu / cpu_count), 1)
            mem_info = info.get("memory_info")
            ram_mb = round((mem_info.rss / (1024 ** 2)), 1) if mem_info else 0.0
            procs.append(
                {
                    "pid": pid,
                    "name": name,
                    "cpu_percent": norm_cpu,
                    "ram_mb": ram_mb,
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    top_cpu = sorted(procs, key=lambda p: (p["cpu_percent"], p["ram_mb"]), reverse=True)[:limit]
    top_ram = sorted(procs, key=lambda p: p["ram_mb"], reverse=True)[:limit]
    result = {"by_cpu": top_cpu, "by_ram": top_ram}

    with _LOCK:
        _PROC_CACHE["ts"] = now
        _PROC_CACHE["data"] = result
    return result


def get_lightweight_telemetry() -> dict[str, Any]:
    """Low-overhead telemetry snapshot used during mascot standby polling."""
    cpu_pct = round(float(psutil.cpu_percent(interval=None)), 1)
    vm = psutil.virtual_memory()
    gpu = _get_gpu_info()
    battery = _get_battery()
    cpu_temp = _get_cpu_temp_safe()

    return {
        "cpu": {
            "percent": cpu_pct,
            "temp_c": cpu_temp,
        },
        "ram": {
            "used_gb": _round_gb(vm.used),
            "total_gb": _round_gb(vm.total),
            "percent": round(float(vm.percent), 1),
        },
        "gpu": gpu,
        "battery": battery,
    }


def get_system_health(include_top_processes: bool = False) -> dict[str, Any]:
    """Full system telemetry snapshot for Live Dashboard and future Gemini Tool."""
    cpu_pct = round(float(psutil.cpu_percent(interval=None)), 1)
    freq = psutil.cpu_freq()
    vm = psutil.virtual_memory()
    disks = _get_disks()
    primary_disk = next(
        (d for d in disks if d["mountpoint"].upper().startswith("C:")),
        disks[0] if disks else None,
    )

    payload: dict[str, Any] = {
        "cpu": {
            "percent": cpu_pct,
            "cores_physical": psutil.cpu_count(logical=False) or 1,
            "cores_logical": psutil.cpu_count(logical=True) or 1,
            "freq_mhz": round(freq.current, 0) if freq else None,
            "freq_max_mhz": round(freq.max, 0) if (freq and freq.max) else None,
            "temp_c": _get_cpu_temp_safe(),
        },
        "ram": {
            "used_gb": _round_gb(vm.used),
            "available_gb": _round_gb(vm.available),
            "total_gb": _round_gb(vm.total),
            "percent": round(float(vm.percent), 1),
        },
        "disks": disks,
        "primary_disk": primary_disk,
        "battery": _get_battery(),
        "gpu": _get_gpu_info(),
        "timestamp": int(time.time()),
    }

    if include_top_processes:
        payload["top_processes"] = _get_top_processes(limit=3)

    return payload
