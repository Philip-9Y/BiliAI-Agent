"""业务编排：截图/文字 → 对话 Agent（工具调用）→ 入库。"""

from __future__ import annotations

import json
import logging
from datetime import datetime

from PIL import Image
from PySide6.QtCore import QObject, Signal

from core.config import Config
from core.context import ContextWatcher
from core.controller_capture import CaptureFlowMixin
from core.controller_memory import MemoryFlowMixin
from core.conversation import ConversationAgent
from core.memory import MemoryManager
from core.store import Store
from core.telemetry import Telemetry

LOGGER = logging.getLogger("biliask")


class Controller(CaptureFlowMixin, MemoryFlowMixin, QObject):
    toast = Signal(str)
    history_changed = Signal(str)
    capture_started = Signal()
    capture_finished = Signal()
    answer_started = Signal(str)
    answer_finished = Signal(str)
    answer_failed = Signal(str, str)
    memory_changed = Signal()
    memory_status = Signal(str)
    settings_changed = Signal()

    def __init__(
        self,
        store: Store,
        config: Config,
        main_window,
        agent: ConversationAgent,
        context_watcher: ContextWatcher | None = None,
        bridge=None,
        question_provider=None,
        ui_adapter=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.config = config
        self.main = main_window
        if ui_adapter is None:
            raise ValueError("Controller 需要 ui_adapter（由 bootstrap 或测试提供）")
        self.ui = ui_adapter
        self.agent = agent
        self.context_watcher = context_watcher
        self.bridge = bridge
        self.memory = agent.memory or MemoryManager(store, config)
        self.telemetry = Telemetry(
            self.store.data_dir, enabled=bool(config.data.get("telemetry_enabled", True))
        )
        self._question_provider = question_provider or self._ask_question

        self._capturing = False
        self._pending_image: Image.Image | None = None
        self._overlay = None
        self._pending_context = None
        self._restore_main = False
        self._consolidating = False
        self._auto_memory_running = False
        self._auto_memory_counts: dict[str, int] = {}

        self.main.capture_requested.connect(self.start_capture)
        self.main.settings_requested.connect(self.open_settings)
        self.main.message_sent.connect(self.send_text)
        self.main.delete_requested.connect(self.delete_session)
        self.main.consolidate_requested.connect(self.consolidate_memories)
        self.main.memory_toggle_requested.connect(self.toggle_memory)
        self.main.memory_delete_requested.connect(self.delete_memory)
        self.main.memory_update_requested.connect(self.update_memory)
        self.main.note_requested.connect(self.create_note_from_message)

        self.agent.started.connect(self._on_agent_started)
        self.agent.step.connect(self._on_agent_step)
        self.agent.delta.connect(self.main.agent_delta)
        self.agent.finished.connect(self._on_agent_finished)
        self.agent.failed.connect(self._on_agent_failed)
        self.agent.confirmation_requested.connect(self._on_confirmation)
        self._consolidation_done.connect(self._on_consolidation_done)

    # ------------------------------------------------------------------ 截图







    # ------------------------------------------------------------------ 上下文

    # ------------------------------------------------------------------ 提交

    def send_text(self, sid: str, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        if sid and self.agent.is_running(sid):
            self.toast.emit("这个会话还在生成，请稍候")
            return
        if not sid:
            context_text = self._collect_context()
            sid = self.store.create_session(
                text,
                None,
                self.config.model,
                datetime.now(),
                context=context_text or None,
            )
        self.store.add_message(sid, "user", text)
        self.main.open_session(sid)
        self.history_changed.emit(sid)
        self.agent.run(sid)

    # ------------------------------------------------------------------ Agent
    def _on_agent_started(self, sid: str) -> None:
        self.main.agent_started(sid)
        self.answer_started.emit(sid)

    def _on_agent_step(self, sid: str, step: dict) -> None:
        self.main.agent_step(sid, step)

    def _on_agent_finished(self, sid: str, text: str) -> None:
        self.main.agent_finished(sid, text)
        self.main.refresh_history()
        self.main.refresh_notes()
        self.answer_finished.emit(sid)
        self._record_run(sid, "ok", text)
        self._maybe_auto_memory(sid)

    def _record_run(self, sid: str, status: str, text: str = "") -> None:
        try:
            messages = self.store.get_messages(sid)
            assistant = next(
                (row for row in reversed(messages) if row["role"] == "assistant"), None
            )
            steps = []
            if assistant and assistant.get("meta"):
                try:
                    steps = json.loads(assistant["meta"]).get("steps") or []
                except (TypeError, ValueError):
                    steps = []
            self.telemetry.record(
                "run",
                session=sid[:12],
                status=status,
                route=getattr(self.agent, "last_route", ""),
                elapsed_s=(assistant or {}).get("elapsed_s"),
                chars=len(text or ""),
                tools=sum(1 for step in steps if step.get("type") == "tool_call"),
                streamed=bool(assistant and assistant.get("meta") and "streamed" in str(assistant["meta"])),
            )
        except Exception:  # noqa: BLE001
            LOGGER.exception("记录运行指标失败")

    def _maybe_auto_memory(self, sid: str) -> None:
        """对话达到一定长度后，在后台自动提取一次长期记忆。"""
        if not bool(self.config.data.get("auto_memory", True)):
            return
        if not self.config.api_key:
            return
        if self._consolidating or self._auto_memory_running:
            return
        messages = self.store.get_messages(sid)
        if len(messages) < 6:
            return
        last_count = self._auto_memory_counts.get(sid, 0)
        if len(messages) - last_count < 6:
            return

        self._auto_memory_counts[sid] = len(messages)
        self._auto_memory_running = True
        self.memory_status.emit("正在自动整理长期记忆…")

        def work() -> None:
            try:
                result = self.memory.consolidate([sid], max_sessions=1)
                added = int(result.get("added") or 0)
                merged = int(result.get("merged") or 0)
                if added or merged:
                    self.memory_status.emit(
                        f"已自动整理记忆：新增 {added} 条，合并 {merged} 条"
                    )
                    self.memory_changed.emit()
                elif result.get("error"):
                    LOGGER.warning("自动整理记忆失败: %s", result["error"])
            except Exception:  # noqa: BLE001
                LOGGER.exception("自动整理记忆异常")
            finally:
                self._auto_memory_running = False

        import threading

        threading.Thread(target=work, daemon=True, name="auto-memory").start()

    def _on_agent_failed(self, sid: str, message: str) -> None:
        self.main.agent_failed(sid, message)
        self.main.refresh_history()
        self.answer_failed.emit(sid, message)
        self._record_run(sid, "error", "")

    def _on_confirmation(self, request_id: str, tool: str, args_json: str) -> None:
        allow = self.ui.confirm_tool(tool, args_json)
        self.agent.resolve_confirmation(request_id, allow)

    # ------------------------------------------------------------------ 笔记

    # ------------------------------------------------------------------ 记忆

    _consolidation_done = Signal(object)





    # ------------------------------------------------------------------ 其他
    def open_settings(self) -> None:
        if self.ui.open_settings():
            self.toast.emit("设置已保存")
            self.settings_changed.emit()

    def open_in_main(self, sid: str) -> None:
        self.main.show_and_raise()
        self.main.open_session(sid)

    def delete_session(self, sid: str) -> None:
        self.agent.stop(sid)
        image_rel = self.store.delete_session(sid)
        if image_rel:
            path = self.store.data_dir / image_rel
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                LOGGER.warning("删除截图失败: %s", path)
        self.main.on_session_deleted(sid)

    def shutdown(self) -> None:
        self.agent.stop()
        self._capturing = False
        self._release_overlay()
