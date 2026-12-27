"""Store 的 会话/消息 方法组。"""

from __future__ import annotations

import uuid
from datetime import datetime

from core.storage.schema import _iso


class SessionMixin:
    def create_session(
        self,
        question: str,
        image_path: str | None = None,
        model: str | None = None,
        when: datetime | None = None,
        context: str | None = None,
    ) -> str:
        sid = uuid.uuid4().hex[:12]
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO sessions (id, created_at, question, image_path, model, context)"
                " VALUES (?,?,?,?,?,?)",
                (sid, _iso(when), question, image_path, model, context),
            )
        return sid

    def get_session(self, sid: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM sessions WHERE id = ?", (sid,)).fetchone()
        return dict(row) if row else None

    def update_session_context(self, sid: str, context: str | None) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE sessions SET context = ? WHERE id = ?",
                (context, sid),
            )

    def update_session_summary(self, sid: str, summary: str, upto: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE sessions SET summary = ?, summary_upto = ? WHERE id = ?",
                (summary, int(upto), sid),
            )

    def list_sessions(self, query: str = "", limit: int = 300) -> list[dict]:
        query = (query or "").strip()
        if query:
            like = f"%{query}%"
            rows = self._conn.execute(
                """
                SELECT s.*, (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS msg_count
                FROM sessions s
                WHERE s.question LIKE ? OR s.id IN (
                    SELECT session_id FROM messages WHERE content LIKE ?
                )
                ORDER BY s.created_at DESC, s.rowid DESC LIMIT ?
                """,
                (like, like, limit),
            ).fetchall()
        else:
            rows = self._conn.execute(
                """
                SELECT s.*, (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS msg_count
                FROM sessions s ORDER BY s.created_at DESC, s.rowid DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def delete_session(self, sid: str) -> str | None:
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT image_path FROM sessions WHERE id = ?", (sid,)
            ).fetchone()
            self._conn.execute("DELETE FROM messages WHERE session_id = ?", (sid,))
            self._conn.execute("DELETE FROM sessions WHERE id = ?", (sid,))
        return row["image_path"] if row else None

    def session_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM sessions").fetchone()
        return int(row["n"])

    def add_message(
        self,
        sid: str,
        role: str,
        content: str,
        image_path: str | None = None,
        elapsed_s: float | None = None,
        when: datetime | None = None,
        meta: str | None = None,
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO messages (session_id, role, content, created_at, elapsed_s, image_path, meta)"
                " VALUES (?,?,?,?,?,?,?)",
                (sid, role, content, _iso(when), elapsed_s, image_path, meta),
            )

    def get_messages(self, sid: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM messages WHERE session_id = ? AND role IN ('user','assistant') ORDER BY id",
            (sid,),
        ).fetchall()
        return [dict(row) for row in rows]

    def get_session_ids(self, limit: int = 40) -> list[str]:
        rows = self._conn.execute(
            "SELECT id FROM sessions ORDER BY created_at DESC, rowid DESC LIMIT ?", (limit,)
        ).fetchall()
        return [row["id"] for row in rows]
