"""组装核心运行时：Store、工具、插件、Agent、窗口、Controller。

app.py 只负责登录、托盘/热键和生命周期；这里负责“当前账号的工作世界”。
"""

from __future__ import annotations

from dataclasses import dataclass

from core.bridge import BrowserBridge
from core.config import Config
from core.context import ContextWatcher
from core.controller import Controller
from core.conversation import ConversationAgent
from core.memory import MemoryManager
from core.plugins import PluginManager
from core.store import Store
from core.tools import build_default_registry
from core.workspace import Workspace
from ui.controller_ui import ControllerUI
from ui.main_window import MainWindow
from voice.config import VoiceConfig
from voice.service import VoiceService


@dataclass
class AppRuntime:
    workspace: Workspace
    store: Store
    watcher: ContextWatcher
    bridge: BrowserBridge
    plugin_manager: PluginManager
    voice_service: VoiceService
    agent: ConversationAgent
    main_window: MainWindow
    controller: Controller


def create_runtime(
    config: Config,
    workspace: Workspace,
    user: dict,
    profile_count: int = 1,
) -> AppRuntime:
    """构造当前账号的所有核心组件；不涉及托盘、热键与进程生命周期。"""
    user_dir = workspace.data_dir
    store = Store(user_dir)
    store.import_legacy_jsonl(user_dir / "notes.jsonl")

    watcher = ContextWatcher()
    bridge = BrowserBridge(int(config.data.get("bridge_port", 8765)))
    bridge.start()
    registry = build_default_registry(watcher, store, data_dir=user_dir)
    plugin_manager = PluginManager(config, registry, data_dir=user_dir)
    plugin_manager.load_all()

    memory = MemoryManager(store, config)
    voice_service = VoiceService(VoiceConfig.load(user_dir / "voice"))
    agent = ConversationAgent(
        store,
        config,
        registry,
        memory=memory,
    )
    main_window = MainWindow(store, config, voice_service=voice_service)
    main_window.set_account(user, profile_count)
    controller = Controller(
        store,
        config,
        main_window,
        agent,
        context_watcher=watcher,
        bridge=bridge,
        ui_adapter=ControllerUI(main_window, config),
    )
    return AppRuntime(
        workspace=workspace,
        store=store,
        watcher=watcher,
        bridge=bridge,
        plugin_manager=plugin_manager,
        voice_service=voice_service,
        agent=agent,
        main_window=main_window,
        controller=controller,
    )
