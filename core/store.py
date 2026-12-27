"""本地存储门面：连接/迁移 + 会话/笔记/记忆方法组。

data/bili_ask.db + captures/YYYY-MM-DD/...
原有 `Store` API 保持兼容。
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from core.storage.base import StoreBase
from core.storage.memory import MemoryMixin
from core.storage.notes import NoteMixin
from core.storage.session import SessionMixin


class Store(StoreBase, SessionMixin, NoteMixin, MemoryMixin):
    def import_legacy_jsonl(self, path: Path) -> int:
        """把旧版 notes.jsonl 导入 SQLite；已有数据则跳过。"""
        path = Path(path)
        if self.session_count() > 0 or not path.exists():
            return 0
        groups: dict[str, list[dict]] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            sid = str(record.get("session") or record.get("ts") or uuid.uuid4().hex[:12])
            groups.setdefault(sid, []).append(record)

        imported = 0
        for sid, records in groups.items():
            records.sort(key=lambda r: str(r.get("ts", "")))
            first = records[0]
            when = _parse_dt(first.get("ts"))
            new_sid = self.create_session(
                str(first.get("question") or ""),
                first.get("image"),
                first.get("model"),
                when=when,
            )
            for record in records:
                record_when = _parse_dt(record.get("ts"))
                question = str(record.get("question") or "")
                answer = str(record.get("answer") or "")
                if question:
                    self.add_message(new_sid, "user", question, when=record_when)
                if answer:
                    self.add_message(
                        new_sid, "assistant", answer, elapsed_s=record.get("elapsed_s"), when=record_when
                    )
            imported += 1
        return imported


def _parse_dt(value) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None
