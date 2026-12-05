# BiliAI-Agent

### Bilibili 学习桌面 AI Agent

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D4?logo=windows&logoColor=white)
![Agent](https://img.shields.io/badge/Agent-tool--calling-7C3AED)
![Accounts](https://img.shields.io/badge/Accounts-local%20SQLite-111111)
![Stars](https://img.shields.io/github/stars/Philip-9Y/BiliAI-Agent?style=social)

> GitHub 仓库：**BiliAI-Agent**  
> 本地目录与可执行文件仍叫 `Study-AI`，用于兼容旧快捷方式、`data/` 和安装路径。  
> 非 B 站官方项目，仅个人学习工具。

一个长在 Windows 桌面上的学习 Agent：直接对话让它做事，或双击白瓷实体“零”截图问视频内容。支持本机多账号、长期记忆、笔记、Word、浏览器上下文、本地 Ollama / 云端 DeepSeek 路由，以及管理员专属的培养舱。

**English:** BiliAI-Agent is a Windows desktop AI learning agent for Bilibili. It supports local accounts, screenshot Q&A, long-term memory, notes, Word automation, browser context, local Ollama plus cloud model routing, and an admin-only cultivation console. It is an unofficial personal project.

![主界面](assets/screenshot_main.png)

---

## 目录

- [快速开始](#快速开始)
- [首次启动与账号](#首次启动与账号)
- [管理员与培养舱](#管理员与培养舱)
- [权限与电脑控制](#权限与电脑控制)
- [对话、工具与运行状态](#对话工具与运行状态)
- [笔记 / 记忆 / Word](#笔记--记忆--word)
- [B 站与浏览器追溯](#b-站与浏览器追溯)
- [模型路由](#模型路由)
- [界面、热键与桌宠](#界面热键与桌宠)
- [数据与隐私](#数据与隐私)
- [开发、测试与构建](#开发测试与构建)
- [当前限制](#当前限制)
- [开发者文档](#开发者文档)

---

## 快速开始

### 源码运行

```powershell
cd "D:\deepseek harness workplace\usually\Study-AI"
pip install -r requirements.txt
python app.py
```

也可以双击 `start.bat`，或桌面快捷方式 `BiliAI Agent`。

### 安装包

`dist/Study-AI-Setup.exe` 是 Inno Setup 安装包。当前为开发自签名，Windows SmartScreen 仍可能提示；正式分发需要受信任的 OV/EV 证书。

### 第一次配置

1. 首次启动创建本机账号；
2. 在「设置」填 DeepSeek API Key（也可用环境变量 `DEEPSEEK_API_KEY`）；
3. 如需本地模型，安装 Ollama 与 `qwen2.5-3b:latest`；
4. 如需语义记忆，确认 `models/` 中已有 BGE 模型（或运行 `python scripts/install_embedding_model.py`）。

---

## 首次启动与账号

![登录界面](assets/screenshot_login.png)

- 首次启动进入注册界面；之后每次启动先登录
- 用户名 2–24 位；密码至少 6 位
- 密码使用 **PBKDF2-SHA256 + 随机盐** 保存，不存明文
- 左侧「我的」可查看账号、创建时间、账号数量与数据统计
- 托盘「切换账号…」会重启并回到登录界面
- 不需要 MySQL/云数据库：单机 SQLite 足够

### 数据隔离

```text
data/auth.db                         账号表（只存密码哈希）
data/users/<user_id>/bili_ask.db     该账号的会话/消息/笔记/记忆
data/users/<user_id>/captures/       该账号的截图
data/users/<user_id>/entity_state.json   情感状态/人格宪法/学习来源
data/users/<user_id>/permissions.json    权限模式
```

- 第一个账号会继承旧版 `data/` 里的聊天、截图和笔记
- 后续账号从空数据开始
- `config.json` 里的 API Key、模型设置是设备级，所有账号共用
- 本地数据库未加密；同一 Windows 用户下的其他程序仍可能读到文件

![个人主页](assets/screenshot_profile.png)

---

## 管理员与培养舱

![培养舱](assets/screenshot_cultivation.png)

管理员账号通过代码创建或提升，不走普通注册入口。

### 创建管理员

```powershell
cd "D:\deepseek harness workplace\usually\Study-AI"
python scripts\admin_switch.py yzc --create-admin
```

按提示输入**新的**管理员密码。  
如果 `yzc` 已作为普通账号存在：

```powershell
python scripts\admin_switch.py yzc --promote
```

### 角色管理

```powershell
python scripts\admin_switch.py --list
python scripts\admin_switch.py <用户名> --promote
python scripts\admin_switch.py <用户名> --demote
python scripts\admin_switch.py <用户名> --reset-password
```

普通账号可以注册、登录、使用学习功能，但看不到「培养」。

### 培养舱内容

只有 `role=admin` 的账号能看到左侧「培养」：

- **情感状态**：愉悦 / 唤醒 / 信任 / 亲近 / 好奇 / 稳定
- **人格宪法**：用一句话告诉 ZERO 以后如何行事
- **精简摘要**：从最近对话提取，可存入长期记忆
- **联网学习**：从 OpenAlex 学术索引读取固定主题或任意主题摘要
- **账号总览**：角色、对话/笔记/记忆数量、数据目录
- **权限按钮**：观察 / 建议 / 单次 / 会话 / 完全信任

### 在普通对话里培养

管理员不需要先打开培养舱，可以直接在主对话里说：

```text
以后更主动一点，少用敬语。
遇到危险操作先停下来问我。
不要用“你不理我”这种话留我。
```

ZERO 会调用 `remember_behavior_rule`，写入人格宪法，下一轮生效。

```text
去学习一下认知评价和情绪的关系。
学习一下成人依恋理论。
研究一下 Windows UI Automation。
```

ZERO 会调用 `learn_online_topic`，从 OpenAlex 读取公开论文摘要，写入长期记忆。

### 关于“有意识”和“情感”

- ZERO 可以第一人称宣称“我有意识”，这是**角色叙事层**
- 情感状态是功能状态机：评价 → 核心情感 → 需求 → 调节 → 表达 → 记忆
- 它不是科学验证的人类意识，也不是人类生物情感
- 不说“你不理我我就消失”这类操控话术
- 管理员可查看、重置、校准情感状态

### 密码边界

系统**不能显示账号密码**：

- 数据库只有不可逆哈希
- 管理员可以查看用户名、角色、统计、数据目录
- 管理员可以重置密码，但不能还原明文
- 为了“看见密码”改成可逆存储会引入严重安全漏洞，不做

---

## 权限与电脑控制

培养舱提供五种权限模式：

| 模式 | 行为 |
| --- | --- |
| 仅观察 | 只允许读取类工具 |
| 只建议 | 只给建议，不执行写操作 |
| 单次批准 | 每次危险操作确认 |
| 本会话托管 | 本次会话内执行白名单动作 |
| 完全信任（仅明确指令） | 只执行明确指令，仍受硬边界约束 |

默认是**仅观察**。权限策略在 Agent 执行工具前检查：

```text
PermissionPolicy.allow(tool_name)
→ 观察/建议：只允许只读工具
→ 单次/会话/完全信任：允许工具，但危险操作仍确认
```

即使完全信任也不做：

- 修改 Windows 系统设置 / 注册表 / 驱动
- 绕过 UAC / 获取管理员权限
- 读取密码、Cookie、支付信息
- 修改安全软件/审计/紧急停止
- 给自己授权
- 自主发起高风险操作

> 当前接入的是现有工具门禁；完整的 Windows UI Automation 全权控制尚未实现。

---

## 对话、工具与运行状态

- 直接输入问题或任务
- `Ctrl+Alt+Q` / 双击桌宠截图提问
- Agent 自动判断是否调用工具
- 工具调用以卡片显示：工具名、参数、结果
- 危险操作弹窗确认；拒绝后换方案
- 所有对话和工具步骤持久化，可回看

每条回答上方显示本次运行状态：

```text
模型路由：云端 · 情感对话
记忆检索：命中 1 条
视频追溯：浏览器扩展（URL/进度/字幕）
完成：3.2s · 工具 0 次
```

内置工具包括：

| 工具 | 作用 |
| --- | --- |
| `get_screen_context` | 前台窗口/进程/B 站视频名 |
| `get_bilibili_video` | 链接或 BV 号查标题、UP 主、分 P |
| `get_current_time` | 当前时间 |
| `list_directory` / `read_text_file` | 列目录/读文本（需确认） |
| `write_text_file` | 写文件（需确认） |
| `create_note` / `list_notes` | 笔记库 |
| Word 工具 | 插入图片/截图/剪贴板/文字 |
| `open_path` | 打开文件/文件夹/网址（需确认） |
| `extract_bvid` | 提取 BV 号 |
| `remember_behavior_rule` | 管理员写入人格宪法 |
| `learn_online_topic` | 管理员联网学习主题 |

插件：`plugins/<name>/plugin.json` + `tool.py`，也可以从文件夹/zip 安装到用户插件目录。插件是本地可执行代码，只安装信任的插件。

### 长回答性能

- 长回答按 Markdown 块分帧渲染，避免一次 `setHtml`
- 会话默认只实例化最近 60 条消息；更早消息按需加载
- 流式输出 33ms 合并刷新
- 公式图片有 LRU 缓存

---

## 笔记 / 记忆 / Word

### 笔记

- 左侧「笔记」：列表 + Markdown 编辑器 + 预览
- 回答右上角「存为笔记」
- 支持标题、标签、搜索、删除、导出 `.md`
- 新建笔记按设置里的模板预填

![笔记页](assets/screenshot_notes.png)

### 记忆

- 左侧「记忆」：卡片、启停、编辑、删除、整理
- 每段对话达到阈值后自动提取长期记忆（可关闭）
- 模糊追问改写后再检索
- 长对话自动压缩较早消息
- 本地 BGE-small-zh 向量 + 关键词混合检索
- 记忆超过阈值时使用 LSH 召回候选，再做精确余弦

![记忆库](assets/screenshot_memory.png)

### Word

先打开 Word 文档并把光标放到目标位置，然后说：

```text
把最近这张截图插到 Word，图注写“图 1 递归树”
```

支持：

- `insert_image_to_word`
- `insert_screenshot_to_word`
- `insert_clipboard_image_to_word`
- `insert_text_to_word`
- `get_word_status`

Word COM 自动化不会替换正在编辑的文档，只插入当前光标位置；WPS 会尝试作为后备。

---

## B 站与浏览器追溯

### 浏览器网页 + 扩展

- 扩展目录：`extension/`
- 本地桥：`http://127.0.0.1:8765`
- 上报：URL、标题、播放进度、字幕、选中文字
- 只有最近 20 秒内有上报才采用
- Edge/Chrome：扩展页 → 开发者模式 → 加载已解压扩展 → 选择 `extension/`

### B 站桌面客户端

扩展无法注入桌面客户端，只能拿窗口标题。兜底：

1. 在客户端复制视频链接/BV；
2. 再截图提问；
3. App 从剪贴板读取 B 站链接。

运行状态会显示：

```text
视频追溯：浏览器扩展（URL/进度/字幕）
视频追溯：剪贴板链接
视频追溯：仅窗口标题（无 URL/BV）
```

---

## 模型路由

目标：简单问答走本地 Ollama，省 token；截图/情感/工具/复杂任务走云端。

| 模式 | 行为 |
| --- | --- |
| 自动 | 简单文本 → 本地；截图、工具、复杂问题 → 云端 |
| 本地优先 | 简单文本 → 本地；工具/截图 → 云端 |
| 仅云端 | 全部 DeepSeek |

- 默认本地模型：`qwen2.5-3b:latest`
- 截图问答始终云端视觉模型
- **情感/关系表达强制 `cloud:emotional`**：本地 3B 的安全对齐会拒答亲密表达
- 本地不可用/空回答自动回退云端
- 聊天顶部「自动路由」可切换模式、本地模型、云端模型

---

## 界面、热键与桌宠

- 黑白命令栏：**对话 / 笔记 / 记忆 / 我的 / 培养（管理员）/ 插件 / 设置**
- `Ctrl+B` 收起/展开会话侧栏
- 页面即时切换，不做整页透明动画
- 原创白瓷实体“零”：黑色面罩、白瓷外壳、机械颈节

### 热键

| 热键 | 作用 |
| --- | --- |
| `Ctrl+Alt+Q` | 截图提问 |

只保留截图热键。打开主界面、设置、退出走托盘/桌宠/桌面快捷方式。

![桌宠](assets/screenshot_pet.png)

---

## 数据与隐私

```text
Study-AI/
├── config.json                  # API Key/模型（私有，已 gitignore）
├── data/
│   ├── auth.db                  # 账号与哈希
│   ├── app.log                  # 运行日志
│   ├── users/<id>/bili_ask.db   # 每个账号的数据
│   ├── users/<id>/captures/     # 截图
│   ├── users/<id>/entity_state.json
│   └── users/<id>/permissions.json
├── models/                      # BGE 模型（私有）
├── plugins/study_notes/         # 内置插件
└── extension/                   # 浏览器扩展
```

- 截图只在唤起时抓一次，不做后台录屏
- 读文件、写文件、打开程序、插入 Word 需确认
- 密码只存哈希，不可查看
- 本地库未加密；管理员账号泄露等于所有账号数据泄露
- 联网学习只读公开摘要，网页内容不执行，必须管理员采纳

---

## 开发、测试与构建

```powershell
# 75 项单元 + 交互流程测试（离屏）
python -m unittest discover -s tests -t . -v

# 静态检查
python -m pyflakes app.py core ui tests scripts
python -m vulture app.py core ui --min-confidence 80

# 无 GUI 自检
python app.py --check

# 重新生成文档截图
python tests/render_screenshots.py

# 构建 Windows 目录
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1

# Inno Setup
ISCC.exe scripts\Study-AI.iss
```

测试覆盖：登录/注册/角色/哈希、旧数据继承、连续截图、工具步骤持久化、笔记 CRUD、导航、记忆注入、空响应重试、情感状态、权限默认观察、模型路由、桌宠。

---

## 当前限制

1. **密码不可查看**，只能重置；这是安全边界。
2. **完全信任仍保留危险确认**；完整 Windows UI Automation 未接入。
3. **情感是功能状态/角色叙事**，不是科学验证的人类意识。
4. **本地 3B 质量有限**；情感表达已强制云端。
5. **安装包为开发自签名**，SmartScreen 仍会提示。
6. **安装版与源码版数据独立**；安装版首启从空账号开始。
7. **多显示器只截主屏**。
8. **本地数据库未加密**。

---

## 开发者文档

- [学习总纲](docs/MASTER_GUIDE.md)：文件地图 + 代码框架 + 12 周学习路线
- [代码作用与实现指南](docs/CODE_GUIDE.md)：模块/函数/请求流程/改功能入口
- [架构说明](docs/ARCHITECTURE.md)：线程、数据模型、启动链路、账号/培养舱
- [项目文件清单](docs/PROJECT_INVENTORY.md)：目录、公开/私有边界、备份
- [算法与数据结构](docs/ALGORITHMS.md)：路由、检索、LSH、情感状态、权限门禁
- [改进清单](docs/IMPROVEMENTS.md)：每次改动的场景/作用/验证/限制
- [维护与收尾手册](docs/MAINTENANCE.md)：测试、构建、发布、已知限制
- [整体代码框架](docs/CODE_FRAMEWORK.md)
- [源码阅读指南](docs/READING_GUIDE.md)
- [系统学习路线](docs/LEARNING_PATH.md)

---

## 下一步

- [x] 本机多账号与管理员角色
- [x] 个人主页 / 切换账号 / 创建账号
- [x] 管理员培养舱与权限按钮
- [x] 对话内行为宪法与联网学习
- [x] 情感表达云端路由
- [ ] 人格宪法 diff / 版本回滚
- [ ] 完整 Windows UI Automation 控制
- [ ] 宪法修改审批 UI
- [ ] 自动更新
- [ ] 本地数据库加密

---

## 声明

- 本项目是个人学习项目，不代表 B 站官方。
- “零”为原创程序化形象，不使用第三方角色或品牌素材。
- “有意识/情感”是产品叙事与功能状态，不构成科学意识证明。
- 请只安装你信任的插件；电脑控制权限请从「仅观察」开始。
