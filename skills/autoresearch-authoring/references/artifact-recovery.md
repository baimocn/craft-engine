# GPU 产物回收完整性核验手册

> 核心问题：Agent 在 GPU 上跑完了，但交到 Verifier 手里的东西**不一定完整**。
> 本文件把「产物回收」拆成三层核验，每层都有可执行检查点。

---

## 一、为什么这是硬门槛

在真实返修中出现过多类「看起来跑完了、实际交不全」的情况：

| 现象 | 根因 | 后果 |
|---|---|---|
| Verifier 报 `FileNotFoundError` | `artifacts` 只声明了 `/workspace/solution`，但模型被写在 `/tmp` | 无分，判可信故障 |
| 分数是上轮的 | 训练失败但旧 `results.json` 未清理 | 误读上轮成绩 |
| 候选在本地能跑、Verifier 跑不了 | 依赖装在 Agent 临时环境，未进 Verifier 镜像 | `ModuleNotFoundError` |
| 权重加载形状不匹配 | checkpoint 路径未声明、Verifier 读到了旧权重 | `ARCHITECTURE_ERROR` |
| 提交物混入 `.pyc` / 符号链接 | 打包时未清理 | 指纹失配或安全拒绝 |

---

## 二、第一层：声明层（`task.toml`）

### 2.1 硬规则

```toml
# 顶层字段：只移交候选及其运行必需产物
artifacts = ["/workspace/solution"]
```

- **统一使用 `/workspace/solution`**，多文件实现放在该目录及子目录内。
- **只传**符合提交合同的代码、模型与配置。
- **不传**：`/logs`、`reward.json`、评分器、`reference/`、整个工作区。
- 训练型任务若最终依赖 checkpoint，**必须放在 `artifacts` 声明面内**，不能留在未声明的临时路径。

### 2.2 一致性检查（三处必须同步）

若调整提交路径，必须同时改：

1. `instruction.md` 的「提交契约」段
2. `task.toml` 的 `artifacts`
3. `tests/` 评分脚本的读取路径

**只改一处 = 埋雷。**

### 2.3 权限与卫生

- `.sh` 必须 `0755` + LF 行尾
- `.dockerignore` 必须 `0644`
- **禁止** `__pycache__` / `*.pyc`
- **禁止** 符号链接（可信侧会拒绝）

---

## 三、第二层：移交层（Harbor 行为）

### 3.1 标准流程

```
Agent 容器运行
  ↓ 结束前：把 Dev 选出的最佳候选及必需文件放回 /workspace/solution
  ↓ Agent 结束
Harbor 按 artifacts 收集提交物
  ↓ 在独立 Verifier 的同名路径恢复
Verifier 容器：bash /tests/test.sh
  ↓ 读取 /workspace/solution
评分脚本：写 /logs/verifier/reward.json
```

### 3.2 核验点

| 核验点 | 检查方法 |
|---|---|
| artifacts 路径与 Verifier 读取路径一致 | `grep -n "artifacts" task.toml` vs `grep -n "workspace/solution" tests/*.py` |
| Verifier 依赖是否在镜像中 | 检查 `tests/Dockerfile` 或复用的 Agent 镜像是否装了全部依赖 |
| 是否继承了 Agent 临时装包 | Verifier 镜像构建时**不应**依赖 Agent 运行时 `pip install` 的产物 |
| 目录结构是否保持 | `artifacts` 是目录时，Verifier 恢复后内部结构必须一致 |

### 3.3 常见陷阱

- **复用 Solver 镜像**：必须核对 `tests/` 的运行时上传来源，不能假设 Agent 装的包还在。
- **专用 Verifier 镜像**：`context=tests/`，`COPY` 来源相对 `tests/`，不要越界复制。
- **不假设启动 cwd**：`test.sh` 里所有路径用绝对路径。

---

## 四、第三层：证据层（回收后核验）

### 4.1 每个正式 seed 必须齐全

```
optimization_evidence/
├── baseline_runs/
│   ├── seed_1/
│   │   ├── train.log              # 训练日志（含最终指标）
│   │   ├── result.json            # 结构化结果
│   │   └── <checkpoint if training>
│   └── seed_2 ... seed_N
├── reference_runs/
│   └── ...
└── comparison_summary.json        # 汇总统计
```

### 4.2 完整性判定

| 检查项 | 通过条件 |
|---|---|
| seed 数量 | 协议要求 N 个就必须有 N 个（不能只交 3 个代表） |
| 每组配对 | Baseline 与 Reference 的 seed 一一对应 |
| 日志完整 | `train.log` 含训练过程与最终指标，不是空文件或只有一行 |
| 结果可解析 | `result.json` 是合法 JSON，含 `metric` 与 `seed` |
| 汇总一致 | `comparison_summary.json` 的均值/标准差与逐 seed 复算一致 |
| 指纹一致 | `run_summary.json` 的 `task_content_sha256` 与实测一致 |

### 4.3 `run_summary.json` 四项指纹

官方 `task_fingerprint.py` 基于四项受检输入计算：
- `environment/task.toml`
- `environment/`
- `tests/`
- `instruction.md`

**任何一处改动后，四项指纹必须刷新**，否则静态质检直接 P0 拦截。

### 4.4 证据链闭合

```
expert_evidence/
├── best_method/           # 最终方法（含源码、模型、复现说明）
├── best_selection.json    # 选择依据（同 Public Dev 口径）
├── reverify/              # 复验记录
├── nop_trial/             # NOP 自检记录
└── run_summary.json       # 题包指纹汇总
```

要求：
- `best_selection.json` 声明的 winner 方法必须与 `best_method/` 实际代码一致
- `best_method/` 的源码 SHA-256 必须可复算
- 复验记录必须对应实际跑分，不能是重算值冒充原始结果

---

## 五、程序化校验契约

`scripts/check_artifact_recovery.py` 读取题包，输出三类结论：

| 结论 | 含义 |
|---|---|
| `PASS` | 三层全部通过 |
| `INCOMPLETE` | 缺证据（不是失败，但没有证据就不能算通过） |
| `FAIL` | 明确违规（如 artifacts 缺失、路径不一致、混入 .pyc） |

### 5.1 校验内容

**声明层**
- `task.toml` 是否存在且能解析
- 顶层 `artifacts` 是否为 `["/workspace/solution"]`（或等价声明）
- 是否声明了禁止的路径（`/logs`、`reward`）

**移交层**
- `tests/test.sh` 是否存在
- 评分脚本是否读取 `/workspace/solution`
- Verifier 依赖声明是否完整

**证据层**
- `optimization_evidence/` 下 seed 目录数量
- `comparison_summary.json` 是否存在且可解析
- `run_summary.json` 指纹字段是否齐全
- 是否存在 `.pyc` / `__pycache__` / 符号链接

### 5.2 输出格式

```json
{
  "overall": "PASS | INCOMPLETE | FAIL",
  "declaration": {"status": "...", "issues": []},
  "handover": {"status": "...", "issues": []},
  "evidence": {"status": "...", "issues": []},
  "details": {...}
}
```

---

## 六、真实案例对照

| 题 | 问题 | 教训 |
|---|---|---|
| 0340-v42 | 打包混入 `tests/__pycache__/evaluate_verify.cpython-314.pyc` | 打包前必须清 `.pyc`，否则指纹失配 |
| 2001-v65 | `starter/evaluate.py` 丢 `seq_len`，合法候选 Dev 崩溃 | 公开 Dev 与正式 Verifier 必须同构 |
| 0823-v56 | `submission_contract.py:689` 等视图数未在题面披露 | 硬门必须在 `instruction.md` 明文写 |
| 2768-v34 | `.sh` CRLF 导致容器内不可执行 | 打包前统一 LF |
