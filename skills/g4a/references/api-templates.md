# Gemini 4 Agents (`g4a`) · SDK 代码、Schema 与标准提示词模板

> 本文件仅在编写/审查 Gemini 4 API / Interactions API 代码或复制三席标准英文 Prompt 时按需加载。

## 1. Neon → Hydrogen 同线程链式派发（省去重发计划）

```python
# Neon 生成计划并持久化（store=True）
plan = client.interactions.create(
    model="gemini-4-neon",
    input=task,
    store=True,
)

# Hydrogen 通过 previous_interaction_id 直接共享前序上下文，零重复喂入计划
step = client.interactions.create(
    model="gemini-4-hydrogen",
    input="Do step 1 of the plan.",
    previous_interaction_id=plan.id,
)
```

## 2. Hydrogen 单轮降档与结构化输出（禁用 `temperature` / `thinking_budget`）

```python
from google.genai import types

config = types.GenerateContentConfig(
    thinking_config=types.ThinkingConfig(thinking_level="MEDIUM"),
    response_mime_type="application/json",
    response_schema=StepReport,
)
# 切勿传 temperature 或 thinking_budget（会被忽略或触发 HTTP 400）
```

## 3. Carbon `v1beta1` 后台超长解码（突破单段 65,536 上限至 1,048,576）

```python
# 需使用 v1beta1；续写段之间严禁改动 model / system_instruction / thinking_level / tools
job = client.interactions.create(
    model="gemini-4-carbon",
    input=deep_step,
    store=True,
    background=True,
)
```

## 4. 状态记录工具 `update` 与单步回报 `StepReport` Schema

```json
{
  "name": "update",
  "description": "Log agent state transitions before executing tool calls.",
  "parameters": {
    "type": "OBJECT",
    "properties": {
      "previous_step": { "type": "STRING" },
      "plan": { "type": "STRING" },
      "next_step": { "type": "STRING" }
    },
    "required": ["previous_step", "plan", "next_step"]
  }
}
```

```json
{
  "title": "StepReport",
  "type": "OBJECT",
  "properties": {
    "step": { "type": "INTEGER" },
    "files_changed": { "type": "ARRAY", "items": { "type": "STRING" } },
    "commands_run": { "type": "ARRAY", "items": { "type": "STRING" } },
    "result": { "type": "STRING", "enum": ["pass", "fail"] },
    "notes": { "type": "STRING" }
  },
  "required": ["step", "files_changed", "commands_run", "result", "notes"]
}
```

## 5. 官方三席精简英文启动提示词（Starter Prompts）

### 01 · Neon（Planner + Verifier）
```text
You are the planner. Read the task and the attached files, then write a numbered plan of 3 to 6 steps. For each step name the owner (worker or deep job), the files it may touch and the check that proves it done. When workers report, verify each step and answer pass or revise with the exact fix.
```

### 02 · Hydrogen（Scoped Fast Worker）
```text
You are worker B. Do step 2 of the plan and nothing else. You may edit src/api/** and tests/api/**. Return JSON with step, files_changed, commands_run, result (pass or fail) and notes. If a tool call fails twice, stop and report what failed.
```

### 03 · Carbon（Long-Horizon Deep Worker）
```text
You are the deep worker. Use the repository files and the plan to design step 4, the storage migration. Map dependencies, compare two approaches and return stages with an acceptance check for each. List every assumption that would change the plan. Do not edit files.
```
