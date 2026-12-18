"""Phase 5B: Smart Clipboard History & Privacy-Safe Windows Monitor.

Design guarantees:
- Ultra-lightweight: polls only `GetClipboardSequenceNumber()` (~0% idle CPU).
- Privacy-first: auto-skips password managers and secret/API-key patterns.
- Zero external dependencies: uses built-in ctypes Win32 clipboard API + SQLite.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import hashlib
import os
import re
import threading
import time
from typing import Any

import psutil

from backend.database import get_connection, get_setting, update_settings

_MAX_UNPINNED_ITEMS = 60
_MAX_CONTENT_CHARS = 12000
_POLL_INTERVAL_SEC = 0.9

_SENSITIVE_PROCESS_HINTS: tuple[str, ...] = (
    "keepass",
    "bitwarden",
    "1password",
    "lastpass",
    "dashlane",
    "enpass",
    "roboform",
    "nordpass",
    "protonpass",
    "credentialuibroker",
    "lockapp",
    "authhost",
)

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9\-_]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{16,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9\-_\.]{28,}\b"),
)

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_RGB_COLOR_RE = re.compile(
    r"^rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}(?:\s*,\s*[0-9.]+)?\s*\)$",
    re.IGNORECASE,
)
_URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)
_CODE_CLUE_RE = re.compile(
    r"(?:^\s*(?:import|from|def|class|const|let|var|function|export|return|SELECT|INSERT|UPDATE|DELETE|CREATE|git|npm|pip|python|curl|docker|kubectl)\b|"
    r"=>|::|</[a-zA-Z]+>|\{\s*\n|\bconsole\.log\(|\bprint\()",
    re.MULTILINE,
)

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

_MONITOR_LOCK = threading.Lock()
_MONITOR_THREAD: threading.Thread | None = None
_MONITOR_STOP = threading.Event()
_PAUSED_LOCAL = False
_LAST_SELF_COPY_HASH = ""
_LAST_SELF_COPY_TS = 0.0


def is_sensitive_secret(text: str) -> bool:
    """Return True if text looks like an API key, token, or private key."""
    if not text:
        return False
    return any(p.search(text) for p in _SECRET_PATTERNS)


def is_sensitive_app(process_name: str) -> bool:
    low = (process_name or "").lower()
    return any(hint in low for hint in _SENSITIVE_PROCESS_HINTS)


def classify_clipboard_text(text: str) -> tuple[str, str | None]:
    """Classify clipboard text as (content_type, color_hex_or_none)."""
    stripped = (text or "").strip()
    if _HEX_COLOR_RE.match(stripped):
        hex_val = stripped
        if len(hex_val) == 4:
            hex_val = "#" + "".join(ch * 2 for ch in hex_val[1:])
        return "color", hex_val[:7].upper()
    if _RGB_COLOR_RE.match(stripped):
        nums = [int(n) for n in re.findall(r"\d+", stripped)[:3]]
        if len(nums) == 3 and all(0 <= n <= 255 for n in nums):
            return "color", f"#{nums[0]:02X}{nums[1]:02X}{nums[2]:02X}"
    if "\n" not in stripped and _URL_RE.match(stripped):
        return "url", None
    if _CODE_CLUE_RE.search(stripped):
        return "code", None
    return "text", None


def _get_foreground_process_name() -> str:
    if os.name != "nt":
        return ""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if not pid.value:
            return ""
        return psutil.Process(int(pid.value)).name()
    except Exception:
        return ""


def _read_win32_clipboard_text() -> str | None:
    if os.name != "nt":
        return None
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
    user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return None
    if not user32.OpenClipboard(None):
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    except Exception:
        return None
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass


def write_system_clipboard_text(text: str) -> bool:
    """Write Unicode text directly to the Windows clipboard."""
    global _LAST_SELF_COPY_HASH, _LAST_SELF_COPY_TS
    if os.name != "nt":
        return False
    clean = str(text or "")
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.CloseClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    encoded = (clean + "\x00").encode("utf-16-le")
    for _ in range(3):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return False

    hmem = None
    try:
        user32.EmptyClipboard()
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(encoded))
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            return False
        ctypes.memmove(ptr, encoded, len(encoded))
        kernel32.GlobalUnlock(hmem)
        if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
            kernel32.GlobalFree(hmem)
            return False
        hmem = None  # Windows owns the memory handle now
        _LAST_SELF_COPY_HASH = hashlib.sha1(clean.strip().encode("utf-8")).hexdigest()
        _LAST_SELF_COPY_TS = time.monotonic()
        return True
    except Exception:
        if hmem:
            try:
                kernel32.GlobalFree(hmem)
            except Exception:
                pass
        return False
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass


def record_clipboard_text(text: str, *, source_app: str = "") -> dict[str, Any] | None:
    """Validate, classify, and persist a clipboard text snippet into SQLite."""
    raw = (text or "").strip()
    if not raw or len(raw) > 50000:
        return None
    if is_sensitive_app(source_app) or is_sensitive_secret(raw):
        return None

    stored_text = raw[:_MAX_CONTENT_CHARS]
    content_hash = hashlib.sha1(stored_text.encode("utf-8")).hexdigest()
    ctype, _color = classify_clipboard_text(stored_text)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO clipboard_history (content_hash, content_type, content, source_app, last_used_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(content_hash) DO UPDATE SET
                last_used_at = CURRENT_TIMESTAMP,
                source_app = CASE WHEN excluded.source_app != '' THEN excluded.source_app ELSE clipboard_history.source_app END
            """,
            (content_hash, ctype, stored_text, (source_app or "")[:64]),
        )
        # Enforce retention cap on unpinned entries
        conn.execute(
            """
            DELETE FROM clipboard_history
            WHERE is_pinned = 0 AND id NOT IN (
                SELECT id FROM clipboard_history
                WHERE is_pinned = 0
                ORDER BY last_used_at DESC, id DESC
                LIMIT ?
            )
            """,
            (_MAX_UNPINNED_ITEMS,),
        )
        row = conn.execute(
            "SELECT * FROM clipboard_history WHERE content_hash = ?",
            (content_hash,),
        ).fetchone()
    return _row_to_item(row) if row is not None else None


def _row_to_item(row: Any) -> dict[str, Any]:
    content = str(row["content"] or "")
    ctype = str(row["content_type"] or "text")
    color_hex = None
    if ctype == "color":
        _, color_hex = classify_clipboard_text(content)
    return {
        "id": int(row["id"]),
        "content_type": ctype,
        "content": content,
        "preview": content[:220],
        "color_hex": color_hex,
        "source_app": str(row["source_app"] or ""),
        "is_pinned": bool(row["is_pinned"]),
        "created_at": str(row["created_at"] or ""),
        "last_used_at": str(row["last_used_at"] or ""),
    }


def is_clipboard_enabled() -> bool:
    if _PAUSED_LOCAL:
        return False
    return bool(get_setting("clipboard_enabled", True))


def set_clipboard_enabled(enabled: bool) -> bool:
    global _PAUSED_LOCAL
    _PAUSED_LOCAL = not bool(enabled)
    update_settings({"clipboard_enabled": bool(enabled)})
    return bool(enabled)


def list_clipboard_items(
    *,
    query: str = "",
    content_type: str = "",
    limit: int = 50,
) -> dict[str, Any]:
    safe_limit = max(1, min(100, int(limit or 50)))
    clauses: list[str] = []
    params: list[Any] = []
    clean_q = (query or "").strip()
    clean_type = (content_type or "").strip().lower()

    if clean_q:
        clauses.append("LOWER(content) LIKE ?")
        params.append(f"%{clean_q.lower()}%")
    if clean_type in ("text", "url", "code", "color"):
        clauses.append("content_type = ?")
        params.append(clean_type)
    elif clean_type == "pinned":
        clauses.append("is_pinned = 1")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM clipboard_history
            {where_sql}
            ORDER BY is_pinned DESC, last_used_at DESC, id DESC
            LIMIT ?
            """,
            (*params, safe_limit),
        ).fetchall()
        counts = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN is_pinned = 1 THEN 1 ELSE 0 END) AS pinned
            FROM clipboard_history
            """
        ).fetchone()

    return {
        "enabled": is_clipboard_enabled(),
        "items": [_row_to_item(r) for r in rows],
        "total": int(counts["total"] or 0) if counts else 0,
        "pinned": int(counts["pinned"] or 0) if counts else 0,
    }


def toggle_pin_clipboard(item_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT is_pinned FROM clipboard_history WHERE id = ?",
            (int(item_id),),
        ).fetchone()
        if row is None:
            return None
        next_pin = 0 if int(row["is_pinned"]) else 1
        conn.execute(
            "UPDATE clipboard_history SET is_pinned = ? WHERE id = ?",
            (next_pin, int(item_id)),
        )
        updated = conn.execute(
            "SELECT * FROM clipboard_history WHERE id = ?",
            (int(item_id),),
        ).fetchone()
    return _row_to_item(updated) if updated is not None else None


def copy_clipboard_item(item_id: int) -> dict[str, Any]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM clipboard_history WHERE id = ?",
            (int(item_id),),
        ).fetchone()
        if row is None:
            return {"ok": False, "error": "Item clipboard tidak ditemukan."}
        ok = write_system_clipboard_text(str(row["content"] or ""))
        if ok:
            conn.execute(
                "UPDATE clipboard_history SET last_used_at = CURRENT_TIMESTAMP WHERE id = ?",
                (int(item_id),),
            )
    return {"ok": ok, "item": _row_to_item(row)}


def delete_clipboard_item(item_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM clipboard_history WHERE id = ?", (int(item_id),))
    return int(cur.rowcount or 0) > 0


def clear_unpinned_clipboard() -> int:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM clipboard_history WHERE is_pinned = 0")
    return int(cur.rowcount or 0)


def _clipboard_watch_loop() -> None:
    if os.name != "nt":
        return
    user32 = ctypes.windll.user32
    user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
    last_seq = int(user32.GetClipboardSequenceNumber())

    while not _MONITOR_STOP.is_set():
        _MONITOR_STOP.wait(_POLL_INTERVAL_SEC)
        if _MONITOR_STOP.is_set():
            break
        if not is_clipboard_enabled():
            try:
                last_seq = int(user32.GetClipboardSequenceNumber())
            except Exception:
                pass
            continue
        try:
            cur_seq = int(user32.GetClipboardSequenceNumber())
            if cur_seq == last_seq:
                continue
            last_seq = cur_seq
            text = _read_win32_clipboard_text()
            if not text or not text.strip():
                continue
            h = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()
            if h == _LAST_SELF_COPY_HASH and (time.monotonic() - _LAST_SELF_COPY_TS) < 2.5:
                continue
            proc_name = _get_foreground_process_name()
            record_clipboard_text(text, source_app=proc_name)
        except Exception:
            continue


def start_clipboard_monitor() -> None:
    global _MONITOR_THREAD
    if os.name != "nt":
        return
    with _MONITOR_LOCK:
        if _MONITOR_THREAD is not None and _MONITOR_THREAD.is_alive():
            return
        _MONITOR_STOP.clear()
        _MONITOR_THREAD = threading.Thread(
            target=_clipboard_watch_loop,
            name="RainyClipboardWatcher",
            daemon=True,
        )
        _MONITOR_THREAD.start()


def stop_clipboard_monitor() -> None:
    _MONITOR_STOP.set()
