"""语音 MVP 测试：规则、Function Calling 接口、确认、白名单、审计（不访问麦克风/网络）。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from voice.config import VoiceConfig  # noqa: E402
from voice.controller import VoiceController  # noqa: E402
from voice.executor import AuditLog, CommandExecutor, SystemAdapter  # noqa: E402
from voice.models import CommandIntent  # noqa: E402
from voice.nlu import ALLOWED_COMMANDS, FunctionCallingRouter, RuleIntentParser  # noqa: E402


class _Speaker:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str) -> None:
        self.spoken.append(text)


class VoiceNluTest(unittest.TestCase):
    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            config = VoiceConfig(data_dir=Path(temp))
            config.wake_model_path = "D:/models/nihao.onnx"
            config.tts_enabled = False
            config.save()
            loaded = VoiceConfig.load(Path(temp))
            self.assertEqual(loaded.wake_model_path, config.wake_model_path)
            self.assertFalse(loaded.tts_enabled)

    def test_mvp_commands_are_parsed(self) -> None:
        parser = RuleIntentParser()
        self.assertEqual(parser.parse("打开记事本").name, "open_app")
        self.assertEqual(parser.parse("打开记事本").args["app"], "记事本")
        self.assertEqual(parser.parse("让助手帮我打开打开哔哩哔哩").args["app"], "哔哩哔哩")
        self.assertEqual(parser.parse("把音量调到 50%").args, {"level": 50})
        self.assertTrue(parser.parse("截图").name == "screenshot")
        self.assertEqual(parser.parse("输入文本：你好").args["text"], "你好")
        self.assertEqual(parser.parse("查状态").name, "query_status")
        self.assertIsNone(parser.parse("今天天气怎么样"))

    def test_no_arbitrary_command(self) -> None:
        self.assertNotIn("run_script", ALLOWED_COMMANDS)
        self.assertIsNone(RuleIntentParser().parse("运行任意 shell 命令"))

    def test_function_calling_fallback_is_whitelisted(self) -> None:
        router = FunctionCallingRouter(
            function_caller=lambda _text, _functions: {
                "name": "open_app",
                "arguments": {"app": "记事本"},
            }
        )
        intent = router.parse("把那个东西启动起来")
        self.assertIsNotNone(intent)
        self.assertEqual(intent.name, "open_app")
        self.assertEqual(intent.source, "llm")
        bad = FunctionCallingRouter(
            function_caller=lambda _text, _functions: {
                "name": "run_script",
                "arguments": {"code": "rm -rf"},
            }
        )
        self.assertIsNone(bad.parse("把那个东西启动起来"))


class VoiceExecutorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.config = VoiceConfig(data_dir=Path(self.tmp.name), dry_run=True)
        self.audit = AuditLog(self.config.audit_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_confirmation_required_for_sensitive_command(self) -> None:
        executor = CommandExecutor(
            self.config,
            adapter=SystemAdapter(self.config),
            audit=self.audit,
            confirm=lambda _intent: False,
        )
        result = executor.execute(CommandIntent("screenshot"))
        self.assertFalse(result.ok)
        self.assertTrue(result.requires_confirmation)
        self.assertFalse(result.confirmation_granted)
        lines = self.config.audit_path.read_text(encoding="utf-8").splitlines()
        self.assertTrue(any('"event": "confirmation_denied"' in line for line in lines))

    def test_confirmed_dry_run_and_query_status(self) -> None:
        executor = CommandExecutor(self.config, adapter=SystemAdapter(self.config), audit=self.audit)
        result = executor.execute(CommandIntent("screenshot"), confirmed=True)
        self.assertTrue(result.ok)
        self.assertTrue(result.dry_run)
        status = executor.execute(CommandIntent("query_status"))
        self.assertTrue(status.ok)
        self.assertFalse(status.requires_confirmation)

    def test_unknown_app_and_script_are_rejected(self) -> None:
        executor = CommandExecutor(self.config, adapter=SystemAdapter(self.config), audit=self.audit)
        result = executor.execute(CommandIntent("open_app", {"app": "evil.exe"}), confirmed=True)
        self.assertFalse(result.ok)
        result2 = executor.execute(CommandIntent("run_script", {"code": "whoami"}))
        self.assertFalse(result2.ok)
        self.assertIn("白名单", result2.message)

    def test_pipeline_logs_and_speaks(self) -> None:
        speaker = _Speaker()
        controller = VoiceController(
            self.config,
            executor=CommandExecutor(self.config, adapter=SystemAdapter(self.config), audit=self.audit),
            speaker=speaker,
        )
        result = controller.handle_text("打开记事本", confirmed=True)
        self.assertTrue(result.ok)
        self.assertEqual(speaker.spoken[-1], result.message)
        events = [
            json.loads(line).get("event")
            for line in self.config.audit_path.read_text(encoding="utf-8").splitlines()
        ]
        self.assertIn("command_success", events)


if __name__ == "__main__":
    unittest.main()
