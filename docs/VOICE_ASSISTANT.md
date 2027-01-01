# Study-AI 语音电脑助手 MVP

> 2027-01-01  
> 可行性分析见 [VOICE_ASSISTANT_FEASIBILITY.md](VOICE_ASSISTANT_FEASIBILITY.md)。  
## 当前收尾状态（2027-01-01）

**语音模块暂未通过真实麦克风验收；不能对外宣称“随时唤醒已交付”。**

- 已通过：文本命令、白名单、确认、审计、TTS、B站浏览器兜底打开、生成音频的 VAD→ASR→执行器模拟链路
- 未通过：真实麦克风仍无有效结果；用户最后反馈“还是不行”
- 当前保存配置：`enabled=false`、`input_device="1"`、`vad_threshold=0.04`、`local_asr_model="tiny"`、`wake_engine="porcupine"` 但无 AccessKey/关键词
- 没有自定义“你好助手”唤醒模型；OpenWakeWord/Porcupine/webrtcvad/pycaw/pyautogui/pyperclip/keyboard 未验证/未安装
- 语音侧边栏是实验性入口，不自动启动，不影响学习功能
- 继续排查所需：Windows 麦克风设置、侧边栏「测试麦克风」的 RMS/百分比、`data/users/<id>/voice/voice_events.jsonl` 最后事件；先证明麦克风有有效电平

> 本模块是**可选独立进程**，不默认启动，不修改现有学习对话、笔记、记忆功能。

## 语音控制侧边栏

主窗口左侧新增「语音」导航页，负责：

- 开始唤醒 / 停止
- 手动听一次（不依赖自定义唤醒词）
- 测试语音反馈（TTS）
- 选择输入设备、刷新设备
- 设置唤醒引擎、唤醒词、模型路径、阈值、VAD 静音阈值
- 设置 ASR 来源、本地模型、云端 ASR 地址
- 设置 TTS 开关/语速
- 查看最近审计
- 保存设置（写入当前账号 `data/users/<id>/voice/config.json`）

![语音控制侧边栏](assets/screenshot_voice.png)

唤醒配置会持久化；勾选启用后，应用启动会读取 `config.enabled` 并尝试自动启动。缺少音频依赖/唤醒模型时页面明确显示错误，不会假启动。

## 1. 先看结论（大白话）

| 问题 | 大白话 | 技术关键词 | 结论 |
| --- | --- | --- | --- |
| 能不能做 | 能，先做文字模拟验收 | 白名单命令、Function Calling | **能做** |
| 麦克风唤醒 | 可以，但要有音频依赖和中文唤醒模型 | OpenWakeWord/Porcupine、VAD | **暂缓到第二阶段** |
| 中文“你好助手” | 不是现成通用模型词 | 自定义唤醒词训练/授权 | **换方案：先按键/文本，或训练模型** |
| 任意 shell | 危险且不可控 | 禁止 subprocess shell=True、禁止动态脚本 | **禁止** |
| 真实延迟验收 | 现在没有麦克风/模型，不能假装测过 | 录音集、端到端时延、误唤醒率 | **需真实设备复测** |

## 2. MVP 能做什么

```text
文本模式：
  打开记事本 / 计算器 / 资源管理器 / 画图
  把音量调到 50% / 静音 / 取消静音
  截图
  输入文本：你好
  查状态
```

默认要求确认的命令：

```text
open_app
volume_set
screenshot
type_text
```

`query_status` 只读查询，不要求确认。  
未注册的 `run_script` 和未知应用一律拒绝。

## 3. 快速运行

```powershell
cd "D:\deepseek harness workplace\usually\Study-AI"

# 检查可选依赖（不会安装，不会说话）
python -m voice --check

# 只用文本模拟语音，不产生真实操作
python -m voice --text-command "打开记事本" --dry-run --confirm --no-tts

python -m voice --text-command "把音量调到 50%" --dry-run --confirm --no-tts
python -m voice --text-command "截图" --dry-run --confirm --no-tts
python -m voice --text-command "输入文本：你好" --dry-run --confirm --no-tts
python -m voice --text-command "查状态" --dry-run --confirm --no-tts

# 真实执行（会操作电脑；先看确认提示）
python -m voice --text-command "打开记事本" --confirm
```

没有 `--confirm` 时，交互终端会询问 `[y/N]`；非交互模式默认拒绝敏感命令。  
`--json` 输出结构化结果，`--list-commands` 查看白名单。

## 4. 真实音频阶段

```powershell
# 在新虚拟环境验证兼容性
pip install -r requirements-voice.txt

# 启动托盘；没有唤醒模型会明确报错
python -m voice --tray

# 没自定义唤醒词时的实测：直接录一次话，不需要唤醒模型
python -m voice --manual --dry-run --confirm --no-tts --data-dir data/voice
# 录一次并执行（真实操作；敏感命令会在终端询问）
python -m voice --manual --confirm --no-tts --data-dir data/voice
# 也可以一次只听一条并退出
python -m voice --listen-once --manual --dry-run --confirm --no-tts
```

真实语音链路：

```text
sounddevice 麦克风
→ OpenWakeWord/Porcupine 检测“你好助手”
→ VAD（WebRTC VAD / 能量阈值 fallback）确认有人说话
→ 静音 800ms 结束
→ faster-whisper 本地 ASR
→ 规则 / Function Calling 生成结构化命令
→ 白名单执行、确认、审计
→ TTS 反馈
```

中文“你好助手”需要：

- OpenWakeWord 自定义模型，或
- Porcupine 自定义中文 `.ppn` + AccessKey。

本项目未附带现成中文唤醒权重；没有模型时不假装可用。

## 本机实测记录（2027-01-01）

本机安装路径：`C:\Program Files\bilibili\哔哩哔哩.exe`。

在当前环境执行：

```powershell
python -m voice --text-command "让助手帮我打开打开哔哩哔哩" --confirm --no-tts --data-dir "$env:TEMP\voice_bili_actual2"
```

结果：

```text
成功：客户端未启动（exit 0），已在浏览器打开：https://www.bilibili.com
```

B 站桌面客户端在当前环境启动后立即退出（exit 0），因此执行器自动回退到浏览器打开官网；浏览器进程已启动。  
如果客户端可正常启动，则优先打开桌面客户端。

TTS：

```powershell
python -m voice --text-command "查状态" --data-dir "$env:TEMP\voice_tts_test"
```

已通过 Windows SAPI COM（pywin32）调用语音合成；若 SAPI COM 不可用，自动回退到 PowerShell System.Speech，再失败才回退控制台。  
`--check` 中 `win32com` 为 OK 表示 TTS 主路径可用；`pyttsx3` 只是备选依赖。

当前环境依赖状态（2027-01-01）：

```text
sounddevice / numpy：已安装
win32com SAPI TTS：可用（主路径）
faster-whisper 1.2.1 / ctranslate2 / av / onnxruntime：已安装；CPU 直读 numpy 音频已验证
openwakeword / Porcupine：尚未安装，且没有“你好助手”自定义模型
webrtcvad：未安装，使用能量阈值 VAD fallback
pycaw / pyautogui / pyperclip / keyboard：未安装，音量/输入文本/托盘的键盘快捷键仍待装
```

### 真实 ASR 验证

用 Windows SAPI 生成“查状态”的 WAV，再由 `FasterWhisperASR('tiny')` 在 CPU 上识别：

```text
RAW: '查状态。'
INTENT: query_status
```

用同一段音频模拟 `VoiceLoop`（VAD → ASR → 规则解析 → 执行器 → 审计）：

```text
STATE listening
STATE recognizing
TEXT '查状态。'
STATE executing
STATE wake
RESULT True [dry-run] query_status {}
AUDIT ['command_start', 'command_success']
```

首次下载 tiny 模型时如果 Hugging Face 被墙，可先设置：

```powershell
$env:HF_ENDPOINT = "https://hf-mirror.com"
python -m voice --manual --local-asr-model tiny --dry-run --confirm --no-tts
```

注意：`small` 是默认模型，尚未下载；`tiny` 已用于验证。CPU 默认设备可避免 CUDA/cublas 缺失的问题。  
真实麦克风来说话、真实“你好助手”唤醒仍未实测；现在文本命令、TTS、真实打开 B 站（浏览器回退）、模拟音频 ASR 已验证。

## 5. 架构图

```text
┌─────────────────────────────────────────────┐
│ 语音入口（可选独立进程）                     │
│ 麦克风 / 快捷键 Ctrl+Alt+V / 托盘状态        │
└────────────────┬────────────────────────────┘
                 │ PCM 16k
┌────────────────▼────────────────────────────┐
│ 音频层 voice/audio.py                        │
│ OpenWakeWord / Porcupine → VAD → 语音片段     │
└────────────────┬────────────────────────────┘
                 │ ndarray / wav path
┌────────────────▼────────────────────────────┐
│ ASR voice/asr.py                             │
│ faster-whisper 本地优先 → 云端兼容接口 fallback│
└────────────────┬────────────────────────────┘
                 │ 文本
┌────────────────▼────────────────────────────┐
│ 意图 voice/nlu.py                            │
│ 规则优先 + LLM Function Calling schema        │
└────────────────┬────────────────────────────┘
                 │ CommandIntent
┌────────────────▼────────────────────────────┐
│ 执行 voice/executor.py                       │
│ 白名单 → 确认 → 超时 → 日志审计 → Handler      │
└────────────────┬────────────────────────────┘
                 │
┌────────────────▼────────────────────────────┐
│ Windows 适配（固定 handler）                  │
│ Popen(shell=False) / pycaw / PIL / pyautogui │
└─────────────────────────────────────────────┘
                 │
         TTS voice/tts.py + 托盘 voice/desktop.py
```

## 6. 模块划分

| 模块 | 大白话 | 技术关键词 |
| --- | --- | --- |
| `voice/config.py` | 配置和默认白名单 | `VoiceConfig` |
| `voice/models.py` | 命令和结果对象 | `CommandIntent` / `CommandResult` |
| `voice/nlu.py` | 听懂要干嘛 | 规则 + Function Calling schema |
| `voice/executor.py` | 门卫 + 执行员 | 白名单、确认、超时、审计 |
| `voice/controller.py` | 总流程 | `VoiceController` / `VoiceLoop` |
| `voice/asr.py` | 把声音转文字 | faster-whisper / OpenAI 兼容云端 |
| `voice/audio.py` | 麦克风、VAD、唤醒词 | sounddevice / OpenWakeWord / Porcupine |
| `voice/tts.py` | 让电脑说话 | pyttsx3 / Console fallback |
| `voice/desktop.py` | 托盘、快捷键、状态 | QSystemTrayIcon / keyboard |
| `tests/test_voice.py` | 文本 MVP 回归 | 不依赖麦克风/网络 |

## 7. 关键代码骨架

```python
# 规则优先，LLM 只负责兜底
intent = router.parse("把音量调到 50%")
# CommandIntent(name="volume_set", args={"level": 50})

# 白名单 + 确认 + 超时 + 审计
result = CommandExecutor(config, confirm=prompt).execute(intent)

# 真实语音
loop = VoiceLoop(mic, wake_detector, vad, asr, controller, config)
loop.run_once(stop_event)
```

## 8. 安全策略

- 只允许 `ALLOWED_COMMANDS` 五个 MVP 命令；`run_script` 不在 schema。
- 打开应用只允许 `allowed_apps` 映射到固定可执行文件。
- `subprocess.Popen(..., shell=False)`；不拼接用户字符串。
- 敏感命令（打开应用/音量/截图/输入文本）必须确认；默认拒绝。
- 输入文本、截图等参数日志脱敏；审计写 `data/voice/audit.jsonl`。
- 保存原始音频默认关闭；只记录事件和耗时。
- 本地 ASR/TTS 优先；云端 ASR 只有用户显式配置 URL/Key 后才用。
- 命令有 10 秒超时；失败/超时写日志，无破坏性回滚；`run_script` 后期另行设计 undo。
- 权限最小化：不提供任意文件、注册表、进程管理、管理员权限提升。

## 9. 开发排期

| 阶段 | 时间 | 交付 |
| --- | --- | --- |
| MVP 文本 + 白名单 + 审计 | 已完成 | `voice/`、`tests/test_voice.py` |
| 音频输入 + VAD + 手动说话 | 1–2 天 | sounddevice、VAD、按键监听 |
| 本地 faster-whisper | 1 天 | 模型缓存、识别结果 |
| 自定义唤醒词 | 2–5 天 | 录音、模型、阈值标定 |
| 云端 ASR 兜底 | 1 天 | 用户显式配置 |
| TTS + 托盘 + 快捷键 | 1–2 天 | pyttsx3 / tray |
| 真实评测与调优 | 3–7 天 | 唤醒延迟/准确率/误唤醒报告 |

## 10. 测试验收清单

```text
[x] 五个文本命令可解析
[x] 未知命令/run_script 被白名单拒绝
[x] 敏感命令拒绝确认时不执行
[x] 确认后 dry-run 成功
[x] 每次执行写 audit.jsonl
[x] Function Calling 只接受白名单 schema
[x] 缺少音频依赖明确报错
[ ] 真实麦克风唤醒延迟 <1.5s（待真实设备）
[ ] 100 条命令识别准确率 >90%（待录音集）
[ ] 静音/噪声误唤醒低（待录音集）
[ ] 断网基础命令可用（文本模式已可；真实 ASR/TTS 待验证）
```

当前自动化测试覆盖：

```text
python -m unittest discover -s tests -t .   # 87 项
python -m pyflakes ... voice
```

## 安装包说明

当前语音 MVP 是**源码可选模块**，真实音频依赖（OpenWakeWord/Porcupine、faster-whisper、pyttsx3 等）不随学习版安装包分发；需要在源码环境安装 `requirements-voice.txt` 后使用。无需这些依赖时，`--text-command --dry-run --confirm --no-tts` 可直接验收。

## 常见问题：没反应 / 看不到听到什么

### 点「开始唤醒」没反应

实际保存的配置是：

```text
enabled = true
wake_engine = porcupine
porcupine_access_key = ""
porcupine_keyword_path = ""
```

所以之前启动唤醒时抛的是：

```text
Porcupine 需要 access_key 与自定义 keyword_path
```

这不是麦克风没听到，而是**唤醒模型配置不完整，唤醒循环没有进入 listening**。  
现已修复：

- 点「开始唤醒」前先校验 AccessKey/关键词/OpenWakeWord 模型路径，不完整直接显示错误
- 错误信息保留在侧边栏，不再一闪而过
- 当前保存配置已把 `enabled` 关掉，并把 `local_asr_model` 从 `small` 改为已缓存的 `tiny`
- 没有唤醒模型时请先点「手动听一次」

### 看不到是否听到

侧边栏状态卡现在显示：

```text
状态：待命 / 请说话 / 识别中 / 执行中 / 启动失败
错误：...
麦克风实时电平：xx% (RMS ...)
最近识别：...
```

顶部「测试麦克风」按钮会录 1 秒，返回电平、RMS、峰值和设备名。  
「语音数据目录」里的 `voice_events.jsonl` 会记录 state / error / asr_result 事件。

### 测试麦克风时电平接近 0

本机实测默认输入和 Realtek 麦克风阵列 RMS 都只有约 `0.000015`（接近底噪），这表示当前系统没有收到有效人声。  
请检查：

1. 侧边栏设备选 `麦克风阵列 (Realtek(R) Audio)` 再点「测试麦克风」
2. 笔记本键盘/耳机线控是否物理静音
3. Windows 设置 → 隐私和安全性 → 麦克风 → 允许桌面应用访问麦克风
4. Windows 声音设置里输入设备和输入音量

代码已经能打开设备，但电平必须由你说话验证。

### 默认模型说明

默认本地 ASR 模型现改为 `tiny`（本机已缓存）；`small` 尚未下载。  
需要更高精度时在「语音」页把本地模型改成 `small`，并等待模型下载完成。

### 第二次测试：设备重名和 VAD 太低

事件日志出现：

```text
Multiple input devices found for '麦克风阵列 (Realtek(R) Audio)'
[1] MME, [5] Windows DirectSound, [9] Windows WASAPI
```

原因是旧配置保存了**设备名称**，而 Windows 同名输入设备有三个；sounddevice 不知道选哪个。  
已改为保存唯一设备编号（当前用户配置 `input_device="1"`），侧边栏设备列表也显示：

```text
[1] 麦克风阵列 (Realtek(R) Audio) · MME
[5] 麦克风阵列 (Realtek(R) Audio) · Windows DirectSound
```

同时旧配置 `vad_threshold=0.001` 低于环境底噪，VAD 会把环境声当人声，可能一直停在 listening；现已恢复默认 `0.015`，侧边栏最小值也改为 `0.005`。单次录音最长 10 秒，不会无限卡在 listening。

当前麦克风实测：设备可打开；一次 0.6 秒采样 RMS 可能接近 `0.000015`（当时没有有效人声），需要你说话时点「测试麦克风」看电平是否明显升高。
