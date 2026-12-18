"""Phase 5B: Quick Scratchpad Notes with SQLite persistence & To-Do conversion."""

from __future__ import annotations

import re
from typing import Any

from backend.database import get_connection
from backend.tools.todos import add_todo, list_todos

_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]\s*(?:\[\s*\]\s*)?|\d+[.)]\s*)")
_DONE_CHECKBOX_RE = re.compile(r"^\s*[-*•]?\s*\[[xX]\]\s*")


def _row_to_note(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "title": str(row["title"] or ""),
        "content": str(row["content"] or ""),
        "is_pinned": bool(row["is_pinned"]),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or ""),
    }


def list_notes(query: str = "") -> dict[str, Any]:
    clean_q = (query or "").strip().lower()
    with get_connection() as conn:
        if clean_q:
            like = f"%{clean_q}%"
            rows = conn.execute(
                """
                SELECT * FROM notes
                WHERE LOWER(title) LIKE ? OR LOWER(content) LIKE ?
                ORDER BY is_pinned DESC, updated_at DESC, id DESC
                """,
                (like, like),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM notes
                ORDER BY is_pinned DESC, updated_at DESC, id DESC
                """
            ).fetchall()
    items = [_row_to_note(r) for r in rows]
    return {"items": items, "count": len(items)}


def create_note(
    title: str = "",
    content: str = "",
    *,
    is_pinned: bool = False,
) -> dict[str, Any]:
    clean_title = (title or "").strip()[:120]
    clean_content = str(content or "")[:20000]
    if not clean_title:
        first_line = next((ln.strip() for ln in clean_content.splitlines() if ln.strip()), "")
        clean_title = first_line[:48] if first_line else "Catatan Baru"

    with get_connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO notes (title, content, is_pinned, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (clean_title, clean_content, 1 if is_pinned else 0),
        )
        new_id = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (new_id,)).fetchone()
    return _row_to_note(row)


def update_note(
    note_id: int,
    *,
    title: str | None = None,
    content: str | None = None,
    is_pinned: bool | None = None,
) -> dict[str, Any] | None:
    fields: list[str] = []
    params: list[Any] = []

    if title is not None:
        clean_title = title.strip()[:120] or "Tanpa Judul"
        fields.append("title = ?")
        params.append(clean_title)
    if content is not None:
        fields.append("content = ?")
        params.append(str(content)[:20000])
    if is_pinned is not None:
        fields.append("is_pinned = ?")
        params.append(1 if is_pinned else 0)

    if not fields:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM notes WHERE id = ?", (int(note_id),)).fetchone()
        return _row_to_note(row) if row is not None else None

    fields.append("updated_at = CURRENT_TIMESTAMP")
    params.append(int(note_id))

    with get_connection() as conn:
        conn.execute(f"UPDATE notes SET {', '.join(fields)} WHERE id = ?", tuple(params))
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (int(note_id),)).fetchone()
    return _row_to_note(row) if row is not None else None


def delete_note(note_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (int(note_id),))
    return int(cur.rowcount or 0) > 0


def convert_note_to_todos(note_id: int, *, priority: str = "medium") -> dict[str, Any]:
    """Convert non-empty unchecked lines from a scratchpad note into To-Do items."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (int(note_id),)).fetchone()
    if row is None:
        return {"ok": False, "error": "Catatan tidak ditemukan.", "created": []}

    content = str(row["content"] or "")
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    created: list[dict[str, Any]] = []
    for raw_line in lines[:12]:
        if _DONE_CHECKBOX_RE.match(raw_line):
            continue
        clean = _BULLET_PREFIX_RE.sub("", raw_line).strip()
        if not clean or len(clean) < 2:
            continue
        item = add_todo(title=clean[:160], priority=priority)
        created.append(item)

    if not created:
        return {
            "ok": False,
            "error": "Tidak ada baris teks aktif di catatan untuk diubah jadi tugas.",
            "created": [],
        }

    return {
        "ok": True,
        "created_count": len(created),
        "created": created,
        "todos_summary": list_todos(include_done=True)["summary"],
    }
