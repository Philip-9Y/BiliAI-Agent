"""语音意图识别：规则优先，可选 LLM Function Calling 兜底。

规则层只输出固定白名单命令；run_script/任意 shell 不在 schema 中。
"""

from __future__ import annotations

import re
from typing import Any

from voice.models import CommandIntent

VOICE_FUNCTIONS: list[dict[str, Any]] = [
    {
        "name": "open_app",
        "description": "打开白名单中的应用",
        "parameters": {
            "type": "object",
            "properties": {"app": {"type": "string"}},
            "required": ["app"],
        },
    },
    {
        "name": "volume_set",
        "description": "设置系统主音量或静音",
        "parameters": {
            "type": "object",
            "properties": {
                "level": {"type": "integer", "minimum": 0, "maximum": 100},
                "mute": {"type": "boolean"},
            },
        },
    },
    {
        "name": "screenshot",
        "description": "截取当前屏幕并保存本地",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "type_text",
        "description": "向当前焦点输入文本",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "query_status",
        "description": "查询系统状态",
        "parameters": {"type": "object", "properties": {}},
    },
]

ALLOWED_COMMANDS = frozenset(item["name"] for item in VOICE_FUNCTIONS)

_TRADITIONAL_MAP = {
    "狀態": "状态", "開啟": "开启", "啟動": "启动", "運行": "运行", "截圖": "截图",
    "截屏": "截屏", "音量": "音量", "聲音": "声音", "輸入": "输入", "文字": "文字",
    "計算器": "计算器", "資源管理器": "资源管理器", "畫圖": "画图",
    "文件管理器": "文件管理器", "嗶哩嗶哩": "哔哩哔哩", "嗶哩": "哔哩",
    "電腦": "电脑", "系統": "系统", "檢查": "检查", "觀看": "观看",
    "必哩必哩": "哔哩哔哩", "必哩": "哔哩",
}


def normalize_transcript(text: str) -> str:
    """Whisper small/tiny 可能输出繁体或常见同音字；做最小命令归一化。"""
    value = text or ""
    for old, new in _TRADITIONAL_MAP.items():
        value = value.replace(old, new)
    return value


class RuleIntentParser:
    def parse(self, text: str) -> CommandIntent | None:
        raw = normalize_transcript((text or "").strip())
        if not raw:
            return None
        normalized = raw.strip(" \t\r\n。.!！?？")
        # 去掉常见礼貌前缀，允许多层“让助手帮我……”
        prefix = re.compile(r"^(?:请|帮我|麻烦|小助手|助手|让助手|让零|零|你|给我)[，,\s]*")
        while True:
            stripped = prefix.sub("", normalized)
            if stripped == normalized:
                break
            normalized = stripped

        # “打开打开哔哩哔哩”这种重复动词只保留一个
        while True:
            first = re.match(r"^(打开|启动|开启|运行)\s*", normalized)
            if not first:
                break
            rest = normalized[first.end():]
            if rest.startswith(("打开", "启动", "开启", "运行", "开一下")):
                normalized = rest
                continue
            break

        if re.search(r"(截图|截屏|屏幕截图|截个图)", normalized):
            return CommandIntent("screenshot", confidence=0.96)

        if re.search(r"(静音|取消静音|恢复音量|恢复声音)", normalized):
            mute = not bool(re.search(r"(取消静音|恢复音量|恢复声音)", normalized))
            return CommandIntent("volume_set", {"mute": mute}, confidence=0.94)

        volume = re.search(
            r"(?:把)?(?:音量|声音)(?:调到|调整到|设为|设置为|到)?\s*(\d{1,3})\s*%?", normalized
        )
        if volume:
            level = max(0, min(100, int(volume.group(1))))
            return CommandIntent("volume_set", {"level": level}, confidence=0.95)

        if re.search(r"(查状态|检查状态|系统状态|电脑状态|查看状态|现在状态|内存使用|CPU占用|cpu占用|状态)", normalized, re.I):
            return CommandIntent("query_status", confidence=0.92)

        # 任意 shell/脚本/命令执行不得落入 open_app
        if re.search(r"(shell|powershell|cmd|命令|脚本|代码|任意)", normalized, re.I):
            return None

        open_match = re.match(
            r"^(?:打开|启动|开启|运行|开一下)\s*(?:一下)?\s*(.+?)(?:程序|应用|软件|吧|一下)?$",
            normalized,
        )
        if open_match and open_match.group(1).strip():
            return CommandIntent(
                "open_app", {"app": open_match.group(1).strip()}, confidence=0.93
            )

        type_match = re.match(
            r"^(?:输入文本|输入文字|键入文本|键入|输入)\s*(?:[:：]\s*)?(.+)$", normalized
        )
        if type_match and type_match.group(1).strip():
            return CommandIntent(
                "type_text", {"text": type_match.group(1).strip()}, confidence=0.9
            )
        return None


class FunctionCallingRouter:
    """规则优先；规则没有命中时，把同一份白名单 schema 交给注入的 LLM 回调。"""

    def __init__(self, parser: RuleIntentParser | None = None, function_caller=None) -> None:
        self.parser = parser or RuleIntentParser()
        self.function_caller = function_caller

    def parse(self, text: str) -> CommandIntent | None:
        intent = self.parser.parse(text)
        if intent is not None:
            return intent
        if self.function_caller is None:
            return None
        try:
            result = self.function_caller(text, VOICE_FUNCTIONS)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(result, dict):
            return None
        name = str(result.get("name") or "")
        if name not in ALLOWED_COMMANDS:
            return None
        args = result.get("arguments") or result.get("args") or {}
        if not isinstance(args, dict):
            args = {}
        return CommandIntent(name, args, confidence=0.75, source="llm")
