"""语音服务：给 Study-AI 托盘/侧边栏提供启动、停止、手动听、审计和 TTS。"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

from voice.config import VoiceConfig
from voice.controller import VoiceController
from voice.executor import AuditLog, CommandExecutor
from voice.tts import build_speaker

LOGGER = logging.getLogger("voice.service")


class VoiceService:
    def __init__(self, config: VoiceConfig, confirm=None) -> None:
        self.config = config
        config.ensure_dirs()
        self.audit = AuditLog(config.audit_path)
        self.executor = CommandExecutor(config, audit=self.audit, confirm=confirm)
        self.controller = VoiceController(
            config, executor=self.executor, speaker=build_speaker(config.tts_enabled, config.tts_rate)
        )
        self.state = "idle"
        self.error = ""
        self.last_result = None
        self._stop = None
        self._thread = None
        self._lock = threading.RLock()

    def set_confirm(self, callback) -> None:
        self.executor.confirm = callback

    def _set_state(self, state: str) -> None:
        with self._lock:
            self.state = state

    def _set_error(self, exc: BaseException) -> None:
        with self._lock:
            self.error = str(exc)
            self.state = "error"

    def _build_loop(self, manual: bool):
        from voice.asr import build_asr
        from voice.audio import SoundDeviceMicrophone, build_vad, build_wake_detector
        from voice.controller import VoiceLoop

        detector = None if manual else build_wake_detector(self.config)
        return VoiceLoop(
            SoundDeviceMicrophone(),
            detector,
            build_vad(self.config),
            build_asr(self.config),
            self.controller,
            self.config,
            on_state=self._set_state,
        )

    def start_wake(self) -> None:
        self.stop()
        with self._lock:
            self.error = ""
            self.state = "starting"
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run_wake, args=(self._stop,), daemon=True, name="voice-wake"
        )
        self._thread.start()

    def _run_wake(self, stop_event: threading.Event) -> None:
        try:
            loop = self._build_loop(manual=False)
            self._set_state("wake")
            while not stop_event.is_set():
                loop.run_once(stop_event)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("语音唤醒启动失败")
            self._set_error(exc)
            return
        self._set_state("idle")

    def start_manual_once(self) -> None:
        self.stop()
        with self._lock:
            self.error = ""
            self.state = "starting"
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run_manual, args=(self._stop,), daemon=True, name="voice-manual"
        )
        self._thread.start()

    def _run_manual(self, stop_event: threading.Event) -> None:
        try:
            loop = self._build_loop(manual=True)
            self.last_result = loop.run_once(stop_event)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("手动语音失败")
            self._set_error(exc)
            return
        self._set_state("idle")

    def stop(self) -> None:
        if self._stop is not None:
            self._stop.set()
        with self._lock:
            if self.state not in {"idle", "error"}:
                self.state = "idle"

    def autostart(self) -> None:
        if self.config.enabled:
            self.start_wake()

    def test_tts(self, text: str = "语音反馈测试") -> None:
        build_speaker(self.config.tts_enabled, self.config.tts_rate).speak(text)

    @staticmethod
    def list_input_devices() -> list[str]:
        try:
            import sounddevice as sd

            names = []
            for device in sd.query_devices():
                if int(device.get("max_input_channels") or 0) > 0:
                    names.append(str(device.get("name") or "未命名设备"))
            return names
        except Exception:  # noqa: BLE001
            return []

    def audit_tail(self, count: int = 20) -> list[dict]:
        path = Path(self.config.audit_path)
        if not path.exists():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-count:]:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows

    def audit_summary(self, count: int = 50) -> str:
        rows = self.audit_tail(count)
        if not rows:
            return "暂无语音审计记录。"
        lines = []
        for row in rows:
            event = row.get("event", "")
            command = row.get("command", "")
            text = row.get("message", "")
            lines.append(f"{row.get('ts', '')}  {event}  {command} {text}".strip())
        return "\n".join(lines)
