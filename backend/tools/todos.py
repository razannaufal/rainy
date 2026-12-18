"""Local SQLite To-Do List Tool (PRD Phase 2 & Phase 3 Agent Tool).

All operations persist directly to SQLite table `todos` in data/rainy.db.
"""

from __future__ import annotations

from typing import Any

from backend.database import get_connection

VALID_PRIORITIES = ("low", "medium", "high")


def _normalize_priority(raw: str | None) -> str:
    val = (raw or "medium").strip().lower()
    return val if val in VALID_PRIORITIES else "medium"


def _row_to_dict(row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "title": str(row["title"]),
        "priority": _normalize_priority(row["priority"]),
        "due_time": row["due_time"] or "",
        "is_done": bool(row["is_done"]),
        "created_at": str(row["created_at"] or ""),
    }


def list_todos(include_done: bool = True) -> dict[str, Any]:
    """Return all todos sorted with active high-priority items first, plus summary counts."""
    where = "" if include_done else "WHERE is_done = 0"
    query = f"""
        SELECT id, title, priority, due_time, is_done, created_at
        FROM todos
        {where}
        ORDER BY
            is_done ASC,
            CASE priority
                WHEN 'high' THEN 0
                WHEN 'medium' THEN 1
                ELSE 2
            END ASC,
            CASE WHEN due_time IS NULL OR due_time = '' THEN 1 ELSE 0 END ASC,
            due_time ASC,
            id DESC
    """
    with get_connection() as conn:
        rows = conn.execute(query).fetchall()
        counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN is_done = 0 THEN 1 ELSE 0 END) AS active,
                SUM(CASE WHEN is_done = 1 THEN 1 ELSE 0 END) AS completed
            FROM todos
            """
        ).fetchone()

    items = [_row_to_dict(r) for r in rows]
    return {
        "items": items,
        "summary": {
            "total": int(counts["total"] or 0),
            "active": int(counts["active"] or 0),
            "completed": int(counts["completed"] or 0),
        },
    }


def get_active_todo_count() -> int:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS c FROM todos WHERE is_done = 0").fetchone()
    return int(row["c"] or 0) if row else 0


def add_todo(
    title: str,
    priority: str = "medium",
    due_time: str | None = None,
) -> dict[str, Any]:
    clean_title = (title or "").strip()
    if not clean_title:
        raise ValueError("Judul tugas tidak boleh kosong")
    clean_priority = _normalize_priority(priority)
    clean_due = (due_time or "").strip() or None

    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO todos (title, priority, due_time, is_done) VALUES (?, ?, ?, 0)",
            (clean_title, clean_priority, clean_due),
        )
        new_id = int(cur.lastrowid)
        row = conn.execute(
            "SELECT id, title, priority, due_time, is_done, created_at FROM todos WHERE id = ?",
            (new_id,),
        ).fetchone()
    return _row_to_dict(row)


def update_todo(
    todo_id: int,
    *,
    title: str | None = None,
    priority: str | None = None,
    due_time: str | None = None,
    is_done: bool | None = None,
) -> dict[str, Any] | None:
    fields: list[str] = []
    values: list[Any] = []

    if title is not None:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Judul tugas tidak boleh kosong")
        fields.append("title = ?")
        values.append(clean_title)
    if priority is not None:
        fields.append("priority = ?")
        values.append(_normalize_priority(priority))
    if due_time is not None:
        fields.append("due_time = ?")
        values.append(due_time.strip() or None)
    if is_done is not None:
        fields.append("is_done = ?")
        values.append(1 if is_done else 0)

    with get_connection() as conn:
        if fields:
            values.append(int(todo_id))
            conn.execute(f"UPDATE todos SET {', '.join(fields)} WHERE id = ?", values)
        row = conn.execute(
            "SELECT id, title, priority, due_time, is_done, created_at FROM todos WHERE id = ?",
            (int(todo_id),),
        ).fetchone()
    return _row_to_dict(row) if row else None


def toggle_todo(todo_id: int) -> dict[str, Any] | None:
    with get_connection() as conn:
        conn.execute(
            "UPDATE todos SET is_done = CASE WHEN is_done = 0 THEN 1 ELSE 0 END WHERE id = ?",
            (int(todo_id),),
        )
        row = conn.execute(
            "SELECT id, title, priority, due_time, is_done, created_at FROM todos WHERE id = ?",
            (int(todo_id),),
        ).fetchone()
    return _row_to_dict(row) if row else None


def delete_todo(todo_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM todos WHERE id = ?", (int(todo_id),))
    return cur.rowcount > 0


def clear_completed_todos() -> int:
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM todos WHERE is_done = 1")
    return int(cur.rowcount or 0)
