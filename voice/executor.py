"""白名单命令执行、确认、超时和审计。

禁止任意 shell 直通；所有动作必须映射到固定 handler。
"""

from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from voice.config import VoiceConfig
from voice.models import CommandIntent, CommandResult
from voice.nlu import ALLOWED_COMMANDS

LOGGER = logging.getLogger("voice.executor")

APP_URLS = {
    "哔哩哔哩": "https://www.bilibili.com",
    "B站": "https://www.bilibili.com",
    "b站": "https://www.bilibili.com",
    "哔哩": "https://www.bilibili.com",
}


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def write(self, event: str, **fields) -> None:
        record = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "event": event,
            **fields,
        }
        with self._lock, self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


class SystemAdapter:
    """Windows 本地执行器；可选依赖在调用时才 import。"""

    def __init__(self, config: VoiceConfig) -> None:
        self.config = config

    def validate(self, intent: CommandIntent) -> None:
        if intent.name == "open_app":
            app = str(intent.args.get("app") or "").strip()
            target = self.config.allowed_apps.get(app) or self.config.allowed_apps.get(
                app.removesuffix("程序").removesuffix("应用").strip()
            )
            if not target:
                raise PermissionError(f"应用不在白名单：{app}")
        elif intent.name == "type_text" and not str(intent.args.get("text") or ""):
            raise ValueError("输入文本为空")
        elif intent.name == "volume_set":
            if "level" in intent.args and not 0 <= int(intent.args["level"]) <= 100:
                raise ValueError("音量必须在 0-100")

    def execute(self, intent: CommandIntent) -> tuple[bool, str]:
        self.validate(intent)
        if self.config.dry_run:
            return True, f"[dry-run] {intent.name} {intent.public()['args']}"
        handler = getattr(self, f"_do_{intent.name}", None)
        if handler is None:
            raise PermissionError(f"命令没有注册执行器：{intent.name}")
        return handler(**intent.args)

    def _do_open_app(self, app: str) -> tuple[bool, str]:
        target = self.config.allowed_apps.get(app) or self.config.allowed_apps.get(
            app.removesuffix("程序").removesuffix("应用").strip()
        )
        if not target:
            raise PermissionError(f"应用不在白名单：{app}")
        process = subprocess.Popen([target], shell=False)
        time.sleep(0.8)
        if process.poll() is not None:
            # 本机 B 站客户端可能立即退出（安装/账号/显卡环境）；有官网入口时用浏览器兜底
            url = APP_URLS.get(app)
            if url:
                import webbrowser

                if webbrowser.open(url):
                    return True, f"客户端未启动（exit {process.returncode}），已在浏览器打开：{url}"
            raise RuntimeError(f"应用启动后立即退出（exit {process.returncode}）：{app}")
        return True, f"已打开：{app}"

    @staticmethod
    def _volume_interface():
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

        device = AudioUtilities.GetSpeakers()
        interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return interface.QueryInterface(IAudioEndpointVolume)

    def _do_volume_set(self, level: int | None = None, mute: bool | None = None):
        volume = self._volume_interface()
        if mute is not None:
            volume.SetMute(bool(mute), None)
            return True, "已静音" if mute else "已取消静音"
        if level is None:
            raise ValueError("volume_set 需要 level 或 mute")
        volume.SetMasterVolumeLevelScalar(max(0, min(100, int(level))) / 100, None)
        return True, f"音量已设置为 {int(level)}%"

    def _do_screenshot(self):
        from PIL import ImageGrab

        folder = self.config.data_dir / "screenshots"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')[:-3]}.png"
        ImageGrab.grab().save(path, format="PNG")
        return True, f"截图已保存：{path}"

    def _do_type_text(self, text: str):
        from pyautogui import hotkey
        import pyperclip

        value = str(text or "")
        if not value:
            raise ValueError("输入文本为空")
        pyperclip.copy(value)
        hotkey("ctrl", "v")
        return True, f"已输入 {len(value)} 个字符"

    def _do_query_status(self):
        import psutil

        memory = psutil.virtual_memory()
        battery = ""
        try:
            battery = f"，电量 {round(psutil.sensors_battery().percent)}%"
        except Exception:  # noqa: BLE001
            pass
        message = (
            f"CPU {psutil.cpu_percent(interval=0.1):.0f}%，"
            f"内存 {memory.percent:.0f}%{battery}"
        )
        return True, message

    def rollback(self, intent: CommandIntent, result: CommandResult) -> bool:
        """MVP 动作没有通用回滚；这里保留扩展点并明确返回 False。"""
        return False


class CommandExecutor:
    def __init__(
        self,
        config: VoiceConfig,
        adapter: SystemAdapter | None = None,
        audit: AuditLog | None = None,
        confirm=None,
    ) -> None:
        self.config = config
        self.config.ensure_dirs()
        self.adapter = adapter or SystemAdapter(config)
        self.audit = audit or AuditLog(config.audit_path)
        self.confirm = confirm

    def execute(self, intent: CommandIntent, confirmed: bool | None = None) -> CommandResult:
        started = time.time()
        if intent.name not in ALLOWED_COMMANDS:
            self.audit.write(
                "rejected", command=intent.name, reason="not_whitelisted", args=intent.public()["args"]
            )
            return CommandResult(False, f"命令不在白名单：{intent.name}", intent.name)

        needs_confirm = intent.name in self.config.confirm_commands
        granted = None if confirmed is None else bool(confirmed)
        if needs_confirm and granted is None and self.confirm is not None:
            granted = bool(self.confirm(intent))
        granted = bool(granted)
        self.audit.write(
            "command_start",
            command=intent.name,
            args=intent.public()["args"],
            confidence=intent.confidence,
            source=intent.source,
            requires_confirmation=needs_confirm,
            confirmed=granted,
        )
        if needs_confirm and not granted:
            self.audit.write("confirmation_denied", command=intent.name)
            return CommandResult(
                False,
                f"命令 {intent.name} 需要确认，已取消",
                intent.name,
                requires_confirmation=True,
                confirmation_granted=False,
                dry_run=self.config.dry_run,
            )

        executor = ThreadPoolExecutor(max_workers=1)
        future = executor.submit(self.adapter.execute, intent)
        try:
            ok, message = future.result(timeout=self.config.command_timeout_s)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("语音命令失败: %s", intent.name)
            try:
                rolled_back = self.adapter.rollback(intent, CommandResult(False, ""))
            except Exception:  # noqa: BLE001
                rolled_back = False
            self.audit.write(
                "command_failed",
                command=intent.name,
                error=type(exc).__name__,
                duration_ms=round((time.time() - started) * 1000),
                rolled_back=rolled_back,
            )
            return CommandResult(
                False,
                f"执行失败：{exc}",
                intent.name,
                requires_confirmation=needs_confirm,
                confirmation_granted=granted,
                dry_run=self.config.dry_run,
                data={"rolled_back": rolled_back},
            )
        finally:
            executor.shutdown(wait=False)

        duration = round((time.time() - started) * 1000)
        self.audit.write(
            "command_success" if ok else "command_failed",
            command=intent.name,
            ok=ok,
            duration_ms=duration,
            dry_run=self.config.dry_run,
        )
        return CommandResult(
            ok,
            message,
            intent.name,
            requires_confirmation=needs_confirm,
            confirmation_granted=granted,
            dry_run=self.config.dry_run,
            data={"duration_ms": duration},
        )
