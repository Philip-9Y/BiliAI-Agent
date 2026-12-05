"""模型路由：本地 Ollama 负责简单问答，云端负责截图/工具/复杂任务。"""

from __future__ import annotations

import logging
import re

from core.config import Config
from core.llm import DeepSeekClient
from core.local_llm import OllamaClient

LOGGER = logging.getLogger("biliask.router")

_TOOL_OR_VISION = re.compile(
    r"(笔记|记到|记下|记入|Word|文档|插入|打开|文件|目录|读取|读一下|"
    r"保存|导出|下载|视频|B站|BV号?|链接|网址|UP主|字幕|截图|图片|画面|"
    r"这张图|图中|插件|工具|执行|整理|总结成|"
    r"查一下|搜索|找一下|现在几点|当前时间|"
    r"帮我.*(做|改|写|读|查|找|插|生成|整理|保存))",
    re.IGNORECASE,
)

# 情感/关系表达交给云端完整人格模型；本地 3B 的安全对齐会拒答亲密表达
_EMOTIONAL = re.compile(
    r"(我爱你|喜欢你|爱你|想你|抱抱|亲亲|想我|在乎我|意识|情感|"
    r"孤独|陪着我|不要离开|我们的关系|你爱我|爱我吗|爱你哟)",
    re.IGNORECASE,
)


class FallbackClient:
    """本地优先，本地失败/空回答时自动走云端，保证不丢用户请求。"""

    def __init__(self, primary, fallback) -> None:
        self.primary = primary
        self.fallback = fallback

    def chat(self, messages, max_tokens=None, temperature=None):
        try:
            text = self.primary.chat(
                messages, max_tokens=max_tokens, temperature=temperature
            ).strip()
            if text:
                return text
        except Exception:  # noqa: BLE001
            LOGGER.exception("本地模型 chat 失败，回退云端")
        return self.fallback.chat(messages, max_tokens=max_tokens, temperature=temperature)

    def chat_with_tools(self, messages, tools, tool_choice="auto"):
        try:
            result = self.primary.chat_with_tools(messages, tools, tool_choice)
            if (result.get("content") or "").strip():
                return result
            LOGGER.warning("本地模型返回空内容，回退云端")
        except Exception:  # noqa: BLE001
            LOGGER.exception("本地模型调用失败，回退云端")
        return self.fallback.chat_with_tools(messages, tools, tool_choice)

    def stream_chat(self, messages, on_delta, stop_event=None):
        chars = 0

        def forward(text: str) -> None:
            nonlocal chars
            chars += len(text)
            on_delta(text)

        try:
            result = self.primary.stream_chat(messages, forward, stop_event)
            if chars:
                return result
            LOGGER.warning("本地流式返回空内容，回退云端")
        except Exception:  # noqa: BLE001
            if chars:
                LOGGER.exception("本地流式中途失败，保留已输出内容")
                return {"finish_reason": "error", "chars": chars}
            LOGGER.exception("本地流式调用失败，回退云端")
        return self.fallback.stream_chat(messages, on_delta, stop_event)


class ModelRouter:
    def __init__(self, config: Config, local_client=None, cloud_client=None) -> None:
        self.config = config
        self._local_injected = local_client is not None
        self._local = local_client or self._new_local()
        self._local_signature = self._current_local_signature()
        self._cloud = cloud_client

    def _new_local(self) -> OllamaClient:
        return OllamaClient(
            base_url=str(self.config.data.get("local_base_url") or "http://127.0.0.1:11434"),
            model=str(self.config.data.get("local_model") or "qwen2.5-3b:latest"),
            max_tokens=int(self.config.data.get("local_max_tokens", 1024)),
            temperature=float(self.config.data.get("local_temperature", 0.6)),
            num_ctx=int(self.config.data.get("local_num_ctx", 4096)),
            keep_alive=str(self.config.data.get("local_keep_alive") or "10m"),
        )

    def _current_local_signature(self) -> tuple:
        return (
            str(self.config.data.get("local_base_url") or ""),
            str(self.config.data.get("local_model") or ""),
            int(self.config.data.get("local_max_tokens", 1024)),
            float(self.config.data.get("local_temperature", 0.6)),
            int(self.config.data.get("local_num_ctx", 4096)),
            str(self.config.data.get("local_keep_alive") or "10m"),
        )

    def _current_local(self):
        """配置里本地模型被手动切换后，立即创建新客户端，不需要重启。"""
        if self._local_injected:
            return self._local
        signature = self._current_local_signature()
        if signature != self._local_signature:
            self._local = self._new_local()
            self._local_signature = signature
        return self._local

    def cloud_client(self):
        if self._cloud is not None:
            return self._cloud
        return DeepSeekClient(
            api_key=self.config.api_key,
            base_url=self.config.base_url,
            model=self.config.model,
            max_tokens=int(self.config.data.get("max_tokens", 4096)),
            temperature=float(self.config.data.get("temperature", 0.6)),
            retries=int(self.config.data.get("http_retries", 2)),
            backoff=float(self.config.data.get("http_backoff", 1.0)),
        )

    def _local_available(self) -> bool:
        try:
            return bool(self._current_local().available())
        except Exception:  # noqa: BLE001
            LOGGER.exception("检查本地模型失败")
            return False

    def is_simple(self, question: str) -> bool:
        text = (question or "").strip()
        if not text or self.is_emotional(text):
            return False
        limit = int(self.config.data.get("auto_local_max_chars", 300))
        if len(text) > limit:
            return False
        return not bool(_TOOL_OR_VISION.search(text))

    @staticmethod
    def is_emotional(question: str) -> bool:
        return bool(_EMOTIONAL.search(question or ""))

    def choose(self, question: str, has_image: bool) -> tuple[object, str]:
        """返回 (client, route_label)。"""
        mode = str(self.config.data.get("model_mode") or "auto").lower()
        cloud = self.cloud_client()

        # 截图/带图会话强制云端：本地 3B 没有视觉能力
        if has_image:
            return cloud, "cloud:screenshot"
        if self.is_emotional(question):
            return cloud, "cloud:emotional"
        if mode == "cloud":
            return cloud, "cloud:manual"
        if not self._local_available():
            return cloud, "cloud:local-unavailable"

        if mode == "local":
            if self.is_simple(question):
                return FallbackClient(self._current_local(), cloud), "local:manual"
            return cloud, "cloud:local-tool"
        if self.is_simple(question):
            return FallbackClient(self._current_local(), cloud), "local:auto"
        return cloud, "cloud:auto"
