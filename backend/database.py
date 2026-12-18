"""SQLite database initialization and helpers for Rainy."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator

from backend.config import DATA_DIR, DB_PATH, DEFAULT_SETTINGS

_DB_LOCK = threading.RLock()

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    priority TEXT DEFAULT 'medium',
    due_time TEXT,
    is_done INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    tools_used TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_cache (
    cache_key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS clipboard_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_hash TEXT UNIQUE NOT NULL,
    content_type TEXT NOT NULL DEFAULT 'text',
    content TEXT NOT NULL,
    source_app TEXT DEFAULT '',
    is_pinned INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    last_used_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_clipboard_order
ON clipboard_history (is_pinned DESC, last_used_at DESC);

CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    is_pinned INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS gemini_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    total_tokens INTEGER DEFAULT 0,
    has_vision INTEGER DEFAULT 0,
    tool_calls INTEGER DEFAULT 0,
    is_estimated INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ok',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_gemini_usage_date
ON gemini_usage (date_key DESC, id DESC);
"""


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Yield a thread-safe SQLite connection with WAL enabled."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with _DB_LOCK:
        conn = sqlite3.connect(str(DB_PATH), timeout=5.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def init_db() -> None:
    """Create all PRD tables, run safe additive migrations, and seed missing defaults."""
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)
        cols = {
            str(row["name"])
            for row in conn.execute("PRAGMA table_info(chat_history)").fetchall()
        }
        if "model_used" not in cols:
            conn.execute("ALTER TABLE chat_history ADD COLUMN model_used TEXT")
        if "used_fallback" not in cols:
            conn.execute("ALTER TABLE chat_history ADD COLUMN used_fallback INTEGER DEFAULT 0")
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
    prune_api_cache()


def _decode_value(raw: str) -> Any:
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


def get_setting(key: str, default: Any = None) -> Any:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM settings WHERE key = ?",
            (key,),
        ).fetchone()
    if row is None:
        return DEFAULT_SETTINGS.get(key, default)
    return _decode_value(row["value"])


def set_setting(key: str, value: Any) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO settings (key, value)
            VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, json.dumps(value)),
        )


def get_all_settings() -> dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    with get_connection() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    for row in rows:
        merged[row["key"]] = _decode_value(row["value"])
    return merged


def update_settings(updates: dict[str, Any]) -> dict[str, Any]:
    allowed_keys = set(DEFAULT_SETTINGS.keys())
    with get_connection() as conn:
        for key, value in updates.items():
            if key not in allowed_keys:
                continue
            conn.execute(
                """
                INSERT INTO settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, json.dumps(value)),
            )
    return get_all_settings()


def get_mascot_position() -> tuple[int | None, int | None]:
    x = get_setting("mascot_x", None)
    y = get_setting("mascot_y", None)
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return int(x), int(y)
    return None, None


def save_mascot_position(x: int, y: int) -> None:
    update_settings({"mascot_x": int(x), "mascot_y": int(y)})


def get_cache(cache_key: str) -> Any | None:
    payload, is_fresh, _ = get_cache_entry(cache_key)
    return payload if is_fresh else None


def get_cache_entry(cache_key: str) -> tuple[Any | None, bool, int]:
    """Return (payload, is_fresh, expires_at) so callers can use stale fallback offline."""
    now = int(time.time())
    with get_connection() as conn:
        row = conn.execute(
            "SELECT payload, expires_at FROM api_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    if row is None:
        return None, False, 0
    expires_at = int(row["expires_at"])
    return _decode_value(row["payload"]), expires_at >= now, expires_at


_CACHE_WRITE_COUNT = 0
_MAX_CACHE_ENTRIES = 120
_MAX_CHAT_HISTORY_ROWS = 200


def prune_api_cache(max_entries: int = _MAX_CACHE_ENTRIES) -> int:
    """Keep api_cache bounded in size so local disk/RAM never grows unbounded.

    Retains recently expired rows up to 24h for offline stale-while-revalidate fallback,
    then removes older expired entries and caps total rows to `max_entries`.
    """
    stale_cutoff = int(time.time()) - (24 * 3600)
    removed = 0
    with get_connection() as conn:
        cur1 = conn.execute(
            "DELETE FROM api_cache WHERE expires_at < ?",
            (stale_cutoff,),
        )
        removed += int(cur1.rowcount or 0)
        count_row = conn.execute("SELECT COUNT(*) AS cnt FROM api_cache").fetchone()
        total = int(count_row["cnt"]) if count_row else 0
        if total > max_entries:
            excess = total - max_entries
            cur2 = conn.execute(
                """
                DELETE FROM api_cache
                WHERE cache_key IN (
                    SELECT cache_key FROM api_cache
                    ORDER BY expires_at ASC
                    LIMIT ?
                )
                """,
                (excess,),
            )
            removed += int(cur2.rowcount or 0)
    return removed


def set_cache(cache_key: str, payload: Any, ttl_seconds: int) -> None:
    global _CACHE_WRITE_COUNT
    expires_at = int(time.time()) + max(1, int(ttl_seconds))
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO api_cache (cache_key, payload, expires_at)
            VALUES (?, ?, ?)
            ON CONFLICT(cache_key)
            DO UPDATE SET payload = excluded.payload, expires_at = excluded.expires_at
            """,
            (cache_key, json.dumps(payload), expires_at),
        )
    _CACHE_WRITE_COUNT += 1
    if _CACHE_WRITE_COUNT % 25 == 0:
        try:
            prune_api_cache()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Phase 3: Persistent Chat History Helpers (`chat_history` table)
# ---------------------------------------------------------------------------


def _chat_row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    raw_tools = row["tools_used"]
    tools: list[Any] = []
    if raw_tools:
        decoded = _decode_value(raw_tools)
        if isinstance(decoded, list):
            tools = decoded
    keys = row.keys()
    model_used = row["model_used"] if "model_used" in keys else None
    used_fallback = bool(row["used_fallback"]) if "used_fallback" in keys else False
    return {
        "id": int(row["id"]),
        "role": str(row["role"]),
        "content": str(row["content"]),
        "tools_used": tools,
        "model_used": str(model_used) if model_used else None,
        "used_fallback": used_fallback,
        "created_at": str(row["created_at"] or ""),
    }


def get_chat_history(limit: int = 60) -> list[dict[str, Any]]:
    """Return recent chat messages in chronological order (oldest -> newest)."""
    safe_limit = max(1, min(200, int(limit)))
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, tools_used, model_used, used_fallback, created_at
            FROM chat_history
            ORDER BY id DESC
            LIMIT ?
            """,
            (safe_limit,),
        ).fetchall()
    return [_chat_row_to_dict(r) for r in reversed(rows)]


def append_chat_message(
    role: str,
    content: str,
    *,
    tools_used: list[dict[str, Any]] | None = None,
    model_used: str | None = None,
    used_fallback: bool = False,
) -> dict[str, Any]:
    """Insert a user or assistant message into SQLite chat_history (bounded)."""
    clean_role = "user" if role == "user" else "assistant"
    tools_json = json.dumps(tools_used) if tools_used else None
    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO chat_history (role, content, tools_used, model_used, used_fallback)
            VALUES (?, ?, ?, ?, ?)
            """,
            (clean_role, str(content), tools_json, model_used or None, 1 if used_fallback else 0),
        )
        new_id = int(cur.lastrowid)
        # Keep stored chat history bounded so memory/DB never grows indefinitely
        conn.execute(
            """
            DELETE FROM chat_history
            WHERE id NOT IN (
                SELECT id FROM chat_history ORDER BY id DESC LIMIT ?
            )
            """,
            (_MAX_CHAT_HISTORY_ROWS,),
        )
        row = conn.execute(
            """
            SELECT id, role, content, tools_used, model_used, used_fallback, created_at
            FROM chat_history
            WHERE id = ?
            """,
            (new_id,),
        ).fetchone()
    return _chat_row_to_dict(row)


def clear_chat_history() -> int:
    """Delete all stored messages in chat_history."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM chat_history")
    return int(cur.rowcount or 0)


# ---------------------------------------------------------------------------
# Gemini Usage Tracking Helpers (`gemini_usage` table)
# ---------------------------------------------------------------------------


def record_gemini_usage(
    *,
    model: str,
    prompt_tokens: int = 0,
    output_tokens: int = 0,
    total_tokens: int = 0,
    has_vision: bool = False,
    tool_calls: int = 0,
    is_estimated: bool = False,
    status: str = "ok",
) -> None:
    """Persist one Gemini API turn's token and request metrics locally."""
    from datetime import datetime

    date_key = datetime.now().strftime("%Y-%m-%d")
    p_tok = max(0, int(prompt_tokens or 0))
    o_tok = max(0, int(output_tokens or 0))
    t_tok = max(p_tok + o_tok, int(total_tokens or 0))
    clean_model = (model or "unknown").strip()[:80]
    clean_status = status if status in ("ok", "error", "rate_limited") else "ok"

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO gemini_usage (
                date_key, model, prompt_tokens, output_tokens, total_tokens,
                has_vision, tool_calls, is_estimated, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                date_key,
                clean_model,
                p_tok,
                o_tok,
                t_tok,
                1 if has_vision else 0,
                max(0, int(tool_calls or 0)),
                1 if is_estimated else 0,
                clean_status,
            ),
        )


def get_gemini_usage_summary() -> dict[str, Any]:
    """Return Today, 7-Day, All-Time, daily trend, and per-model Gemini usage stats."""
    from datetime import datetime, timedelta

    now = datetime.now()
    today_key = now.strftime("%Y-%m-%d")
    week_keys = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
    week_start = week_keys[0]

    with get_connection() as conn:
        today_row = conn.execute(
            """
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                   COALESCE(SUM(output_tokens), 0) AS output_tokens,
                   COALESCE(SUM(total_tokens), 0) AS total_tokens,
                   COALESCE(SUM(has_vision), 0) AS vision_requests,
                   COALESCE(SUM(tool_calls), 0) AS tool_calls,
                   COALESCE(SUM(CASE WHEN status != 'ok' THEN 1 ELSE 0 END), 0) AS errors
            FROM gemini_usage
            WHERE date_key = ?
            """,
            (today_key,),
        ).fetchone()

        week_row = conn.execute(
            """
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                   COALESCE(SUM(output_tokens), 0) AS output_tokens,
                   COALESCE(SUM(total_tokens), 0) AS total_tokens,
                   COALESCE(SUM(has_vision), 0) AS vision_requests
            FROM gemini_usage
            WHERE date_key >= ?
            """,
            (week_start,),
        ).fetchone()

        total_row = conn.execute(
            """
            SELECT COUNT(*) AS requests,
                   COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                   COALESCE(SUM(output_tokens), 0) AS output_tokens,
                   COALESCE(SUM(total_tokens), 0) AS total_tokens,
                   COALESCE(SUM(has_vision), 0) AS vision_requests
            FROM gemini_usage
            """
        ).fetchone()

        daily_rows = conn.execute(
            """
            SELECT date_key,
                   COUNT(*) AS requests,
                   COALESCE(SUM(total_tokens), 0) AS total_tokens
            FROM gemini_usage
            WHERE date_key >= ?
            GROUP BY date_key
            """,
            (week_start,),
        ).fetchall()

        model_rows = conn.execute(
            """
            SELECT model,
                   COUNT(*) AS requests,
                   COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                   COALESCE(SUM(output_tokens), 0) AS output_tokens,
                   COALESCE(SUM(total_tokens), 0) AS total_tokens
            FROM gemini_usage
            WHERE date_key >= ?
            GROUP BY model
            ORDER BY total_tokens DESC, requests DESC
            LIMIT 6
            """,
            (week_start,),
        ).fetchall()

    daily_map = {str(r["date_key"]): r for r in daily_rows}
    day_names_id = ("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")
    daily_series: list[dict[str, Any]] = []
    for dk in week_keys:
        dt = datetime.strptime(dk, "%Y-%m-%d")
        row = daily_map.get(dk)
        daily_series.append(
            {
                "date": dk,
                "label": day_names_id[dt.weekday()],
                "is_today": dk == today_key,
                "requests": int(row["requests"]) if row else 0,
                "total_tokens": int(row["total_tokens"]) if row else 0,
            }
        )

    return {
        "today_date": today_key,
        "today": {
            "requests": int(today_row["requests"] or 0) if today_row else 0,
            "prompt_tokens": int(today_row["prompt_tokens"] or 0) if today_row else 0,
            "output_tokens": int(today_row["output_tokens"] or 0) if today_row else 0,
            "total_tokens": int(today_row["total_tokens"] or 0) if today_row else 0,
            "vision_requests": int(today_row["vision_requests"] or 0) if today_row else 0,
            "tool_calls": int(today_row["tool_calls"] or 0) if today_row else 0,
            "errors": int(today_row["errors"] or 0) if today_row else 0,
        },
        "last_7d": {
            "requests": int(week_row["requests"] or 0) if week_row else 0,
            "prompt_tokens": int(week_row["prompt_tokens"] or 0) if week_row else 0,
            "output_tokens": int(week_row["output_tokens"] or 0) if week_row else 0,
            "total_tokens": int(week_row["total_tokens"] or 0) if week_row else 0,
            "vision_requests": int(week_row["vision_requests"] or 0) if week_row else 0,
        },
        "all_time": {
            "requests": int(total_row["requests"] or 0) if total_row else 0,
            "prompt_tokens": int(total_row["prompt_tokens"] or 0) if total_row else 0,
            "output_tokens": int(total_row["output_tokens"] or 0) if total_row else 0,
            "total_tokens": int(total_row["total_tokens"] or 0) if total_row else 0,
            "vision_requests": int(total_row["vision_requests"] or 0) if total_row else 0,
        },
        "daily": daily_series,
        "by_model": [
            {
                "model": str(r["model"]),
                "requests": int(r["requests"] or 0),
                "prompt_tokens": int(r["prompt_tokens"] or 0),
                "output_tokens": int(r["output_tokens"] or 0),
                "total_tokens": int(r["total_tokens"] or 0),
            }
            for r in model_rows
        ],
    }


def reset_gemini_usage() -> int:
    """Clear all locally tracked Gemini usage rows."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM gemini_usage")
    return int(cur.rowcount or 0)
