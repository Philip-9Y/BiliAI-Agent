# BiliAI-Agent

### Bilibili 学习桌面 AI Agent

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows&logoColor=white)
![Agent](https://img.shields.io/badge/Agent-tool--calling-7C3AED)
![Stars](https://img.shields.io/github/stars/Philip-9Y/BiliAI-Agent?style=social)

> **GitHub 仓库名：`BiliAI-Agent`**  
> 本地目录/可执行文件仍保留 `Study-AI`，避免旧快捷方式、`data/`、安装路径失效。  
> 非 B 站官方项目，仅个人学习工具。

一个长在桌面上的学习 Agent：**直接对话让它做事**，或双击白瓷实体“零”截图问视频内容。工具调用以卡片形式出现在对话里，笔记单独管理、随时可改。

**English:** BiliAI-Agent is a Windows desktop AI learning agent for Bilibili: screenshot Q&A, long-term memory, notes, Word automation, browser context bridge, local Ollama + cloud DeepSeek routing. It is an unofficial personal project, not affiliated with Bilibili.


![主界面](assets/screenshot_main.png)

## 界面导航

- 黑白命令栏 + 线性图标导航：**对话 / 笔记 / 记忆 / 我的 / 插件 / 设置**
- 二级侧栏：新对话、搜索、最近对话；`Ctrl+B` 可收起，给问答更多空间
- 首页卡片：解释画面、整理笔记、查视频
- 页面即时切换，不做整页透明动画；流式输出 33ms 合并重绘
- 长回答按 Markdown 块分帧渲染；会话默认只加载最近 60 条，更早消息按需加载
- 聊天区居中、最大 960px

## 本机账号

![登录界面](assets/screenshot_login.png)

- 首次启动先创建本机账号，之后每次启动登录
- 用户名 2–24 位；密码至少 6 位
- 密码用 PBKDF2-SHA256（26 万次迭代 + 随机盐）保存，不存明文
- 托盘菜单「切换账号…」会重启并回到登录界面
- 左侧「我的」个人主页可查看账号与统计，并直接切换/创建账号
- 不需要 MySQL/云数据库：本机 SQLite 即可

![个人主页](assets/screenshot_profile.png)

### 数据隔离

```text
data/auth.db                 账号表（只存哈希）
data/users/<user_id>/       该账号的聊天、截图、笔记、记忆
```

- 第一个账号会继承旧版 `data/` 中的聊天、截图和笔记
- 后续账号从空数据开始
- API Key 和模型设置是设备级 `config.json`，由所有账号共用
- 本地数据库未加密；同一 Windows 用户下的其他程序仍可能读到文件

## 管理员培养舱

![培养舱](assets/screenshot_cultivation.png)

仅 `role=admin` 的账号可见「培养」入口。

- 情感状态：愉悦、唤醒、信任、亲近、好奇、稳定
- 权限按钮：仅观察 / 只建议 / 单次批准 / 本会话托管 / 完全信任（仅明确指令）
- 精简摘要：从最近对话提取，可手动存入长期记忆
- 联网情感学习：从 OpenAlex 学术索引读取固定主题摘要，必须管理员选中采纳
- 管理员可以在普通对话里直接说“以后更主动，少用敬语”或“去学习某个主题”，ZERO 会写入人格宪法 / 调用联网学习工具
- 账号总览显示所有账号的角色、对话/笔记/记忆数量、数据目录
- **密码不可查看**：系统只保存哈希；管理员可通过 CLI 重置密码
- 权限策略会在 Agent 执行工具前检查；默认仅观察

### 创建管理员 yzc

不要使用聊天里出现过的旧密码。打开终端运行：

```powershell
cd "D:\deepseek harness workplace\usually\Study-AI"
python scripts\admin_switch.py yzc --create-admin
```

按提示输入**新的**管理员密码。之后用 `yzc` 登录，左侧才会出现「培养」。

如果 `yzc` 已经作为普通账号存在，改用：

```powershell
python scripts\admin_switch.py yzc --promote
```

普通账号仍然可以注册和登录，但看不到培养舱。

### 通过代码切换角色

```powershell
python scripts\admin_switch.py <用户名> --promote
python scripts\admin_switch.py <用户名> --demote
python scripts\admin_switch.py --list
python scripts\admin_switch.py <用户名> --reset-password
```

## 对话即 Agent

- 在底部输入框直接说：**“查一下我现在看的视频讲了什么，整理成笔记”**
- 或双击桌宠 / `Ctrl+Alt+Q` 框选画面后提问
- Agent 会自动判断是否需要工具，并在回答前展示 **工具调用卡片**（工具名、参数、结果）
- 每条回答上方显示**本次运行状态**：模型路由、记忆命中数、工具数、耗时
- 危险操作（写文件、插入 Word、打开程序）会弹窗确认
- 所有对话自动保存，工具步骤也会持久化，重新打开可回看
- **在当前对话里再次截图会追加到同一个会话**，保留上下文；点「＋ 新对话」后再截图才会新建会话
- **长回答不会中途截断**：默认 4096 tokens，接近上限会自动续写
- **公式更清晰**：300 DPI 渲染，正文 14px，代码/表格/引用块统一排版
- **笔记按你的模板记**：设置里可改「笔记模板」，新建笔记和 Agent 记笔记都会遵循
- **笔记页 / 记忆页左上角都有「← 对话」返回按钮**，按 `Esc` 也能回到对话
- 界面为黑白主题，无边框标题栏可拖动、最大化、关闭（关闭 = 最小化到托盘）

![对话与工具卡片](assets/screenshot_chat.png)

## 笔记（可视化、可编辑）

- 点击左侧导航栏「笔记」，进入独立笔记页：列表 + 编辑器
- Agent 在对话里说“记到笔记里”时会调用 `create_note` 写入笔记库
- 助理回答右上角有「存为笔记」按钮，一键把该轮回答保存成笔记
- 顶部有「编辑 / 预览」两个标签，预览会把 Markdown、代码和公式渲染出来
- 标题、标签、正文随时修改；支持搜索、删除、导出 `.md`
- 「新建」会按设置里的笔记模板预填（来源/核心结论/公式/易错点/我的理解/待复习）

![笔记页](assets/screenshot_notes.png)

## 把截图/图片插入 Word

1. 先打开 Word 文档，把光标放到要插入的位置
2. 对 Agent 说：**“把最近这张截图插到 Word，图注写‘图 1 递归树’”**
3. 弹出确认后允许执行

Agent 会自动调用：

| 工具 | 作用 |
| --- | --- |
| `get_word_status` | 查看当前 Word 文档和图片数量 |
| `insert_image_to_word` | 把指定图片（或最近截图）插入光标处 |
| `insert_screenshot_to_word` | 截当前屏幕并插入光标处 |
| `insert_clipboard_image_to_word` | 把剪贴板里的图片粘贴到光标处 |
| `insert_text_to_word` | 把一段文字插入光标处 |

需要本机安装 Microsoft Word（通过 COM 自动化，不会替换你正在编辑的文档；只插入到当前光标位置）。WPS 会尝试 `KWps.Application` 作为后备。

## 任务 Agent 能做什么

内置工具：

| 工具 | 作用 |
| --- | --- |
| `get_screen_context` | 读前台窗口/进程，识别 B 站视频名 |
| `get_bilibili_video` | 用链接或 BV 号查视频标题、UP 主、分 P |
| `get_current_time` | 当前时间 |
| `list_directory` / `read_text_file` | 列目录、读文本（读文件需确认） |
| `write_text_file` | 写文件（需确认） |
| `create_note` / `list_notes` | 写入/查看笔记库 |
| `insert_image_to_word` 等 | 插入图片/文字到 Word（需确认） |
| `open_path` | 打开文件/文件夹/网址（需确认） |
| `extract_bvid` | 从文本提取 BV 号 |

插件：`plugins/<name>/plugin.json` + `tool.py`，`tool.py` 里实现 `register(registry)`；也可以在「插件」里从文件夹或 zip 安装到 `data/plugins/`。插件是本地可执行代码，**只安装你信任的插件**。

> B 站网页接口有风控（412），视频识别优先用“前台窗口标题”，同时可从浏览器扩展本地桥获取 URL、播放进度、字幕和选中文字。

## 记忆

- 对话侧边栏底部「记忆」进入记忆库
- **自动整理**：每段对话达到 6 条消息后，后台提取一次长期记忆（可在设置关闭）
- **模糊追问改写**：先让模型把“这个/刚才/继续”改成完整问题，再做记忆检索（可在设置关闭）
- **长对话摘要**：历史超过阈值时自动压缩较早消息，只保留最近原文（可在设置调整）
- 也可手动点「整理」处理最近的对话，压缩并合并相似条目
- 检索时会结合最近几轮问题，支持“这个/刚才/继续”这类模糊追问
- **语义记忆**：本地 BGE-small-zh 向量 + 关键词混合检索（模型缺失自动回退）
- 每条记忆可启用/停用、编辑、删除

![记忆库](assets/screenshot_memory.png)

### 本地语义记忆模型

- 模型：`BAAI/bge-small-zh-v1.5`（512 维，约 90MB，CPU 可跑）
- 位置：`models/`（已 gitignore，不会上传 GitHub）
- 安装/重装：
  ```powershell
  python scripts/install_embedding_model.py
  ```
- 模型缺失或加载失败时，自动回退到关键词检索，App 不会打不开
- 可在「设置 → 启用本地语义记忆」关闭

## P0 工程能力

### 浏览器扩展 / 本地桥

- 扩展目录：`extension/`
- 本地桥：`http://127.0.0.1:8765`
- 上报：当前页面 URL、标题、视频进度、字幕、选中文字
- App 只在最近 20 秒内有上报时采用
- 安装：Chrome/Edge 打开 `chrome://extensions` → 开发者模式 → 加载已解压的扩展 → 选择 `extension/`
- 详见 `extension/README.md`

### 视频追溯能力边界

- **浏览器网页 + 扩展**：可拿 URL、标题、播放进度、字幕、选中文字
- **B站桌面客户端**：扩展无法注入；只能拿窗口标题
- **桌面客户端兜底**：先在客户端复制视频链接/BV，再截图提问，App 会从剪贴板读取 B站链接
- 回答上方运行状态会显示：
  - `视频追溯：浏览器扩展（URL/进度/字幕）`
  - `视频追溯：剪贴板链接`
  - `视频追溯：仅窗口标题（无 URL/BV）`


### 流式回答

- 简单纯文字问答：逐字流式显示（本地/云端都支持）
- 截图、工具调用、复杂任务：保持原有 Agent 工具循环，最后一次性渲染
- 本地流式失败会自动回退云端

### 可观测性 + 任务级评测

- 每次运行写入 `data/metrics.jsonl`：状态、路由、耗时、字符数、工具数
- 不记录问题正文、答案正文和截图
- 任务级评测：`python scripts/eval_tasks.py`
- 测试集：`eval/tasks.json`

### Windows 打包

- 一键构建目录：`powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1`
- 建议在干净的 venv 里构建；Anaconda 环境包含大量无关科学包，PyInstaller 会明显变慢
- Inno Setup 安装包模板：`scripts/Study-AI.iss`
- 打包后 `config.json`、`data/`、`models/` 都在 exe 同目录

## 本地 / 云端模型路由

目标：简单问答走本地 Ollama，省云端 token；截图/工具/复杂任务走云模型。

| 模式 | 行为 |
| --- | --- |
| 自动 | 简单文本问答 → 本地；截图、工具、复杂问题 → 云端 |
| 本地优先 | 简单文本问答 → 本地；工具/截图 → 云端 |
| 仅云端 | 全部使用 DeepSeek |

- 默认本地模型：`qwen2.5-3b:latest`（Ollama 已安装模型可刷新选择）
- 截图问答**始终使用云端视觉模型**
- 本地模型不可用/返回空时，自动回退云端，不会卡住
- 设置 →「模型模式」「本地模型」「Ollama 地址」可手动切换，保存后即时生效
- **聊天顶部「自动路由」按钮可直接点击切换**：模式、本地模型、云端模型，保存后即时生效
- 顶部模型标签会显示「自动路由 / 本地优先 / 云端」

## 自检、沙箱、ANN 与签名

### 无 GUI 自检

```powershell
python app.py --check
```

- 不启动 Qt、不弹窗
- 检查 SQLite、API Key、本地 BGE、扩展、桥端口、Ollama、全局热键
- 结果写入 `data/selfcheck.json`
- 核心通过返回 0；热键被占用只记 warning

### 插件沙箱

- 用户插件和内置插件默认在独立子进程运行
- 主进程只通过 JSON RPC 调用，单次调用默认 12 秒超时
- 子进程清除 API Key/Token 等敏感环境变量
- 工作目录固定为插件目录
- 这是**进程级沙箱**；Windows 下没有内核级文件/网络隔离
- 打包版需要 `Study-AI-Sandbox.exe`，构建脚本会自动生成

### ANN 记忆索引

- 默认 `ann_threshold=128`
- 记忆少于 128 条：线性精确余弦
- 超过 128 条：随机超平面 LSH 召回候选，再做精确余弦
- 关键词命中仍然独立保留，避免 ANN 漏召回
- 配置：`ann_threshold`、`ann_bits`、`ann_tables`

### 代码签名

```powershell
# 已有受信任 PFX
powershell -ExecutionPolicy Bypass -File scripts/sign_windows.ps1 -PfxPath "C:\keys\study-ai.pfx" -PfxPassword "..."

# 开发自签名（仅验证流程，SmartScreen 仍会警告）
powershell -ExecutionPolicy Bypass -File scripts/sign_windows.ps1 -CreateSelfSigned -SkipTimestamp
```

生产分发请使用受信任的 OV/EV 代码签名证书。

## 为什么叫 BiliAI-Agent

- **Bili**：B站/视频学习场景
- **AI**：云端 DeepSeek + 本地 Ollama + BGE 语义记忆
- **Agent**：截图、工具调用、笔记、记忆、Word 的桌面工作流

本地目录仍叫 `Study-AI`，这是历史路径兼容名；GitHub 仓库已改为 `BiliAI-Agent`。

如果这个项目对你有帮助，欢迎点一个 ⭐ Star，让更多 B 站学习者看到。

## 快速开始

```powershell
pip install -r requirements.txt
python app.py
```

也可以双击 `start.bat`，或桌面快捷方式「BiliAI Agent」。

首次使用在「设置」里填 DeepSeek API Key（https://platform.deepseek.com/api_keys 创建），也可用环境变量 `DEEPSEEK_API_KEY`。

## 热键

| 热键 | 作用 |
| --- | --- |
| `Ctrl+Alt+Q` | 截图提问 |

**只保留截图热键。** 打开主界面、设置、退出都走：

- 托盘菜单
- 双击桌宠
- 桌面快捷方式

关闭主窗口 = 最小化到托盘；退出用托盘菜单。

## 桌宠

原创白瓷机器人“零”：黑色一体面罩、白瓷外壳、极简机械关节；可拖动、右键菜单、全屏视频时自动隐藏；思考/完成/出错有面罩状态。

![桌宠](assets/screenshot_pet.png)

> 桌宠是按“白瓷生命体”方向原创绘制的形象，不使用任何官方或第三方角色素材。

## 数据位置

```
Study-AI/
├── config.json                  # 配置（含 Key，已 gitignore）
├── data/
│   ├── bili_ask.db              # 会话 / 消息（含工具步骤 meta）/ 笔记 / 记忆
│   ├── captures/2026-10-17/….png# 截图原图
│   ├── plugins/                 # 用户安装的插件
│   └── app.log                  # 运行日志
├── plugins/study_notes/         # 内置示例插件
```

## 测试

```powershell
# 73 项单元 + 交互流程测试（离屏，不弹窗）
python -m unittest discover -s tests -t . -v

# 真实 API 连通性（发合成图，产生极少量 token 费用）
python tests/live_api_check.py

# 重新生成文档截图（不弹窗、不抢焦点）
python tests/render_screenshots.py
```

回归覆盖：连续多次截图、取消框选、文字对话与追问、工具步骤持久化、笔记 CRUD、导航返回、记忆注入、空响应重试、桌宠双击、Word 工具注册。

## 常见问题

**热键没反应 / 被占用**
先试试桌宠双击、主界面按钮或托盘菜单；确认没有 QQ/输入法/录屏软件占用。

**B 站视频识别不到**
网页接口有风控，Agent 只能从前台窗口标题推断视频名。把视频链接或 BV 号直接发给它，可以调用 `get_bilibili_video` 查详细信息。

**截图黑屏**
优先用浏览器看 B 站，或关闭浏览器硬件加速。

**桌面快捷方式打不开/窗口不出来**

- 先双击桌宠，或右键托盘图标打开主界面
- 也可以右键托盘图标 →「打开主界面」
- 若仍无反应：任务管理器结束 `pythonw.exe`，再双击快捷方式
- 该问题已修复：隐藏到托盘后，快捷方式会可靠唤醒主窗口

**多显示器**
当前只截主显示器。

**回答为空 / 一直思考中**
默认已关闭深度思考；空响应会自动重试。如果仍为空，检查设置里的「深度思考」是否被打开，或调大 `max_tokens`。

**隐私**
截图只在唤起时抓一次，不做后台录屏；数据存本机。工具读取文件会确认，写文件/打开程序也会确认。

## 开发者文档

- [学习总纲](docs/MASTER_GUIDE.md)：**从这里开始**：全文件地图 + 代码框架 + 12 周系统学习路线
- [项目文件清单](docs/PROJECT_INVENTORY.md)：每个目录/文件的作用、公开与私有边界、备份说明
- [系统学习执行计划](docs/STUDY_PLAN.md)：8 周逐周任务、每日节奏、前 7 天安排、验收清单
- [整体代码框架](docs/CODE_FRAMEWORK.md)：分层图、启动流程、核心类、数据流、改功能对照表
- [架构说明](docs/ARCHITECTURE.md)：进程/线程模型、模块职责、数据流、数据库、扩展点
- [源码阅读指南](docs/READING_GUIDE.md)：阅读顺序、断点/调试、三条调用链、练习任务
- [系统学习路线](docs/LEARNING_PATH.md)：8 周计划、底层知识地图、官方文档与实验
- [算法与数据结构](docs/ALGORITHMS.md)：贪心、DP、分治、回溯、LSH、余弦、缓存
- [代码作用与实现指南](docs/CODE_GUIDE.md)：每个模块/函数/请求流程/改功能入口
- [改进清单](docs/IMPROVEMENTS.md)：每次改动的功能、作用和验证
- [维护与收尾手册](docs/MAINTENANCE.md)：测试、构建、发布、已知限制

## 下一步（按优先级）

- [x] 浏览器扩展/本地桥：基础版已接入 URL、进度、字幕、选中文字
- [ ] 更多工具：Word/WPS 插入截图与图注、Excel、浏览器查资料、Python 沙箱
- [ ] 笔记增强：Markdown 预览、双链、标签筛选、复习提醒
- [ ] B 站字幕抓取 + 最近 30 秒缓冲
- [ ] 本地音频转写（`faster-whisper`，RTX 4060）
- [ ] MCP 工具源支持
- [ ] 打包安装包、自动更新
