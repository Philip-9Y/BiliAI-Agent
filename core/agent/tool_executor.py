"""工具执行器：参数解析、权限门禁、危险确认、调用和数据返回。"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from core.tools import ToolRegistry


@dataclass
class ToolOutcome:
    name: str
    arguments: dict = field(default_factory=dict)
    ok: bool = False
    text: str = ""


class ToolExecutor:
    def __init__(self, registry: ToolRegistry, permission=None, confirm=None) -> None:
        self.registry = registry
        self.permission = permission
        self.confirm = confirm

    @staticmethod
    def parse_arguments(raw_arguments: str | None) -> dict:
        text = raw_arguments or "{}"
        try:
            value = json.loads(text) if text.strip() else {}
        except (TypeError, json.JSONDecodeError):
            return {}
        return value if isinstance(value, dict) else {}

    def execute(self, name: str, raw_arguments) -> ToolOutcome:
        arguments = (
            raw_arguments
            if isinstance(raw_arguments, dict)
            else self.parse_arguments(raw_arguments)
        )
        denied = ""
        if self.permission is not None:
            allowed, denied = self.permission.allow(name)
            if not allowed:
                return ToolOutcome(name, arguments, False, denied)

        spec = self.registry.get(name)
        if spec is not None and spec.dangerous and self.confirm is not None:
            if not self.confirm(name, arguments):
                return ToolOutcome(
                    name,
                    arguments,
                    False,
                    "用户拒绝了这次操作，请换一种方式或询问用户。",
                )

        result = self.registry.execute(name, arguments)
        return ToolOutcome(name, arguments, bool(result.ok), result.content)
