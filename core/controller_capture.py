"""截图提问流程：抓屏、遮罩、提问、提交为会话消息。"""

from __future__ import annotations

import logging
from datetime import datetime

from PIL import Image
from PySide6.QtCore import QTimer

from core.capture import crop_image, grab_primary_screen
from core.context import get_foreground_context, parse_bvid

LOGGER = logging.getLogger("biliask")


class CaptureFlowMixin:
    def start_capture(self) -> None:
        if self._capturing:
            self.toast.emit("正在框选中，请稍候")
            return
        self._capturing = True
        if self.context_watcher is not None:
            self._pending_context = self.context_watcher.best()
        else:
            self._pending_context = get_foreground_context()
        self.capture_started.emit()
        if self.main.isVisible():
            self._restore_main = True
            self.main.hide()
            QTimer.singleShot(180, self._capture_now)
        else:
            self._restore_main = False
            self._capture_now()

    def _capture_now(self) -> None:
        if not self._capturing:
            return
        try:
            image = grab_primary_screen()
        except Exception as exc:  # noqa: BLE001
            self._capturing = False
            LOGGER.exception("截屏失败")
            self.toast.emit(f"截屏失败：{exc}")
            self._restore_main_window()
            self.capture_finished.emit()
            return
        self._pending_image = image
        overlay = self.ui.create_overlay(image)
        overlay.selected.connect(self._on_region_selected)
        overlay.cancelled.connect(self._on_capture_cancelled)
        self._overlay = overlay
        overlay.show_overlay()

    def _release_overlay(self) -> None:
        overlay, self._overlay = self._overlay, None
        if overlay is not None:
            try:
                overlay.hide()
                overlay.deleteLater()
            except RuntimeError:
                pass

    def _restore_main_window(self) -> None:
        if self._restore_main:
            self._restore_main = False
            self.main.show_and_raise()

    def _on_capture_cancelled(self) -> None:
        self._capturing = False
        self._pending_image = None
        self._release_overlay()
        self.capture_finished.emit()
        self._restore_main_window()

    def _on_region_selected(self, rect) -> None:  # QRect（物理像素）
        image = self._pending_image
        self._pending_image = None
        self._release_overlay()
        if image is None:
            self._capturing = False
            self.capture_finished.emit()
            self._restore_main_window()
            return
        crop = crop_image(image, rect.x(), rect.y(), rect.width(), rect.height())
        try:
            question = self._question_provider(crop)
        except Exception:  # noqa: BLE001
            LOGGER.exception("提问失败")
            question = None
        finally:
            self._capturing = False
        if question:
            self._restore_main = False
            self._submit_screenshot(question, crop)
            self.capture_finished.emit()
        else:
            self.capture_finished.emit()
            self._restore_main_window()

    def _ask_question(self, crop: Image.Image) -> str | None:
        return self.ui.ask_question(crop)

    def _collect_context(self, pending=None) -> str:
        """窗口标题 + 浏览器扩展上报的 URL/字幕/进度，合并成上下文。"""
        parts: list[str] = []
        context = pending
        if context is None and self.context_watcher is not None:
            context = self.context_watcher.best()
        if context is not None:
            text = context.prompt_text()
            if text:
                parts.append(text)
        if self.bridge is not None:
            try:
                bridge_text = self.bridge.context_text(max_age=20)
                if bridge_text:
                    parts.append(bridge_text)
            except Exception:  # noqa: BLE001
                LOGGER.exception("读取浏览器桥上下文失败")

        # 桌面客户端无法被浏览器扩展注入；剪贴板里的 B站链接做兜底
        has_video_link = any(part.startswith("【浏览器上下文") for part in parts)
        if not has_video_link:
            try:
                clipboard = self.ui.clipboard_text()
            except Exception:  # noqa: BLE001
                clipboard = ""
            if clipboard and len(clipboard) <= 2000 and (
                parse_bvid(clipboard) or "bilibili.com/video" in clipboard.lower()
            ):
                parts.append("【剪贴板视频链接】\n" + clipboard[:800])
        return "\n\n".join(parts)

    def _submit_screenshot(self, question: str, crop: Image.Image) -> None:
        if not self.config.api_key:
            self.open_settings()
            if not self.config.api_key:
                self.toast.emit("未配置 API Key，本次提问已取消")
                return

        active_sid = self.main.active_session_id()
        if active_sid and self.agent.is_running(active_sid):
            self.toast.emit("当前对话还在生成，请稍候再截图提问")
            self.main.show_and_raise()
            return

        when = datetime.now()
        image_rel = None
        if self.config.data.get("save_captures", True):
            image_rel = self.store.save_capture(crop, when)
        context_text = self._collect_context(self._pending_context)

        # 当前已有对话：把这次截图作为该对话的下一轮，保留上下文
        if active_sid and self.store.get_session(active_sid):
            if context_text:
                self.store.update_session_context(active_sid, context_text)
            self.store.add_message(
                active_sid, "user", question, image_path=image_rel, when=when
            )
            self.main.open_session(active_sid)
            self.main.show_and_raise()
            self.history_changed.emit(active_sid)
            self.agent.run(active_sid)
            return

        # 没有当前对话：新建会话
        sid = self.store.create_session(
            question, image_rel, self.config.model, when, context=context_text or None
        )
        self.store.add_message(sid, "user", question, image_path=image_rel, when=when)
        self.main.open_session(sid)
        self.main.show_and_raise()
        self.history_changed.emit(sid)
        self.agent.run(sid)
