"""应用配置。

优先级：环境变量 DEEPSEEK_API_KEY > config.json > 默认值。
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # PyInstaller 打包后：配置、data、models 都放在 exe 同目录，便于用户备份
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = APP_DIR / "config.json"
DATA_DIR = APP_DIR / "data"
_ACTIVE_DATA_DIR = DATA_DIR


def set_active_data_dir(path) -> None:
    """登录后把截图、笔记、遥测切到当前账号的数据目录。"""
    global _ACTIVE_DATA_DIR
    _ACTIVE_DATA_DIR = Path(path)
    _ACTIVE_DATA_DIR.mkdir(parents=True, exist_ok=True)


def get_data_dir() -> Path:
    return _ACTIVE_DATA_DIR


DEFAULTS = {
    "api_key": "",
    "base_url": "https://api.deepseek.com",
    "model": "deepseek-flash",
    "max_tokens": 4096,
    "temperature": 0.6,
    "save_captures": True,
    "thinking": False,
    "auto_memory": True,
    "query_rewrite": True,
    "summary_enabled": True,
    "history_char_limit": 18000,
    "history_keep_messages": 12,
    "embedding_enabled": True,
    "embedding_model": "BAAI/bge-small-zh-v1.5",
    "embedding_cache_dir": "models",
    "model_mode": "auto",
    "local_base_url": "http://127.0.0.1:11434",
    "local_model": "qwen2.5-3b:latest",
    "local_max_tokens": 1024,
    "local_temperature": 0.6,
    "local_num_ctx": 4096,
    "local_keep_alive": "10m",
    "auto_local_max_chars": 300,
    "http_retries": 2,
    "http_backoff": 1.0,
    "telemetry_enabled": True,
    "plugin_sandbox": True,
    "plugin_timeout": 12,
    "ann_threshold": 128,
    "ann_bits": 8,
    "ann_tables": 4,
    "bridge_port": 8765,
    "hotkey_capture": "Ctrl+Alt+Q",
    "note_template": (
        "## 来源\n\n## 核心结论\n\n## 关键公式 / 推导\n\n"
        "## 易错点\n\n## 我的理解\n\n## 待复习\n"
    ),
}


class Config:
    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path else CONFIG_PATH
        self.data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
            except Exception as exc:  # 配置坏了不影响启动
                print(f"[config] 读取失败，使用默认配置: {exc}")
        env_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
        if env_key:
            self.data["api_key"] = env_key

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @property
    def api_key(self) -> str:
        return str(self.data.get("api_key") or "").strip()

    @property
    def base_url(self) -> str:
        return str(self.data.get("base_url") or DEFAULTS["base_url"]).rstrip("/")

    @property
    def model(self) -> str:
        return str(self.data.get("model") or DEFAULTS["model"])

    @property
    def note_template(self) -> str:
        return str(self.data.get("note_template") or DEFAULTS["note_template"])
