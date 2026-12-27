"""当前登录账号的显式运行环境，替代全局活动数据目录。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Workspace:
    user_id: str
    username: str
    role: str
    data_dir: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "data_dir", Path(self.data_dir))
        self.data_dir.mkdir(parents=True, exist_ok=True)

    @property
    def captures_dir(self) -> Path:
        return self.data_dir / "captures"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"
