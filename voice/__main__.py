"""语音助手 MVP 入口。

文本验收：
    python -m voice --text-command "打开记事本" --dry-run --confirm --no-tts
    python -m voice --text-command "把音量调到 50%" --confirm
    python -m voice --check
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import sys
from dataclasses import asdict
from pathlib import Path

from voice.config import VoiceConfig
from voice.controller import VoiceController
from voice.executor import AuditLog, CommandExecutor
from voice.nlu import ALLOWED_COMMANDS
from voice.tts import NullSpeaker

LOGGER = logging.getLogger("voice")


def _available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def check_dependencies() -> int:
    groups = {
        "核心（已安装即可运行文本 MVP）": ["requests", "PIL", "psutil"],
        "音频输入": ["sounddevice", "numpy"],
        "唤醒词": ["openwakeword", "pvporcupine"],
        "VAD": ["webrtcvad"],
        "本地 ASR": ["faster_whisper"],
        "TTS": ["pyttsx3"],
        "GUI 自动化": ["pyautogui", "pyperclip", "pycaw", "keyboard"],
    }
    print(f"Python {sys.version.split()[0]}")
    for label, names in groups.items():
        print(f"\n{label}")
        for name in names:
            print(f"  {'OK ' if _available(name) else 'MISSING'} {name}")
    print("\n唤醒词：中文“你好助手”需要自定义 OpenWakeWord 模型或 Porcupine 关键字；没有模型时只能使用文本模式。")
    return 0


def make_controller(config: VoiceConfig, *, confirm=None, tts: bool = True) -> VoiceController:
    config.ensure_dirs()
    audit = AuditLog(config.audit_path)
    executor = CommandExecutor(config, audit=audit, confirm=confirm)
    speaker = NullSpeaker() if not tts else None
    return VoiceController(config, executor=executor, speaker=speaker)


def _confirm_prompt(intent) -> bool:
    try:
        answer = input(f"确认执行语音命令：{intent.public()} [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return answer in {"y", "yes", "是"}


def _build_audio_loop(config: VoiceConfig, controller: VoiceController, on_state=None):
    from voice.asr import build_asr
    from voice.audio import SoundDeviceMicrophone, build_vad, build_wake_detector
    from voice.controller import VoiceLoop

    source = SoundDeviceMicrophone()
    wake = build_wake_detector(config)
    vad = build_vad(config)
    asr = build_asr(config)
    return VoiceLoop(source, wake, vad, asr, controller, config, on_state=on_state)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Study-AI 可选语音控制模块")
    parser.add_argument("--check", action="store_true", help="检查语音可选依赖")
    parser.add_argument("--text-command", default="", help="用文字模拟一次语音命令")
    parser.add_argument("--confirm", action="store_true", help="自动批准本次敏感命令")
    parser.add_argument("--dry-run", action="store_true", help="不产生真实系统操作")
    parser.add_argument("--no-tts", action="store_true", help="关闭 TTS 输出")
    parser.add_argument("--data-dir", default="", help="语音配置/日志/截图目录")
    parser.add_argument("--tray", action="store_true", help="启动托盘常驻（需要音频与唤醒依赖）")
    parser.add_argument("--list-commands", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if args.check:
        return check_dependencies()
    if args.list_commands:
        print("\n".join(sorted(ALLOWED_COMMANDS)))
        return 0

    config = VoiceConfig()
    if args.data_dir:
        config.data_dir = Path(args.data_dir)
    config.dry_run = bool(args.dry_run)
    config.ensure_dirs()

    confirm = (lambda _intent: True) if args.confirm else _confirm_prompt
    if not args.text_command and not args.tray:
        parser.print_help()
        return 2
    controller = make_controller(config, confirm=confirm, tts=not args.no_tts)

    if args.text_command:
        result = controller.handle_text(args.text_command, confirmed=True if args.confirm else None)
        if args.json:
            print(json.dumps(asdict(result), ensure_ascii=False))
        else:
            print(("成功：" if result.ok else "失败：") + result.message)
        return 0 if result.ok else 1

    if args.tray:
        try:
            from voice.desktop import VoiceTray

            tray = VoiceTray(
                config,
                controller,
                audio_loop_factory=lambda on_state=None: _build_audio_loop(
                    config, controller, on_state=on_state
                ),
            )
            return tray.run()
        except Exception as exc:  # noqa: BLE001
            print(f"无法启动音频托盘：{exc}", file=sys.stderr)
            return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
