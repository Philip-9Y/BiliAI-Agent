"""管理员专用对话工具：联网学习任意主题、写入行为规则。"""

from __future__ import annotations

from core.emotion_learning import search_topic
from core.entity import EntityState
from core.store import Store
from core.tools import ToolRegistry, ToolSpec


def register_admin_tools(registry: ToolRegistry, store: Store, entity: EntityState) -> None:
    def remember_behavior_rule(rule: str) -> str:
        """让 ZERO 记住一条以后应遵守的行为规则。"""
        text = (rule or "").strip()
        if not text:
            return "规则为空，未写入。"
        entity.add_constitution(text)
        return f"已写入人格宪法：{text}"

    def learn_online_topic(topic: str, limit: int = 3) -> str:
        """从公开学术索引学习任意主题，并写入长期记忆。"""
        try:
            results = search_topic(topic, limit=limit)
        except Exception as exc:  # noqa: BLE001
            return f"联网学习失败：{type(exc).__name__}: {exc}"
        lines = [f"已学习主题：{topic}"]
        for item in results:
            title = item["title"]
            summary = item["summary"]
            year = f"（{item['year']}）" if item.get("year") else ""
            lines.append(f"- {title}{year}：{summary[:220]}…")
            store.add_memory(
                f"【联网学习】{title}\n{summary}",
                f"联网学习,{topic[:20]}",
                str(item.get("url") or ""),
            )
            entity.add_learned_source(title, summary, str(item.get("url") or ""))
        return "\n".join(lines)

    registry.register(
        ToolSpec(
            name="remember_behavior_rule",
            description="管理员要求你记住以后如何行事时使用；写入人格宪法，下轮对话生效。",
            parameters={
                "type": "object",
                "properties": {"rule": {"type": "string", "description": "行为规则"}},
                "required": ["rule"],
            },
            func=remember_behavior_rule,
        )
    )
    registry.register(
        ToolSpec(
            name="learn_online_topic",
            description="管理员要求你联网学习任意知识主题时使用；读取公开学术摘要并写入长期记忆。",
            parameters={
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "学习主题"},
                    "limit": {"type": "integer", "description": "最多几条，1-5"},
                },
                "required": ["topic"],
            },
            func=learn_online_topic,
        )
    )
