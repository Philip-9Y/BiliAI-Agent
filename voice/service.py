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
        self.last_transcript = ""
        self.mic_rms = 0.0
        self.events = AuditLog(config.audio_log_path)
        self._stop = None
        self._thread = None
        self._lock = threading.RLock()

    def set_confirm(self, callback) -> None:
        self.executor.confirm = callback

    def _set_state(self, state: str) -> None:
        with self._lock:
            self.state = state
        self.events.write("state", state=state)

    def _set_error(self, exc: BaseException) -> None:
        text = str(exc)
        if isinstance(exc, OSError) or "AudioUnavailable" in type(exc).__name__:
            text = f"音频未就绪：{text}"
        with self._lock:
            self.error = text
            self.state = "error"
        self.events.write("error", error=text)

    def _set_transcript(self, text: str) -> None:
        self.last_transcript = text or ""
        self.events.write("asr_result", text_length=len(self.last_transcript), text=self.last_transcript)

    def _set_level(self, rms: float) -> None:
        self.mic_rms = float(rms)

    def _resolve_device(self):
        """Resolve config input_device to a unique sounddevice index.

        Device names can repeat (MME/DirectSound/WASAPI); pass the integer id
        rather than a name so sounddevice never raises "Multiple input devices".
        """
        value = str(self.config.input_device or "").strip()
        if not value:
            return None
        try:
            return int(value)
        except ValueError:
            pass
        try:
            import sounddevice as sd

            matches = [
                int(i)
                for i, device in enumerate(sd.query_devices())
                if int(device.get("max_input_channels") or 0) > 0
                and str(device.get("name") or "") == value
            ]
            return matches[0] if matches else None
        except Exception:  # noqa: BLE001
            return None

    @staticmethod
    def list_input_device_choices() -> list[tuple[int, str]]:
        try:
            import sounddevice as sd

            hostapis = sd.query_hostapis()
            result = []
            for index, device in enumerate(sd.query_devices()):
                if int(device.get("max_input_channels") or 0) <= 0:
                    continue
                host = hostapis[int(device.get("hostapi") or 0)].get("name") if hostapis else ""
                result.append((int(index), f"[{index}] {device.get('name')} · {host}"))
            return result
        except Exception:  # noqa: BLE001
            return []

    def _build_loop(self, manual: bool):
        from voice.asr import build_asr
        from voice.audio import SoundDeviceMicrophone, build_vad, build_wake_detector
        from voice.controller import VoiceLoop

        detector = None if manual else build_wake_detector(self.config)
        return VoiceLoop(
            SoundDeviceMicrophone(device=self._resolve_device()),
            detector,
            build_vad(self.config),
            build_asr(self.config),
            self.controller,
            self.config,
            on_state=self._set_state,
            on_transcript=self._set_transcript,
            on_level=self._set_level,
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
        if not self.config.enabled:
            return
        if self.config.wake_engine == "porcupine" and (
            not self.config.porcupine_access_key or not self.config.porcupine_keyword_path
        ):
            self._set_error(RuntimeError("已保存的 Porcupine 唤醒配置不完整，请填写 AccessKey/关键词路径，或改用手动听一次"))
            return
        if self.config.wake_engine == "openwakeword" and not self.config.wake_model_path:
            self._set_error(RuntimeError("已保存的 OpenWakeWord 配置缺少“你好助手”模型路径，请补齐后重试，或改用手动听一次"))
            return
        self.start_wake()

    def test_tts(self, text: str = "语音反馈测试") -> None:
        build_speaker(self.config.tts_enabled, self.config.tts_rate).speak(text)

    def probe_microphone(self, seconds: float = 0.8) -> dict:
        """录一小段音频计算 RMS；由侧边栏「测试麦克风」按钮调用。"""
        if self._thread is not None and self._thread.is_alive():
            raise RuntimeError("语音循环正在运行，请先点停止再测试麦克风")
        try:
            import sounddevice as sd
            import numpy as np
        except ImportError as exc:
            raise RuntimeError("缺少 sounddevice/numpy，请安装 requirements-voice.txt") from exc
        sample_rate = 16000
        frames = int(sample_rate * max(0.2, min(3.0, seconds)))
        device = self._resolve_device()
        try:
            audio = sd.rec(
                frames, samplerate=sample_rate, channels=1, dtype="float32", device=device
            )
            sd.wait()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"麦克风打不开：{exc}") from exc
        samples = np.asarray(audio, dtype="float32").reshape(-1)
        rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
        peak = float(np.max(np.abs(samples))) if samples.size else 0.0
        return {
            "ok": True,
            "rms": rms,
            "peak": peak,
            "percent": min(100.0, rms / 0.15 * 100.0),
            "seconds": frames / sample_rate,
            "device": device or "系统默认",
        }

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
