"""主窗口（DSH 风格）：左侧会话列表，右侧对话 / 笔记 / 记忆。

对话即 Agent：文字消息和截图提问都进入同一个对话，工具调用以卡片形式内联展示。
"""

from __future__ import annotations

import json

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizeGrip,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.config import Config
from core.entity import EntityState
from core.local_llm import OllamaClient
from core.permissions import PermissionPolicy
from core.services.workspace_data import WorkspaceData
from core.store import Store
from ui.answer_render import render_answer, split_markdown
from ui.cultivation_pane import CultivationPane
from ui.memory_pane import MemoryPane
from ui.nav_icons import nav_icon
from ui.notes_pane import NotesPane
from ui.pet_art import render_pet
from ui.profile_pane import ProfilePane
from ui.theme import make_icon
from ui.utils import elide, format_time


class _TitleBar(QFrame):
    """无边框窗口的自定义浅色标题栏。"""

    def __init__(self, window: QWidget) -> None:
        super().__init__(window)
        self._window = window
        self.setObjectName("TitleBar")
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(6)

        icon = QLabel()
        icon.setPixmap(make_icon().pixmap(18, 18))
        icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        title = QLabel("BiliAI Agent · 零")
        title.setObjectName("TitleBarTitle")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(icon)
        layout.addWidget(title)
        layout.addSpacing(6)
        self.sidebar_btn = QPushButton("☰")
        self.sidebar_btn.setObjectName("TitleButton")
        self.sidebar_btn.setFixedSize(34, 26)
        self.sidebar_btn.setToolTip("收起/展开会话列表（Ctrl+B）")
        self.sidebar_btn.setFocusPolicy(Qt.NoFocus)
        self.sidebar_btn.clicked.connect(window.toggle_sidebar)
        layout.addWidget(self.sidebar_btn)
        layout.addStretch(1)

        self.min_btn = QPushButton("—")
        self.max_btn = QPushButton("□")
        self.close_btn = QPushButton("×")
        for button in (self.min_btn, self.max_btn, self.close_btn):
            button.setObjectName("TitleButton")
            button.setFixedSize(34, 26)
            button.setFocusPolicy(Qt.NoFocus)
            layout.addWidget(button)
        self.close_btn.setObjectName("TitleCloseButton")
        self.min_btn.clicked.connect(window.showMinimized)
        self.max_btn.clicked.connect(self._toggle_max)
        self.close_btn.clicked.connect(window.close)

    def _toggle_max(self) -> None:
        if self._window.isMaximized():
            self._window.showNormal()
            self.max_btn.setText("□")
        else:
            self._window.showMaximized()
            self.max_btn.setText("❐")

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None:
                handle.startSystemMove()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._toggle_max()
            return
        super().mouseDoubleClickEvent(event)


class _Composer(QTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and (
            event.modifiers() & Qt.ControlModifier
        ):
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class MainWindow(QWidget):
    capture_requested = Signal()
    settings_requested = Signal()
    plugins_requested = Signal()
    message_sent = Signal(str, str)
    delete_requested = Signal(str)
    stop_requested = Signal(str)
    note_requested = Signal(str, str)
    consolidate_requested = Signal()
    memory_toggle_requested = Signal(str, bool)
    memory_delete_requested = Signal(str)
    memory_update_requested = Signal(str, str, str)
    switch_account_requested = Signal()
    create_account_requested = Signal()
    hidden_to_tray = Signal()

    def __init__(
        self,
        store: Store,
        config: Config,
        parent=None,
        entity_state: EntityState | None = None,
        permission_policy: PermissionPolicy | None = None,
        is_admin: bool = False,
        accounts: list[dict] | None = None,
    ) -> None:
        super().__init__(parent)
        self.data = WorkspaceData(store)
        self.config = config
        self.entity_state = entity_state or EntityState(store.data_dir)
        self.permission_policy = permission_policy or PermissionPolicy(store.data_dir)
        self.is_admin = bool(is_admin)
        self.accounts = list(accounts or [])
        self._active_sid = ""
        self._running_sid = ""
        self._live_bubble: dict | None = None
        self._live_stream_text = ""
        self._render_generation = 0
        self._session_messages: list[dict] = []
        self._session_render_limit = 60
        self._sidebar_anim: QPropertyAnimation | None = None
        self._sidebar_collapsed = False
        self._stream_timer = QTimer(self)
        self._stream_timer.setSingleShot(True)
        self._stream_timer.setInterval(33)
        self._stream_timer.timeout.connect(self._paint_stream)

        self.setWindowTitle("BiliAI Agent · 零")
        self.setWindowIcon(make_icon())
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.resize(1240, 820)
        self.setMinimumSize(1040, 700)

        self._build_ui()
        self._size_grip = QSizeGrip(self)
        self._size_grip.setFixedSize(16, 16)
        self._size_grip.raise_()
        self.refresh_history()
        self.refresh_memories()
        self.notes_pane.refresh()
        self.show_empty()
        self.refresh_model_label()
        self._sync_nav(0)
        self._back_shortcut = QShortcut(QKeySequence("Esc"), self)
        self._back_shortcut.activated.connect(self._back_to_chat)
        self._sidebar_shortcut = QShortcut(QKeySequence("Ctrl+B"), self)
        self._sidebar_shortcut.activated.connect(self.toggle_sidebar)

    # ------------------------------------------------------------------ UI
    def _build_ui(self) -> None:
        self.setObjectName("Root")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(_TitleBar(self))
        body = QWidget()
        layout = QHBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_nav_rail())
        layout.addWidget(self._build_sidebar())
        layout.addWidget(self._build_main(), 1)
        outer.addWidget(body, 1)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "_size_grip"):
            self._size_grip.move(self.width() - 18, self.height() - 18)
            self._size_grip.raise_()

    def _build_nav_rail(self) -> QWidget:
        rail = QFrame()
        rail.setObjectName("NavRail")
        rail.setFixedWidth(76)
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(8, 14, 8, 12)
        layout.setSpacing(6)

        logo = QLabel()
        logo.setPixmap(make_icon().pixmap(40, 40))
        logo.setAlignment(Qt.AlignCenter)
        logo.setToolTip("BiliAI Agent")
        layout.addWidget(logo)
        layout.addSpacing(8)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        pages = [
            (0, "对话", "chat"),
            (1, "笔记", "notes"),
            (2, "记忆", "memory"),
            (3, "我的", "profile"),
        ]
        if self.is_admin:
            pages.append((4, "培养", "cultivation"))
        for index, label, icon_name in pages:
            button = QToolButton()
            button.setObjectName("RailButton")
            button.setText(label)
            button.setIcon(nav_icon(icon_name, "#6f6f69"))
            button.setIconSize(QSize(20, 20))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(
                {
                    "对话": "对话工作台",
                    "笔记": "笔记库",
                    "记忆": "长期记忆",
                    "我的": "个人主页",
                    "培养": "管理员培养舱",
                }[label]
            )
            button.toggled.connect(
                lambda checked, b=button, n=icon_name: b.setIcon(
                    nav_icon(n, "#ffffff" if checked else "#6f6f69")
                )
            )
            button.clicked.connect(
                lambda _checked=False, page=index: self._switch_page(page)
            )
            self.nav_group.addButton(button, index)
            layout.addWidget(button)
        self.nav_group.button(0).setChecked(True)

        layout.addStretch(1)
        for label, icon_name, handler, tip in (
            ("插件", "plugins", self.plugins_requested.emit, "插件管理"),
            ("设置", "settings", self.settings_requested.emit, "打开设置"),
        ):
            button = QToolButton()
            button.setObjectName("RailAction")
            button.setText(label)
            button.setIcon(nav_icon(icon_name, "#6f6f69"))
            button.setIconSize(QSize(18, 18))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip(tip)
            button.clicked.connect(handler)
            layout.addWidget(button)
        return rail

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setMinimumWidth(276)
        side.setMaximumWidth(276)
        side.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self.sidebar = side
        layout = QVBoxLayout(side)
        layout.setContentsMargins(14, 16, 14, 12)
        layout.setSpacing(9)

        top = QWidget()
        top.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(9)

        header = QVBoxLayout()
        header.setSpacing(1)
        title = QLabel("BiliAI Agent")
        title.setObjectName("AppTitle")
        subtitle = QLabel("零 · B站学习实体 / 在线")
        subtitle.setObjectName("AppSubtitle")
        self.subtitle_label = subtitle
        header.addWidget(title)
        header.addWidget(subtitle)
        top_layout.addLayout(header)

        new_chat = QPushButton("＋ 新对话")
        new_chat.setObjectName("Primary")
        new_chat.setMinimumHeight(38)
        new_chat.clicked.connect(self.new_chat)
        top_layout.addWidget(new_chat)

        self.search = QLineEdit()
        self.search.setObjectName("Search")
        self.search.setPlaceholderText("搜索对话记录…")
        self.search.setClearButtonEnabled(True)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(120)
        self._search_timer.timeout.connect(self.refresh_history)
        self.search.textChanged.connect(lambda _: self._search_timer.start())
        top_layout.addWidget(self.search)

        section = QLabel("最近对话")
        section.setObjectName("SidebarSection")
        top_layout.addWidget(section)

        self.history_empty = QLabel("还没有对话\n直接输入，或截图提问")
        self.history_empty.setObjectName("HistoryEmpty")
        self.history_empty.setAlignment(Qt.AlignCenter)
        top_layout.addWidget(self.history_empty, 0, Qt.AlignTop)
        layout.addWidget(top, 0, Qt.AlignTop)

        self.history = QListWidget()
        self.history.setObjectName("HistoryList")
        self.history.setSelectionMode(QListWidget.SingleSelection)
        self.history.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.history.setUniformItemSizes(True)
        self.history.setSpacing(2)
        self.history.itemClicked.connect(self._on_history_clicked)
        layout.addWidget(self.history, 1)
        return side

    def _build_main(self) -> QWidget:
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_chat_page())
        self.notes_pane = NotesPane(self.data, self.config)
        self.notes_pane.back_requested.connect(self._back_to_chat)
        notes_page = QWidget()
        notes_layout = QVBoxLayout(notes_page)
        notes_layout.setContentsMargins(0, 0, 0, 0)
        notes_layout.addWidget(self.notes_pane)
        self.stack.addWidget(notes_page)
        self.memory_pane = MemoryPane()
        memory_page = QWidget()
        memory_layout = QVBoxLayout(memory_page)
        memory_layout.setContentsMargins(26, 16, 26, 20)
        memory_header = QHBoxLayout()
        memory_back = QPushButton("← 对话")
        memory_back.setObjectName("Ghost")
        memory_back.clicked.connect(self._back_to_chat)
        memory_header.addWidget(memory_back)
        memory_header.addStretch(1)
        memory_layout.addLayout(memory_header)
        memory_layout.addWidget(self.memory_pane)
        self.stack.addWidget(memory_page)
        self.memory_pane.consolidate_requested.connect(self.consolidate_requested.emit)
        self.memory_pane.toggle_requested.connect(self.memory_toggle_requested.emit)
        self.memory_pane.delete_requested.connect(self.memory_delete_requested.emit)
        self.memory_pane.update_requested.connect(self.memory_update_requested.emit)
        self.profile_pane = ProfilePane(self.data)
        self.profile_pane.switch_requested.connect(self.switch_account_requested.emit)
        self.profile_pane.create_requested.connect(self.create_account_requested.emit)
        self.stack.addWidget(self.profile_pane)
        if self.is_admin:
            self.cultivation_pane = CultivationPane(
                self.data, self.entity_state, self.permission_policy, self.accounts
            )
            cultivation_scroll = QScrollArea()
            cultivation_scroll.setWidgetResizable(True)
            cultivation_scroll.setFrameShape(QFrame.NoFrame)
            cultivation_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            cultivation_scroll.setWidget(self.cultivation_pane)
            self.stack.addWidget(cultivation_scroll)
        return self.stack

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
        stage.setObjectName("EntityStage")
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

    # ------------------------------------------------------------------ 会话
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
        self.entity_state.observe("user", text)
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

    # ------------------------------------------------------------------ Agent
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
            self.entity_state.observe("assistant", text)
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

    # ------------------------------------------------------------------ 气泡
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

    # ------------------------------------------------------------------ 笔记/记忆
    def refresh_notes(self, select: str | None = None) -> None:
        self.notes_pane.refresh(select)

    def set_account(self, user: dict, account_count: int = 1) -> None:
        username = str(user.get("username") or "本机账号")
        self.subtitle_label.setText(f"零 · {username} / 在线")
        self.profile_pane.set_account(user, account_count)

    def set_account_name(self, username: str) -> None:
        self.set_account({"username": username}, 1)

    def _sync_nav(self, index: int) -> None:
        button = self.nav_group.button(index) if hasattr(self, "nav_group") else None
        if button is not None:
            button.setChecked(True)

    def toggle_sidebar(self) -> None:
        """收起/展开会话列表；只动画宽度，不重建内容。"""
        if not hasattr(self, "sidebar"):
            return
        if self._sidebar_anim is not None:
            self._sidebar_anim.stop()
        if self._sidebar_collapsed:
            self.sidebar.show()
            self.sidebar.setMinimumWidth(0)
            self.sidebar.setMaximumWidth(0)
            start, end = 0, 276
        else:
            self.sidebar.setMinimumWidth(0)
            start, end = self.sidebar.width(), 0
        anim = QPropertyAnimation(self.sidebar, b"maximumWidth", self)
        anim.setDuration(180)
        anim.setStartValue(max(0, start))
        anim.setEndValue(end)
        anim.setEasingCurve(QEasingCurve.OutCubic)

        def finished() -> None:
            self._sidebar_collapsed = end == 0
            if end == 0:
                self.sidebar.hide()
                self.sidebar.setMaximumWidth(0)
            else:
                self.sidebar.setMinimumWidth(276)
                self.sidebar.setMaximumWidth(276)
            self._sidebar_anim = None

        anim.finished.connect(finished)
        self._sidebar_anim = anim
        anim.start()

    def _switch_page(self, index: int) -> None:
        """切换页面：即时切换，避免整页透明动画带来的卡顿。"""
        if not hasattr(self, "stack"):
            return
        if self.stack.currentIndex() != index:
            self.stack.setCurrentIndex(index)
        self._sync_nav(index)
        if index == 3 and hasattr(self, "profile_pane"):
            self.profile_pane.refresh()
        if index == 4 and hasattr(self, "cultivation_pane"):
            self.cultivation_pane.refresh()

    def show_notes(self, select: str | None = None) -> None:
        self._switch_page(1)
        self.notes_pane.refresh(select)

    def show_memory(self) -> None:
        self._switch_page(2)
        self.refresh_memories()

    def show_profile(self) -> None:
        self._switch_page(3)
        self.profile_pane.refresh()

    def show_cultivation(self) -> None:
        if self.is_admin:
            self._switch_page(4)
            self.cultivation_pane.refresh()

    def show_chat(self) -> None:
        self._switch_page(0)
        self.composer.setFocus()

    def _back_to_chat(self) -> None:
        self._switch_page(0)
        self.composer.setFocus()

    def refresh_memories(self) -> None:
        self.memory_pane.refresh(self.data)

    def set_memory_status(self, text: str) -> None:
        self.memory_pane.set_status(text)

    def set_memory_busy(self, busy: bool, text: str = "") -> None:
        self.memory_pane.set_busy(busy, text)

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

    # ------------------------------------------------------------------ 其他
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

    def show_and_raise(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _scroll_bottom(self) -> None:
        QTimer.singleShot(0, self._do_scroll_bottom)

    def _do_scroll_bottom(self) -> None:
        bar = self.chat_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def closeEvent(self, event) -> None:  # noqa: N802
        event.ignore()
        self.hide()
        self.hidden_to_tray.emit()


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
