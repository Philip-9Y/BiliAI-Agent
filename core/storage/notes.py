"""Store 的 笔记 方法组。"""

from __future__ import annotations

import uuid
from datetime import datetime

from core.storage.schema import _iso


class NoteMixin:
    def add_note(
        self,
        title: str,
        content: str,
        tags: str = "",
        source_session: str | None = None,
        when: datetime | None = None,
    ) -> str:
        nid = uuid.uuid4().hex[:12]
        now = _iso(when)
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO notes (id, created_at, updated_at, title, content, tags, source_session, pinned)"
                " VALUES (?,?,?,?,?,?,?,0)",
                (nid, now, now, title, content, tags, source_session),
            )
        return nid

    def update_note(
        self,
        nid: str,
        title: str | None = None,
        content: str | None = None,
        tags: str | None = None,
    ) -> None:
        fields = []
        values = []
        if title is not None:
            fields.append("title = ?")
            values.append(title)
        if content is not None:
            fields.append("content = ?")
            values.append(content)
        if tags is not None:
            fields.append("tags = ?")
            values.append(tags)
        if not fields:
            return
        fields.append("updated_at = ?")
        values.append(_iso())
        values.append(nid)
        with self._lock, self._conn:
            self._conn.execute(f"UPDATE notes SET {', '.join(fields)} WHERE id = ?", values)

    def get_note(self, nid: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM notes WHERE id = ?", (nid,)).fetchone()
        return dict(row) if row else None

    def list_notes(self, query: str = "") -> list[dict]:
        query = (query or "").strip()
        if query:
            like = f"%{query}%"
            rows = self._conn.execute(
                "SELECT * FROM notes WHERE title LIKE ? OR content LIKE ? OR tags LIKE ?"
                " ORDER BY updated_at DESC, rowid DESC",
                (like, like, like),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM notes ORDER BY updated_at DESC, rowid DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_note(self, nid: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM notes WHERE id = ?", (nid,))
