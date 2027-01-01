"""主窗口（DSH 风格）：左侧会话列表，右侧对话 / 笔记 / 记忆。

对话即 Agent：文字消息和截图提问都进入同一个对话，工具调用以卡片形式内联展示。
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSizeGrip,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.config import Config
from core.services.workspace_data import WorkspaceData
from core.store import Store
from ui.chat_page import ChatPageMixin
from ui.memory_pane import MemoryPane
from ui.nav_icons import nav_icon
from ui.notes_pane import NotesPane
from ui.profile_pane import ProfilePane
from ui.shell_widgets import _TitleBar
from ui.theme import make_icon
from ui.voice_pane import VoicePane
from voice.config import VoiceConfig
from voice.service import VoiceService


class MainWindow(ChatPageMixin, QWidget):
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
        voice_service: VoiceService | None = None,
    ) -> None:
        super().__init__(parent)
        self.data = WorkspaceData(store)
        self.config = config
        self.voice_service = voice_service or VoiceService(
            VoiceConfig.load(store.data_dir / "voice")
        )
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
            (4, "语音", "voice"),
        ]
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
                    "语音": "语音控制",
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
        self.voice_pane = VoicePane(self.voice_service)
        self.stack.addWidget(self.voice_pane)
        return self.stack





    # ------------------------------------------------------------------ 会话

















    # ------------------------------------------------------------------ Agent







    # ------------------------------------------------------------------ 气泡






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
        if index == 4 and hasattr(self, "voice_pane"):
            self.voice_pane.refresh()

    def show_notes(self, select: str | None = None) -> None:
        self._switch_page(1)
        self.notes_pane.refresh(select)

    def show_memory(self) -> None:
        self._switch_page(2)
        self.refresh_memories()

    def show_profile(self) -> None:
        self._switch_page(3)
        self.profile_pane.refresh()

    def show_voice(self) -> None:
        self._switch_page(4)
        self.voice_pane.refresh()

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


    # ------------------------------------------------------------------ 其他



    def show_and_raise(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()



    def closeEvent(self, event) -> None:  # noqa: N802
        event.ignore()
        self.hide()
        self.hidden_to_tray.emit()
