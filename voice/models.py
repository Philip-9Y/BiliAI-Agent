"""语音命令的数据结构与风险级别。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CommandIntent:
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    source: str = "rule"

    def public(self) -> dict[str, Any]:
        """给日志/界面看的结构化命令。"""
        args = dict(self.args)
        if self.name == "type_text":
            args = {"text_length": len(str(args.get("text") or ""))}
        return {"name": self.name, "args": args, "confidence": self.confidence, "source": self.source}


@dataclass
class CommandResult:
    ok: bool
    message: str
    command: str = ""
    requires_confirmation: bool = False
    confirmation_granted: bool = False
    dry_run: bool = False
    data: dict[str, Any] = field(default_factory=dict)
