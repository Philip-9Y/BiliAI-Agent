"""组装核心运行时：Store、工具、插件、Agent、窗口、Controller。

app.py 只负责登录、托盘/热键和生命周期；这里负责“当前账号的工作世界”。
"""

from __future__ import annotations

from dataclasses import dataclass

from core.admin_tools import register_admin_tools
from core.bridge import BrowserBridge
from core.config import Config
from core.context import ContextWatcher
from core.controller import Controller
from core.conversation import ConversationAgent
from core.entity import EntityState
from core.memory import MemoryManager
from core.permissions import PermissionPolicy
from core.plugins import PluginManager
from core.store import Store
from core.tools import build_default_registry
from core.workspace import Workspace
from ui.controller_ui import ControllerUI
from ui.main_window import MainWindow


@dataclass
class AppRuntime:
    workspace: Workspace
    store: Store
    watcher: ContextWatcher
    bridge: BrowserBridge
    plugin_manager: PluginManager
    entity: EntityState
    permission_policy: PermissionPolicy
    agent: ConversationAgent
    main_window: MainWindow
    controller: Controller


def create_runtime(
    config: Config,
    workspace: Workspace,
    user: dict,
    accounts: list[dict] | None = None,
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
    entity = EntityState(user_dir)
    permission_policy = PermissionPolicy(user_dir)
    if workspace.is_admin:
        register_admin_tools(registry, store, entity)

    agent = ConversationAgent(
        store,
        config,
        registry,
        memory=memory,
        permission=permission_policy if workspace.is_admin else None,
        entity=entity if workspace.is_admin else None,
    )
    main_window = MainWindow(
        store,
        config,
        entity_state=entity,
        permission_policy=permission_policy,
        is_admin=workspace.is_admin,
        accounts=accounts or [],
    )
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
        entity=entity,
        permission_policy=permission_policy,
        agent=agent,
        main_window=main_window,
        controller=controller,
    )
