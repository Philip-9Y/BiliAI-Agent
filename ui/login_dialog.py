"""登录 / 注册界面：本机账号，密码只保存哈希。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.auth import AuthError, AuthService
from ui.pet_art import render_pet


class LoginDialog(QDialog):
    def __init__(self, auth: AuthService, parent=None, start_register: bool = False) -> None:
        super().__init__(parent)
        self.auth = auth
        self.user: dict | None = None
        self.start_register = start_register
        self.setWindowTitle("BiliAI Agent · 登录")
        self.setObjectName("LoginDialog")
        self.setFixedSize(460, 650)
        self.setModal(True)
        self._build_ui()
        self._start_mode()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(0)

        card = QFrame()
        card.setObjectName("LoginCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(34, 26, 34, 26)
        layout.setSpacing(8)

        logo = QLabel()
        logo.setPixmap(render_pet(112))
        logo.setAlignment(Qt.AlignCenter)
        title = QLabel("BiliAI Agent")
        title.setObjectName("LoginTitle")
        title.setAlignment(Qt.AlignCenter)
        subtitle = QLabel("进入你的学习实体")
        subtitle.setObjectName("LoginSubtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(logo)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(12)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._login_page())
        self.stack.addWidget(self._register_page())
        layout.addWidget(self.stack)
        root.addWidget(card, 1)

    def _field(self, placeholder: str, password: bool = False) -> QLineEdit:
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        field.setMinimumHeight(40)
        if password:
            field.setEchoMode(QLineEdit.Password)
        return field

    def _login_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.login_name = self._field("用户名")
        self.login_password = self._field("密码", password=True)
        self.login_error = QLabel("")
        self.login_error.setObjectName("LoginError")
        self.login_error.setWordWrap(True)
        login_btn = QPushButton("登录")
        login_btn.setObjectName("Primary")
        login_btn.setMinimumHeight(40)
        login_btn.clicked.connect(self._do_login)
        switch = QPushButton("没有账号？创建一个")
        switch.setObjectName("LinkButton")
        switch.clicked.connect(self._show_register)
        layout.addWidget(self.login_name)
        layout.addWidget(self.login_password)
        layout.addWidget(self.login_error)
        layout.addWidget(login_btn)
        layout.addWidget(switch, 0, Qt.AlignCenter)

        self.login_password.returnPressed.connect(self._do_login)
        self.login_name.returnPressed.connect(self.login_password.setFocus)
        return page

    def _register_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.register_name = self._field("用户名（2–24 位）")
        self.register_password = self._field("密码（至少 6 位）", password=True)
        self.register_confirm = self._field("再次输入密码", password=True)
        self.register_error = QLabel("")
        self.register_error.setObjectName("LoginError")
        self.register_error.setWordWrap(True)
        register_btn = QPushButton("创建账号")
        register_btn.setObjectName("Primary")
        register_btn.setMinimumHeight(40)
        register_btn.clicked.connect(self._do_register)
        switch = QPushButton("已有账号？返回登录")
        switch.setObjectName("LinkButton")
        switch.clicked.connect(self._show_login)
        layout.addWidget(self.register_name)
        layout.addWidget(self.register_password)
        layout.addWidget(self.register_confirm)
        layout.addWidget(self.register_error)
        layout.addWidget(register_btn)
        layout.addWidget(switch, 0, Qt.AlignCenter)

        self.register_confirm.returnPressed.connect(self._do_register)
        self.register_password.returnPressed.connect(self.register_confirm.setFocus)
        self.register_name.returnPressed.connect(self.register_password.setFocus)
        return page

    def _start_mode(self) -> None:
        if self.start_register or self.auth.count_users() == 0:
            self._show_register()
            self.register_name.setFocus()
        else:
            self._show_login()
            self.login_name.setText(self.auth.last_username())
            self.login_password.setFocus()

    def _show_register(self) -> None:
        self.setWindowTitle("BiliAI Agent · 创建账号")
        self.stack.setCurrentIndex(1)
        self.register_error.setText("")
        self.register_name.setFocus()

    def _show_login(self) -> None:
        self.setWindowTitle("BiliAI Agent · 登录")
        self.stack.setCurrentIndex(0)
        self.login_error.setText("")
        self.login_name.setFocus()

    def _do_login(self) -> None:
        self.login_error.setText("")
        try:
            self.user = self.auth.login(
                self.login_name.text().strip(), self.login_password.text()
            )
        except AuthError as exc:
            self.login_error.setText(str(exc))
            return
        self.accept()

    def _do_register(self) -> None:
        self.register_error.setText("")
        name = self.register_name.text().strip()
        password = self.register_password.text()
        if password != self.register_confirm.text():
            self.register_error.setText("两次输入的密码不一致")
            return
        try:
            self.user = self.auth.register(name, password)
        except AuthError as exc:
            self.register_error.setText(str(exc))
            return
        self.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.user is None:
            event.accept()
            return
        super().closeEvent(event)
