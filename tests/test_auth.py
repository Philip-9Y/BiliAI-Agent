"""本机账号测试：哈希、登录、重复用户名、旧数据继承。"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.auth import AuthError, AuthService, prepare_user_data  # noqa: E402


class AuthTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.auth = AuthService(self.root / "auth.db")

    def tearDown(self) -> None:
        self.auth.close()
        self.tmp.cleanup()

    def test_register_and_login(self) -> None:
        user = self.auth.register("alice", "secret123")
        self.assertEqual(user["username"], "alice")
        self.assertEqual(self.auth.login("alice", "secret123")["id"], user["id"])
        with self.assertRaises(AuthError):
            self.auth.login("alice", "wrong-password")

    def test_password_is_hashed(self) -> None:
        self.auth.register("bob", "secret123")
        row = self.auth._conn.execute(
            "SELECT password_hash FROM users WHERE username = ?", ("bob",)
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertTrue(row["password_hash"].startswith("pbkdf2_sha256$"))
        self.assertNotIn("secret123", row["password_hash"])

    def test_admin_role(self) -> None:
        self.auth.register("yzc", "new-password-123")
        self.assertEqual(self.auth.login("yzc", "new-password-123")["role"], "user")
        self.auth.set_role("yzc", "admin")
        self.assertEqual(self.auth.login("yzc", "new-password-123")["role"], "admin")

    def test_duplicate_username(self) -> None:
        self.auth.register("alice", "secret123")
        with self.assertRaises(AuthError):
            self.auth.register("ALICE", "secret456")

    def test_first_profile_copies_legacy_database(self) -> None:
        legacy = self.root / "legacy"
        legacy.mkdir()
        conn = sqlite3.connect(legacy / "bili_ask.db")
        conn.execute("CREATE TABLE sessions (id TEXT)")
        conn.execute("INSERT INTO sessions VALUES ('old-session')")
        conn.commit()
        conn.close()
        target = self.root / "users" / "u1"
        prepare_user_data(target, legacy)
        copied = sqlite3.connect(target / "bili_ask.db")
        try:
            self.assertEqual(
                copied.execute("SELECT id FROM sessions").fetchone()[0], "old-session"
            )
        finally:
            copied.close()


if __name__ == "__main__":
    unittest.main()
