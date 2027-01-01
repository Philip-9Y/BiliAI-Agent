"""语音助手配置（不保存麦克风原始音频）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from core.config import APP_DIR


def _default_allowed_apps() -> dict[str, str]:
    apps = {
        "记事本": "notepad.exe",
        "计算器": "calc.exe",
        "资源管理器": "explorer.exe",
        "文件管理器": "explorer.exe",
        "画图": "mspaint.exe",
    }
    # 本机安装的哔哩哔哩桌面客户端；不是所有机器都有，因此存在才注册。
    for candidate in (
        Path(r"C:\Program Files\bilibili\哔哩哔哩.exe"),
        Path(r"C:\Program Files (x86)\bilibili\哔哩哔哩.exe"),
    ):
        if candidate.exists():
            for alias in ("哔哩哔哩", "B站", "b站", "哔哩"):
                apps[alias] = str(candidate)
            break
    return apps


@dataclass
class VoiceConfig:
    data_dir: Path = field(default_factory=lambda: APP_DIR / "data" / "voice")
    wake_word: str = "你好助手"
    wake_threshold: float = 0.55
    wake_model_path: str = ""
    wake_engine: str = "openwakeword"
    porcupine_access_key: str = ""
    porcupine_keyword_path: str = ""
    vad_threshold: float = 0.015
    vad_silence_ms: int = 800
    asr_provider: str = "local"  # local | cloud | hybrid
    local_asr_model: str = "small"
    cloud_asr_url: str = ""
    cloud_asr_key: str = ""
    tts_enabled: bool = True
    tts_rate: int = 185
    command_timeout_s: float = 10.0
    confirm_commands: frozenset[str] = frozenset(
        {"open_app", "volume_set", "screenshot", "type_text"}
    )
    allowed_apps: dict[str, str] = field(default_factory=_default_allowed_apps)
    dry_run: bool = False

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "screenshots").mkdir(exist_ok=True)

    @property
    def audit_path(self) -> Path:
        return self.data_dir / "audit.jsonl"

    @property
    def audio_log_path(self) -> Path:
        # 只记录状态/耗时，不保存麦克风原始 PCM
        return self.data_dir / "voice_events.jsonl"
