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


class SapiComSpeaker:
    """Windows SAPI via pywin32；本机已验证可说话。"""

    def __init__(self) -> None:
        self._voice = None

    def speak(self, text: str) -> None:
        import win32com.client

        if self._voice is None:
            self._voice = win32com.client.Dispatch("SAPI.SpVoice")
        self._voice.Speak(text)


class PowerShellSapiSpeaker:
    """SAPI fallback when win32com gen_py is unavailable (e.g. restricted TEMP)."""

    def speak(self, text: str) -> None:
        import subprocess

        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$s.Speak([Console]::In.ReadToEnd())"
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            input=text,
            text=True,
            capture_output=True,
            timeout=20,
            shell=False,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr[:200] or "PowerShell SAPI 失败")


class SafeSpeaker:
    def __init__(self, primary, fallback=None) -> None:
        self.primary = primary
        self.fallback = fallback or ConsoleSpeaker()

    def speak(self, text: str) -> None:
        try:
            self.primary.speak(text)
        except Exception:  # noqa: BLE001
            LOGGER.exception("TTS 失败，使用 fallback")
            try:
                self.fallback.speak(text)
            except Exception:  # noqa: BLE001
                LOGGER.exception("TTS fallback 失败")
                ConsoleSpeaker().speak(text)


def build_speaker(enabled: bool = True, rate: int = 185):
    if not enabled:
        return NullSpeaker()
    # SAPI COM 优先；受限环境下用 PowerShell System.Speech 兜底，保证真的能发声
    return SafeSpeaker(
        SapiComSpeaker(),
        fallback=PowerShellSapiSpeaker(),
    )
