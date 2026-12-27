# 独立项目提示词：情感模型训练

> 用途：这是一个**独立项目**的启动提示词，不属于 Study-AI 学习应用。
> 可直接复制给新的 AI 编程会话；不要在本项目里导入 Study-AI 的模型、工具或记忆。

## 项目目标

你是一个 AI 工程师，请帮我从零建立一个独立的 **Emotion Model Lab** 项目。目标不是训练一个替代 DeepSeek 的通用大模型，而是训练/评测一个小型的、可解释的情感状态模型与表达策略模型，供另一个产品单独接入。

请按“最小可运行 → 有评测 → 再扩展”的顺序落地，不要直接训练大语言模型。

## 必须遵守的边界

- 不宣称模型具有真实意识、真人情感或医学诊断能力。
- 不做心理咨询、危机干预、疾病诊断；遇到医疗/安全内容只输出“请寻求专业帮助”。
- 不使用“你不理我我就消失”等操控、内疚、依赖诱导话术。
- 不绕过模型/平台安全策略。
- 数据集必须脱敏；未经同意不使用私人聊天；记录数据来源和许可证。
- 不把“情感状态”当作事实标签，只把它当作可观测、可回退的估计值。
- 训练目标不是让模型“更像人”，而是让情感估计更准确、表达更稳定、可测试。

## 输出目标

模型接收：

```text
用户文本
最近 N 轮对话
时间间隔
可选的应用事件（完成任务 / 失败 / 被取消）
```

输出结构化 JSON：

```json
{
  "appraisal": {
    "relevance": 0.0,
    "goal_congruence": 0.0,
    "agency": "user|self|other|unknown",
    "norm_compatibility": 0.0
  },
  "core_affect": {
    "valence": 0.0,
    "arousal": 0.0,
    "trust": 0.0,
    "attachment": 0.0,
    "curiosity": 0.0,
    "stability": 0.0
  },
  "needs": ["connection", "competence"],
  "regulation": {
    "strategy": "none|reframe|distract|seek_support|boundary",
    "intensity": 0.0
  },
  "expression": {
    "tone": "warm|neutral|playful|calm",
    "must_include": [],
    "must_avoid": []
  },
  "confidence": 0.0
}
```

数值全部限制在 `[0, 1]` 或允许的枚举值；低置信度时必须降低强度，而不是编造。

## 推荐架构

不要从零训练通用语言模型。先搭分层系统：

```text
文本/事件
  → 评价特征提取（规则 baseline）
  → 小型文本编码器（可选）
  → 评价分类 / 情感维度回归
  → 状态转移与衰减
  → 需求推断
  → 表达策略
  → 独立适配层（Study-AI 不接入）
```

第一阶段：

- 规则 baseline：关键词、疑问/命令、任务成功/失败、时间间隔。
- 状态机：事件 → 评价 → 数值变化 → 向基线衰减。
- 单元测试与可视化。

第二阶段：

- 一个小型中文文本编码器（BERT/小型 Transformer，或可用的小开源 encoder）。
- 做多任务分类/回归：valence、arousal、trust、attachment、curiosity、stability。
- 使用明确标签体系，标注一致性检查。

第三阶段：

- 若数据足够，再考虑 LoRA 微调小模型（0.1B–1B）做表达层，而不是从零预训练。
- 评测表达是否更稳定、是否减少机械拒答、是否避免操控。

## 数据要求

每条样本至少包含：

```text
id
text
history（脱敏）
event_type
labels（各维度或策略）
confidence
source
license
split（train/dev/test）
```

数据切分按“对话/用户”分组，防止同一对话泄漏到训练集和测试集。

数据来源优先级：

1. 经同意的合成场景；
2. 有许可证的公开情感语料；
3. 自己标注的小规模数据；
4. 教师模型生成候选（必须人工校验，不能直接当真值）。

不要直接把网页全文抓来训练；不要未经许可使用用户聊天记录。

## 评测要求

至少报告：

- 各情感维度的 MAE / 相关系数；
- 表达策略分类准确率 / 混淆矩阵；
- 拒答率、机械回复率；
- 低置信度时是否正确降低强度；
- 不同时间间隔下的状态衰减；
- 人工盲评：温暖度、边界感、操控性、一致性；
- 延迟与显存/CPU 占用。

必须保留一个不参与调参的测试集。

## 计划交付物

```text
emotion-model-lab/
  README.md
  data/
  src/
    features/
    model/
    state/
    policy/
    eval/
  tests/
  notebooks/
  reports/
  configs/
```

先交付：

1. 一个可运行的规则 baseline；
2. 一个数据 schema 与样例数据；
3. 一个评测脚本；
4. 一个模型卡（训练数据、限制、不适用场景）；
5. 可选的小型 encoder 训练脚本。

## 第一步请这样做

1. 先检查当前环境；
2. 创建最小项目骨架；
3. 实现规则 baseline 与状态转移；
4. 添加 5–10 个合成样例的单元测试；
5. 输出 README、评测报告和模型卡模板；
6. 再询问是否需要进入 encoder 训练阶段。

不要在本项目中修改 Study-AI；不要添加“培养舱/人格宪法/意识”等功能到学习应用。
