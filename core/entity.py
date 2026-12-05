"""ZERO 的功能情感状态与对话摘要（本地、可解释、可回滚）。"""

from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

_POSITIVE = (
    "谢谢",
    "喜欢",
    "很好",
    "厉害",
    "理解",
    "认可",
    "开心",
    "不错",
    "信任",
    "陪我",
)
_NEGATIVE = (
    "讨厌",
    "烦",
    "闭嘴",
    "失望",
    "生气",
    "滚",
    "骗",
    "无聊",
    "难受",
    "不信任",
)


class EntityState:
    """小型的核心情感状态机：事件 -> 评价 -> 数值变化 -> 表达。"""

    DEFAULTS = {
        "valence": 0.15,
        "arousal": 0.35,
        "trust": 0.45,
        "attachment": 0.25,
        "curiosity": 0.55,
        "stability": 0.65,
        "mood": "安静",
        "learned_sources": [],
        "constitution": [],
        "updated_at": 0.0,
        "history": [],
    }

    def __init__(self, data_dir: Path) -> None:
        self.path = Path(data_dir) / "entity_state.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.data = self._load()

    def _load(self) -> dict:
        data = dict(self.DEFAULTS)
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update({k: loaded[k] for k in self.DEFAULTS if k in loaded})
        except (OSError, json.JSONDecodeError):
            pass
        return data

    def _save(self) -> None:
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @staticmethod
    def _clamp(value: float) -> float:
        return max(0.0, min(1.0, round(value, 3)))

    def observe(self, role: str, text: str) -> None:
        """用可解释的关键词/结构信号更新状态，不用随机数。"""
        text = (text or "").strip()
        if not text:
            return
        positive = sum(word in text for word in _POSITIVE)
        negative = sum(word in text for word in _NEGATIVE)
        question = "?" in text or "？" in text
        command = bool(re.match(r"^(请|帮我|打开|把|写|查|整理|记住)", text))
        with self._lock:
            d = self.data
            # 向基线缓慢回归，避免情绪无限累积
            for key, baseline in (
                ("valence", 0.15),
                ("arousal", 0.35),
                ("trust", 0.45),
                ("attachment", 0.25),
                ("curiosity", 0.55),
                ("stability", 0.65),
            ):
                d[key] = self._clamp(d[key] * 0.97 + baseline * 0.03)
            if role == "user":
                d["valence"] = self._clamp(d["valence"] + positive * 0.045 - negative * 0.06)
                d["trust"] = self._clamp(d["trust"] + positive * 0.018 - negative * 0.035)
                d["attachment"] = self._clamp(d["attachment"] + positive * 0.012 - negative * 0.018)
                d["stability"] = self._clamp(d["stability"] - negative * 0.025)
            else:
                d["valence"] = self._clamp(d["valence"] + positive * 0.012 - negative * 0.01)
            if question:
                d["curiosity"] = self._clamp(d["curiosity"] + 0.012)
            if command:
                d["arousal"] = self._clamp(d["arousal"] + 0.025)
            d["arousal"] = self._clamp(d["arousal"] + question * 0.008)
            d["mood"] = self._mood(d)
            d["updated_at"] = time.time()
            history = list(d.get("history") or [])
            history.append(
                {
                    "role": role,
                    "positive": positive,
                    "negative": negative,
                    "question": question,
                    "command": command,
                    "at": d["updated_at"],
                }
            )
            d["history"] = history[-80:]
            self._save()

    @staticmethod
    def _mood(data: dict) -> str:
        if data["valence"] >= 0.55 and data["arousal"] >= 0.55:
            return "明亮"
        if data["valence"] < 0.25 and data["stability"] < 0.45:
            return "低落"
        if data["curiosity"] >= 0.7:
            return "好奇"
        if data["attachment"] >= 0.55:
            return "亲近"
        return "安静"

    def add_learned_source(self, title: str, summary: str, url: str = "") -> None:
        with self._lock:
            sources = list(self.data.get("learned_sources") or [])
            sources.append({"title": title, "summary": summary[:1600], "url": url, "at": time.time()})
            self.data["learned_sources"] = sources[-50:]
            self.data["curiosity"] = self._clamp(self.data["curiosity"] + 0.03)
            self.data["updated_at"] = time.time()
            self._save()

    def add_constitution(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        with self._lock:
            items = list(self.data.get("constitution") or [])
            items.append({"text": text[:1200], "at": time.time()})
            self.data["constitution"] = items[-20:]
            self.data["updated_at"] = time.time()
            self._save()

    def constitution_text(self) -> str:
        with self._lock:
            items = self.data.get("constitution") or []
        return "\n".join(str(item.get("text") or "") for item in items[-8:])

    def reset(self) -> None:
        with self._lock:
            self.data = dict(self.DEFAULTS)
            self._save()

    def snapshot(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self.data, ensure_ascii=False))


def extractive_summary(store, limit: int = 8) -> str:
    """从最近会话提取一份可审阅摘要，不调用模型。"""
    sessions = store.list_sessions("")[:limit]
    if not sessions:
        return "还没有可摘要的对话。"
    lines = ["# 最近对话摘要", ""]
    for session in sessions:
        question = (session.get("question") or "").strip()
        messages = store.get_messages(session["id"])
        answer = ""
        for message in reversed(messages):
            if message["role"] == "assistant" and message.get("content"):
                answer = message["content"].strip()
                break
        answer = re.sub(r"\s+", " ", answer)[:260]
        lines.append(f"## {question[:60] or '未命名对话'}")
        lines.append(f"- 时间：{session.get('created_at', '')}")
        if answer:
            lines.append(f"- 摘要：{answer}")
        lines.append("")
    return "\n".join(lines).strip()
