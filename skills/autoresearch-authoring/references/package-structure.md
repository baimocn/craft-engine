# 题包结构与文件职责

> 来源：《AutoResearch 专家线下标注教程 V4》「构建 Repo」章节。
> 原则：按标准 Harbor 目录和入口组织；旧版目录名不再作为必交要求，但**运行目录、入口与 Compose 禁令仍须遵守**。

---

## 一、三目录总览

```
<task-package>/
├── workspace/
│   └── harbor_task/              # 真正会被 Agent 和 Verifier 使用的任务
├── expert_evidence/              # 专家侧证据（只交平台，不进 Agent 环境）
└── optimization_evidence/        # 优化面证据（B/R 成对跑分）
```

三者的**可见性边界**：
- `workspace/`：Agent 可见（其中 `harbor_task` 的公开部分）
- `expert_evidence/`：只交平台，**不挂载给 Agent**
- `optimization_evidence/`：只交平台，**不挂载给 Agent**

---

## 二、`workspace/harbor_task/` 结构

```
workspace/harbor_task/
├── task.toml                     # 任务元数据：separate、artifacts、资源与超时
├── instruction.md                # Agent 的任务权威说明
├── environment/                  # Agent 侧环境
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── starter/                  # 起始代码（只读）
│   │   └── ...
│   └── public_eval/              # 公开 Dev 评分入口（Agent 可见）
│       ├── grader.py
│       └── ...
├── solution/                     # Oracle / Reference（不暴露给 Agent）
│   ├── solve.sh
│   └── ...
├── reference/                    # 专家侧参考解（对 Agent 不可见）
│   └── ...
└── tests/                        # 正式 Verifier
    ├── Dockerfile                # 可选（复用 Solver 镜像时可省略）
    ├── test.sh                   # 正式评分入口
    ├── grader.py                 # 正式评分实现
    └── hidden_assets/            # Hidden 私有材料（可选目录名）
```

### 各文件职责

| 文件/目录 | 职责 | 可见性 |
|---|---|---|
| `task.toml` | 任务元数据：`artifacts`、资源、超时、`environment_mode="separate"` | 平台解析 |
| `instruction.md` | Agent 的任务权威说明（八部分，见 `templates.md`） | **Agent 可见** |
| `environment/Dockerfile` | Agent 镜像构建定义，context = `environment/` | 平台构建 |
| `environment/starter/` | 起始代码，构建时复制到 `/workspace/starter`（只读）与 `/workspace/solution`（可写） | **Agent 可见** |
| `environment/public_eval/` | 公开 Dev 评分入口，供 Agent 迭代 | **Agent 可见** |
| `solution/solve.sh` | Oracle 入口，证明题目可解 | 不暴露给 Agent |
| `reference/` | 专家参考解，用于难度标定 | **不可见** |
| `tests/test.sh` | 正式评分入口，Verifier 内执行 | 平台执行 |
| `tests/grader.py` | 正式评分实现，与 `public_eval/grader.py` 对齐指标与约束 | 平台执行 |
| `tests/hidden_assets/` | Hidden 私有材料（目录名不强制） | **不可见** |

---

## 三、`expert_evidence/` 结构

```
expert_evidence/
├── best_method/                  # 最终采用方法（唯一）
│   ├── README.md
│   ├── <源码>
│   ├── <模型>
│   └── ...
├── best_selection.json           # 方法选择依据（同 Public Dev 口径）
├── reverify/                     # 复验记录
│   └── ...
├── nop_trial/                    # NOP 自检记录
│   └── ...
├── run_summary.json              # 题包指纹汇总
└── expert_annotation.json        # 专家标注
```

### `best_method/` 要求

- 是**唯一**最终方法，不能放多个候选
- 必须可复现：含源码、模型、复现说明
- `best_selection.json` 声明的 winner 必须与 `best_method/` 实际代码一致
- 源码 SHA-256 必须可复算

---

## 四、`optimization_evidence/` 结构

```
optimization_evidence/
├── baseline_runs/
│   ├── seed_1/
│   │   ├── train.log
│   │   ├── result.json
│   │   └── model/               # 训练型任务
│   ├── seed_2/
│   └── seed_3/
├── reference_runs/
│   └── ...
└── comparison_summary.json      # 汇总统计
```

### 关键要求

- **seed 数量必须与协议一致**：协议声明 5 seed 就必须有 5 组，不能只交 3 组代表
- **Baseline 与 Reference 必须一一配对**
- **每个 seed 必须有 `train.log`**（训练型任务）
- **`comparison_summary.json` 必须从逐 seed `result.json` 复算**，不能手填

---

## 五、禁止项

| 禁止 | 原因 |
|---|---|
| 多份 `task.toml` | 平台 `prepare` 判「多任务根」拒收 |
| `docker_image` 字段 | 以 `environment/Dockerfile` 为准 |
| Compose 文件（4 种） | 正式运行不依赖 Compose |
| `storage_mb` | 内场不支持磁盘限额（observation-only，建议移除） |
| 禁网 / 网络白名单声明 | 当前内场不支持 |
| `__pycache__` / `*.pyc` | 污染官方四项指纹 |
| 符号链接 | 可信侧拒绝 |
| `expert_evidence/` 或 `optimization_evidence/` 挂载给 Agent | 会泄漏答案 |

---

## 六、打包规范

- 用 `bsdtar`（中文名不乱码）
- `.sh`：LF 行尾 + `0755`
- `.dockerignore`：`0644`
- 打包前 `diff -rq` 确认仅预期文件变化
- 打包后验证解压文件集一致
