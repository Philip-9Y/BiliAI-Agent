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
import threading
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
        "TTS（SAPI COM / pyttsx3）": ["win32com", "pyttsx3"],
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


def _build_audio_loop(
    config: VoiceConfig,
    controller: VoiceController,
    on_state=None,
    manual: bool = False,
    on_transcript=None,
):
    from voice.asr import build_asr
    from voice.audio import SoundDeviceMicrophone, build_vad, build_wake_detector
    from voice.controller import VoiceLoop

    source = SoundDeviceMicrophone()
    detector = None if manual else build_wake_detector(config)
    vad = build_vad(config)
    asr = build_asr(config)
    return VoiceLoop(
        source, detector, vad, asr, controller, config,
        on_state=on_state, on_transcript=on_transcript,
    )


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Study-AI 可选语音控制模块")
    parser.add_argument("--check", action="store_true", help="检查语音可选依赖")
    parser.add_argument("--text-command", default="", help="用文字模拟一次语音命令")
    parser.add_argument("--confirm", action="store_true", help="自动批准本次敏感命令")
    parser.add_argument("--dry-run", action="store_true", help="不产生真实系统操作")
    parser.add_argument("--no-tts", action="store_true", help="关闭 TTS 输出")
    parser.add_argument("--data-dir", default="", help="语音配置/日志/截图目录")
    parser.add_argument("--tray", action="store_true", help="启动托盘常驻（需要音频依赖）")
    parser.add_argument("--listen-once", action="store_true", help="录一次话并转写/执行（需要音频依赖）")
    parser.add_argument("--manual", action="store_true", help="不等待唤醒词，直接开始一次录音")
    parser.add_argument("--wake-model", default="", help="OpenWakeWord 自定义模型路径")
    parser.add_argument("--wake-engine", choices=["openwakeword", "porcupine"], default="openwakeword")
    parser.add_argument("--wake-threshold", type=float, default=0.55)
    parser.add_argument("--porcupine-key", default="")
    parser.add_argument("--porcupine-keyword", default="")
    parser.add_argument("--asr-provider", choices=["local", "cloud", "hybrid"], default="local")
    parser.add_argument("--local-asr-model", default="small")
    parser.add_argument("--cloud-asr-url", default="")
    parser.add_argument("--cloud-asr-key", default="")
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
    config.wake_model_path = args.wake_model
    config.wake_engine = args.wake_engine
    config.wake_threshold = args.wake_threshold
    config.porcupine_access_key = args.porcupine_key
    config.porcupine_keyword_path = args.porcupine_keyword
    config.asr_provider = args.asr_provider
    config.local_asr_model = args.local_asr_model
    config.cloud_asr_url = args.cloud_asr_url
    config.cloud_asr_key = args.cloud_asr_key
    config.ensure_dirs()

    confirm = (lambda _intent: True) if args.confirm else _confirm_prompt
    if not args.text_command and not args.tray and not args.listen_once and not args.manual:
        parser.print_help()
        return 2
    controller = make_controller(config, confirm=confirm, tts=not args.no_tts)

    if args.listen_once or args.manual:
        try:
            stop_event = threading.Event()
            loop = _build_audio_loop(
                config,
                controller,
                on_state=lambda state: print(f"[语音状态] {state}", flush=True),
                manual=args.manual,
                on_transcript=lambda text: print(f"[识别] {text}", flush=True),
            )
            result = loop.run_once(stop_event)
            if result is None:
                print("没有检测到有效语音")
                return 1
            if args.json:
                print(json.dumps(asdict(result), ensure_ascii=False))
            else:
                print(("成功：" if result.ok else "失败：") + result.message)
            return 0 if result.ok else 1
        except Exception as exc:  # noqa: BLE001
            print(f"音频测试失败：{exc}", file=sys.stderr)
            return 2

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
                    config, controller, on_state=on_state, manual=args.manual
                ),
            )
            return tray.run()
        except Exception as exc:  # noqa: BLE001
            print(f"无法启动音频托盘：{exc}", file=sys.stderr)
            return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
