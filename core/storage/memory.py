"""Store 的 记忆 方法组。"""

from __future__ import annotations

import uuid

from core.storage.schema import _iso


class MemoryMixin:
    def add_memory(self, content: str, tags: str = "", sources: str = "") -> str:
        mid = uuid.uuid4().hex[:12]
        now = _iso()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO memories (id, created_at, updated_at, content, tags, sources, enabled)"
                " VALUES (?,?,?,?,?,?,1)",
                (mid, now, now, content, tags, sources),
            )
        return mid

    def update_memory(
        self,
        mid: str,
        content: str | None = None,
        tags: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        fields = []
        values = []
        if content is not None:
            fields.append("content = ?")
            values.append(content)
        if tags is not None:
            fields.append("tags = ?")
            values.append(tags)
        if enabled is not None:
            fields.append("enabled = ?")
            values.append(1 if enabled else 0)
        if not fields:
            return
        fields.append("updated_at = ?")
        values.append(_iso())
        values.append(mid)
        with self._lock, self._conn:
            self._conn.execute(f"UPDATE memories SET {', '.join(fields)} WHERE id = ?", values)

    def get_memory(self, mid: str) -> dict | None:
        row = self._conn.execute("SELECT * FROM memories WHERE id = ?", (mid,)).fetchone()
        return dict(row) if row else None

    def set_memory_embedding(self, mid: str, embedding: bytes, text_hash: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE memories SET embedding = ?, embedding_hash = ? WHERE id = ?",
                (embedding, text_hash, mid),
            )

    def list_memories(self, query: str = "", include_disabled: bool = True) -> list[dict]:
        query = (query or "").strip()
        conditions = []
        params: list = []
        if not include_disabled:
            conditions.append("enabled = 1")
        if query:
            conditions.append("(content LIKE ? OR tags LIKE ?)")
            params.extend([f"%{query}%", f"%{query}%"])
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        rows = self._conn.execute(
            f"SELECT * FROM memories {where} ORDER BY updated_at DESC, rowid DESC", params
        ).fetchall()
        return [dict(row) for row in rows]

    def delete_memory(self, mid: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM memories WHERE id = ?", (mid,))

    def memory_count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM memories").fetchone()
        return int(row["n"])
