"""管理员电脑权限策略：默认观察，逐级授权，完整信任仍只执行明确指令。"""

from __future__ import annotations

import json
import threading
from pathlib import Path

READ_ONLY_TOOLS = {
    "get_time",
    "get_screen_context",
    "get_bilibili_video",
    "list_directory",
    "read_text_file",
    "list_notes",
    "get_word_status",
    "extract_bvid",
    "learn_online_topic",
    "remember_behavior_rule",
}

MODES = {
    "observe": "仅观察",
    "suggest": "只建议",
    "once": "单次批准",
    "session": "本会话托管",
    "full": "完全信任（仅明确指令）",
}


class PermissionPolicy:
    def __init__(self, data_dir: Path) -> None:
        self.path = Path(data_dir) / "permissions.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.data = {"mode": "observe", "directive_only": True, "allowed_apps": [], "allowed_dirs": []}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
        if self.data.get("mode") not in MODES:
            self.data["mode"] = "observe"

    @property
    def mode(self) -> str:
        return str(self.data.get("mode") or "observe")

    def set_mode(self, mode: str) -> None:
        if mode not in MODES:
            raise ValueError("未知权限模式")
        with self._lock:
            self.data["mode"] = mode
            self.data["directive_only"] = True
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    def allow(self, tool_name: str) -> tuple[bool, str]:
        if self.mode in {"observe", "suggest"} and tool_name not in READ_ONLY_TOOLS:
            return (
                False,
                f"当前权限为「{MODES[self.mode]}」：只允许读取，不能执行 {tool_name}。",
            )
        if self.mode == "full" and not self.data.get("directive_only", True):
            return False, "完全信任必须保持 directive_only。"
        return True, ""

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self.data)
