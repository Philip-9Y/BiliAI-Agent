"""主窗口外壳控件：自定义标题栏与对话输入框。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QWidget,
)

from ui.theme import make_icon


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
        title = QLabel("BiliAI Agent")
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
