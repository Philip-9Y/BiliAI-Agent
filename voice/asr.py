"""ASR：faster-whisper 本地优先，OpenAI 兼容云端兜底。"""

from __future__ import annotations

import io
import os
import wave
from typing import Protocol

from voice.config import VoiceConfig

# This environment can reach the HF mirror more reliably than huggingface.co;
# users may override HF_ENDPOINT explicitly.
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


class ASRProvider(Protocol):
    def transcribe(self, audio, sample_rate: int = 16000) -> str: ...


class FasterWhisperASR:
    def __init__(self, model_size: str = "small", device: str = "cpu", compute_type: str = "int8") -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model = None

    def transcribe(self, audio, sample_rate: int = 16000) -> str:
        # Anaconda 与 ctranslate2 可能各带一份 OpenMP；本地实测需要此兼容开关。
        os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
        import numpy as np
        from faster_whisper import WhisperModel

        if self._model is None:
            self._model = WhisperModel(
                self.model_size, device=self.device, compute_type=self.compute_type
            )
        samples = np.asarray(audio, dtype=np.float32).reshape(-1)
        segments, _info = self._model.transcribe(
            samples,
            language="zh",
            beam_size=3,
            vad_filter=True,
            initial_prompt="学习助手语音命令：查状态，打开记事本，打开哔哩哔哩，截图，把音量调到五十，输入文本，你好。",
        )
        return "".join(segment.text for segment in segments).strip()


class WhisperCppASR:
    """调用已安装 whisper.cpp CLI；只允许固定可执行文件和参数列表。"""

    def __init__(self, executable: str, model_path: str) -> None:
        self.executable = executable
        self.model_path = model_path

    def transcribe(self, audio_path: str, sample_rate: int = 16000) -> str:
        import subprocess

        result = subprocess.run(
            [self.executable, "-m", self.model_path, "-l", "zh", "-nt", "-f", str(audio_path)],
            capture_output=True,
            text=True,
            timeout=60,
            shell=False,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr[:300] or "whisper.cpp 失败")
        return " ".join(result.stdout.splitlines()).strip()


class OpenAICompatibleASR:
    """可选云端 ASR；不默认上传音频，只有用户显式配置后才使用。"""

    def __init__(self, url: str, api_key: str, model: str = "whisper-1") -> None:
        self.url = url
        self.api_key = api_key
        self.model = model

    def transcribe(self, audio, sample_rate: int = 16000) -> str:
        import numpy as np
        import requests

        # audio: float32 [-1, 1] 或 int16 ndarray
        samples = np.asarray(audio)
        if samples.dtype.kind == "f":
            samples = np.clip(samples * 32767, -32768, 32767).astype("<i2")
        else:
            samples = samples.astype("<i2")
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(sample_rate)
            wav.writeframes(samples.tobytes())
        buffer.seek(0)
        response = requests.post(
            self.url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            files={"file": ("speech.wav", buffer, "audio/wav")},
            data={"model": self.model, "language": "zh"},
            timeout=30,
        )
        response.raise_for_status()
        return str(response.json().get("text") or "").strip()


class HybridASR:
    def __init__(self, local: ASRProvider, cloud: ASRProvider | None = None) -> None:
        self.local = local
        self.cloud = cloud

    def transcribe(self, audio, sample_rate: int = 16000) -> str:
        if self.cloud is None:
            return self.local.transcribe(audio, sample_rate)
        try:
            text = self.local.transcribe(audio, sample_rate)
            if text:
                return text
        except Exception:  # noqa: BLE001
            if self.cloud is not None:
                return self.cloud.transcribe(audio, sample_rate)
            raise
        return self.cloud.transcribe(audio, sample_rate)


class MockASR:
    def __init__(self, text: str = "") -> None:
        self.text = text

    def transcribe(self, audio, sample_rate: int = 16000) -> str:
        return self.text


def build_asr(config: VoiceConfig):
    local = FasterWhisperASR(config.local_asr_model)
    cloud = None
    if config.cloud_asr_url and config.cloud_asr_key:
        cloud = OpenAICompatibleASR(config.cloud_asr_url, config.cloud_asr_key)
    if config.asr_provider == "cloud" and cloud is not None:
        return cloud
    if config.asr_provider == "hybrid":
        return HybridASR(local, cloud)
    return local
