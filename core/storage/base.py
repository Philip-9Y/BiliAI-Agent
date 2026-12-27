"""SQLite 连接、迁移与截图存储。"""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from PIL import Image

from core.storage.schema import SCHEMA


class StoreBase:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.captures_dir = self.data_dir / "captures"
        self.captures_dir.mkdir(exist_ok=True)
        self.db_path = self.data_dir / "bili_ask.db"
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()
        self._ensure_columns()

    def _ensure_columns(self) -> None:
        session_columns = [row[1] for row in self._conn.execute("PRAGMA table_info(sessions)")]
        if "context" not in session_columns:
            self._conn.execute("ALTER TABLE sessions ADD COLUMN context TEXT")
        if "summary" not in session_columns:
            self._conn.execute("ALTER TABLE sessions ADD COLUMN summary TEXT")
        if "summary_upto" not in session_columns:
            self._conn.execute(
                "ALTER TABLE sessions ADD COLUMN summary_upto INTEGER DEFAULT 0"
            )
        memory_columns = [row[1] for row in self._conn.execute("PRAGMA table_info(memories)")]
        if "embedding" not in memory_columns:
            self._conn.execute("ALTER TABLE memories ADD COLUMN embedding BLOB")
        if "embedding_hash" not in memory_columns:
            self._conn.execute("ALTER TABLE memories ADD COLUMN embedding_hash TEXT")
        message_columns = [row[1] for row in self._conn.execute("PRAGMA table_info(messages)")]
        if "meta" not in message_columns:
            self._conn.execute("ALTER TABLE messages ADD COLUMN meta TEXT")
        self._conn.commit()

    def save_capture(self, img: Image.Image, when: datetime | None = None) -> str:
        when = when or datetime.now()
        day_dir = self.captures_dir / when.strftime("%Y-%m-%d")
        day_dir.mkdir(parents=True, exist_ok=True)
        path = day_dir / (when.strftime("%H%M%S_%f")[:-3] + ".png")
        img.save(path, format="PNG")
        return path.relative_to(self.data_dir).as_posix()

    def image_abspath(self, rel_path: str | None) -> Path | None:
        if not rel_path:
            return None
        path = (self.data_dir / rel_path).resolve()
        try:
            path.relative_to(self.data_dir.resolve())
        except ValueError:
            return None
        return path if path.exists() else None

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
