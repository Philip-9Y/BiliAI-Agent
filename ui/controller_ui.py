"""Controller 的 Qt 交互适配器：截图遮罩、提问框、确认框、设置窗口。"""

from __future__ import annotations

from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QDialog, QMessageBox

from ui.capture_overlay import CaptureOverlay
from ui.question_dialog import QuestionDialog
from ui.settings_dialog import SettingsDialog
from ui.utils import pil_to_pixmap


class ControllerUI:
    def __init__(self, main_window, config) -> None:
        self.main = main_window
        self.config = config

    def create_overlay(self, image):
        return CaptureOverlay(image)

    def ask_question(self, crop) -> str | None:
        dialog = QuestionDialog(
            pil_to_pixmap(crop),
            QCursor.pos(),
            parent=self.main if self.main.isVisible() else None,
        )
        if dialog.exec() == QDialog.Accepted and dialog.question():
            return dialog.question()
        return None

    def confirm_tool(self, tool: str, args_json: str) -> bool:
        preview = args_json if len(args_json) <= 500 else args_json[:500] + "…"
        answer = QMessageBox.question(
            self.main,
            "工具需要确认",
            f"Agent 想执行危险操作：\n\n工具：{tool}\n参数：\n{preview}\n\n允许执行吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes

    def open_settings(self) -> bool:
        dialog = SettingsDialog(self.config, parent=self.main)
        return bool(dialog.exec())

    def clipboard_text(self) -> str:
        return QGuiApplication.clipboard().text().strip()
