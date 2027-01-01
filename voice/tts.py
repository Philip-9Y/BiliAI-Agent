"""TTS 适配：离线 Windows SAPI（pyttsx3）优先，失败退回控制台。"""

from __future__ import annotations

import logging

LOGGER = logging.getLogger("voice.tts")


class NullSpeaker:
    def speak(self, text: str) -> None:
        return None


class ConsoleSpeaker:
    def speak(self, text: str) -> None:
        print(f"[TTS] {text}", flush=True)


class Pyttsx3Speaker:
    def __init__(self, rate: int = 185) -> None:
        self.rate = rate

    def speak(self, text: str) -> None:
        import pyttsx3

        engine = pyttsx3.init()
        engine.setProperty("rate", self.rate)
        engine.say(text)
        engine.runAndWait()


class SafeSpeaker:
    def __init__(self, primary, fallback=None) -> None:
        self.primary = primary
        self.fallback = fallback or ConsoleSpeaker()

    def speak(self, text: str) -> None:
        try:
            self.primary.speak(text)
        except Exception:  # noqa: BLE001
            LOGGER.exception("TTS 失败，使用控制台输出")
            self.fallback.speak(text)


def build_speaker(enabled: bool = True, rate: int = 185):
    if not enabled:
        return NullSpeaker()
    return SafeSpeaker(Pyttsx3Speaker(rate=rate))
