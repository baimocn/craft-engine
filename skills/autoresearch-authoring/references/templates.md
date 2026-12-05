# 字段级模板（task.toml / instruction.md / run_summary.json）

> **重要**：本模板已按**现行验收口径**（`0.5.6-current.2` + rev 819）改写，与教程 V4 的示例有差异。
> 差异点用 `⚠️` 标出，完整对比见 `current-policy-deltas.md`。

---

## 一、`task.toml`

```toml
artifacts = ["/workspace/solution"]     # ⚠️ 现行：必须显式声明，只移交候选

[task]
name = "autoresearch/<task-name>"      # ⚠️ 现行：必须 <org>/<name>
title = "<题目标题>"
version = "1.0.0"
description = "<一句话描述>"
difficulty = "easy|medium|hard"
category = "ml-modeling"
task_id = "<task-id>"
language = "python"
metric = "score"
metric_direction = "maximize"

[agent]
timeout_sec = 43200                    # 须容纳有效迭代要求

[environment]
docker_image = ""                      # ⚠️ 现行：必须留空（以 Dockerfile 为准）
cpus = 16                              # ⚠️ 现行：建议不写，平台默认 32 核
memory_mb = 65536                      # ⚠️ 现行：建议不写，平台默认 64GB
gpus = 1                               # CPU 题改 0
gpu_types = ["H20", "<实际运行卡>"]     # ⚠️ 现行：第二项必须与实测卡一致
build_timeout_sec = 3600

[verifier]
timeout_sec = 3600
environment_mode = "separate"          # ⚠️ 现行：必须 separate

[verifier.environment]
docker_image = ""                      # ⚠️ 现行：必须留空
cpus = 8                               # 建议不写
memory_mb = 32768                      # 建议不写
gpus = 0                               # 评分用 CPU；需 GPU 时填
gpu_types = []                         # 仅 gpus > 0 时填
build_timeout_sec = 3600
```

### 检查清单

- [ ] `artifacts` 恰好是 `["/workspace/solution"]`
- [ ] `[task].name` 含 `/`
- [ ] `environment_mode = "separate"`
- [ ] `gpu_types[1]` 与正式 B/R `result.json` 实测卡一致
- [ ] 无 `docker_image` 实际值
- [ ] 无 `storage_mb`（或已知为 observation-only）
- [ ] 无 Compose 文件

---

## 二、`instruction.md`

必须覆盖以下八部分（标题可调整，内容必须完整）：

```markdown
# <Task Title>

## Goal
给定什么、产出什么、优化哪个指标及方向；一句话定义合法提交。

## Task Setting
环境、Starter/Baseline、Public/Dev 迭代方式、Hidden 隔离。

## Data & Assets
数据来源、切分方式、公开/私有边界。

## Submission Contract
- 提交目录：`/workspace/solution`
- 必须文件：<列出>
- 文件格式：<列出>
- 禁止：符号链接、`.pyc`、超出大小限制

## Scoring
- 主指标：<名称>
- 方向：maximize / minimize
- 公式：<归一化公式>
- 质量门：<阈值>
- 锚点：B = <值>，U = <值>

## Allowed Scope
⚠️ 必须明确写出**方法级**修改范围（非仅超参）：
- 允许：目标函数形式、采样/更新规则、模型模块、推理策略
- 不允许：修改评分器、访问 Hidden、伪造结果

## Forbidden
- 不得访问 `/tests/` 或 Hidden 材料
- 不得修改评分器
- 不得使用外部数据或预训练权重（除非明确允许）

## Runtime & Budget
- 单轮预算：≤7200 秒
- Agent 总时长：<值>
- 评分阶段：<值>
```

### 披露检查（现行 P0）

以下硬门必须在 `instruction.md` **默认/普通模式**段落明文写出：

| 硬门类型 | 必须写清 |
|---|---|
| 跨成员等视图数 | 「所有 members 必须声明相同数量的 views」 |
| 成员数上限 | 「members ≤ N」 |
| 检查点总大小 | 「所有 checkpoint 合计 ≤ N GiB」 |
| 源码大小上限 | 「每个源文件 ≤ N bytes/characters」 |
| 文件扫描范围 | 「扫描哪些扩展名/目录」 |
| 名字白名单/黑名单 | 「哪些名字会被拒绝」 |

> ⚠️ **不能只写在 `public_eval/` 代码里**。官方只认 `instruction.md`。

---

## 三、`run_summary.json`

```json
{
  "schema_version": 1,
  "task_id": "<task-id>",
  "status": "delivered_nop_trial_passed",
  "task_binding": {
    "hash_profile": "harbor-task-inputs-v1",
    "task_content_sha256": "<64位十六进制>"
  },
  "agent_execution": [
    {
      "runtime": "Codex",
      "model": "<模型名>",
      "duration_hours": 10.5,
      "effective_hours": 10.2,
      "task_binding": {"task_content_sha256": "..."}
    },
    {
      "runtime": "<另一模型>",
      "model": "<模型名>",
      "duration_hours": 10.2,
      "effective_hours": 10.0,
      "task_binding": {"task_content_sha256": "..."}
    }
  ],
  "validation": {
    "baseline_passed": true,
    "reference_passed": true,
    "optimization_evidence_complete": true
  }
}
```

### 关键字段

- `task_binding.task_content_sha256`：官方四项受检输入的指纹，**必须与实测一致**
- `agent_execution[].duration_hours`：两种模型组合各自有效执行时长（≥10h，或 ≥7h 满足例外）
- `validation`：三项必须全 `true`

---

## 四、`expert_annotation.json`

```json
{
  "task_id": "<task-id>",
  "optimization_surface": "<优化面描述>",
  "baseline": {
    "method": "<Baseline 方法>",
    "source": "<源码路径>",
    "mean": "<均值>",
    "sigma_b": "<标准差>"
  },
  "reference": {
    "method": "<Reference 方法>",
    "source": "<源码路径>",
    "mean": "<均值>"
  },
  "formal_seeds": [1, 2, 3],
  "protocol": "<协议描述>",
  "quality_gates": {
    "G01": "PASS",
    "G02": "PASS",
    "G03": "PASS"
  },
  "normalization": {
    "baseline": 0.0,
    "reference": 0.25,
    "upper": 489.3319,
    "band": [0.15, 0.8]
  }
}
```

---

## 五、`comparison_summary.json`

```json
{
  "schema_version": 2,
  "status": "PASS",
  "seeds": [1, 2, 3],
  "baseline": {
    "method": "<Baseline 方法>",
    "mean": 0.053252,
    "sigma_b": 0.063992,
    "sigma_b_definition": "stdev of per-seed values, n-1"
  },
  "reference": {
    "method": "<Reference 方法>",
    "mean": 122.354071
  },
  "gate": {
    "delta": 122.300819,
    "sigma_b": 0.063992,
    "delta_over_sigma_b": 1911.2,
    "verdict": "PASS"
  },
  "upper": 489.3319,
  "normalization": {
    "formula": "(R - B) / (U - B), maximize",
    "reference_normalized": 0.249961,
    "official_band": [0.15, 0.8],
    "in_band": true
  }
}
```

> `comparison_summary.json` 必须由脚本从逐 seed `result.json` 复算生成，**禁止手填**。`check_quality_gates.py` 会交叉验证。
