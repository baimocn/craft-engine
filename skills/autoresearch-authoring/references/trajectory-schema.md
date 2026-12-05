# 轨迹与证据 Schema

> 来源：《AutoResearch 专家线下标注教程 V4》「执行 Agent 自迭代」+「整理轨迹与专家证据」章节。

---

## 一、双轨八字段轨迹（硬要求）

每轮必须写全 **8 个字段**：

| 字段 | 含义 | 示例 |
|---|---|---|
| `round` | 轮次编号 | `1`, `2`, ... |
| `policy_name` | 本轮方法名 | `"Calibrated Counterfactual Anchor"` |
| `method_summary` | 方法摘要（具体做了什么改动） | `"引入 in-sample 软回归替代硬 TD 目标"` |
| `status` | 状态 | `success` / `failure` / `timeout` |
| `score` | Public Dev 分数（未出分填 `null`） | `0.85` |
| `failure_reason` | 失败原因（成功填 `null`） | `"训练崩溃：CUDA OOM"` |
| `retained_best` | 是否保留为当前最佳 | `true` / `false` |
| `time` | 本轮耗时（秒） | `1240` |

### 规则

- **失败也保留记录**，不能删
- **未出分记 `null`**，并写明原因
- **两条轨迹分别整理**（模型 A / 模型 B），不能混在一起
- 两种模型组合**分别有效执行至少 10h**；各 ≥7h 例外仅限不涉及训练且单轮很短的任务，须满足全部例外证据条件

---

## 二、轨迹文件

```
expert_evidence/
├── trajectory_seed.json      # Seed Agent（模型 A）轨迹
├── trajectory_codex.json     # Codex（模型 B）轨迹
```

### 结构

```json
{
  "model": "<模型名>",
  "runtime": "Codex",
  "total_hours": 10.5,
  "effective_hours": 10.2,
  "rounds": [
    {
      "round": 1,
      "policy_name": "...",
      "method_summary": "...",
      "status": "success",
      "score": 0.85,
      "failure_reason": null,
      "retained_best": true,
      "time": 1240
    }
  ]
}
```

---

## 三、`best_method/` 要求

| 要求 | 说明 |
|---|---|
| 唯一性 | 只能有一个最终方法，不能放多个候选 |
| 可复现 | 含源码、模型、复现说明 |
| 身份绑定 | 源码 SHA-256 必须可复算 |
| 与选择依据一致 | `best_selection.json` 声明的 winner 必须与本目录实际代码一致 |

### 目录结构

```
expert_evidence/best_method/
├── README.md                  # 方法说明与复现步骤
├── MODEL_SHA_MANIFEST.json    # 模型文件哈希清单
├── <源码>
└── <模型>
```

---

## 四、`best_selection.json`

```json
{
  "selection_rule": "同 Public Dev 口径的质量门与聚合分数取最高",
  "winner": {
    "round": 84,
    "policy_name": "...",
    "dev_score": 86.54,
    "method_source_sha256": "<64位>"
  },
  "candidates": [
    {"round": 69, "dev_score": 85.2, "...": "..."}
  ]
}
```

### 红线

- **不能用最终 Hidden 反馈反复调优**（这是作弊）
- **不能把训练随机 seed 与 Seed Agent 模型名称混为一谈**
- **`method_source_sha256` 必须能对到实际文件**

---

## 五、`nop_trial/`

NOP（不操作）自检记录，证明「不改任何东西也能正常跑完并出分」。

```
expert_evidence/nop_trial/
├── verifier/
│   ├── reward.json
│   └── reward.txt
├── run_config.json
└── result.json
```

---

## 六、`reverify/`

复验记录，证明 `best_method/` 在当前合同下可复现。

```
expert_evidence/reverify/
├── track_<name>_reverify.json
├── track_<name>_verifier.log
└── track_<name>_reward/
    └── reward.json
```

---

## 七、八字段填写的常见错误

| 错误 | 后果 |
|---|---|
| 失败轮次直接删除 | 轨迹不完整，无法证明迭代过程 |
| `score` 填 0 而非 `null` | 会被误读为真实得分 0 |
| `retained_best` 全填 `true` | 逻辑矛盾 |
| `time` 填累计时间而非单轮 | 时长统计失真 |
| 两条轨迹混在一个文件 | 无法分别核对 |
| `method_summary` 写「优化了一下」 | 泛化，判不合格 |

---

## 八、时长核算

- **有效执行时长** = 实际在跑迭代的时间，**不含**排队、安装、构建故障、长时间阻塞
- **两种模型组合分别 ≥10h**，不能相加
- **例外 ≥7h**：仅适用于不涉及训练且单轮迭代很短的任务，且须满足：
  - 有明确证据证明单轮迭代确实很短
  - 有明确的非训练性质说明
  - 全部例外证据条件齐备
- **容器应能稳定存活至少 12h**，这是环境稳定性目标，独立于有效迭代时长

> ⚠️ 启动词里的旧「12h 且大于 15 轮」**不再作为统一门槛**。
