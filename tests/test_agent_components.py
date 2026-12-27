"""Agent 组件测试：PromptBuilder 与 ToolExecutor 可以脱离对话循环测试。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.agent.model_gateway import ModelGateway  # noqa: E402
from core.agent.prompt_builder import CHAT_SYSTEM_PROMPT, PromptBuilder  # noqa: E402
from core.agent.tool_executor import ToolExecutor  # noqa: E402
from core.config import Config  # noqa: E402
from core.store import Store  # noqa: E402
from core.tools import ToolRegistry, ToolSpec  # noqa: E402


class _Deny:
    def allow(self, name: str):
        return False, f"当前权限不允许 {name}"


class AgentComponentsTest(unittest.TestCase):
    def test_model_gateway_route_label(self) -> None:
        self.assertEqual(ModelGateway.route_label("cloud:emotional"), "云端 · 情感对话")
        self.assertEqual(ModelGateway.route_label("local:auto"), "本地 Ollama · 自动")

    def test_prompt_builder_builds_system_and_history(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            store = Store(Path(temp) / "user")
            try:
                sid = store.create_session("什么是递归？")
                store.add_message(sid, "user", "什么是递归？")
                config = Config(path=Path(temp) / "config.json")
                config.data["summary_enabled"] = False
                bundle = PromptBuilder(store, config).build(sid)
                self.assertEqual(bundle.messages[0]["role"], "system")
                self.assertIn(CHAT_SYSTEM_PROMPT, bundle.messages[0]["content"])
                self.assertEqual(bundle.messages[-1]["content"], "什么是递归？")
            finally:
                store.close()

    def test_tool_executor_permission_denies_before_calling(self) -> None:
        called = []
        registry = ToolRegistry()
        registry.register(
            ToolSpec("danger_tool", "test", {"type": "object"}, lambda: called.append(1) or "ok")
        )
        outcome = ToolExecutor(registry, permission=_Deny()).execute("danger_tool", "{}")
        self.assertFalse(outcome.ok)
        self.assertIn("当前权限不允许", outcome.text)
        self.assertEqual(called, [])

    def test_tool_executor_confirmation_rejection(self) -> None:
        registry = ToolRegistry()
        called = []
        registry.register(
            ToolSpec(
                "danger_tool",
                "test",
                {"type": "object"},
                lambda: called.append(1) or "ok",
                dangerous=True,
            )
        )
        executor = ToolExecutor(registry, confirm=lambda _name, _args: False)
        outcome = executor.execute("danger_tool", {})
        self.assertFalse(outcome.ok)
        self.assertIn("用户拒绝", outcome.text)
        self.assertEqual(called, [])
        self.assertEqual(executor.parse_arguments("not-json"), {})


if __name__ == "__main__":
    unittest.main()
