<p align="center">
	<img src="VeriTax.jpg" alt="VeriTax" width="180"/>
</p>

# Flash 4选项问题 — 调研笔记与解决方案

> This memo is intentionally kept as a focused public engineering note.
> It preserves one concrete model-behavior failure that materially affected product correctness.

## 问题描述

用户在 TG Bot 说 "运行demo" 后，Flash 显示 4 个场景选项：
1. 全流程演示 (Master Pipeline)
2. 日本税务合规 (Japan Compliance)  
3. TLH 策略优化 (Optimizer)
4. 持续监控演示 (Continuous Monitoring)

**期望行为**：只显示 2 个选项 (A) 一次性税务审查 (B) Continuous Mode。

**根因**：Flash 将 SKILL.md Step 1 中的 (A)/(B) 模板视为"参考"而非"逐字输出"，自行创造性地拆分为 4 个场景。经 codebase grep 确认，4 个选项不存在于任何代码中，100% 为 Flash 编造。

## 调研来源

1. **Google Gemini 3 提示设计策略**（ai.google.dev, 2026-03-15 更新）
2. **Google Gemini 结构化输出文档**（ai.google.dev）
3. **Anthropic Claude Prompting Best Practices**（platform.claude.com）
4. **OpenClaw Skills 文档**（docs.openclaw.ai/tools/skills）
5. **OpenClaw System Prompt 文档**（docs.openclaw.ai/concepts/system-prompt）
6. **OpenClaw Agent Loop 文档**（docs.openclaw.ai/concepts/agent-loop）

## 关键发现

### Gemini 3 Flash 官方最佳实践
- **XML 标记分隔**：使用 `<role>`, `<constraints>`, `<task>` 等标记分隔提示不同部分，减少误解。
- **少样本示例**：在 `<example>` 标签中放入 3-5 个示例是最可靠的输出格式控制手段。
- **部分补全策略**：提供输出开头，让模型按格式补全——可强制格式一致性。
- **事实锚定**：可在系统指令中声明 "不在上下文中的信息视为不真实"，防止编造。
- **关键约束前置**：将行为限制、角色定义、格式要求放在最开头。
- **温度 0.3**：当前已设为低温，但 Gemini 3 建议保持 1.0；不修改以免引入新问题。

### Anthropic 通用最佳实践（跨模型适用）
- **说"做什么"比"不做什么"更有效**：正面约束优于负面约束。
- **XML 标签消除歧义**：`<instructions>`, `<constraints>`, `<example>` 明确区分指令和上下文。
- **少样本示例包在 `<example>` 标签中**：模型能可靠区分示例和指令。
- **角色 + 格式约束组合**：先定义角色，再给精确格式，最有效。

### OpenClaw 架构限制
- SKILL.md 的 `description` 字段注入到系统提示的 `<available_skills>` 列表中。
- SKILL.md 正文（instructions）是模型 on-demand `read` 加载的，不在系统提示中。
- OpenClaw 无内置 "强制模板" 或 "结构化输出 schema" 机制。
- `command-dispatch: tool` 可绕过模型直接调度工具，但不适用于需要多步交互的 CM 流程。
- Gemini API 支持 `response_json_schema` + `enum` 强制输出，但 OpenClaw 不暴露此接口。

## 解决方案：A+B 双保险

### 方案 A：SKILL.md 三层 prompt 约束

在 Step 1 的 demo 分支中添加：

**第一层 — `<required_output>` 逐字输出模板**：
用 XML 标签包裹精确文本，明确标注"你必须逐字输出此文本"。

**第二层 — `<forbidden_output>` 负面示例**：
展示 Flash 之前犯的错（4选项），标注"以下是错误输出，绝对禁止"。

**第三层 — 枚举约束声明**：
"你的回复只能包含 required_output 中的精确文本。不允许改写、拆分、增加选项。选项数量固定为 2。"

### 方案 B：menu.py 工具兜底

创建 `skills/master-claw/menu.py` 脚本，输出精确菜单文本。
SKILL.md 指示 Flash 先 exec menu.py，然后 verbatim 转发其输出。
即使 Flash 忽略 prompt 约束，工具输出也是确定性的。

## 实施状态

- [x] 研究文档编写
- [x] SKILL.md Step 1 三层约束重写
- [x] menu.py 工具创建
- [x] 部署到 WSL
- [x] TG Bot 验证
