"""管理员 CLI：创建/提升/降级本机账号，不把密码写进代码。"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.auth import AuthError, AuthService  # noqa: E402
from core.config import DATA_DIR  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="BiliAI Agent 管理员切换")
    parser.add_argument("username", nargs="?", help="账号名")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--promote", action="store_true", help="提升为管理员")
    group.add_argument("--demote", action="store_true", help="降为普通用户")
    group.add_argument("--create-admin", action="store_true", help="创建独立管理员账号")
    group.add_argument("--reset-password", action="store_true", help="重置指定账号密码")
    group.add_argument("--list", action="store_true", help="列出本机账号")
    args = parser.parse_args()

    auth = AuthService(DATA_DIR / "auth.db")
    try:
        if args.list:
            for user in auth.list_users():
                print(f"{user['username']}\t{user['role']}\t{user['created_at']}")
            return 0
        if not args.username:
            parser.print_help()
            return 2
        if args.create_admin:
            password = getpass.getpass("新管理员密码（至少 6 位）: ")
            if password != getpass.getpass("再次输入: "):
                print("两次密码不一致")
                return 2
            auth.register(args.username, password)
            auth.set_role(args.username, "admin")
            print(f"已创建管理员：{args.username}")
            return 0
        if args.reset_password:
            password = getpass.getpass("新密码（至少 6 位）: ")
            if password != getpass.getpass("再次输入: "):
                print("两次密码不一致")
                return 2
            auth.set_password(args.username, password)
            print(f"已重置密码：{args.username}")
            return 0
        if args.promote:
            auth.set_role(args.username, "admin")
            print(f"已提升为管理员：{args.username}")
            return 0
        if args.demote:
            auth.set_role(args.username, "user")
            print(f"已降为普通用户：{args.username}")
            return 0
        parser.print_help()
        return 2
    except AuthError as exc:
        print(f"失败：{exc}")
        return 1
    finally:
        auth.close()


if __name__ == "__main__":
    raise SystemExit(main())
