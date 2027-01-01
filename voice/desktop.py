"""可选托盘常驻与快捷键开关（PySide6 + 可选 keyboard）。"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

LOGGER = logging.getLogger("voice.desktop")


class VoiceTray:
    def __init__(self, config, controller, audio_loop_factory=None, parent=None) -> None:
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon
        from core.config import APP_DIR

        self.config = config
        self.controller = controller
        self.audio_loop_factory = audio_loop_factory
        self.app = QApplication.instance() or QApplication([])
        self._stop = threading.Event()
        self._loop_thread = None
        self._hotkey = None
        if hasattr(controller, "executor") and controller.executor is not None:
            controller.executor.confirm = self._confirm_on_ui_thread

        icon_path = Path(APP_DIR) / "assets" / "zero.ico"
        icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
        self.tray = QSystemTrayIcon(icon, self.app)
        self.tray.setToolTip("语音助手 · 待命")
        self.menu = QMenu()
        self.status_action = self.menu.addAction("状态：待命")
        self.toggle_action = self.menu.addAction("开始唤醒")
        self.toggle_action.setCheckable(True)
        self.toggle_action.toggled.connect(self._toggle)
        self.menu.addSeparator()
        self.menu.addAction("退出").triggered.connect(self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.show()
        self._install_hotkey()

    def _confirm_on_ui_thread(self, intent) -> bool:
        """从语音线程请求 Qt 主线程弹出确认框。"""
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QMessageBox

        event = threading.Event()
        result = {"allow": False}

        def ask() -> None:
            answer = QMessageBox.question(
                None,
                "语音命令确认",
                f"确认执行：{intent.name}\n参数：{intent.public()['args']}",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            result["allow"] = answer == QMessageBox.Yes
            event.set()

        QTimer.singleShot(0, ask)
        event.wait(timeout=30)
        return result["allow"]

    def _install_hotkey(self) -> None:
        try:
            import keyboard

            self._hotkey = keyboard.add_hotkey("ctrl+alt+v", self.toggle)
        except Exception:  # noqa: BLE001
            LOGGER.warning("无法注册 Ctrl+Alt+V，可用托盘菜单控制")
            self._hotkey = None

    def set_state(self, state: str) -> None:
        labels = {"wake": "待命", "listening": "请说话", "recognizing": "识别中", "executing": "执行中"}
        label = labels.get(state, state)
        self.status_action.setText(f"状态：{label}")
        self.tray.setToolTip(f"语音助手 · {label}")

    def toggle(self, _checked=False) -> None:
        self.toggle_action.setChecked(not self.toggle_action.isChecked())

    def _toggle(self, checked: bool) -> None:
        if not checked:
            self._stop.set()
            self.toggle_action.setText("开始唤醒")
            self.set_state("paused")
            return
        self.toggle_action.setText("暂停唤醒")
        if self.audio_loop_factory is None:
            self.set_state("wake")
            return
        self._stop = threading.Event()
        loop = self.audio_loop_factory(on_state=self.set_state)
        self._loop_thread = threading.Thread(
            target=self._run_loop, args=(loop, self._stop), daemon=True, name="voice-loop"
        )
        self._loop_thread.start()

    @staticmethod
    def _run_loop(loop, stop_event) -> None:
        while not stop_event.is_set():
            try:
                loop.run_once(stop_event)
            except Exception:  # noqa: BLE001
                LOGGER.exception("语音循环异常")
                break

    def quit(self) -> None:
        self._stop.set()
        self.tray.hide()
        if self._hotkey is not None:
            try:
                import keyboard

                keyboard.remove_hotkey(self._hotkey)
            except Exception:  # noqa: BLE001
                pass
        self.app.quit()

    def run(self) -> int:
        self.app.setQuitOnLastWindowClosed(False)
        return int(self.app.exec())
