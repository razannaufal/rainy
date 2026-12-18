"""Windows Startup (HKCU Run), Icon Export & Shortcut Management (Rainy Phase 4).

- Auto-start uses HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Run
  (zero admin/UAC prompts required).
- Launches via `pythonw.exe` when running from source (zero console window) or directly
  via the packaged `.exe` when frozen with PyInstaller.
- Generates a crisp multi-resolution painterly `assets/rainy.ico` from `tray_icon.py`.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from backend.config import BASE_DIR, DATA_DIR
from backend.tray_icon import create_rainy_tray_icon

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "Rainy"
ICON_PATH = BASE_DIR / "assets" / "rainy.ico"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_pythonw_executable() -> Path:
    """Resolve `pythonw.exe` beside current Python interpreter (falls back to python.exe)."""
    exe = Path(sys.executable).resolve()
    if exe.name.lower() == "python.exe":
        candidate = exe.with_name("pythonw.exe")
        if candidate.exists():
            return candidate
    return exe


def get_launch_target() -> tuple[str, str, str]:
    """Return `(executable, arguments, working_dir)` for windowless Windows startup."""
    if is_frozen():
        exe = Path(sys.executable).resolve()
        return str(exe), "", str(exe.parent)

    pyw = get_pythonw_executable()
    entry = (BASE_DIR / "rainy.pyw").resolve()
    if not entry.exists():
        entry = (BASE_DIR / "main.py").resolve()
    return str(pyw), f'"{entry}"', str(BASE_DIR.resolve())


def get_autostart_command() -> str:
    exe, args, _ = get_launch_target()
    return f'"{exe}" {args}'.strip()


def ensure_app_icon(force: bool = False) -> Path:
    """Export multi-size painterly Rainy `.ico` file for shortcuts & packaging."""
    target = ICON_PATH if not is_frozen() else (DATA_DIR / "rainy.ico")
    if target.exists() and not force:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    img = create_rainy_tray_icon(256)
    img.save(
        str(target),
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return target


def get_autostart_status() -> dict[str, Any]:
    """Read current HKCU Run startup status cleanly without raising."""
    if os.name != "nt":
        return {
            "supported": False,
            "enabled": False,
            "command": "",
            "launch_mode": "unsupported",
        }

    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, RUN_VALUE_NAME)
            enabled = bool(str(value or "").strip())
            return {
                "supported": True,
                "enabled": enabled,
                "command": str(value or ""),
                "launch_mode": "exe" if is_frozen() else "pythonw",
            }
    except FileNotFoundError:
        return {
            "supported": True,
            "enabled": False,
            "command": "",
            "launch_mode": "exe" if is_frozen() else "pythonw",
        }
    except Exception as exc:
        return {
            "supported": True,
            "enabled": False,
            "command": "",
            "launch_mode": "exe" if is_frozen() else "pythonw",
            "error": str(exc),
        }


def set_autostart(enabled: bool) -> dict[str, Any]:
    """Enable or disable automatic startup at Windows user sign-in."""
    if os.name != "nt":
        return {"ok": False, "supported": False, "enabled": False, "error": "Windows only"}

    try:
        import winreg

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            RUN_REG_PATH,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_READ,
        ) as key:
            if enabled:
                cmd = get_autostart_command()
                winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, RUN_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return {"ok": True, **get_autostart_status()}
    except Exception as exc:
        return {"ok": False, **get_autostart_status(), "error": str(exc)}


def _ps_escape(val: str) -> str:
    return val.replace("'", "''")


def create_windows_shortcut(location: str = "desktop") -> dict[str, Any]:
    """Create a windowless `.lnk` shortcut on the user's Desktop or Start Menu."""
    if os.name != "nt":
        return {"ok": False, "error": "Hanya didukung di Windows"}

    loc = (location or "desktop").strip().lower()
    if loc not in ("desktop", "start_menu"):
        return {"ok": False, "error": "Lokasi shortcut harus 'desktop' atau 'start_menu'"}

    try:
        icon_file = ensure_app_icon(force=False)
        exe, args, workdir = get_launch_target()

        if loc == "desktop":
            folder_expr = "[Environment]::GetFolderPath('Desktop')"
        else:
            folder_expr = "Join-Path ([Environment]::GetFolderPath('Programs')) 'Rainy'"

        ps_script = (
            f"$dir = {folder_expr}; "
            "if (!(Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }; "
            "$lnk = Join-Path $dir 'Rainy.lnk'; "
            "$ws = New-Object -ComObject WScript.Shell; "
            "$sc = $ws.CreateShortcut($lnk); "
            f"$sc.TargetPath = '{_ps_escape(exe)}'; "
            f"$sc.Arguments = '{_ps_escape(args)}'; "
            f"$sc.WorkingDirectory = '{_ps_escape(workdir)}'; "
            f"$sc.IconLocation = '{_ps_escape(str(icon_file))},0'; "
            "$sc.Description = 'Rainy — Desktop AI Companion (Alt+Space)'; "
            "$sc.Save(); "
            "Write-Output $lnk"
        )

        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=creation_flags,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Gagal membuat shortcut").strip()
            return {"ok": False, "error": err}

        created_path = (proc.stdout or "").strip().splitlines()[-1]
        return {"ok": True, "location": loc, "path": created_path, "icon": str(icon_file)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
