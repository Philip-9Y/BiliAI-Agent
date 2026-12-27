"""模型网关：选择本地/云端、回退云端、流式资格与路由文案。"""

from __future__ import annotations

import logging

from core.config import Config
from core.llm import DeepSeekClient
from core.model_router import ModelRouter
from core.store import Store

LOGGER = logging.getLogger("biliask.gateway")

ROUTE_LABELS = {
    "cloud:screenshot": "云端视觉模型 · 截图",
    "cloud:emotional": "云端 · 情感对话",
    "cloud:manual": "云端 · 手动",
    "cloud:auto": "云端 · 自动",
    "cloud:local-unavailable": "云端 · 本地不可用",
    "cloud:local-tool": "云端 · 本地优先但工具任务",
    "local:auto": "本地 Ollama · 自动",
    "local:manual": "本地 Ollama · 手动",
}


class ModelGateway:
    def __init__(
        self,
        store: Store,
        config: Config,
        model_router: ModelRouter | None = None,
        llm_factory=None,
    ) -> None:
        self.store = store
        self.config = config
        self.model_router = model_router or ModelRouter(config)
        self._llm_factory = llm_factory
        self.last_route = ""

    def choose_client(self, sid: str):
        if self._llm_factory is not None:
            return self._llm_factory()
        try:
            session = self.store.get_session(sid) or {}
            rows = self.store.get_messages(sid)
            has_image = bool(session.get("image_path")) or any(
                row.get("image_path") for row in rows
            )
            question = ""
            for row in reversed(rows):
                if row["role"] == "user":
                    question = row["content"] or ""
                    break
            client, route = self.model_router.choose(question, has_image)
            self.last_route = route
            LOGGER.info("模型路由: %s", route)
            return client
        except Exception:  # noqa: BLE001
            LOGGER.exception("模型路由失败，使用云端")
            return DeepSeekClient(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                model=self.config.model,
                max_tokens=int(self.config.data.get("max_tokens", 4096)),
                temperature=float(self.config.data.get("temperature", 0.6)),
                retries=int(self.config.data.get("http_retries", 2)),
                backoff=float(self.config.data.get("http_backoff", 1.0)),
            )

    def stream_allowed(self, sid: str, client, task: str) -> bool:
        if self._llm_factory is not None or task:
            return False
        if not hasattr(client, "stream_chat"):
            return False
        session = self.store.get_session(sid) or {}
        if session.get("image_path"):
            return False
        rows = self.store.get_messages(sid)
        if any(row.get("image_path") for row in rows):
            return False
        question = ""
        for row in reversed(rows):
            if row["role"] == "user":
                question = row["content"] or ""
                break
        return self.model_router.is_simple(question)

    @staticmethod
    def route_label(route: str) -> str:
        return ROUTE_LABELS.get(route, route or "未知")
