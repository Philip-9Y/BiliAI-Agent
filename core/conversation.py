"""对话式 Agent：在同一个会话里回答问题或调用工具完成任务。

与旧 AgentRunner 的区别：
- 直接读写会话历史（截图/追问都在同一上下文里）
- 工具调用结果持久化到 assistant 消息的 meta 字段，历史可回放
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid

from PySide6.QtCore import QObject, Signal

from core.agent.model_gateway import ModelGateway
from core.agent.prompt_builder import CHAT_SYSTEM_PROMPT, PromptBuilder
from core.agent.tool_executor import ToolExecutor
from core.config import Config
from core.memory import MemoryManager
from core.store import Store
from core.tools import ToolRegistry

LOGGER = logging.getLogger("biliask.chat")

__all__ = ["ConversationAgent", "CHAT_SYSTEM_PROMPT"]


class ConversationAgent(QObject):
    started = Signal(str)
    step = Signal(str, dict)
    delta = Signal(str, str)
    finished = Signal(str, str)
    failed = Signal(str, str)
    confirmation_requested = Signal(str, str, str)

    def __init__(
        self,
        store: Store,
        config: Config,
        registry: ToolRegistry,
        memory: MemoryManager | None = None,
        llm_factory=None,
        model_router=None,
        max_steps: int = 8,
        permission=None,
        entity=None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self.config = config
        self.registry = registry
        self.memory = memory
        self.permission = permission
        self.entity = entity
        self.prompt_builder = PromptBuilder(
            store, config, memory=memory, entity=entity
        )
        self._llm_factory = llm_factory
        self.model_gateway = ModelGateway(
            store, config, model_router=model_router, llm_factory=llm_factory
        )
        self.model_router = self.model_gateway.model_router
        self.last_route = ""
        self.last_memory_count = 0
        self.last_tool_count = 0
        self.last_video_source = ""
        self.max_steps = max_steps
        self._runs: dict[str, threading.Event] = {}
        self._stop_events: dict[str, threading.Event] = {}
        self._confirm_waiters: dict[str, threading.Event] = {}
        self._confirm_results: dict[str, bool] = {}
        self.tool_executor = ToolExecutor(
            registry, permission=permission, confirm=self._ask_confirmation
        )

    # ------------------------------------------------------------------
    def is_running(self, sid: str) -> bool:
        return sid in self._runs

    def stop(self, sid: str | None = None) -> None:
        if sid is None:
            for event in self._stop_events.values():
                event.set()
        else:
            event = self._stop_events.get(sid)
            if event is not None:
                event.set()

    def resolve_confirmation(self, request_id: str, allowed: bool) -> None:
        self._confirm_results[request_id] = allowed
        waiter = self._confirm_waiters.pop(request_id, None)
        if waiter is not None:
            waiter.set()

    def run(self, sid: str, task: str = "") -> None:
        if sid in self._runs:
            self.failed.emit(sid, "这个会话正在生成中")
            return
        stop_event = threading.Event()
        self._runs[sid] = stop_event
        self._stop_events[sid] = stop_event
        self.started.emit(sid)
        threading.Thread(
            target=self._run, args=(sid, task, stop_event), daemon=True, name=f"chat-{sid}"
        ).start()

    # ------------------------------------------------------------------
    def _make_client(self, sid: str):
        client = self.model_gateway.choose_client(sid)
        self.last_route = self.model_gateway.last_route
        return client

    def _build_messages(self, sid: str, client=None) -> list[dict]:
        bundle = self.prompt_builder.build(sid, client)
        self.last_memory_count = bundle.memory_count
        self.last_video_source = bundle.video_source
        return bundle.messages

    def _stream_allowed(self, sid: str, client, task: str) -> bool:
        return self.model_gateway.stream_allowed(sid, client, task)

    def _route_label(self) -> str:
        return self.model_gateway.route_label(self.last_route)

    def _status(self, sid: str, steps: list[dict], text: str) -> None:
        steps.append({"type": "status", "text": text})
        self.step.emit(sid, {"type": "status", "text": text})

    def _run(self, sid: str, task: str, stop_event: threading.Event) -> None:
        started = time.time()
        steps: list[dict] = []
        self.last_memory_count = 0
        self.last_tool_count = 0
        try:
            client = self._make_client(sid)
            self._status(sid, steps, f"模型路由：{self._route_label()}")
            messages = self._build_messages(sid, client=client)
            self._status(sid, steps, f"记忆检索：命中 {self.last_memory_count} 条")
            self._status(sid, steps, f"视频追溯：{self.last_video_source}")
            if task:
                messages.append({"role": "user", "content": task})
            tools = self.registry.specs()

            # 简单纯文字问答直接流式输出；工具/截图仍走下面的 Agent 循环
            if self._stream_allowed(sid, client, task):
                parts: list[str] = []
                result = {}
                try:
                    result = client.stream_chat(
                        messages, lambda chunk: (parts.append(chunk), self.delta.emit(sid, chunk)), stop_event
                    )
                except Exception:  # noqa: BLE001
                    LOGGER.exception("流式回答失败，回退普通流程")
                if stop_event.is_set():
                    self.failed.emit(sid, "已停止")
                    return
                if parts:
                    final_text = "".join(parts).strip()
                    if result.get("finish_reason") == "length":
                        final_text += (
                            "\n\n> ⚠️ 回答达到模型长度上限，可能未完整。"
                            "可以在设置里调大「最大回复 tokens」。"
                        )
                    elapsed = round(time.time() - started, 2)
                    self._status(
                        sid,
                        steps,
                        f"完成：流式 · {elapsed}s · 工具 {self.last_tool_count} 次",
                    )
                    self.store.add_message(
                        sid,
                        "assistant",
                        final_text,
                        elapsed_s=elapsed,
                        meta=json.dumps(
                            {"steps": steps, "streamed": True}, ensure_ascii=False
                        ),
                    )
                    self.finished.emit(sid, final_text)
                    return

            final_parts: list[str] = []
            continuations = 0
            empty_retries = 0
            for _ in range(self.max_steps):
                if stop_event.is_set():
                    self.failed.emit(sid, "已停止")
                    return
                message = client.chat_with_tools(messages, tools)
                content = (message.get("content") or "").strip()
                tool_calls = message.get("tool_calls") or []
                finish_reason = message.get("_finish_reason")

                if not tool_calls:
                    if content:
                        final_parts.append(content)

                    # 被 max_tokens 截断：让模型从断点继续写，最多续写 2 次
                    if finish_reason == "length" and continuations < 2:
                        continuations += 1
                        self.step.emit(
                            sid, {"type": "assistant", "text": "回答较长，正在自动续写…"}
                        )
                        if content:
                            messages.append({"role": "assistant", "content": content})
                        messages.append(
                            {
                                "role": "user",
                                "content": (
                                    "上一条回答因长度限制被截断。请从截断处直接继续写，"
                                    "不要重复已有内容，不要重新开头。"
                                ),
                            }
                        )
                        continue

                    # 模型偶尔返回空正文：给一次明确的重试机会
                    if not content and not final_parts and empty_retries < 1:
                        empty_retries += 1
                        messages.append(
                            {
                                "role": "user",
                                "content": "请直接输出正文，不要留空；如果无法回答，请说明原因。",
                            }
                        )
                        continue

                    final_text = "".join(final_parts).strip()
                    if not final_text:
                        final_text = "（模型没有返回内容）"
                    truncated = finish_reason == "length"
                    if truncated:
                        final_text += (
                            "\n\n> ⚠️ 回答达到模型长度上限，可能未完整。"
                            "可以在设置里调大「最大回复 tokens」。"
                        )
                    elapsed = round(time.time() - started, 2)
                    self._status(
                        sid,
                        steps,
                        f"完成：{self._route_label()} · {elapsed}s · 工具 {self.last_tool_count} 次",
                    )
                    meta_data: dict = {"steps": steps}
                    if truncated:
                        meta_data["truncated"] = True
                    self.store.add_message(
                        sid,
                        "assistant",
                        final_text,
                        elapsed_s=elapsed,
                        meta=(
                            json.dumps(meta_data, ensure_ascii=False)
                            if (steps or truncated)
                            else None
                        ),
                    )
                    self.finished.emit(sid, final_text)
                    return

                if content:
                    steps.append({"type": "assistant", "text": content})
                    self.step.emit(sid, {"type": "assistant", "text": content})

                messages.append(
                    {"role": "assistant", "content": content, "tool_calls": tool_calls}
                )
                for call in tool_calls:
                    if stop_event.is_set():
                        self.failed.emit(sid, "已停止")
                        return
                    function = call.get("function") or {}
                    name = function.get("name") or ""
                    raw_arguments = function.get("arguments") or "{}"
                    arguments = self.tool_executor.parse_arguments(raw_arguments)
                    self.step.emit(
                        sid, {"type": "tool_call", "name": name, "args": arguments}
                    )
                    steps.append(
                        {"type": "tool_call", "name": name, "args": arguments}
                    )
                    self.last_tool_count += 1

                    outcome = self.tool_executor.execute(name, arguments)
                    result_text = outcome.text
                    ok = outcome.ok
                    self.step.emit(
                        sid,
                        {
                            "type": "tool_result",
                            "name": name,
                            "ok": ok,
                            "summary": result_text[:300],
                        },
                    )
                    steps.append(
                        {
                            "type": "tool_result",
                            "name": name,
                            "ok": ok,
                            "summary": result_text[:300],
                        }
                    )
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                            "content": result_text[:6000],
                        }
                    )
            self.failed.emit(sid, f"超过最大步数（{self.max_steps}），任务未完成")
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("对话 Agent 执行失败")
            self.failed.emit(sid, str(exc))
        finally:
            self._runs.pop(sid, None)
            self._stop_events.pop(sid, None)

    def _needs_confirmation(self, tool_name: str) -> bool:
        spec = self.registry.get(tool_name)
        return bool(spec and spec.dangerous)

    def _ask_confirmation(self, tool_name: str, arguments: dict) -> bool:
        request_id = uuid.uuid4().hex[:8]
        waiter = threading.Event()
        self._confirm_waiters[request_id] = waiter
        self.confirmation_requested.emit(
            request_id, tool_name, json.dumps(arguments, ensure_ascii=False)
        )
        if not waiter.wait(timeout=90):
            self._confirm_waiters.pop(request_id, None)
            return False
        return self._confirm_results.pop(request_id, False)
