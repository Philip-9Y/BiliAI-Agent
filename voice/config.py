"""语音助手配置（不保存麦克风原始音频）。"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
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
            for alias in ("哔哩哔哩", "B站", "b站", "哔哩", "bilibili"):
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
    local_asr_model: str = "tiny"
    input_device: str = ""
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
    enabled: bool = False

    def __post_init__(self) -> None:
        self.data_dir = Path(self.data_dir)

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.data_dir / "screenshots").mkdir(exist_ok=True)

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "wake_word": self.wake_word,
            "wake_threshold": self.wake_threshold,
            "wake_model_path": self.wake_model_path,
            "wake_engine": self.wake_engine,
            "porcupine_access_key": self.porcupine_access_key,
            "porcupine_keyword_path": self.porcupine_keyword_path,
            "vad_threshold": self.vad_threshold,
            "vad_silence_ms": self.vad_silence_ms,
            "asr_provider": self.asr_provider,
            "local_asr_model": self.local_asr_model,
            "input_device": self.input_device,
            "cloud_asr_url": self.cloud_asr_url,
            # 不把云端 Key 写到日志；配置文件仍按本机私有保存
            "cloud_asr_key": self.cloud_asr_key,
            "tts_enabled": self.tts_enabled,
            "tts_rate": self.tts_rate,
            "command_timeout_s": self.command_timeout_s,
            "confirm_commands": sorted(self.confirm_commands),
            "allowed_apps": dict(self.allowed_apps),
            "dry_run": self.dry_run,
        }

    @classmethod
    def load(cls, data_dir: Path | None = None) -> "VoiceConfig":
        config = cls(data_dir=data_dir) if data_dir is not None else cls()
        path = config.data_dir / "config.json"
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return config
        if not isinstance(payload, dict):
            return config
        for key in (
            "enabled", "wake_word", "wake_threshold", "wake_model_path", "wake_engine",
            "porcupine_access_key", "porcupine_keyword_path", "vad_threshold",
            "vad_silence_ms", "asr_provider", "local_asr_model", "input_device",
            "cloud_asr_url", "cloud_asr_key", "tts_enabled", "tts_rate",
            "command_timeout_s", "dry_run",
        ):
            if key in payload:
                setattr(config, key, payload[key])
        if isinstance(payload.get("confirm_commands"), list):
            config.confirm_commands = frozenset(str(x) for x in payload["confirm_commands"])
        if isinstance(payload.get("allowed_apps"), dict):
            config.allowed_apps = {str(k): str(v) for k, v in payload["allowed_apps"].items()}
        config.data_dir = Path(config.data_dir)
        config.ensure_dirs()
        return config

    def save(self) -> None:
        self.ensure_dirs()
        (self.data_dir / "config.json").write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @property
    def audit_path(self) -> Path:
        return self.data_dir / "audit.jsonl"

    @property
    def audio_log_path(self) -> Path:
        # 只记录状态/耗时，不保存麦克风原始 PCM
        return self.data_dir / "voice_events.jsonl"
