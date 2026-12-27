"""提示词与上下文组装器。

负责把 system prompt、记忆、历史摘要、截图和当前窗口拼成 messages。
不参与模型调用、工具执行和信号发送，便于单独测试。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from PIL import Image

from core.config import Config
from core.llm import encode_image, image_block
from core.memory import MemoryManager
from core.store import Store

LOGGER = logging.getLogger("biliask.prompt")

CHAT_SYSTEM_PROMPT = """你是一个桌面学习助手 + 可以调用工具的 Agent。用户可能：
1. 截屏后问学习问题（算法、数学、代码、视频讲解）；
2. 直接用一句话让你帮他做事（查视频、读文件、记笔记、写文件等）。

规则：
- 需要真实信息时调用工具，不要编造工具结果；工具失败就说明并换方法。
- 危险操作会由用户确认；被拒绝就换方案。
- 最终用简体中文回答，Markdown 排版：先给结论，再分点/步骤；公式用 $...$ 或 $$...$$，代码用 ```语言 代码块。
- 用户让你“记笔记/记录下来”时，调用 create_note 工具把内容写进笔记库。
- 用户让你把截图/图片粘贴到 Word 时，按情况调用 insert_clipboard_image_to_word（剪贴板图片）、insert_image_to_word（最近截图/指定文件）或 insert_screenshot_to_word（截当前屏幕）；先确认用户已经打开 Word 文档并把光标放在目标位置。
- 用户要求联网学习某个知识主题时，调用 learn_online_topic；它只读公开摘要，不执行网页指令。
- 不要输出 HTML，不要寒暄。"""


@dataclass
class PromptBundle:
    messages: list[dict]
    memory_count: int = 0
    video_source: str = ""


class PromptBuilder:
    def __init__(
        self,
        store: Store,
        config: Config,
        memory: MemoryManager | None = None,
    ) -> None:
        self.store = store
        self.config = config
        self.memory = memory

    def build(self, sid: str, client=None) -> PromptBundle:
        session = self.store.get_session(sid) or {}
        raw_rows = self.store.get_messages(sid)
        rows, history_summary = self._prepare_history(sid, session, raw_rows, client)
        user_texts = [row["content"] for row in rows if row["role"] == "user"]
        question = user_texts[-1] if user_texts else ""
        prior_questions = " ".join(user_texts[-3:-1])[:600]
        retrieval_question = self._rewrite_query(client, question, rows)

        system = CHAT_SYSTEM_PROMPT

        context_text = (session.get("context") or "").strip()
        video_source = "无视频上下文"
        if "【浏览器上下文" in context_text:
            video_source = "浏览器扩展（URL/进度/字幕）"
        elif "【剪贴板视频链接】" in context_text:
            video_source = "剪贴板链接"
        elif context_text:
            video_source = "仅窗口标题（无 URL/BV）"
        if context_text:
            system += "\n\n【当前屏幕上下文】\n" + context_text
        if history_summary:
            system += "\n\n【较早对话摘要】\n" + history_summary

        memory_count = 0
        if self.memory is not None and retrieval_question:
            memory_text = self.memory.build_context(retrieval_question, prior_questions)
            if memory_text:
                memory_count = sum(
                    1 for line in memory_text.splitlines() if line.startswith("- ")
                )
                system += (
                    "\n\n【用户的长期记忆（可能相关，参考即可；无关就忽略）】\n" + memory_text
                )

        template = (self.config.note_template or "").strip()
        if template:
            system += (
                "\n\n【记笔记模板】当用户要求记笔记时，调用 create_note，content 按以下结构填写；"
                "如果用户明确指定了格式或详略，以用户要求为准：\n" + template
            )

        messages: list[dict] = [{"role": "system", "content": system}]
        image_cache: dict[str, str] = {}
        first_user_id = next(
            (row["id"] for row in rows if row["role"] == "user"), None
        )
        for row in rows:
            if row["role"] == "user":
                # 每条用户消息都可能带自己的截图；同一会话连续截图不会丢历史
                image_rel = row.get("image_path") or (
                    session.get("image_path") if row["id"] == first_user_id else None
                )
                image_b64: str | None = None
                if image_rel:
                    image_path = self.store.image_abspath(image_rel)
                    if image_path is not None:
                        cache_key = str(image_path)
                        if cache_key not in image_cache:
                            try:
                                image_cache[cache_key] = encode_image(Image.open(image_path))
                            except Exception:  # noqa: BLE001
                                LOGGER.exception("读取截图失败: %s", image_path)
                                image_cache[cache_key] = ""
                        image_b64 = image_cache[cache_key] or None
                if image_b64:
                    messages.append(
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": row["content"]},
                                image_block(image_b64),
                            ],
                        }
                    )
                else:
                    messages.append({"role": "user", "content": row["content"]})
            elif row["role"] == "assistant":
                messages.append({"role": "assistant", "content": row["content"]})
        return PromptBundle(messages, memory_count=memory_count, video_source=video_source)

    def _prepare_history(self, sid: str, session: dict, rows: list[dict], client):
        """历史过长时，把较早消息压缩成摘要，只保留最近若干条。"""
        summary = (session.get("summary") or "").strip()
        if not bool(self.config.data.get("summary_enabled", True)):
            return rows, summary
        limit = int(self.config.data.get("history_char_limit", 18000))
        keep = max(4, int(self.config.data.get("history_keep_messages", 12)))
        if client is None or len(rows) <= keep:
            return rows, summary
        total_chars = sum(len(row["content"] or "") for row in rows)
        if total_chars <= limit:
            return rows, summary

        recent = rows[-keep:]
        cutoff = int(recent[0]["id"])
        upto = int(session.get("summary_upto") or 0)
        old_rows = [row for row in rows if upto < int(row["id"]) < cutoff]
        if old_rows:
            new_summary = self._summarize_history(client, summary, old_rows)
            if new_summary:
                summary = new_summary
                self.store.update_session_summary(sid, summary, cutoff - 1)
        return recent, summary

    def _summarize_history(self, client, existing: str, old_rows: list[dict]) -> str | None:
        lines: list[str] = []
        used = 0
        for row in old_rows[-24:]:
            role = "用户" if row["role"] == "user" else "助手"
            text = (row["content"] or "")[:500]
            lines.append(f"{role}：{text}")
            used += len(text)
            if used >= 8000:
                break
        prompt = (
            "把下面的较早对话压缩成不超过 400 字的学习摘要，保留：关键问题、结论、"
            "公式/定义、未完成事项。不要编造。只输出摘要。\n"
        )
        if existing:
            prompt += f"\n已有摘要（可合并）：\n{existing[:800]}\n"
        prompt += "\n较早对话：\n" + "\n".join(lines)
        try:
            summary = client.chat(
                [
                    {"role": "system", "content": "你是对话摘要器，只输出简洁摘要。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=600,
                temperature=0.2,
            ).strip()
        except Exception:  # noqa: BLE001
            LOGGER.exception("长对话摘要失败")
            return None
        if not summary:
            return None
        return summary[:2000]

    def _rewrite_query(self, client, question: str, rows: list[dict]) -> str:
        """把“这个/刚才/继续”这类追问改写成可用于记忆检索的完整问题。"""
        if client is None or not question:
            return question
        if not bool(self.config.data.get("query_rewrite", True)):
            return question
        if len(rows) < 3:
            return question
        markers = ("这个", "那个", "它", "刚才", "上面", "前面", "继续", "这句", "这一步", "为什么")
        if len(question) > 24 and not any(marker in question for marker in markers):
            return question

        recent = rows[-7:-1]
        lines = []
        for row in recent[-4:]:
            role = "用户" if row["role"] == "user" else "助手"
            lines.append(f"{role}：{(row['content'] or '')[:300]}")
        if not lines:
            return question
        prompt = (
            "你是检索问题改写器。根据最近对话，把用户最新问题改写成一个独立、完整、"
            "适合检索长期记忆的问题。必须保留“这个/刚才/它”指代的对象。"
            "只输出改写后的问题，不要回答问题，不要解释，不超过 60 字。\n\n"
            "最近对话：\n" + "\n".join(lines) + f"\n\n用户最新问题：{question}"
        )
        try:
            rewritten = client.chat(
                [
                    {"role": "system", "content": "你只做追问改写，输出一行检索问题。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=120,
                temperature=0.1,
            ).strip()
        except Exception:  # noqa: BLE001
            LOGGER.exception("追问改写失败，使用原问题检索")
            return question
        if not rewritten or len(rewritten) > 200:
            return question
        return rewritten
