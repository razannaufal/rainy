"""Phase 5C: Rainy Vision (Screen Snip, Active Window & Clipboard Image Capture).

Privacy & Memory Guarantees:
- Captured screenshots stay strictly in RAM with a 5-minute TTL (never written to disk).
- Images are downscaled to max 1280px JPEG (< ~180 KB) before storing or sending to Gemini.
- Region snipping runs in an isolated short-lived subprocess (`snip_overlay.py`) so idle RAM = 0 MB.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from typing import Any, Callable

_VISION_LOCK = threading.Lock()
# token -> {"bytes": bytes, "mime": str, "width": int, "height": int, "mode": str, "expires_at": float}
_VISION_STORE: dict[str, dict[str, Any]] = {}
_VISION_TTL_SEC = 300.0
_MAX_STORE_ITEMS = 6
_MAX_IMAGE_SIDE = 1280

DWMWA_EXTENDED_FRAME_BOUNDS = 9


def _prune_expired_locked(now: float) -> None:
    expired = [k for k, v in _VISION_STORE.items() if v["expires_at"] <= now]
    for k in expired:
        _VISION_STORE.pop(k, None)
    while len(_VISION_STORE) > _MAX_STORE_ITEMS:
        oldest = min(_VISION_STORE.items(), key=lambda kv: kv[1]["expires_at"])[0]
        _VISION_STORE.pop(oldest, None)


def _store_jpeg(jpeg_bytes: bytes, width: int, height: int, mode: str) -> dict[str, Any]:
    token = secrets.token_urlsafe(12)
    now = time.monotonic()
    entry = {
        "bytes": jpeg_bytes,
        "mime": "image/jpeg",
        "width": int(width),
        "height": int(height),
        "mode": mode,
        "expires_at": now + _VISION_TTL_SEC,
    }
    with _VISION_LOCK:
        _prune_expired_locked(now)
        _VISION_STORE[token] = entry

    b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    return {
        "ok": True,
        "cancelled": False,
        "token": token,
        "mode": mode,
        "width": int(width),
        "height": int(height),
        "size_kb": round(len(jpeg_bytes) / 1024.0, 1),
        "preview_data_url": f"data:image/jpeg;base64,{b64}",
    }


def _encode_pil_to_jpeg(img: Any) -> tuple[bytes, int, int]:
    from PIL import Image

    rgb = img.convert("RGB")
    if max(rgb.size) > _MAX_IMAGE_SIDE:
        rgb.thumbnail((_MAX_IMAGE_SIDE, _MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=84, optimize=True)
    return buf.getvalue(), rgb.size[0], rgb.size[1]


def get_vision_image(token: str, *, consume: bool = False) -> tuple[bytes, str] | None:
    """Retrieve stored in-RAM image bytes by token."""
    clean = (token or "").strip()
    if not clean:
        return None
    now = time.monotonic()
    with _VISION_LOCK:
        _prune_expired_locked(now)
        entry = _VISION_STORE.pop(clean, None) if consume else _VISION_STORE.get(clean)
    if entry is None:
        return None
    return entry["bytes"], entry["mime"]


def delete_vision_image(token: str) -> bool:
    clean = (token or "").strip()
    if not clean:
        return False
    with _VISION_LOCK:
        return _VISION_STORE.pop(clean, None) is not None


def _get_foreground_window_bbox() -> tuple[int, int, int, int] | None:
    if os.name != "nt":
        return None
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        rect = wintypes.RECT()
        try:
            dwmapi = ctypes.windll.dwmapi
            hr = dwmapi.DwmGetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(DWMWA_EXTENDED_FRAME_BOUNDS),
                ctypes.byref(rect),
                ctypes.sizeof(rect),
            )
            if hr == 0 and rect.right > rect.left + 40 and rect.bottom > rect.top + 40:
                return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
        except Exception:
            pass
        if user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
            if rect.right > rect.left + 40 and rect.bottom > rect.top + 40:
                return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)
    except Exception:
        return None
    return None


def capture_vision(
    mode: str = "region",
    *,
    before_capture: Callable[[], None] | None = None,
    after_capture: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Capture screen region, active window, full screen, or clipboard image into RAM."""
    clean_mode = (mode or "region").strip().lower()

    if clean_mode == "clipboard":
        try:
            from PIL import Image, ImageGrab

            clip = ImageGrab.grabclipboard()
            if isinstance(clip, Image.Image):
                raw, w, h = _encode_pil_to_jpeg(clip)
                return _store_jpeg(raw, w, h, "clipboard")
            if isinstance(clip, list) and clip:
                first = Path(str(clip[0]))
                if first.is_file() and first.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
                    with Image.open(first) as opened:
                        raw, w, h = _encode_pil_to_jpeg(opened)
                        return _store_jpeg(raw, w, h, "clipboard")
            return {
                "ok": False,
                "cancelled": False,
                "error": "Tidak ada gambar di clipboard. Salin gambar atau tekan Win+Shift+S dulu.",
            }
        except Exception as exc:
            return {"ok": False, "cancelled": False, "error": f"Gagal membaca gambar clipboard: {exc}"}

    if before_capture is not None:
        try:
            before_capture()
            time.sleep(0.22)
        except Exception:
            pass

    try:
        if clean_mode == "region":
            creationflags = 0x08000000 if os.name == "nt" else 0
            # Run isolated Tkinter region overlay in child process
            cmd = [sys.executable, "-m", "backend.tools.snip_overlay"]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=90,
                creationflags=creationflags,
                cwd=str(Path(__file__).resolve().parent.parent.parent),
            )
            stdout = (proc.stdout or "").strip()
            if not stdout:
                return {
                    "ok": False,
                    "cancelled": False,
                    "error": "Overlay tangkap layar tidak mengembalikan hasil.",
                }
            data = json.loads(stdout.splitlines()[-1])
            if data.get("cancelled"):
                return {"ok": True, "cancelled": True}
            if not data.get("ok") or not data.get("b64"):
                return {
                    "ok": False,
                    "cancelled": False,
                    "error": data.get("error") or "Gagal menangkap area layar.",
                }
            raw_bytes = base64.b64decode(data["b64"])
            return _store_jpeg(raw_bytes, int(data["width"]), int(data["height"]), "region")

        from PIL import ImageGrab

        if clean_mode == "active_window":
            bbox = _get_foreground_window_bbox()
            img = ImageGrab.grab(bbox=bbox, all_screens=True) if bbox else ImageGrab.grab()
            raw, w, h = _encode_pil_to_jpeg(img)
            return _store_jpeg(raw, w, h, "active_window")

        if clean_mode == "full_screen":
            img = ImageGrab.grab()
            raw, w, h = _encode_pil_to_jpeg(img)
            return _store_jpeg(raw, w, h, "full_screen")

        return {"ok": False, "cancelled": False, "error": f"Mode tangkap '{clean_mode}' tidak dikenal."}

    except subprocess.TimeoutExpired:
        return {"ok": False, "cancelled": True, "error": "Waktu pilih area layar habis."}
    except Exception as exc:
        return {"ok": False, "cancelled": False, "error": f"Gagal menangkap layar: {exc}"}
    finally:
        if after_capture is not None:
            try:
                after_capture()
            except Exception:
                pass
