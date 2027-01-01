"""语音命令主流程：识别 → 授权/确认 → 执行 → TTS。"""

from __future__ import annotations

import logging
import threading

from voice.config import VoiceConfig
from voice.executor import AuditLog, CommandExecutor
from voice.models import CommandIntent, CommandResult
from voice.nlu import FunctionCallingRouter, RuleIntentParser
from voice.tts import build_speaker

LOGGER = logging.getLogger("voice.controller")


class VoiceController:
    def __init__(
        self,
        config: VoiceConfig,
        router: FunctionCallingRouter | None = None,
        executor: CommandExecutor | None = None,
        speaker=None,
    ) -> None:
        self.config = config
        self.router = router or FunctionCallingRouter(RuleIntentParser())
        self.audit = AuditLog(config.audit_path)
        self.executor = executor or CommandExecutor(config, audit=self.audit)
        self.speaker = speaker or build_speaker(config.tts_enabled, config.tts_rate)

    def parse(self, text: str) -> CommandIntent | None:
        return self.router.parse(text)

    def handle_text(self, text: str, confirmed: bool | None = None) -> CommandResult:
        intent = self.parse(text)
        if intent is None:
            self.audit.write("intent_unrecognized", text_length=len(text or ""))
            result = CommandResult(False, "没有听懂，请说打开应用、调音量、截图、输入文本或查状态。")
        else:
            result = self.executor.execute(intent, confirmed=confirmed)
        self.speak(result.message)
        return result

    def speak(self, text: str) -> None:
        try:
            self.speaker.speak(text)
        except Exception:  # noqa: BLE001
            LOGGER.exception("TTS 输出失败")


class VoiceLoop:
    """唤醒 → VAD 录音 → ASR → VoiceController 的最小循环适配器。"""

    def __init__(
        self,
        source,
        wake_detector,
        vad,
        asr,
        controller: VoiceController,
        config: VoiceConfig,
        on_state=None,
        on_transcript=None,
        on_level=None,
    ) -> None:
        self.source = source
        self.wake = wake_detector
        self.vad = vad
        self.asr = asr
        self.controller = controller
        self.config = config
        self.on_state = on_state or (lambda _state: None)
        self.on_transcript = on_transcript or (lambda _text: None)
        self.on_level = on_level or (lambda _rms: None)

    def _emit_level(self, frame) -> None:
        try:
            import numpy as np

            samples = np.asarray(frame, dtype="float32").reshape(-1)
            self.on_level(float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0)
        except Exception:  # noqa: BLE001
            pass

    def _frame(self):
        frame = self.source.read()
        try:
            self.source.wait()
        except Exception:  # noqa: BLE001
            pass
        return frame

    def wait_for_wake(self, stop_event: threading.Event):
        while not stop_event.is_set():
            frame = self._frame()
            self._emit_level(frame)
            try:
                if self.wake.predict(frame):
                    return frame
            except Exception:  # noqa: BLE001
                LOGGER.exception("唤醒检测失败")
        return None

    def collect_utterance(self, stop_event: threading.Event):
        import numpy as np

        frames = []
        speech_started = False
        silence_ms = 0
        block_ms = 80
        max_frames = max(1, int(10000 / block_ms))
        while not stop_event.is_set():
            frame = self._frame()
            self._emit_level(frame)
            is_speech = self.vad.is_speech(frame)
            if is_speech:
                speech_started = True
                silence_ms = 0
                frames.append(np.asarray(frame, dtype="float32").reshape(-1))
                if len(frames) >= max_frames:
                    break
            elif speech_started:
                silence_ms += block_ms
                if silence_ms >= self.config.vad_silence_ms:
                    break
        if not frames:
            return None
        return np.concatenate(frames)

    def run_once(self, stop_event: threading.Event) -> CommandResult | None:
        if self.wake is None:
            # 手动模式：没有唤醒词模型时，直接进入一次 VAD 录音
            self.on_state("listening")
        else:
            self.on_state("wake")
            if self.wait_for_wake(stop_event) is None:
                return None
            self.on_state("listening")
        audio = self.collect_utterance(stop_event)
        if audio is None:
            self.on_state("wake")
            return None
        self.on_state("recognizing")
        try:
            text = self.asr.transcribe(audio)
        except Exception:  # noqa: BLE001
            LOGGER.exception("ASR 失败")
            text = ""
        if not text:
            self.on_state("wake")
            return None
        self.on_transcript(text)
        self.on_state("executing")
        result = self.controller.handle_text(text)
        self.on_state("wake")
        return result
