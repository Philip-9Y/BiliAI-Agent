"""BiliAI Agent —— 桌面版入口（对话即 Agent）。

    python app.py           启动
    python app.py --check   自检（热键注册 + 启动退出）

热键：只保留 Ctrl+Alt+Q 截图提问；打开/设置/退出走托盘、桌宠或桌面快捷方式。
"""

from __future__ import annotations

import ctypes
import logging
import os
import queue
import sys

from PySide6.QtCore import QPoint, QProcess, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QSystemTrayIcon

from core.auth import AuthService, prepare_user_data, user_data_dir, user_stats
from core.admin_tools import register_admin_tools
from core.bridge import BrowserBridge
from core.config import APP_DIR, DATA_DIR, Config, set_active_data_dir
from core.context import ContextWatcher
from core.controller import Controller
from core.conversation import ConversationAgent
from core.entity import EntityState
from core.hotkey import DEFAULT_BINDINGS, HotkeyManager
from core.memory import MemoryManager
from core.permissions import PermissionPolicy
from core.plugins import PluginManager
from core.store import Store
from core.tools import build_default_registry
from ui.main_window import MainWindow
from ui.login_dialog import LoginDialog
from ui.pet_window import PetWindow
from ui.plugins_dialog import PluginsDialog
from ui.theme import apply_theme, make_icon

LOGGER = logging.getLogger("biliask")
SERVER_NAME = "bili-ask-single-v4"


def setup_logging() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = logging.FileHandler(DATA_DIR / "app.log", encoding="utf-8")
    file_handler.setFormatter(fmt)
    handlers = [file_handler]
    if sys.stderr is not None:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(fmt)
        handlers.append(stream_handler)
    logging.basicConfig(level=logging.INFO, handlers=handlers)


def apply_dark_title_bar(widget) -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = int(widget.winId())
        value = ctypes.c_int(0)
        for attribute in (20, 19):
            if (
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attribute, ctypes.byref(value), ctypes.sizeof(value)
                )
                == 0
            ):
                return
    except Exception:
        pass


def default_pet_position(pet: PetWindow) -> QPoint:
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return QPoint(100, 100)
    area = screen.availableGeometry()
    return QPoint(area.right() - pet.width() - 24, area.bottom() - pet.height() - 16)


def main() -> int:
    if "--sandbox-worker" in sys.argv:
        from core.sandbox_worker import main as sandbox_main

        index = sys.argv.index("--sandbox-worker")
        plugin_dir = sys.argv[index + 1] if index + 1 < len(sys.argv) else ""
        return sandbox_main(plugin_dir)
    setup_logging()
    if "--check" in sys.argv:
        config = Config()
        store = Store(DATA_DIR)
        try:
            from core.selfcheck import run_self_check

            return run_self_check(config, store)
        finally:
            store.close()
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BiliAsk.Zero.v6")
        except Exception:
            pass
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("BiliAI Agent")
    app.setQuitOnLastWindowClosed(False)
    apply_theme(app)
    icon_file = APP_DIR / "assets" / "zero.ico"
    if not icon_file.exists():
        icon_file = APP_DIR / "assets" / "luffy_v3.ico"
    if not icon_file.exists():
        icon_file = APP_DIR / "assets" / "luffy_v2.ico"
    if not icon_file.exists():
        icon_file = APP_DIR / "assets" / "luffy.ico"
    icon = QIcon(str(icon_file)) if icon_file.exists() else make_icon()
    app.setWindowIcon(icon)

    # ---------------------------------------------------------- 单实例
    probe = QLocalSocket()
    probe.connectToServer(SERVER_NAME)
    if probe.waitForConnected(400):
        probe.write(b"show")
        probe.flush()
        probe.waitForBytesWritten(400)
        probe.disconnectFromServer()
        return 0
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.listen(SERVER_NAME)

    # ---------------------------------------------------------- 本机账号
    config = Config()
    auth = AuthService(DATA_DIR / "auth.db")
    try:
        login = LoginDialog(auth, start_register="--register" in sys.argv)
        if login.exec() != QDialog.Accepted or login.user is None:
            return 0
        user = login.user
        profile_count = auth.count_users()
        is_admin = str(user.get("role") or "user") == "admin"
        accounts = auth.list_users() if is_admin else []
        if is_admin:
            for account in accounts:
                account["stats"] = user_stats(DATA_DIR, str(account["id"]))
    finally:
        auth.close()

    user_dir = user_data_dir(DATA_DIR, str(user["id"]))
    if profile_count == 1:
        # 第一个账号继承旧版 data/ 的聊天、截图和笔记
        prepare_user_data(user_dir, DATA_DIR)
    set_active_data_dir(user_dir)
    LOGGER.info("登录账号: %s", user["username"])

    # ---------------------------------------------------------- 数据与核心
    store = Store(user_dir)
    store.import_legacy_jsonl(user_dir / "notes.jsonl")

    watcher = ContextWatcher()
    bridge = BrowserBridge(int(config.data.get("bridge_port", 8765)))
    bridge.start()
    registry = build_default_registry(watcher, store)
    plugin_manager = PluginManager(config, registry)
    plugin_manager.load_all()

    memory = MemoryManager(store, config)
    entity = EntityState(user_dir)
    permission_policy = PermissionPolicy(user_dir)
    is_admin = str(user.get("role") or "user") == "admin"
    if is_admin:
        register_admin_tools(registry, store, entity)
    agent = ConversationAgent(
        store,
        config,
        registry,
        memory=memory,
        permission=permission_policy if is_admin else None,
        entity=entity if is_admin else None,
    )
    main_window = MainWindow(
        store,
        config,
        entity_state=entity,
        permission_policy=permission_policy,
        is_admin=is_admin,
        accounts=accounts,
    )
    main_window.set_account(user, profile_count)
    controller = Controller(
        store, config, main_window, agent, context_watcher=watcher, bridge=bridge
    )
    pet = PetWindow()

    pet_position = config.data.get("pet_pos")
    if isinstance(pet_position, list) and len(pet_position) == 2:
        try:
            pet.move(int(pet_position[0]), int(pet_position[1]))
        except (TypeError, ValueError):
            pet.move(default_pet_position(pet))
    else:
        pet.move(default_pet_position(pet))

    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip("BiliAI Agent · 零")
    menu = QMenu()
    act_show = menu.addAction("打开主界面")
    act_capture = menu.addAction("截图提问")
    act_pet = menu.addAction("显示桌宠")
    act_pet.setCheckable(True)
    menu.addSeparator()
    act_plugins = menu.addAction("插件管理…")
    act_settings = menu.addAction("设置…")
    act_account = menu.addAction("切换账号…")
    menu.addSeparator()
    act_quit = menu.addAction("退出")

    events: queue.Queue = queue.Queue()
    hotkeys = HotkeyManager(DEFAULT_BINDINGS, events.put)

    def show_main() -> None:
        main_window.show_and_raise()

    def sync_pet_action(enabled: bool) -> None:
        act_pet.blockSignals(True)
        act_pet.setChecked(enabled)
        act_pet.blockSignals(False)

    def set_pet_enabled(enabled: bool, save: bool = True) -> None:
        pet.set_enabled(enabled)
        sync_pet_action(enabled)
        if save:
            config.data["pet_enabled"] = enabled
            config.save()

    def open_plugins() -> None:
        dialog = PluginsDialog(plugin_manager, main_window)
        dialog.exec()

    def quit_app() -> None:
        if getattr(quit_app, "_done", False):
            return
        quit_app._done = True  # type: ignore[attr-defined]
        try:
            config.data["pet_pos"] = [pet.x(), pet.y()]
            config.save()
        except Exception:
            pass
        controller.shutdown()
        watcher.stop()
        hotkeys.stop()
        server.close()
        pet.hide()
        tray.hide()
        plugin_manager.close()
        store.close()
        bridge.stop()
        app.quit()
        QTimer.singleShot(800, lambda: os._exit(0))

    def switch_account() -> None:
        """关闭当前实例并启动登录窗口，让用户切换账号。"""
        restart_for_login(False)

    def create_account() -> None:
        restart_for_login(True)

    def restart_for_login(register: bool) -> None:
        try:
            config.data["pet_pos"] = [pet.x(), pet.y()]
            config.save()
        except Exception:
            pass
        server.close()
        QLocalServer.removeServer(SERVER_NAME)
        extra = ["--register"] if register else []
        if getattr(sys, "frozen", False):
            QProcess.startDetached(sys.executable, extra, str(APP_DIR))
        else:
            QProcess.startDetached(
                sys.executable,
                [str(APP_DIR / "app.py"), *extra],
                str(APP_DIR),
            )
        quit_app()

    act_show.triggered.connect(show_main)
    act_capture.triggered.connect(controller.start_capture)
    act_pet.toggled.connect(lambda checked: set_pet_enabled(checked))
    act_plugins.triggered.connect(open_plugins)
    act_settings.triggered.connect(controller.open_settings)
    act_account.triggered.connect(switch_account)
    act_quit.triggered.connect(quit_app)
    main_window.switch_account_requested.connect(switch_account)
    main_window.create_account_requested.connect(create_account)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: show_main() if reason == QSystemTrayIcon.DoubleClick else None
    )
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray.show()

    # ---------------------------------------------------------- 主窗口连接
    main_window.plugins_requested.connect(open_plugins)
    controller.memory_changed.connect(main_window.refresh_memories)

    def on_memory_status(text: str) -> None:
        main_window.set_memory_status(text)
        main_window.set_memory_busy(text.startswith("正在整理"), text)

    controller.memory_status.connect(on_memory_status)

    # ---------------------------------------------------------- 桌宠
    pet.capture_requested.connect(controller.start_capture)
    pet.open_main_requested.connect(show_main)
    pet.settings_requested.connect(controller.open_settings)
    pet.quit_requested.connect(quit_app)

    def on_pet_hidden() -> None:
        set_pet_enabled(False)
        if tray.isVisible():
            tray.showMessage(
                "桌宠已隐藏",
                "可在托盘菜单勾选「显示桌宠」重新打开",
                QSystemTrayIcon.Information,
                2500,
            )

    pet.hidden_requested.connect(on_pet_hidden)

    pet_position_timer = QTimer()
    pet_position_timer.setSingleShot(True)
    pet_position_timer.setInterval(500)
    pending_position = {"value": None}

    def save_pet_position() -> None:
        position = pending_position["value"] or pet.pos()
        config.data["pet_pos"] = [position.x(), position.y()]
        config.save()

    pet_position_timer.timeout.connect(save_pet_position)

    def on_pet_moved(position: QPoint) -> None:
        pending_position["value"] = position
        pet_position_timer.start()

    pet.moved.connect(on_pet_moved)
    controller.capture_started.connect(pet.hide_pet)

    def on_capture_finished() -> None:
        if config.data.get("pet_enabled", True):
            pet.show_pet()

    controller.capture_finished.connect(on_capture_finished)
    controller.answer_started.connect(lambda _sid: pet.set_state("thinking"))
    controller.answer_finished.connect(lambda _sid: pet.set_state("done", "回答好啦 · 点我看"))
    controller.answer_failed.connect(
        lambda _sid, _message: pet.set_state("error", "出错了 · 点我看")
    )

    def on_settings_changed() -> None:
        enabled = bool(config.data.get("pet_enabled", True))
        pet.set_enabled(enabled)
        sync_pet_action(enabled)
        main_window.refresh_model_label()

    controller.settings_changed.connect(on_settings_changed)

    pet_enabled = bool(config.data.get("pet_enabled", True))
    set_pet_enabled(pet_enabled, save=False)

    # 把主窗口放到主屏中央，避免系统恢复到一个已经离开屏幕的位置
    screen = QGuiApplication.primaryScreen()
    if screen is not None:
        area = screen.availableGeometry()
        main_window.move(
            area.left() + (area.width() - main_window.width()) // 2,
            area.top() + (area.height() - main_window.height()) // 2,
        )

    def toast(message: str) -> None:
        LOGGER.info("提示: %s", message)
        if tray.isVisible():
            tray.showMessage("BiliAI Agent", message, QSystemTrayIcon.Information, 2600)

    controller.toast.connect(toast)

    balloon_shown = {"value": False}

    def on_hidden_to_tray() -> None:
        if not balloon_shown["value"]:
            balloon_shown["value"] = True
            tray.showMessage(
                "仍在后台运行",
                "双击桌宠或 Ctrl+Alt+Q 截图提问 · 托盘菜单打开/设置/退出",
                QSystemTrayIcon.Information,
                3000,
            )

    main_window.hidden_to_tray.connect(on_hidden_to_tray)

    # ---------------------------------------------------------- 单实例唤醒
    def on_new_connection() -> None:
        connection = server.nextPendingConnection()
        if connection is None:
            return

        def handle() -> None:
            try:
                data = bytes(connection.readAll())
            except Exception:
                data = b""
            if b"show" in data:
                show_main()

        connection.readyRead.connect(handle)
        # 短连接可能已经把 show 写进缓冲区，readyRead 不会再次触发；补一次读取
        QTimer.singleShot(50, handle)

    server.newConnection.connect(on_new_connection)

    # ---------------------------------------------------------- 热键
    def poll_hotkeys() -> None:
        while True:
            try:
                event = events.get_nowait()
            except queue.Empty:
                break
            kind = event[0]
            if kind == "hotkey":
                action = event[1]
                if action == 1:
                    controller.start_capture()
            elif kind == "hotkeys_ready":
                LOGGER.info("全局热键注册成功")
            elif kind == "hotkey_fallback":
                old_name = event[1] if len(event) > 1 else "热键"
                new_name = event[2] if len(event) > 2 else "备用热键"
                LOGGER.warning("热键 %s 被占用，已启用备用 %s", old_name, new_name)
                if tray.isVisible():
                    tray.showMessage(
                        "热键已自动切换",
                        f"{old_name} 被占用，已改用 {new_name}。",
                        QSystemTrayIcon.Information,
                        4000,
                    )
            elif kind == "hotkey_error":
                name = event[1] if len(event) > 1 else "热键"
                LOGGER.error("热键注册失败: %s", name)
                if tray.isVisible():
                    tray.showMessage(
                        "热键被占用",
                        f"{name} 被其他程序占用，可用托盘菜单或主界面按钮。",
                        QSystemTrayIcon.Warning,
                        5000,
                    )

    poll_timer = QTimer()
    poll_timer.timeout.connect(poll_hotkeys)
    poll_timer.start(80)
    hotkeys.start()

    main_window.show_and_raise()
    QTimer.singleShot(120, lambda: apply_dark_title_bar(main_window))
    LOGGER.info("启动完成")
    if not config.api_key:
        QTimer.singleShot(600, controller.open_settings)

    code = app.exec()
    try:
        poll_timer.stop()
    except Exception:
        pass
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
