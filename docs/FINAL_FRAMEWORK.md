# BiliAI-Agent 最终框架（学习版）

> 2026-12-27 收口版。情感/意识/培养舱已剥离为独立项目；本应用只做学习业务。
> 本文是当前代码与功能的总地图。

## 1. 定位

一个 Windows 桌面学习 Agent：

```text
学习问题 / 截图 / 视频 / 文件
  → 对话 Agent
  → 工具 + 记忆 + 笔记
  → 本地/云端模型
  → 长期学习资产
```

不包含：情感状态、人格宪法、意识叙事、培养舱、权限模式面板。

## 2. 分层

```text
┌──────────────────────────────────────────────┐
│ ui/                                          │
│ MainWindow 外壳 / ChatPageMixin / 页面 / 对话框 │
│ ControllerUI（遮罩/提问/确认/设置）           │
└───────────────┬──────────────────────────────┘
                │ 信号、命令、ViewModel 数据
┌───────────────▼──────────────────────────────┐
│ Application / Orchestration                  │
│ bootstrap.application.create_runtime()       │
│ Controller / CaptureFlow / MemoryFlow        │
└───────────────┬──────────────────────────────┘
                │
┌───────────────▼──────────────────────────────┐
│ Agent Runtime                                │
│ ConversationAgent                            │
│ PromptBuilder / ModelGateway / ToolExecutor  │
└───────────────┬──────────────────────────────┘
                │
┌───────────────▼──────────────────────────────┐
│ Domain / Data Services                       │
│ Workspace / WorkspaceData / MemoryManager    │
│ Store facade + core/storage/* repositories   │
└───────────────┬──────────────────────────────┘
                │
┌───────────────▼──────────────────────────────┐
│ Infrastructure                               │
│ SQLite / JSON / DeepSeek / Ollama / OpenAlex │
│ Windows 截屏 / Word / 热键 / 托盘 / 桌宠       │
└──────────────────────────────────────────────┘
```

## 3. 启动链路

```text
QApplication
→ 单实例 QLocalServer
→ Config + AuthService(data/auth.db)
→ LoginDialog
→ data/users/<user_id>/
→ Workspace(data_dir)
→ bootstrap.application.create_runtime()
    → Store
    → ContextWatcher + BrowserBridge
    → ToolRegistry
    → PluginManager(user_dir/plugins)
    → MemoryManager + ConversationAgent
    → MainWindow + Controller
→ Pet / Tray / Hotkey
```

## 4. 核心数据流

### 文字对话

```text
MainWindow._send
→ Controller.send_text
→ Store.add_message(user)
→ ConversationAgent.run(worker)
→ PromptBuilder.build
→ ModelGateway.choose_client
→ local/cloud model
→ ToolExecutor → ToolRegistry
→ Store.add_message(assistant)
→ MainWindow.agent_finished
→ 记忆自动整理（可配置）
```

### 截图学习

```text
Ctrl+Alt+Q / 桌宠双击
→ Controller.start_capture
→ CaptureFlowMixin
→ 截屏 / 遮罩 / 提问
→ crop + context
→ Store.save_capture + 会话消息
→ ConversationAgent.run
```

### 通用联网学习

```text
“去学习一下某个主题”
→ ModelRouter 识别为工具任务（cloud:auto）
→ learn_online_topic
→ core/web_learning.search_topic
→ OpenAlex 公开摘要
→ Store.add_memory
→ 来源 URL 随摘要保存
```

## 5. 模块地图

```text
app.py                    登录、单实例、托盘、热键、生命周期
bootstrap/
  application.py          当前账号运行时装配
core/
  workspace.py            显式账号数据目录
  auth.py                 账号、PBKDF2、角色
  controller.py           聊天/Agent 编排
  controller_capture.py   截图流程 mixin
  controller_memory.py    记忆整理/操作 mixin
  conversation.py         Agent 运行循环（门面）
  agent/
    prompt_builder.py     prompt/记忆/历史/截图组装
    model_gateway.py      本地/云端路由
    tool_executor.py      参数/确认/工具调用
  tools.py                工具注册表与内置工具
  web_learning.py         OpenAlex 通用主题学习
  services/workspace_data.py  UI 数据服务边界
  store.py                Store 兼容门面
  storage/
    schema.py             SQL schema
    base.py               连接、迁移、截图
    session.py            会话/消息
    notes.py              笔记
    memory.py             记忆
  memory.py               检索/整理/合并
  model_router.py         路由规则
  plugins.py              插件系统
  word.py                 Word COM
  capture.py              截屏/裁剪
  bridge.py              浏览器桥
  ...
ui/
  main_window.py          外壳、导航、侧栏、页面切换
  chat_page.py            对话页 mixin
  shell_widgets.py        TitleBar / Composer
  controller_ui.py        Controller 的 Qt 适配器
  notes_pane.py
  memory_pane.py
  profile_pane.py
  settings_dialog.py
  pet_window.py
  ...
```

## 6. 功能框架（只列已实现）

| 模块 | 能力 |
| --- | --- |
| 账号 | 注册、登录、角色字段、密码哈希、每账号独立目录 |
| 对话 | 文字学习问答、流式、自动续写、空响应重试 |
| 截图 | `Ctrl+Alt+Q`、框选、当前屏幕上下文 |
| 学习工具 | 查 B 站视频、读文件、笔记、联网学习主题 |
| 笔记 | 列表、编辑、Markdown/公式预览、导出、模板 |
| 记忆 | 自动提取、合并、语义/关键词检索、启停/编辑/删除 |
| Word | 插图、截图、剪贴板、文字 |
| 浏览器 | 扩展/本地桥、URL/字幕/进度、最近 20 秒 |
| 模型 | 本地 Ollama / 云端 DeepSeek / 自动、手动、回退 |
| 插件 | 内置/用户插件、进程沙箱、启停/安装 |
| 桌面 | 白瓷桌宠、托盘、全局热键、黑白主题 |
| 数据 | SQLite WAL、截图文件、备份边界 |
| 开发 | 88 项测试、pyflakes、vulture、打包/签名 |

## 7. 明确不做/已剥离

- 情感状态机
- 人格宪法
- 意识叙事
- 培养舱
- 情感论文学习
- 权限模式面板
- 管理员培养界面

独立情感训练提示词：`docs/EMOTION_MODEL_TRAINING_PROMPT.md`。

## 8. 后续建议

### 功能

1. 学习计划与复习队列（间隔重复）
2. 学习材料导入（PDF/文本）与引用来源
3. 学习报告（本周学了什么、薄弱点）
4. 题目/错题本
5. 多端同步（需先解决加密与账号安全）

### 页面

1. 学习主页（继续学习、最近笔记、复习）
2. 笔记增强（标签筛选、双链、版本）
3. 记忆可视化（来源、更新时间、引用）
4. 学习报告页
5. 设置分组（模型、工具、数据、插件）

### 美术

1. 统一黑白学习终端视觉
2. 空状态与加载态插画
3. 工具卡片层级更清晰
4. 桌宠更多学习状态（专注/完成，不加情感人格）
5. 文档与安装包视觉统一

以上均为后期建议，本次未新增功能。

## 9. 当前限制

- 账号切换仍通过重启进程
- 本地数据库未加密
- 完整 Windows UI Automation 未接入
- 网页学习只读摘要，来源可信度未做
- 学习版安装包已重建（2026-12-27）；开发自签名，Windows SmartScreen 仍可能提示；语音 MVP 是源码可选模块，未打进安装包。

## 10. 可选语音控制（独立 MVP + 主窗口侧边栏）

语音模块当前是**实验性、未通过真实麦克风验收**；`enabled=false`，不自动启动。

`voice/` 是可选模块；主窗口左侧新增「语音」侧边栏（`ui/voice_pane.py`），由 `voice/service.py` 管理启动/停止/手动听/TTS/审计。

```text
麦克风/文本 → 唤醒/VAD → ASR → 规则/Function Calling
→ 白名单 CommandExecutor → Windows 固定 handler → TTS + 审计
```

- 入口：`python -m voice`
- 当前仅文本命令/白名单/确认/审计已有自动化测试；真实唤醒/ASR 音频链路需安装可选依赖、自定义唤醒模型和真实设备复测。
- 详见 `docs/VOICE_ASSISTANT.md`。
