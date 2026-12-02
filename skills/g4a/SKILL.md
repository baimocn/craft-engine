---
name: g4a
version: 1.0.0
description: >-
  Gemini 4 Agents (g4a)：基于 Neon（规划/验收）、Hydrogen（并行窄步执行）、Carbon（长程深潜）的三席编排与省 Token 协议。
  当开发或审查 Gemini 4 API / Interactions API / ADK 2.0 多代理应用、配置 thinking_level / 隐式缓存 / 长解码，或在本地多子代理任务中希望按三席分工大幅节省推理与上下文 Token 时激活。
---

# `g4a` · Gemini 4 三席编排与省 Token 协议

> **One agent, three seats**：`Neon` 规划与验收，`Hydrogen` 并行跑单步，`Carbon` 啃长程硬骨头。
> 本文件已浓缩全部路由与省流规则；**仅在编写 SDK 代码或复制标准 Schema / Prompt 时**再按需读取 [`references/api-templates.md`](references/api-templates.md)。

## 1. 三席职责、思考档位与计费基线

三模型共享 **`1,048,576` tokens（输入 + 输出合计）** 上下文预算，前缀满 **`4,096+` tokens** 自动触发隐式缓存（区域：`global` / `us` / `eu`）：

| 席位 | Model ID | 核心职责 | 默认思考档 | 可选档位与省流调优铁律 | 参考单价 (1M in / out) |
|---|---|---|---|---|---|
| **01 Planner + Verifier** | `gemini-4-neon` | 拆解 3–6 步计划；汇合验收判 `pass` 或给精确 `revise` 修复点 | `HIGH` | `LOW` → `XHIGH`；常规多步循环保 `HIGH`，最复杂跨多文件才升 `XHIGH`，路由/分类一律降 `LOW` | \$3 / \$15（缓存 \$0.15） |
| **02 Parallel Worker** | `gemini-4-hydrogen` | 低延迟并行执行单个窄域步骤（日常编码、企业工具流） | `HIGH` | `LOW` → `XHIGH`（注意默认由旧版 `MEDIUM` 升为 `HIGH`）；**延迟敏感工具轮次显式降 `MEDIUM`**，高吞吐分类/抽取降 `LOW` | \$1.50 / \$7.50 |
| **03 Deep Worker** | `gemini-4-carbon` | 仅接手 `Neon` 标为最难的单步深水区（跨文件重构、架构、安全挖洞、科研/法务/金融） | `MEDIUM` | `LOW` → `HIGH`（**无 `XHIGH`！**）；常规编码与工具调用保 `MEDIUM`，仅架构设计/多文件攻坚/漏洞发现升 `HIGH` | \$4 / \$20 |

## 2. 六条硬核省 Token 纪律

1. **同线程链式传参，零重复发计划**：在 Interactions API 中用 `store=True` 保存 `Neon` 计划，下游 `Hydrogen` 仅传 `previous_interaction_id=plan.id` 与单句指令（如 `"Do step 1 of the plan."`），严禁把长计划与历史文本重新拼接重发。
2. **一工一步一白名单，失败两次即停**：严禁把整道大题丢给 Worker。每次派发只给 **1 个步骤 + 允许读写的文件路径白名单 + 1 条验收命令**；工具调用连续失败 2 次立即停机回报错误，禁止盲目循环重试烧 Token。
3. **锁死 `4,096+` 前缀吃隐式缓存**：保持 `system_instruction`、工具声明与内置工具在会话/续写段之间完全固定（`Neon` 命中缓存输入成本降 95%）。
4. **按轮次压降思考预算**：推理 Token 直接计入 `max_output_tokens` 与输出账单。路由/提取锁 `LOW`，`Hydrogen` 工具执行轮次主动压回 `MEDIUM`，把 `HIGH` / `XHIGH` 留给真正的规划裁决与跨文件难题。
5. **MCP 延迟挂载 + 富媒体走 `FunctionResponse`**：远端 MCP 工具启用 `defer_loading` 避免首轮全量塞入 Schema；PDF、Office、图片、音视频统一放进工具返回的 `FunctionResponse`（绝不另起新 `user` 轮塞附件；视频在设 `media_processing="agentic"` 前保持静态省流）。
6. **用工具与 Schema 记状态，砍掉散文复述**：调用工具前通过 `update(previous_step, plan, next_step)` 函数记录状态演进；返回结果用 `response_mime_type="application/json"` + `response_schema` 强约束输出，不写寒暄与车轱辘总结。

## 3. 四条 `HTTP 400` 必炸禁区（写代码必查）

- **禁用废弃参数**：传 `thinking_budget` 或 `thinking_level="MINIMAL"` 直接触发 `HTTP 400`；不要传 `temperature`（会被忽略或拒绝，一律靠 `response_schema` 塑形）。
- **Carbon 档位越界**：对 `gemini-4-carbon` 传 `thinking_level="XHIGH"` 必报错（最高仅支持 `HIGH`）。
- **并行调用签名与顺序错位**：单轮并行 `functionCall` 中**仅第 1 个调用携带 `thought_signature`**，后续轮次必须原样回放 `thought_signature`，且同一模型轮的所有结果必须在同一用户轮按**完全匹配的 `id`、`name` 与顺序**回传，否则 `HTTP 400`。
- **长解码中途变配**：前台单段上限为流式 `65,536` / 非流式 `32,768` tokens；`Carbon` 跑最高 `1,048,576` tokens 超长输出须走 `v1beta1`（跟进 `continuation_token` 或设 `background=True, store=True`），续写段之间改动 `model`、`system_instruction`、`thinking_level` 或函数声明直接返回 `HTTP 400`。

## 4. 在 Antigravity / 本地多代理中的直接落地

- **主控（对应 `Neon`）**：先列 3–6 步极简计划，每步写明「执行席位（快速 Worker / 深潜 Job）+ 允许触碰文件 + 验收检查命令」；收到子代理回报后只判 `pass` 或给出精确到行号的 `revise` 指令。
- **并行窄步（对应 `Hydrogen`）**：独立子步骤优先用 `invoke_subagent(..., Model="flash")` 或 `run_workflow` 并行派发，Prompt 严控在百字内（路径白名单 + 验收命令 + 失败两次停机回报 JSON）。
- **深水区攻坚（对应 `Carbon`）**：仅将最复杂的单步架构推演、根因取证或跨模块迁移留在高阶模型深入执行，绝不用高阶重模型跑机械搬运与格式清洗。
