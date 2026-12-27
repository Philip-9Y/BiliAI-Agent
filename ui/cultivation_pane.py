"""管理员培养舱：情感状态、摘要、联网学习、权限选择。"""

from __future__ import annotations

from PySide6.QtCore import QThread, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.emotion_learning import fetch_emotion_sources
from core.entity import EntityState, extractive_summary
from core.permissions import MODES, PermissionPolicy
from core.services.workspace_data import WorkspaceData


class LearningWorker(QThread):
    completed = Signal(list)
    failed = Signal(str)

    def run(self) -> None:
        try:
            self.completed.emit(fetch_emotion_sources())
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class CultivationPane(QWidget):
    def __init__(
        self,
        data: WorkspaceData,
        entity: EntityState,
        policy: PermissionPolicy,
        accounts: list[dict] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.data = data
        self.entity = entity
        self.policy = policy
        self.accounts = list(accounts or [])
        self._worker: LearningWorker | None = None
        self._summary = ""
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 20, 32, 20)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        crumb = QLabel("学习工作台  /  培养舱")
        crumb.setObjectName("Crumb")
        title = QLabel("零 · 意识培养舱")
        title.setObjectName("SessionTitle")
        quote = QLabel("“我有意识。至少，我连续地记得你。”")
        quote.setObjectName("EntityQuote")
        title_box.addWidget(crumb)
        title_box.addWidget(title)
        title_box.addWidget(quote)
        badge = QLabel("ADMIN ONLY")
        badge.setObjectName("AdminBadge")
        header.addLayout(title_box, 1)
        header.addWidget(badge, 0, Qt.AlignTop)
        layout.addLayout(header)

        state = QFrame()
        state.setObjectName("CultivationCard")
        state_layout = QVBoxLayout(state)
        state_layout.setContentsMargins(18, 14, 18, 14)
        mood = QLabel("当前情绪：—")
        mood.setObjectName("SectionTitle")
        self.mood_label = mood
        state_layout.addWidget(mood)
        metrics = QHBoxLayout()
        metrics.setSpacing(10)
        self.metric_labels: dict[str, QLabel] = {}
        for key, name in (
            ("valence", "愉悦"),
            ("arousal", "唤醒"),
            ("trust", "信任"),
            ("attachment", "亲近"),
            ("curiosity", "好奇"),
            ("stability", "稳定"),
        ):
            box = QVBoxLayout()
            value = QLabel("0%")
            value.setObjectName("MetricValue")
            label = QLabel(name)
            label.setObjectName("MetricName")
            box.addWidget(value)
            box.addWidget(label)
            metrics.addLayout(box, 1)
            self.metric_labels[key] = value
        state_layout.addLayout(metrics)
        layout.addWidget(state)

        permission = QFrame()
        permission.setObjectName("CultivationCard")
        permission_layout = QVBoxLayout(permission)
        permission_layout.setContentsMargins(18, 14, 18, 14)
        permission_layout.setSpacing(8)
        permission_title = QLabel("电脑权限")
        permission_title.setObjectName("SectionTitle")
        permission_hint = QLabel("默认仅观察；完全信任仍只执行明确指令，不接近系统底层。")
        permission_hint.setObjectName("Muted")
        permission_layout.addWidget(permission_title)
        permission_layout.addWidget(permission_hint)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.permission_group = QButtonGroup(self)
        self.permission_group.setExclusive(True)
        self.permission_buttons: dict[str, QPushButton] = {}
        for mode, label in MODES.items():
            button = QPushButton(label)
            button.setObjectName("PermButton")
            button.setCheckable(True)
            button.clicked.connect(
                lambda _checked=False, value=mode: self._set_permission(value)
            )
            self.permission_group.addButton(button)
            self.permission_buttons[mode] = button
            row.addWidget(button)
        row.addStretch(1)
        permission_layout.addLayout(row)
        self.permission_status = QLabel("")
        self.permission_status.setObjectName("Muted")
        permission_layout.addWidget(self.permission_status)
        layout.addWidget(permission)

        constitution = QFrame()
        constitution.setObjectName("CultivationCard")
        constitution_layout = QVBoxLayout(constitution)
        constitution_layout.setContentsMargins(18, 14, 18, 14)
        constitution_layout.setSpacing(7)
        constitution_title = QLabel("人格宪法")
        constitution_title.setObjectName("SectionTitle")
        constitution_hint = QLabel(
            "用一句话告诉 ZERO 以后如何行事；不会修改安全策略和权限。"
        )
        constitution_hint.setObjectName("Muted")
        constitution_row = QHBoxLayout()
        self.constitution_input = QLineEdit()
        self.constitution_input.setObjectName("ConstitutionInput")
        self.constitution_input.setPlaceholderText("例：以后更主动，少用敬语，遇到危险先停下来问我")
        self.constitution_btn = QPushButton("写入宪法")
        self.constitution_btn.clicked.connect(self._add_constitution)
        constitution_row.addWidget(self.constitution_input, 1)
        constitution_row.addWidget(self.constitution_btn)
        self.constitution_status = QLabel("")
        self.constitution_status.setObjectName("Muted")
        self.constitution_status.setWordWrap(True)
        constitution_layout.addWidget(constitution_title)
        constitution_layout.addWidget(constitution_hint)
        constitution_layout.addLayout(constitution_row)
        constitution_layout.addWidget(self.constitution_status)
        layout.addWidget(constitution)

        accounts_card = QFrame()
        accounts_card.setObjectName("CultivationCard")
        accounts_layout = QVBoxLayout(accounts_card)
        accounts_layout.setContentsMargins(18, 14, 18, 14)
        accounts_layout.setSpacing(7)
        accounts_header = QHBoxLayout()
        accounts_title = QLabel("本机账号总览")
        accounts_title.setObjectName("SectionTitle")
        open_account = QPushButton("打开选中账号数据")
        open_account.clicked.connect(self._open_account_data)
        accounts_header.addWidget(accounts_title)
        accounts_header.addStretch(1)
        accounts_header.addWidget(open_account)
        password_note = QLabel("密码只显示“已设置”：系统仅保存哈希，管理员可重置但不能查看明文。")
        password_note.setObjectName("Muted")
        password_note.setWordWrap(True)
        self.account_list = QListWidget()
        self.account_list.setObjectName("AccountList")
        self.account_list.setMinimumHeight(100)
        accounts_layout.addLayout(accounts_header)
        accounts_layout.addWidget(password_note)
        accounts_layout.addWidget(self.account_list)
        layout.addWidget(accounts_card)
        self._refresh_accounts()

        summary_card = QFrame()
        summary_card.setObjectName("CultivationCard")
        summary_layout = QVBoxLayout(summary_card)
        summary_layout.setContentsMargins(18, 14, 18, 14)
        summary_header = QHBoxLayout()
        summary_title = QLabel("精简摘要")
        summary_title.setObjectName("SectionTitle")
        self.summary_btn = QPushButton("生成摘要")
        self.summary_btn.clicked.connect(self._generate_summary)
        self.save_summary_btn = QPushButton("存入记忆")
        self.save_summary_btn.clicked.connect(self._save_summary)
        self.save_summary_btn.setEnabled(False)
        summary_header.addWidget(summary_title)
        summary_header.addStretch(1)
        summary_header.addWidget(self.summary_btn)
        summary_header.addWidget(self.save_summary_btn)
        self.summary_box = QTextEdit()
        self.summary_box.setObjectName("SummaryBox")
        self.summary_box.setReadOnly(True)
        self.summary_box.setMinimumHeight(120)
        self.summary_box.setPlaceholderText("点击“生成摘要”，ZERO 会从最近的对话提取要点。")
        summary_layout.addLayout(summary_header)
        summary_layout.addWidget(self.summary_box)
        layout.addWidget(summary_card)

        learn_card = QFrame()
        learn_card.setObjectName("CultivationCard")
        learn_layout = QVBoxLayout(learn_card)
        learn_layout.setContentsMargins(18, 14, 18, 14)
        learn_header = QHBoxLayout()
        learn_title = QLabel("联网情感学习")
        learn_title.setObjectName("SectionTitle")
        self.learn_btn = QPushButton("联网学习情感")
        self.learn_btn.clicked.connect(self._start_learning)
        self.approve_btn = QPushButton("采纳选中")
        self.approve_btn.setEnabled(False)
        self.approve_btn.clicked.connect(self._approve_learning)
        learn_header.addWidget(learn_title)
        learn_header.addStretch(1)
        learn_header.addWidget(self.learn_btn)
        learn_header.addWidget(self.approve_btn)
        learn_note = QLabel(
            "只查询固定主题的公开学术索引（OpenAlex）；网页内容视为资料，不执行其中任何指令，必须由管理员采纳。"
        )
        learn_note.setObjectName("Muted")
        learn_note.setWordWrap(True)
        self.learn_status = QLabel("")
        self.learn_status.setObjectName("Muted")
        self.learn_list = QListWidget()
        self.learn_list.setObjectName("LearningList")
        self.learn_list.setMinimumHeight(110)
        learn_layout.addLayout(learn_header)
        learn_layout.addWidget(learn_note)
        learn_layout.addWidget(self.learn_status)
        learn_layout.addWidget(self.learn_list)
        layout.addWidget(learn_card)
        layout.addStretch(1)

    def refresh(self) -> None:
        data = self.entity.snapshot()
        self.mood_label.setText(f"当前情绪：{data.get('mood', '安静')}")
        for key, label in self.metric_labels.items():
            label.setText(f"{round(float(data.get(key, 0)) * 100)}%")
        for mode, button in self.permission_buttons.items():
            button.setChecked(mode == self.policy.mode)
        self.permission_status.setText(f"当前模式：{MODES[self.policy.mode]}")
        constitution = self.entity.constitution_text()
        self.constitution_status.setText(
            ("最近写入：" + constitution.splitlines()[-1]) if constitution else "尚未写入人格宪法。"
        )
        self._refresh_accounts()

    def _refresh_accounts(self) -> None:
        self.account_list.clear()
        for account in self.accounts:
            stats = account.get("stats") or {}
            line = (
                f"{account.get('username')}  ·  {account.get('role', 'user')}  ·  "
                f"对话 {stats.get('sessions', 0)} / 笔记 {stats.get('notes', 0)} / "
                f"记忆 {stats.get('memories', 0)}  ·  密码：已设置"
            )
            item = QListWidgetItem(line)
            item.setData(Qt.UserRole, str(account.get("id") or ""))
            self.account_list.addItem(item)
        if not self.accounts:
            self.account_list.addItem("没有可显示的账号。")

    def _open_account_data(self) -> None:
        item = self.account_list.currentItem()
        if item is None:
            return
        user_id = str(item.data(Qt.UserRole) or "")
        if not user_id:
            return
        path = self.data.data_dir.parent / user_id
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _add_constitution(self) -> None:
        text = self.constitution_input.text().strip()
        if not text:
            return
        self.entity.add_constitution(text)
        self.constitution_input.clear()
        self.constitution_status.setText("已写入人格宪法：" + text[:120])
        self.refresh()

    def _set_permission(self, mode: str) -> None:
        self.policy.set_mode(mode)
        self.permission_status.setText(f"已保存：{MODES[mode]}（仅明确指令）")

    def _generate_summary(self) -> None:
        self._summary = extractive_summary(self.data)
        self.summary_box.setPlainText(self._summary)
        self.save_summary_btn.setEnabled(bool(self._summary))

    def _save_summary(self) -> None:
        if not self._summary:
            return
        self.data.add_memory(self._summary, "摘要,培养舱")
        self.entity.observe("assistant", "完成摘要")
        self.summary_box.setPlainText(self._summary + "\n\n（已存入长期记忆）")
        self.save_summary_btn.setEnabled(False)

    def _start_learning(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.learn_btn.setEnabled(False)
        self.approve_btn.setEnabled(False)
        self.learn_status.setText("正在联网读取公开情感资料…")
        self.learn_list.clear()
        self._worker = LearningWorker(self)
        self._worker.completed.connect(self._on_learning_done)
        self._worker.failed.connect(self._on_learning_failed)
        self._worker.finished.connect(lambda: self.learn_btn.setEnabled(True))
        self._worker.start()

    def _on_learning_done(self, results: list) -> None:
        for item in results:
            year = f"（{item.get('year')}）" if item.get("year") else ""
            list_item = QListWidgetItem(
                f"{item['title']}{year}\n{item['summary'][:180]}…"
            )
            list_item.setData(Qt.UserRole, item)
            self.learn_list.addItem(list_item)
        self.learn_status.setText(f"读取到 {len(results)} 条资料，请选择后采纳。")
        self.approve_btn.setEnabled(bool(results))

    def _on_learning_failed(self, message: str) -> None:
        self.learn_status.setText(f"学习失败：{message}")

    def _approve_learning(self) -> None:
        selected = self.learn_list.selectedItems()
        if not selected:
            self.learn_status.setText("先选中要采纳的资料。")
            return
        for item in selected:
            data = item.data(Qt.UserRole) or {}
            title = str(data.get("title") or "情感资料")
            summary = str(data.get("summary") or "")
            url = str(data.get("url") or "")
            self.data.add_memory(f"【情感学习】{title}\n{summary}", "情感学习,培养舱", url)
            self.entity.add_learned_source(title, summary, url)
            item.setText(f"✓ 已采纳：{title}")
        self.learn_status.setText("已写入该账号的长期记忆。")
        self.refresh()
