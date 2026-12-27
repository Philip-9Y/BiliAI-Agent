"""Workspace 注入边界测试：账号目录显式传递，不再依赖全局活动目录。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.config import Config  # noqa: E402
from core.plugins import PluginManager  # noqa: E402
from core.services.workspace_data import WorkspaceData  # noqa: E402
from core.store import Store  # noqa: E402
from core.tools import ToolRegistry  # noqa: E402
from core.workspace import Workspace  # noqa: E402


class WorkspaceTest(unittest.TestCase):
    def test_workspace_owns_data_dir_and_role(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            workspace = Workspace("u1", "yzc", "admin", Path(temp) / "user")
            self.assertTrue(workspace.data_dir.is_dir())
            self.assertTrue(workspace.is_admin)
            self.assertEqual(workspace.captures_dir, workspace.data_dir / "captures")

    def test_plugin_manager_honors_injected_data_dir(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            workspace = Workspace("u1", "philip", "user", root / "user")
            manager = PluginManager(
                Config(path=root / "config.json"),
                ToolRegistry(),
                data_dir=workspace.data_dir,
            )
            try:
                self.assertEqual(manager.user_dir, workspace.data_dir / "plugins")
                self.assertTrue(manager.user_dir.is_dir())
            finally:
                manager.close()

    def test_workspace_data_is_ui_facade(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "user")
            try:
                data = WorkspaceData(store)
                data.add_note("标题", "正文", "标签")
                self.assertEqual(data.stats(), {"sessions": 0, "notes": 1, "memories": 0})
                self.assertEqual(len(data.list_notes("标题")), 1)
            finally:
                store.close()


if __name__ == "__main__":
    unittest.main()
