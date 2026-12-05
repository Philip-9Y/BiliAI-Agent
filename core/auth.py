"""本地账号：SQLite + PBKDF2 密码哈希 + 每账号独立数据目录。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import shutil
import sqlite3
import threading
import uuid
from datetime import datetime
from pathlib import Path

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{2,24}$")
_ITERATIONS = 260_000
_PREFIX = "pbkdf2_sha256"


class AuthError(ValueError):
    """可直接展示给用户的登录/注册错误。"""


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _hash_password(password: str, salt: bytes, iterations: int = _ITERATIONS) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return (
        f"{_PREFIX}${iterations}$"
        f"{base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"
    )


def _verify_password(password: str, encoded: str) -> bool:
    try:
        prefix, iterations, salt_b64, expected_b64 = encoded.split("$", 3)
        if prefix != _PREFIX:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(expected_b64)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(iterations)
        )
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


class AuthService:
    """账号只存密码哈希；聊天/笔记/记忆放到每个用户自己的目录。"""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL,
                last_login TEXT
            );
            """
        )
        self._ensure_role_column()
        self._conn.commit()

    def _ensure_role_column(self) -> None:
        columns = [row[1] for row in self._conn.execute("PRAGMA table_info(users)")]
        if "role" not in columns:
            self._conn.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'"
            )

    def count_users(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    def last_username(self) -> str:
        with self._lock:
            row = self._conn.execute(
                "SELECT username FROM users ORDER BY COALESCE(last_login, created_at) DESC LIMIT 1"
            ).fetchone()
        return str(row["username"]) if row else ""

    def register(self, username: str, password: str) -> dict:
        username = (username or "").strip()
        if not _USERNAME_RE.fullmatch(username):
            raise AuthError("用户名需为 2–24 位中文、字母、数字、下划线或短横线")
        if len(password or "") < 6:
            raise AuthError("密码至少 6 位")
        if len(password) > 128:
            raise AuthError("密码过长")
        salt = secrets.token_bytes(16)
        created = _now()
        try:
            with self._lock:
                user_id = uuid.uuid4().hex
                self._conn.execute(
                    "INSERT INTO users (id, username, password_hash, created_at, last_login) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (user_id, username, _hash_password(password, salt), created, created),
                )
                self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise AuthError("这个用户名已经存在") from exc
        return {
            "id": user_id,
            "username": username,
            "role": "user",
            "created_at": created,
            "last_login": created,
        }

    def login(self, username: str, password: str) -> dict:
        username = (username or "").strip()
        if not username or not password:
            raise AuthError("请输入用户名和密码")
        with self._lock:
            row = self._conn.execute(
                "SELECT id, username, password_hash, role, created_at FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            if row is None or not _verify_password(password, row["password_hash"]):
                raise AuthError("用户名或密码错误")
            self._conn.execute(
                "UPDATE users SET last_login = ? WHERE id = ?", (_now(), row["id"])
            )
            self._conn.commit()
        return {
            "id": str(row["id"]),
            "username": str(row["username"]),
            "role": str(row["role"] or "user"),
            "created_at": str(row["created_at"]),
            "last_login": _now(),
        }

    def set_role(self, username: str, role: str) -> None:
        if role not in {"admin", "user"}:
            raise AuthError("角色只能是 admin 或 user")
        with self._lock:
            cursor = self._conn.execute(
                "UPDATE users SET role = ? WHERE username = ?", (role, username)
            )
            self._conn.commit()
            if cursor.rowcount == 0:
                raise AuthError("用户不存在")

    def set_password(self, username: str, password: str) -> None:
        if len(password or "") < 6:
            raise AuthError("密码至少 6 位")
        salt = secrets.token_bytes(16)
        with self._lock:
            cursor = self._conn.execute(
                "UPDATE users SET password_hash = ? WHERE username = ?",
                (_hash_password(password, salt), username),
            )
            self._conn.commit()
            if cursor.rowcount == 0:
                raise AuthError("用户不存在")

    def list_users(self) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, username, role, created_at, last_login FROM users ORDER BY created_at"
            ).fetchall()
        return [dict(row) for row in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def user_data_dir(base_dir: Path, user_id: str) -> Path:
    return Path(base_dir) / "users" / user_id


def prepare_user_data(target_dir: Path, legacy_dir: Path) -> None:
    """首个账号继承旧版 data/ 中的聊天、截图和笔记，不移动原目录。"""
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    legacy_dir = Path(legacy_dir)
    db = target_dir / "bili_ask.db"
    legacy_db = legacy_dir / "bili_ask.db"
    if not db.exists() and legacy_db.exists():
        # 用 SQLite backup 而不是直接复制，兼容 WAL 中尚未 checkpoint 的数据
        source = sqlite3.connect(str(legacy_db))
        target = sqlite3.connect(str(db))
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
    captures = target_dir / "captures"
    if not captures.exists() and (legacy_dir / "captures").is_dir():
        shutil.copytree(legacy_dir / "captures", captures)
    notes = target_dir / "notes.jsonl"
    if not notes.exists() and (legacy_dir / "notes.jsonl").exists():
        shutil.copy2(legacy_dir / "notes.jsonl", notes)


def user_stats(base_dir: Path, user_id: str) -> dict:
    """管理员总览用：只返回数量，不读取密码或消息内容。"""
    db = Path(base_dir) / "users" / user_id / "bili_ask.db"
    if not db.exists():
        return {"sessions": 0, "notes": 0, "memories": 0, "has_data": False}
    try:
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            def count(table: str) -> int:
                try:
                    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                except sqlite3.Error:
                    return 0

            return {
                "sessions": count("sessions"),
                "notes": count("notes"),
                "memories": count("memories"),
                "has_data": True,
            }
        finally:
            conn.close()
    except sqlite3.Error:
        return {"sessions": 0, "notes": 0, "memories": 0, "has_data": False}
