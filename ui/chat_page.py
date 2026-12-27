"""主窗口的对话页逻辑：欢迎页、消息渲染、会话切换、Agent 事件与模型菜单。"""

from __future__ import annotations

import json

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.local_llm import OllamaClient
from ui.answer_render import render_answer, split_markdown
from ui.pet_art import render_pet
from ui.shell_widgets import _Composer
from ui.utils import elide, format_time


class ChatPageMixin:
    def _build_chat_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("ChatPage")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 18, 32, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        crumb = QLabel("学习工作台  /  对话")
        crumb.setObjectName("Crumb")
        self.title_label = QLabel("新对话")
        self.title_label.setObjectName("SessionTitle")
        self.context_label = QLabel("")
        self.context_label.setObjectName("ContextChip")
        self.context_label.setVisible(False)
        title_box.addWidget(crumb)
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.context_label)
        self.status_label = QLabel("")
        self.status_label.setObjectName("Status")
        self.model_label = QPushButton("自动路由")
        self.model_label.setObjectName("ModelChip")
        self.model_label.setCursor(Qt.PointingHandCursor)
        self.model_label.clicked.connect(self._show_model_menu)
        self.note_btn = QPushButton("存为笔记")
        self.note_btn.setObjectName("Ghost")
        self.note_btn.clicked.connect(self.note_from_last)
        self.note_btn.hide()
        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("DangerGhost")
        self.delete_btn.clicked.connect(self._delete_current)
        self.delete_btn.hide()
        header.addLayout(title_box, 1)
        header.addWidget(self.status_label)
        header.addWidget(self.model_label)
        header.addWidget(self.note_btn)
        header.addWidget(self.delete_btn)
        layout.addLayout(header)

        self.chat_stack = QStackedWidget()
        self.chat_stack.addWidget(self._build_welcome())
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setObjectName("ChatScroll")
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setFrameShape(QFrame.NoFrame)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chat_scroll.verticalScrollBar().setSingleStep(24)
        self._reset_chat_container()
        self.chat_stack.addWidget(self.chat_scroll)
        layout.addWidget(self.chat_stack, 1)

        composer = QFrame()
        composer.setObjectName("Composer")
        composer_layout = QVBoxLayout(composer)
        composer_layout.setContentsMargins(14, 10, 14, 10)
        composer_layout.setSpacing(7)
        self.composer = _Composer()
        self.composer.setObjectName("ComposerEdit")
        self.composer.setPlaceholderText(
            "问点什么，或直接让 Agent 帮你做事：查视频、读文件、记笔记…"
        )
        self.composer.setFixedHeight(82)
        self.composer.submitted.connect(self._send)
        composer_layout.addWidget(self.composer)
        row = QHBoxLayout()
        self.screenshot_btn = QPushButton("截图提问")
        self.screenshot_btn.setObjectName("Ghost")
        self.screenshot_btn.clicked.connect(self.capture_requested.emit)
        hint = QLabel("Ctrl+Enter 发送")
        hint.setObjectName("ComposerHint")
        self.stop_btn = QPushButton("停止")
        self.stop_btn.setObjectName("DangerGhost")
        self.stop_btn.hide()
        self.stop_btn.clicked.connect(self._stop)
        self.send_btn = QPushButton("发送")
        self.send_btn.setObjectName("SendButton")
        self.send_btn.setMinimumWidth(58)
        self.send_btn.setFixedHeight(30)
        self.send_btn.clicked.connect(self._send)
        row.addWidget(self.screenshot_btn)
        row.addWidget(hint)
        row.addStretch(1)
        row.addWidget(self.stop_btn)
        row.addWidget(self.send_btn)
        composer_layout.addLayout(row)
        layout.addWidget(composer)
        return page

    def _build_welcome(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("WelcomeCard")
        card.setMaximumWidth(620)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(38, 30, 38, 30)
        layout.setSpacing(8)

        stage = QFrame()
        stage.setObjectName("WelcomeStage")
        stage.setFixedSize(200, 200)
        stage_layout = QVBoxLayout(stage)
        stage_layout.setContentsMargins(0, 0, 0, 0)
        pet = QLabel()
        pet.setPixmap(render_pet(170))
        pet.setAlignment(Qt.AlignCenter)
        stage_layout.addWidget(pet, 0, Qt.AlignCenter)
        title = QLabel("开始今天的学习")
        title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignCenter)
        text = QLabel(
            "直接输入任务或问题，也可以截图问视频里的内容。\n"
            "Agent 会自己调用工具：查视频、读文件、写笔记……"
        )
        text.setObjectName("EmptyText")
        text.setAlignment(Qt.AlignCenter)
        text.setWordWrap(True)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        for label, prompt in (
            ("解释画面\n截图 / 当前窗口", "解释一下当前画面里的内容"),
            ("整理笔记\n要点自动成稿", "把当前内容整理成笔记"),
            ("查视频\nB站上下文", "查一下当前视频讲了什么"),
        ):
            chip = QPushButton(label)
            chip.setObjectName("ActionTile")
            chip.setMinimumHeight(64)
            chip.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(
                lambda _checked=False, value=prompt: self._apply_suggestion(value)
            )
            chips.addWidget(chip, 1)

        capture = QPushButton("截图提问")
        capture.setObjectName("Primary")
        capture.setMinimumHeight(38)
        capture.clicked.connect(self.capture_requested.emit)
        button_row = QHBoxLayout()
        button_row.addStretch(1)
        button_row.addWidget(capture)
        button_row.addStretch(1)

        layout.addWidget(stage, 0, Qt.AlignHCenter)
        layout.addWidget(title)
        layout.addWidget(text)
        layout.addSpacing(6)
        layout.addLayout(chips)
        layout.addSpacing(6)
        layout.addLayout(button_row)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(card)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        return page

    def _apply_suggestion(self, text: str) -> None:
        self.show_chat()
        self.composer.setPlainText(text)
        cursor = self.composer.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.composer.setTextCursor(cursor)
        self.composer.setFocus()

    def _reset_chat_container(self) -> None:
        self._render_generation += 1
        old = self.chat_scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        holder = QWidget()
        holder_layout = QHBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.setSpacing(0)
        holder_layout.addStretch(1)
        container = QWidget()
        container.setObjectName("ChatContainer")
        container.setMaximumWidth(960)
        self.chat_layout = QVBoxLayout(container)
        self.chat_layout.setContentsMargins(2, 4, 8, 4)
        self.chat_layout.setSpacing(14)
        self.chat_layout.addStretch(1)
        holder_layout.addWidget(container, 1)
        holder_layout.addStretch(1)
        self.chat_scroll.setWidget(holder)

    def refresh_history(self) -> None:
        sessions = self.data.list_sessions(self.search.text().strip())
        self.history.setUpdatesEnabled(False)
        self.history.blockSignals(True)
        self.history.clear()
        selected = None
        for session in sessions:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, session["id"])
            widget = QLabel()
            widget.setTextFormat(Qt.RichText)
            widget.setText(
                f'<div style="font-size:12px;color:#111111;">{elide(session["question"], 26)}</div>'
                f'<div style="font-size:10px;color:#8a8a84;margin-top:3px;">'
                f'{format_time(session["created_at"])} · {max(0, session["msg_count"])} 条</div>'
            )
            widget.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            widget.setContentsMargins(10, 7, 10, 7)
            widget.setFixedSize(232, 58)
            item.setSizeHint(widget.size())
            self.history.addItem(item)
            self.history.setItemWidget(item, widget)
            if session["id"] == self._active_sid:
                selected = item
        if selected is not None:
            selected.setSelected(True)
        self.history.blockSignals(False)
        self.history.setUpdatesEnabled(True)
        self.history.setVisible(bool(sessions))
        self.history_empty.setVisible(not sessions)

    def active_session_id(self) -> str:
        return self._active_sid

    def _on_history_clicked(self, item: QListWidgetItem) -> None:
        sid = item.data(Qt.UserRole)
        if sid:
            self.open_session(sid)

    def open_session(self, sid: str) -> None:
        session = self.data.get_session(sid)
        if not session:
            return
        self._switch_page(0)
        self._active_sid = sid
        self._live_bubble = None
        self._session_messages = self.data.get_messages(sid)
        self._session_render_limit = 60
        self._render_session_window(session)
        self.delete_btn.show()
        self.note_btn.show()
        self.status_label.setText(format_time(session["created_at"]))
        self.chat_stack.setCurrentWidget(self.chat_scroll)
        self._set_running(False)
        self._enable_composer(True)
        self._scroll_bottom()

    def _render_session_window(self, session: dict) -> None:
        """只实例化最近一页消息；更早消息按需加载，避免长会话卡死。"""
        self._reset_chat_container()
        messages = self._session_messages
        start = max(0, len(messages) - self._session_render_limit)
        if start > 0:
            older = QPushButton(f"加载更早的 {start} 条")
            older.setObjectName("Ghost")
            older.setCursor(Qt.PointingHandCursor)
            older.clicked.connect(self._load_older_messages)
            self.chat_layout.addWidget(older, 0, Qt.AlignHCenter)

        for index, message in enumerate(messages[start:], start=start):
            steps = _parse_steps(message.get("meta"))
            if message["role"] == "user":
                image_path = message.get("image_path") or (
                    session.get("image_path") if index == 0 else None
                )
                self._add_user_bubble(message["content"], image_path)
            elif message["role"] == "assistant":
                self._add_assistant_bubble(message["content"], steps)

        self.title_label.setText(elide(session["question"], 54))
        self.set_video_context(session.get("context") or "")

    def _load_older_messages(self) -> None:
        self._session_render_limit += 60
        session = self.data.get_session(self._active_sid) if self._active_sid else None
        if session:
            self._render_session_window(session)
            self.chat_stack.setCurrentWidget(self.chat_scroll)
            QTimer.singleShot(0, lambda: self.chat_scroll.verticalScrollBar().setValue(0))

    def new_chat(self) -> None:
        self._switch_page(0)
        self.show_empty()
        self.composer.setFocus()

    def refresh_model_label(self) -> None:
        mode = str(self.config.data.get("model_mode") or "auto")
        labels = {"auto": "自动路由", "local": "本地优先", "cloud": "云端"}
        self.model_label.setText(labels.get(mode, "自动路由"))
        local_model = str(self.config.data.get("local_model") or "qwen2.5-3b:latest")
        self.model_label.setToolTip(
            f"点击切换模型模式/本地模型/云端模型\n"
            f"云端：{self.config.model}\n本地：{local_model}\n"
            "自动模式下，简单问答走本地，截图和工具走云端"
        )

    def _show_model_menu(self) -> None:
        menu = QMenu(self)
        current_mode = str(self.config.data.get("model_mode") or "auto")
        for key, label in (
            ("auto", "自动：简单问答本地，其余云端"),
            ("local", "本地优先：简单问答本地，工具/截图云端"),
            ("cloud", "仅云端：全部使用 DeepSeek"),
        ):
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(current_mode == key)
            action.triggered.connect(
                lambda _checked=False, mode=key: self._set_model_mode(mode)
            )

        menu.addSeparator()
        local_menu = menu.addMenu("切换本地模型")
        current_local = str(self.config.data.get("local_model") or "qwen2.5-3b:latest")
        base_url = str(self.config.data.get("local_base_url") or "http://127.0.0.1:11434")
        models = OllamaClient.list_models(base_url) or []
        for name in ("qwen2.5-3b:latest", "qwen2.5-3b-cpu:latest", "qwen3.5:4b"):
            if name not in models:
                models.append(name)
        if current_local and current_local not in models:
            models.insert(0, current_local)
        for name in models:
            action = local_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == current_local)
            action.triggered.connect(
                lambda _checked=False, model=name: self._set_local_model(model)
            )
        local_menu.addSeparator()
        local_menu.addAction("刷新/更多本地模型…", self.settings_requested.emit)

        cloud_menu = menu.addMenu("切换云端模型")
        current_cloud = self.config.model
        cloud_models = ["deepseek-flash", "deepseek-pro"]
        if current_cloud not in cloud_models:
            cloud_models.insert(0, current_cloud)
        for name in cloud_models:
            action = cloud_menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name == current_cloud)
            action.triggered.connect(
                lambda _checked=False, model=name: self._set_cloud_model(model)
            )

        menu.addSeparator()
        menu.addAction("打开完整设置…", self.settings_requested.emit)
        menu.exec(self.model_label.mapToGlobal(self.model_label.rect().bottomLeft()))

    def _set_model_mode(self, mode: str) -> None:
        self.config.data["model_mode"] = mode
        self.config.save()
        self.refresh_model_label()
        self.status_label.setText(
            {"auto": "已切换：自动路由", "local": "已切换：本地优先", "cloud": "已切换：仅云端"}.get(
                mode, "已切换模型模式"
            )
        )

    def _set_local_model(self, model: str) -> None:
        self.config.data["local_model"] = model
        self.config.save()
        self.refresh_model_label()
        self.status_label.setText(f"已切换本地模型：{model}")

    def _set_cloud_model(self, model: str) -> None:
        self.config.data["model"] = model
        self.config.save()
        self.refresh_model_label()
        self.status_label.setText(f"已切换云端模型：{model}")

    def show_empty(self) -> None:
        self._active_sid = ""
        self._live_bubble = None
        self._reset_chat_container()
        self.title_label.setText("新对话")
        self.context_label.hide()
        self.status_label.setText("")
        self.delete_btn.hide()
        self.note_btn.hide()
        self.chat_stack.setCurrentIndex(0)
        self._enable_composer(True)
        self.history.clearSelection()

    def _send(self) -> None:
        if self._running_sid:
            return
        text = self.composer.toPlainText().strip()
        if not text:
            return
        self.composer.clear()
        self._enable_composer(False)
        self.message_sent.emit(self._active_sid, text)

    def _stop(self) -> None:
        if self._running_sid:
            self.stop_requested.emit(self._running_sid)

    def _enable_composer(self, enabled: bool) -> None:
        self.composer.setEnabled(enabled)
        self.send_btn.setEnabled(enabled)
        self.screenshot_btn.setEnabled(enabled)

    def _set_running(self, running: bool, sid: str = "") -> None:
        self._running_sid = sid if running else ""
        self.stop_btn.setVisible(running)
        if running:
            self.status_label.setText("生成中…")
            return
        session = self.data.get_session(self._active_sid) if self._active_sid else None
        self.status_label.setText(format_time(session["created_at"]) if session else "")

    def agent_started(self, sid: str) -> None:
        if sid != self._active_sid:
            return
        self._set_running(True, sid)
        self._enable_composer(False)
        self._live_stream_text = ""
        self._stream_timer.stop()
        self._begin_live_bubble()

    def agent_delta(self, sid: str, text: str) -> None:
        if sid != self._active_sid or self._live_bubble is None or not text:
            return
        self._live_stream_text += text
        # 不是每个 token 都重排 QTextBrowser；33ms 合并一次，流式更顺
        if not self._stream_timer.isActive():
            self._stream_timer.start()

    def _paint_stream(self) -> None:
        if self._live_bubble is None:
            return
        body = self._live_bubble["body"]
        try:
            body.setTextFormat(Qt.PlainText)
            body.setText(self._live_stream_text)
        except RuntimeError:
            return
        self._scroll_bottom()

    def agent_step(self, sid: str, step: dict) -> None:
        if sid != self._active_sid or self._live_bubble is None:
            return
        self._add_step_card(self._live_bubble["steps"], step)
        self._scroll_bottom()

    def agent_finished(self, sid: str, text: str) -> None:
        if sid == self._active_sid:
            self._stream_timer.stop()
            if self._live_bubble is not None:
                body = self._live_bubble["body"]
                self._render_answer_into(body, text, scroll=True)
                self._live_bubble = None
                self._enable_composer(True)
                self._set_running(False)
                self._scroll_bottom()
            else:
                self.open_session(sid)
        self.refresh_history()

    def agent_failed(self, sid: str, message: str) -> None:
        if sid == self._active_sid:
            self._stream_timer.stop()
            if self._live_bubble is not None:
                body = self._live_bubble["body"]
                try:
                    body.setTextFormat(Qt.RichText)
                    body.setText(f'<span style="color:#111111;">错误：{_escape(message)}</span>')
                except RuntimeError:
                    pass
                self._live_bubble = None
                self._enable_composer(True)
                self._set_running(False)
            else:
                self.open_session(sid)
        self.refresh_history()

    def _begin_live_bubble(self) -> None:
        frame, steps, body = self._add_assistant_shell("正在思考…")
        self._live_bubble = {"frame": frame, "steps": steps, "body": body}
        self._scroll_bottom()

    def _add_user_bubble(self, text: str, image_path: str | None = None) -> None:
        frame = QFrame()
        frame.setObjectName("UserBubble")
        frame.setMaximumWidth(760)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(8)
        role = QLabel("你")
        role.setObjectName("BubbleRole")
        body = QLabel(text)
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(role)
        lay.addWidget(body)
        if image_path:
            abs_path = self.data.image_abspath(image_path)
            if abs_path:
                pixmap = QPixmap(str(abs_path))
                if not pixmap.isNull():
                    thumb = pixmap.scaledToWidth(320, Qt.SmoothTransformation)
                    image_label = QLabel()
                    image_label.setPixmap(thumb)
                    image_label.setStyleSheet("border-radius:8px;")
                    lay.addWidget(image_label)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        row.addWidget(frame)
        row.addWidget(self._avatar("你", "AvatarUser"), 0, Qt.AlignTop)
        self.chat_layout.insertLayout(self.chat_layout.count() - 1, row)

    def _add_assistant_shell(self, initial_text: str):
        frame = QFrame()
        frame.setObjectName("AssistantBubble")
        frame.setMaximumWidth(920)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(8)
        steps = QVBoxLayout()
        steps.setSpacing(6)
        role = QLabel("助手")
        role.setObjectName("BubbleRole")
        body = QLabel(initial_text)
        body.setWordWrap(True)
        body.setTextFormat(Qt.MarkdownText)
        body.setTextInteractionFlags(Qt.TextBrowserInteraction)
        body.setOpenExternalLinks(True)
        lay.addWidget(role)
        lay.addLayout(steps)
        lay.addWidget(body)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self._avatar("B", "AvatarBot"), 0, Qt.AlignTop)
        row.addWidget(frame, 1)
        row.addStretch(0)
        self.chat_layout.insertLayout(self.chat_layout.count() - 1, row)
        return frame, steps, body

    def _render_answer_into(self, body, text: str, scroll: bool = False) -> None:
        """长回答按 Markdown 块分帧渲染，避免一次 setHtml 卡住主线程。"""
        chunks = split_markdown(text)
        if not chunks:
            body.setTextFormat(Qt.RichText)
            body.setText("")
            return
        if len(chunks) == 1:
            body.setTextFormat(Qt.RichText)
            body.setText(render_answer(chunks[0]))
            return

        generation = self._render_generation

        def step(index: int, html: str) -> None:
            if generation != self._render_generation:
                return
            try:
                body.setTextFormat(Qt.RichText)
                body.setText(html)
            except RuntimeError:
                return
            if index + 1 < len(chunks):
                next_html = html + '<div style="height:8px;"></div>' + render_answer(
                    chunks[index + 1]
                )
                QTimer.singleShot(12, lambda: step(index + 1, next_html))
            elif scroll:
                self._scroll_bottom()

        step(0, render_answer(chunks[0]))

    def _add_assistant_bubble(self, text: str, steps: list[dict] | None = None) -> None:
        frame, steps_layout, body = self._add_assistant_shell("")
        for step in steps or []:
            self._add_step_card(steps_layout, step)
        self._render_answer_into(body, text)

    def _add_step_card(self, layout: QVBoxLayout, step: dict) -> None:
        kind = step.get("type")
        if kind == "status":
            text = _escape(str(step.get("text") or ""))
            if text:
                label = QLabel(text)
                label.setObjectName("RunStatus")
                label.setTextFormat(Qt.PlainText)
                label.setWordWrap(True)
                layout.addWidget(label)
        elif kind == "tool_call":
            name = _escape(step.get("name") or "")
            args = json.dumps(step.get("args") or {}, ensure_ascii=False)
            if len(args) > 240:
                args = args[:240] + "…"
            card = QFrame()
            card.setObjectName("ToolCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 7, 10, 7)
            card_layout.setSpacing(2)
            title = QLabel(f"🔧 调用工具 <b>{name}</b>")
            title.setObjectName("ToolTitle")
            title.setTextFormat(Qt.RichText)
            detail = QLabel(args)
            detail.setObjectName("ToolDetail")
            detail.setTextFormat(Qt.PlainText)
            detail.setWordWrap(True)
            detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
            card_layout.addWidget(title)
            card_layout.addWidget(detail)
            layout.addWidget(card)
        elif kind == "tool_result":
            ok = step.get("ok")
            summary = str(step.get("summary") or "")
            card = QFrame()
            card.setObjectName("ToolResult")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 6, 10, 6)
            title = QLabel(("✓ " if ok else "✗ ") + _escape(step.get("name") or ""))
            title.setObjectName("ToolTitle")
            title.setStyleSheet("color:#111111;" if ok else "color:#8a8a84;")
            detail = QLabel(summary)
            detail.setObjectName("ToolDetail")
            detail.setTextFormat(Qt.PlainText)
            detail.setWordWrap(True)
            detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
            card_layout.addWidget(title)
            card_layout.addWidget(detail)
            layout.addWidget(card)
        elif kind == "assistant":
            text = _escape(str(step.get("text") or "")).replace("\n", "<br>")
            if text:
                label = QLabel(f'<span style="color:#8a8a84;">Agent：</span>{text}')
                label.setObjectName("ToolDetail")
                label.setWordWrap(True)
                layout.addWidget(label)

    def _avatar(self, text: str, role: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName(role)
        label.setAlignment(Qt.AlignCenter)
        label.setFixedSize(28, 28)
        return label

    def note_from_last(self) -> None:
        if not self._active_sid:
            return
        messages = self.data.get_messages(self._active_sid)
        assistant = next((m for m in reversed(messages) if m["role"] == "assistant"), None)
        session = self.data.get_session(self._active_sid) or {}
        if assistant and assistant["content"].strip():
            title = session.get("question") or "学习笔记"
            self.note_requested.emit(elide(title, 40), assistant["content"])
        else:
            self.status_label.setText("还没有可保存的回答")

    def set_video_context(self, context_text: str) -> None:
        text = " ".join((context_text or "").split())
        if not text:
            self.context_label.setText("")
            self.context_label.setVisible(False)
            self.context_label.setToolTip("")
            return
        self.context_label.setText(elide(text, 64))
        self.context_label.setToolTip(text)
        self.context_label.setVisible(True)

    def _delete_current(self) -> None:
        if not self._active_sid:
            return
        answer = QMessageBox.question(
            self,
            "删除对话",
            "确定删除这条对话吗？截图文件也会一并删除。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self.delete_requested.emit(self._active_sid)

    def on_session_deleted(self, sid: str) -> None:
        if sid == self._active_sid:
            self.show_empty()
        self.refresh_history()

    def _scroll_bottom(self) -> None:
        QTimer.singleShot(0, self._do_scroll_bottom)

    def _do_scroll_bottom(self) -> None:
        bar = self.chat_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())


def _parse_steps(meta: str | None) -> list[dict]:
    if not meta:
        return []
    try:
        data = json.loads(meta)
        steps = data.get("steps") or []
        return [step for step in steps if isinstance(step, dict)]
    except (json.JSONDecodeError, TypeError):
        return []


def _escape(text: str) -> str:
    import html

    return html.escape(text or "")
