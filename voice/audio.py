"""音频输入、VAD 与唤醒词适配器；缺少可选依赖时明确报错。"""

from __future__ import annotations

import logging

from voice.config import VoiceConfig

LOGGER = logging.getLogger("voice.audio")


class AudioUnavailable(RuntimeError):
    pass


class SoundDeviceMicrophone:
    def __init__(self, sample_rate: int = 16000, block_ms: int = 80, device=None) -> None:
        self.sample_rate = sample_rate
        self.blocksize = int(sample_rate * block_ms / 1000)
        self.device = device or None

    def read(self):
        try:
            import sounddevice as sd
        except ImportError as exc:
            raise AudioUnavailable("缺少 sounddevice，请安装 requirements-voice.txt") from exc
        return sd.rec(
            self.blocksize, samplerate=self.sample_rate, channels=1, dtype="float32",
            device=self.device,
        )

    @staticmethod
    def wait():
        import sounddevice as sd

        sd.wait()


class EnergyVad:
    """无外部依赖的能量阈值 fallback；适合文本/模拟测试，不适合复杂噪声环境。"""

    def __init__(self, threshold: float = 0.015) -> None:
        self.threshold = threshold

    def is_speech(self, frame, sample_rate: int = 16000) -> bool:
        import numpy as np

        samples = np.asarray(frame, dtype="float32").reshape(-1)
        if samples.size == 0:
            return False
        rms = float((samples * samples).mean() ** 0.5)
        return rms >= self.threshold


class WebRtcVad:
    """可选 WebRTC VAD；缺依赖时退回 EnergyVad。"""

    def __init__(self, level: int = 2, fallback_threshold: float = 0.015) -> None:
        self.level = level
        self.fallback = EnergyVad(fallback_threshold)
        self._vad = None

    def is_speech(self, frame, sample_rate: int = 16000) -> bool:
        if self._vad is None:
            try:
                import webrtcvad

                self._vad = webrtcvad.Vad(self.level)
            except ImportError:
                self._vad = False
        if not self._vad:
            return self.fallback.is_speech(frame, sample_rate)
        import numpy as np

        pcm = (np.asarray(frame, dtype="float32").reshape(-1) * 32767).astype("<i2")
        if pcm.size not in (480, 960, 1440, 1920):
            return self.fallback.is_speech(frame, sample_rate)
        try:
            return self._vad.is_speech(pcm.tobytes(), sample_rate)
        except Exception:  # noqa: BLE001
            return self.fallback.is_speech(frame, sample_rate)


class OpenWakeWordDetector:
    def __init__(self, model_path: str, threshold: float = 0.55) -> None:
        if not model_path:
            raise AudioUnavailable(
                "未配置自定义唤醒模型；请训练 OpenWakeWord 的“你好助手”模型并设置 wake_model_path"
            )
        self.model_path = model_path
        self.threshold = threshold
        self._model = None

    def predict(self, frame) -> bool:
        if self._model is None:
            from openwakeword.model import Model

            self._model = Model(wakeword_models=[self.model_path])
        scores = self._model.predict(frame)
        return max((float(value) for value in scores.values()), default=0.0) >= self.threshold


class PorcupineDetector:
    def __init__(self, access_key: str, keyword_path: str, sensitivity: float = 0.5) -> None:
        if not access_key or not keyword_path:
            raise AudioUnavailable("Porcupine 需要 access_key 与自定义 keyword_path")
        self.access_key = access_key
        self.keyword_path = keyword_path
        self.sensitivity = sensitivity
        self._porcupine = None

    def predict(self, frame) -> bool:
        if self._porcupine is None:
            import pvporcupine

            self._porcupine = pvporcupine.create(
                access_key=self.access_key,
                keyword_paths=[self.keyword_path],
                sensitivities=[self.sensitivity],
            )
        import numpy as np

        pcm = (np.asarray(frame, dtype="float32").reshape(-1) * 32767).astype("<i2")
        return self._porcupine.process(pcm) >= 0


def build_wake_detector(config: VoiceConfig):
    if config.wake_engine == "porcupine":
        return PorcupineDetector(
            config.porcupine_access_key, config.porcupine_keyword_path, config.wake_threshold
        )
    return OpenWakeWordDetector(config.wake_model_path, config.wake_threshold)


def build_vad(config: VoiceConfig):
    return WebRtcVad(fallback_threshold=config.vad_threshold)
