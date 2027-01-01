# 项目文件清单（公开透明版）

> 统计时间：2026-10-17
> 说明：本文件列出项目里**每一个目录和文件的作用**，以及哪些内容会进入 Git/GitHub、哪些只保存在本机。
> 密钥、聊天内容、截图内容不会写进本文件。

---

## 0. 一句话结论

- **源码、文档、测试、插件、图标、示例截图**：都在 GitHub 仓库里。
- **`config.json`（含 API Key）和 `data/`（聊天记录、记忆、截图、日志、数据库）**：只在本机，**不会上传**。
- `.git/`：版本库内部数据，不是项目源码。
- `__pycache__/`：Python 自动生成的字节码缓存，可随时删除。

---

## 1. 顶层结构

```
Study-AI/
├── .git/                  # Git 版本库（本地）
├── .gitignore             # 忽略 config.json / data/ / __pycache__ / backup/
├── app.py                 # 程序入口
├── config.json            # 本机配置（含 API Key，私有）
├── config.example.json    # 配置模板（公开）
├── requirements.txt       # Python 依赖
├── start.bat              # Windows 启动脚本
├── README.md              # 使用说明
├── assets/                # 图标、文档截图
├── core/                  # 业务核心（不依赖 Qt 界面）
├── ui/                    # PySide6 界面
├── tests/                 # 测试与开发脚本
├── docs/                  # 架构/阅读/学习文档
├── plugins/               # 内置插件
├── backup/                # 本机源码备份（gitignore，不上传）
├── models/                # 本地 embedding 模型（gitignore，不上传）
├── data/                  # 运行时私有数据（不上传）
└── __pycache__/           # Python 缓存（可删）
```

> 同级目录 `..\DSH-debug-20261017\` 是 DSH 调试/配置归档，不属于 Study-AI 项目。

---

## 2. 根目录文件

| 文件 | 作用 | 是否上 GitHub |
| --- | --- | --- |
| `app.py` | 入口：单实例、QApplication、组装组件、热键、托盘、退出 | 是 |
| `config.example.json` | 配置示例（不含真实 Key） | 是 |
| `config.json` | 本机配置：API Key、模型、tokens、桌宠位置等 | **否（私有）** |
| `requirements.txt` | 依赖：PySide6、Pillow、requests、matplotlib、markdown、pygments、pywin32 | 是 |
| `start.bat` | `pythonw app.py` 启动脚本 | 是 |
| `README.md` | 功能、使用、热键、测试、开发者文档入口 | 是 |
| `.gitignore` | 排除 `config.json`、`data/`、`__pycache__/`、`*.pyc` | 是 |
| `.git/` | 提交历史、分支、remote 配置 | 版本库内部 |
| `__pycache__/` | 根目录 Python 缓存 | 否（忽略） |

---

## 3. core/：业务核心

| 文件 | 作用 |
| --- | --- |
| `__init__.py` | 空包标记 |
| `agent.py` | **旧版**独立 AgentRunner（当前主流程已改用 `conversation.py`，保留供旧测试参考） |
| `bilibili.py` | B 站视频信息查询：API + 页面标题兜底 |
| `capture.py` | 抓主屏、裁剪图片 |
| `config.py` | `config.json` 读写与默认值 |
| `context.py` | 前台窗口/进程/视频标题上下文、`ContextWatcher` |
| `controller.py` | 业务编排：截图流程、文字消息、Agent 回调、确认、记忆/笔记入口 |
| `conversation.py` | **对话式 Agent 核心**：运行循环、信号、持久化 |
| `web_learning.py` | OpenAlex 通用学习主题检索 |
| `auth.py` | 账号表、角色、PBKDF2 密码哈希、用户目录 |
| `hotkey.py` | Win32 全局热键线程（RegisterHotKey + 消息循环） |
| `llm.py` | DeepSeek/OpenAI 兼容客户端：chat、stream、tool calling、图片编码 |
| `memory.py` | 长期记忆：检索、注入 prompt、LLM 整理合并 |
| `plugins.py` | 插件发现/安装/启用/卸载 |
| `store.py` | SQLite 数据层：会话、消息、笔记、记忆、截图路径、迁移 |
| `tools.py` | 工具注册表 + 15 个内置工具 |
| `word.py` | Word COM 自动化：插入图片/截图/剪贴板图片/文字 |

> `core/` 里除 `agent.py` 外，其余都在当前主流程中。

---

## 4. ui/：PySide6 界面

| 文件 | 作用 |
| --- | --- |
| `__init__.py` | 空包标记 |
| `login_dialog.py` | 本机账号登录/注册界面 |
| `profile_pane.py` | 个人主页：账号、统计、切换/创建 |
| `main_window.py` | 主窗口外壳：导航、侧栏、页面切换、账号、窗口 |
| `chat_page.py` | 对话页 mixin：欢迎页、消息、会话、流式、模型菜单 |
| `shell_widgets.py` | 标题栏与输入框 |
| `controller_ui.py` | Controller 的 Qt 交互适配器 |
| `notes_pane.py` | 笔记页：列表 + 编辑器 + Markdown/公式预览 + 自动保存 + 导出 |
| `memory_pane.py` | 记忆页：卡片、启停、编辑、删除、整理入口 |
| `answer_render.py` | Markdown/代码高亮/LaTeX 公式 → 富文本 HTML |
| `theme.py` | 黑白 QSS 全局样式 |
| `pet_window.py` | 桌宠窗口：透明、拖动、右键菜单、全屏隐藏 |
| `pet_art.py` | 程序化绘制白瓷实体“零”、生成应用图标 |
| `capture_overlay.py` | 全屏框选遮罩 |
| `question_dialog.py` | 截图后输入问题的弹窗 |
| `settings_dialog.py` | API Key、模型、tokens、桌宠、深度思考等设置 |
| `plugins_dialog.py` | 插件管理：安装文件夹/zip、启停、卸载、打开目录 |
| `utils.py` | 时间格式化、文本截断、PIL→QPixmap |

---

## 3.2 services/ 与 UI 适配

| 文件 | 作用 |
| --- | --- |
| `core/services/workspace_data.py` | UI 读取会话/笔记/记忆/统计的数据服务 |

## 3.3 core/agent/：Agent 内部组件

| 文件 | 作用 |
| --- | --- |
| `core/agent/prompt_builder.py` | prompt、人格、记忆、历史摘要、截图 |
| `core/agent/model_gateway.py` | 本地/云端路由与路由文案 |
| `core/agent/tool_executor.py` | 参数解析、权限、确认、工具调用 |

## 3.0 storage/ 与 Controller 拆分

| 文件 | 作用 |
| --- | --- |
| `core/storage/schema.py` | SQLite schema |
| `core/storage/base.py` | 连接/迁移/截图 |
| `core/storage/session.py` | 会话/消息 |
| `core/storage/notes.py` | 笔记 |
| `core/storage/memory.py` | 记忆 |
| `core/controller_capture.py` | 截图提问流程 |
| `core/controller_memory.py` | 记忆整理/编辑 |

## 3.1 bootstrap/

| 文件 | 作用 |
| --- | --- |
| `bootstrap/application.py` | 当前账号运行时装配：Store/Tools/Plugins/Agent/MainWindow/Controller |
| `core/workspace.py` | 显式 Workspace 数据目录，替代全局活动账号目录 |

## 4.1 scripts/：构建与管理员

| 文件 | 作用 |
| --- | --- |
| `admin_switch.py` | 创建管理员、提升/降级、重置密码 |
| `build_windows.ps1` | PyInstaller + worker 构建 |
| `sign_windows.ps1` | 代码签名 |
| `Study-AI.iss` | Inno Setup 模板 |
| `install_embedding_model.py` | 安装 BGE 模型 |
| `eval_tasks.py` | 任务评测 |

## 5. tests/：测试与开发脚本

| 文件 | 作用 |
| --- | --- |
| `__init__.py` | 测试包标记 |
| `test_core.py` | 配置、Store、会话上下文、笔记 CRUD、消息 meta |
| `test_flow.py` | 连续截图、取消、文字任务/追问、工具步骤、导航、Word 工具注册 |
| `test_memory.py` | 记忆检索、整理、合并 |
| `test_context.py` | 前台上下文、B 站标题解析、BV 号 |
| `test_plugins.py` | 插件加载、安装、卸载 |
| `test_render.py` | Markdown/公式/代码/表格/异常公式 |
| `test_pet.py` | 桌宠状态、双击 |
| `live_api_check.py` | 手动真实 API 连通性检查（会产生少量 token 费用） |
| `render_screenshots.py` | 不弹窗生成 `assets/screenshot_*.png` |

运行：

```powershell
$env:QT_QPA_PLATFORM='offscreen'
python -m unittest discover -s tests -t .
```

---

## 6. docs/：开发者文档

| 文件 | 作用 |
| --- | --- |
| `MASTER_GUIDE.md` | 总纲：全文件地图 + 代码框架 + 12 周系统学习路线 |
| `ARCHITECTURE.md` | 架构、线程模型、数据流、数据库、扩展点、技术债 |
| `CODE_FRAMEWORK.md` | 整体代码框架：分层图、启动流程、核心类、数据流、改功能对照表 |
| `READING_GUIDE.md` | 源码阅读顺序、断点、三条调用链、练习任务 |
| `LEARNING_PATH.md` | 8 周系统学习路线、底层知识地图、官方资源 |
| `STUDY_PLAN.md` | 可执行的 8 周学习计划、每日模板、前 7 天安排、验收清单 |

---

## 7. plugins/：内置插件

```
plugins/study_notes/
├── plugin.json     # 插件元数据：名称、版本、入口
└── tool.py         # register(registry)，注册 add_study_note/list_study_notes
```

插件运行在本机进程内，**没有沙箱**；只安装信任的插件。用户安装的插件会放到 `data/plugins/`（当前为空）。

---

## 8. assets/：图标与文档截图

| 文件 | 作用 |
| --- | --- |
| `app.png` | 应用图标源图 |
| `app.ico` | 通用 Windows 图标 |
| `zero.ico` | **当前使用**：白瓷实体“零”的黑白图标 |
| `luffy.ico` | 旧版图标（保留兼容） |
| `luffy_v2.ico` | 旧版图标（保留兼容） |
| `luffy_v3.ico` | 旧版图标（保留兼容） |
| `screenshot_main.png` | 欢迎页截图 |
| `screenshot_chat.png` | 对话 + 工具卡片截图 |
| `screenshot_notes.png` | 笔记页截图 |
| `screenshot_memory.png` | 记忆页截图 |
| `screenshot_pet.png` | 桌宠截图 |

---


## 10. data/：本机私有数据（不上传）

```
data/
├── bili_ask.db          # SQLite：会话/消息/笔记/记忆
├── bili_ask.db-shm      # SQLite WAL 共享内存
├── bili_ask.db-wal      # SQLite WAL 日志（当前空）
├── app.log              # 运行日志
├── captures/            # 截图
│   └── 2026-10-17/      # 按日期分目录（当前 4 张）
├── notes/               # 旧版笔记文件目录（当前空）
└── plugins/             # 用户安装的插件（当前空）
```

数据库当前行数（会随使用变化）：

| 表 | 行数 |
| --- | --- |
| `sessions` | 5 |
| `messages` | 15 |
| `notes` | 0 |
| `memories` | 8 |

**为什么不上传 `data/`：**

- 里面有你的真实提问、回答、截图、长期记忆；
- 可能包含个人信息/学习内容；
- 体积会持续增长；
- GitHub 不是私人网盘，公开仓库会把内容公开。

需要备份时，单独复制 `data/` 和 `config.json`，或者用项目外的加密压缩包。

---

## 11. config.json：本机配置（不上传）

包含：

- `api_key`：**已设置，但不在本文件/仓库中显示**
- `base_url`：`https://api.deepseek.com`
- `model`：`deepseek-flash`
- `max_tokens`（默认 4096，长回答会自动续写）、`temperature`
- `save_captures`、`thinking`、`auto_memory`、`query_rewrite`、`summary_enabled`、`history_char_limit`、`history_keep_messages`、`embedding_enabled`、`embedding_model`、`embedding_cache_dir`、`model_mode`、`local_model`、`local_base_url`、`bridge_port`、`http_retries`、`http_backoff`、`telemetry_enabled`、`note_template`
- `hotkey_capture`、`pet_pos`、`pet_enabled`

`config.example.json` 只保留空 Key 模板，可安全公开。

**如果 `config.json` 曾经被发到公开渠道：请立刻去 DeepSeek 平台轮换 Key。**

---

## 12. Git 与 GitHub 上到底有什么

当前仓库：https://github.com/Philip-9Y/Study-AI

- 分支：`main`
- 提交：以 `git log --oneline -1` 为准
- 跟踪文件：69 个

**不在 GitHub：**

- `config.json`（Key）
- `data/`（数据库、截图、日志、记忆）
- `__pycache__/`、`*.pyc`
- `backup/`（源码 zip、git bundle；已在 gitignore）

`.git/` 里保存提交历史；`git status` 干净表示本地与远程同步。

---

## 13. 本机备份（backup/，已 gitignore）

在 `Study-AI/backup/`：

| 文件/目录 | 说明 |
| --- | --- |
| `bili-ask-20261017-1917-source.zip` | 源码快照（不含 config/data） |
| `bili-ask-20261017-1917.bundle` | Git 完整历史 bundle，可 clone 恢复 |

`backup/README.md` 记录了每项的用途和恢复方式。整个 `backup/` 不会进入 Git。

与 Study-AI 无关的 DSH 调试/配置归档已移到项目外：

```
..\DSH-debug-20261017\
├── profile-backup-20261017/
├── tools/
├── err.txt
└── out.txt
```

---

## 14. 缓存与可删除内容

- `__pycache__/`、`*.pyc`：Python 字节码，删除后会自动重建；
- `data/math_cache/`：公式图片缓存，删除后会重新生成（变慢一次）；
- `data/bili_ask.db-shm` / `-wal`：SQLite 运行时文件，**退出 App 后再删**，不要手动编辑；
- `data/captures/`：截图，删除后历史里的图片会缺失；
- `data/app.log`：可删，下一次启动会新建。

---

## 15. 如何自己核对

```powershell
cd "D:\deepseek harness workplace\usually\Study-AI"

# 看所有文件（含隐藏）
Get-ChildItem -Force -Recurse | Select-Object FullName, Length

# 看每个目录大小
Get-ChildItem -Directory | ForEach-Object {
  $s = (Get-ChildItem $_.FullName -Recurse -File | Measure-Object Length -Sum).Sum
  "{0} {1:N0} KB" -f $_.Name, ($s/1KB)
}

# 看 Git 跟踪了什么
git ls-files

# 看哪些被忽略
git status --ignored --short

# 看数据库行数
python -c "import sqlite3; c=sqlite3.connect('data/bili_ask.db'); print({t:c.execute(f'select count(*) from {t}').fetchone()[0] for t in ('sessions','messages','notes','memories')})"
```

---

## 16. 一句话总结

**GitHub 上是“可公开的源代码 + 文档 + 资源”；本地 `config.json` 和 `data/` 是“你的私人 Key + 学习数据”。这两类内容刻意分开，是安全设计，不是隐藏。**

---

## 2026-11 新增能力（与 README 同步）

- 无 GUI 自检：`python app.py --check` → `data/selfcheck.json`
- 用户/内置插件进程沙箱：`core/sandbox.py`、`core/sandbox_worker.py`
- ANN 记忆召回：`core/ann.py`（随机超平面 LSH，阈值 `ann_threshold`）
- 浏览器桥：`core/bridge.py` + `extension/`
- 本地/云端路由：`core/model_router.py`、`core/local_llm.py`
- 可观测性：`core/telemetry.py`、`data/metrics.jsonl`
- 代码签名：`scripts/sign_windows.ps1`
- 算法说明：`docs/ALGORITHMS.md`
- 改进清单：`docs/IMPROVEMENTS.md`

- 维护手册：`docs/MAINTENANCE.md`
- 代码指南：`docs/CODE_GUIDE.md`

## 2026-12-27 学习版清理

已移除：`core/entity.py`、`core/permissions.py`、`core/emotion_learning.py`、`core/admin_tools.py`、`ui/cultivation_pane.py`、`tests/test_entity.py`。
新增：`core/web_learning.py`、`docs/EMOTION_MODEL_TRAINING_PROMPT.md`。
保留：账号、个人主页、学习对话、工具、笔记、记忆、Word、OpenAlex 通用主题学习。

- `FINAL_FRAMEWORK.md`：最终代码层级与功能框架总图。

## 17. voice/：可选语音控制 MVP

| 文件 | 作用 |
| --- | --- |
| `voice/nlu.py` | 规则意图解析 + Function Calling schema |
| `voice/executor.py` | 白名单、确认、超时、审计、系统适配器 |
| `voice/controller.py` | 文本命令流程 + Wake/VAD/Loop 骨架 |
| `voice/asr.py` | faster-whisper 本地 ASR + 云端兼容接口 |
| `voice/audio.py` | 麦克风、VAD、OpenWakeWord/Porcupine |
| `voice/tts.py` | pyttsx3 TTS + fallback |
| `voice/desktop.py` | 托盘与快捷键 |
| `voice/service.py` | 主窗口语音服务（线程、配置、TTS、审计） |
| `ui/voice_pane.py` | 主窗口「语音」侧边栏页面 |
| `assets/screenshot_voice.png` | 语音侧边栏截图 |
| `voice/__main__.py` | `python -m voice` CLI |
| `requirements-voice.txt` | 可选音频/ASR/GUI 依赖 |
| `docs/VOICE_ASSISTANT.md` | 使用与验收文档 |
| `docs/VOICE_ASSISTANT_FEASIBILITY.md` | 可行性分析 |

