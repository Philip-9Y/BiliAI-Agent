"""个人主页：当前账号、数据统计、切换/创建账号。"""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.services.workspace_data import WorkspaceData
from ui.pet_art import render_pet
from ui.utils import format_time


class ProfilePane(QWidget):
    switch_requested = Signal()
    create_requested = Signal()

    def __init__(self, data: WorkspaceData, parent=None) -> None:
        super().__init__(parent)
        self.data = data
        self.user: dict = {}
        self.account_count = 1
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 20, 32, 20)
        layout.setSpacing(14)

        crumb = QLabel("学习工作台  /  个人主页")
        crumb.setObjectName("Crumb")
        title = QLabel("个人主页")
        title.setObjectName("SessionTitle")
        subtitle = QLabel("管理本机账号与学习数据")
        subtitle.setObjectName("Muted")
        layout.addWidget(crumb)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        hero = QFrame()
        hero.setObjectName("ProfileHero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_layout.setSpacing(18)
        avatar = QLabel()
        avatar.setPixmap(render_pet(96))
        avatar.setFixedSize(104, 104)
        avatar.setAlignment(Qt.AlignCenter)
        avatar.setObjectName("ProfileAvatar")
        text_box = QVBoxLayout()
        text_box.setSpacing(4)
        self.name_label = QLabel("本机账号")
        self.name_label.setObjectName("ProfileName")
        self.meta_label = QLabel("")
        self.meta_label.setObjectName("ProfileMeta")
        self.count_label = QLabel("")
        self.count_label.setObjectName("ProfileMeta")
        text_box.addWidget(self.name_label)
        text_box.addWidget(self.meta_label)
        text_box.addWidget(self.count_label)
        text_box.addStretch(1)
        hero_layout.addWidget(avatar)
        hero_layout.addLayout(text_box, 1)
        layout.addWidget(hero)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.stat_values: dict[str, QLabel] = {}
        for key, label in (
            ("sessions", "对话"),
            ("notes", "笔记"),
            ("memories", "记忆"),
        ):
            card = QFrame()
            card.setObjectName("StatCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 12, 16, 12)
            card_layout.setSpacing(2)
            value = QLabel("0")
            value.setObjectName("StatNumber")
            caption = QLabel(label)
            caption.setObjectName("StatLabel")
            card_layout.addWidget(value)
            card_layout.addWidget(caption)
            self.stat_values[key] = value
            stats.addWidget(card, 1)
        layout.addLayout(stats)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        switch = QPushButton("切换账号")
        switch.setObjectName("Primary")
        switch.setMinimumHeight(38)
        switch.clicked.connect(self.switch_requested)
        create = QPushButton("创建新账号")
        create.setMinimumHeight(38)
        create.clicked.connect(self.create_requested)
        actions.addWidget(switch)
        actions.addWidget(create)
        actions.addStretch(1)
        layout.addLayout(actions)

        info = QFrame()
        info.setObjectName("ProfileInfo")
        info_layout = QVBoxLayout(info)
        info_layout.setContentsMargins(16, 12, 16, 12)
        info_layout.setSpacing(5)
        info_title = QLabel("账号数据")
        info_title.setObjectName("SectionTitle")
        self.path_label = QLabel("")
        self.path_label.setObjectName("DataPath")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        hint = QLabel("切换账号会重启应用；每个账号的对话、笔记、记忆和截图独立保存。")
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        open_btn = QPushButton("打开数据目录")
        open_btn.setObjectName("Ghost")
        open_btn.clicked.connect(self._open_data)
        info_layout.addWidget(info_title)
        info_layout.addWidget(self.path_label)
        info_layout.addWidget(hint)
        info_layout.addWidget(open_btn, 0, Qt.AlignLeft)
        layout.addWidget(info)
        layout.addStretch(1)

    def set_account(self, user: dict, account_count: int = 1) -> None:
        self.user = user or {}
        self.account_count = account_count
        self.name_label.setText(str(self.user.get("username") or "本机账号"))
        created = str(self.user.get("created_at") or "")
        self.meta_label.setText(
            f"本机账号 · 创建于 {format_time(created)}" if created else "本机账号"
        )
        self.count_label.setText(f"本机共 {account_count} 个账号 · 数据相互独立")
        self.path_label.setText(str(self.data.data_dir))
        self.refresh()

    def refresh(self) -> None:
        try:
            counts = {
                "sessions": len(self.data.list_sessions("")),
                "notes": len(self.data.list_notes("")),
                "memories": len(self.data.list_memories("")),
            }
        except Exception:
            counts = {"sessions": 0, "notes": 0, "memories": 0}
        for key, value in counts.items():
            self.stat_values[key].setText(str(value))

    def _open_data(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data.data_dir)))
