---
name: autoresearch-authoring
version: 1.0.0
description: >-
  AutoResearch / Harbor 论文题包的「出题工程」Skill：从任务卡与论文出发，完成题目设计、Harbor 题包构建、Baseline/Reference 复现、Agent 双轨自迭代、专家证据整理到最终交付的全流程，并对两道硬门槛做程序化判定——① 题目是否达到质量门槛（G01 方法优化面 / G02 合理 Baseline / G03 提升充分性），② GPU 上跑完后的产物是否回收完整（artifacts 移交 / Verifier 读取 / 证据链闭合）。
  当用户要求「出一套 AutoResearch 题」「把这篇论文做成评测题包」「按标注教程做 Harbor task」「检查题目质量门槛是否达标」「核验 GPU 跑完的产物是否交全」，或需要 S1/S2/S3 模式出题、变体设计、expert_evidence/optimization_evidence 整理时激活。纯验收他人已做好的题包请用 adversarial-engineering-qa，不激活本 Skill。
---

# AutoResearch 出题工程（`autoresearch-authoring`）

本 Skill 覆盖**从任务卡到可提交题包的全流程**，并把两道最容易翻车的硬门槛做成**可程序化验卷**的形态：

1. **质量硬门槛**：题目必须证明「存在真实、可测、非纯调参的优化空间」，用 G01/G02/G03 三关判定（见 `references/quality-gates.md`）。
2. **产物回收完整性**：Agent 在 GPU 上跑完后，`artifacts` 声明面必须在独立 Verifier 内完整恢复、可读、可评分，且证据链（逐 seed 日志 / 汇总 / 指纹）闭合（见 `references/artifact-recovery.md`）。

> **上下游边界**：本 Skill 负责「做题」；做完后的交付前深度质检用 `adversarial-engineering-qa`（v4.6.2，强制底稿验卷），上传与飞书盯盘用 `autoresearch-loop`。三者构成「出题 → 自检 → 提交」闭环。

---

## 零、开工前必读：现行口径与教程 V4 的差异

《AutoResearch 专家线下标注教程 V4》是主流程依据，但它对应的是 Skill `0.3.10` 时代。**平台验收口径已经多轮收紧**，出题时必须按现行口径执行，否则做出来的包会在静态质检或终检被打回。差异清单见 `references/current-policy-deltas.md`，其中最关键的六条：

| 项 | 教程 V4 | 现行口径（必须遵守） |
|---|---|---|
| `task.toml` 的 `[task].name` | 未强调 | **必须是 `<org>/<name>` 格式**，0340/0823 均因此打回 |
| `reward.json` | 可写数值键值对象 | **只写 `{"reward": <数值>}` 单键**；诊断信息写 `reward_detail.json` |
| `gpu_types` | 含 H20/L20 即可 | 必填 `["H20", "<专家实际运行卡>"]`，第二项必须与正式 B/R `result.json` 实测卡一致 |
| `.dockerignore` 权限 | 未提 | **必须 0644**；`0444` 等异常权限会在构建准备阶段直接失败 |
| `__pycache__` / `.pyc` | 未提 | **严禁混入**，会污染官方四项指纹 |
| Landlock | 未提 | Linux 5.4 内场**不支持**，必须用 `unshare(CLONE_NEWUSER\|CLONE_NEWNS)` + `pivot_root` 方案 |

---

## 一、四阶段主流程

### 阶段 1 · 领题与题目设计

**目标**：确认任务输入、出题模式与资源边界，产出可施工的题目定义。

1. **核对任务卡**（不可跳过）：
   - 任务输入可正常下载，代码与数据使用范围明确；
   - 主指标名称与 `maximize` / `minimize` 方向已确认；
   - CPU/GPU 类型已确认：CPU 题两个环境均 `gpus=0` 且不写 `gpu_types`；GPU 题优先 H20、也接受 L20；
   - 题目**不依赖磁盘限额**（内场不支持 `storage_mb`）、正式运行**不依赖 Compose**；
   - Starter / Public Dev / Hidden / Reference 四者的可见性边界已确认；
   - 最终需交 `workspace/` + `expert_evidence/` + `optimization_evidence/` 三目录。

2. **判断出题模式**（S1 / S2 / S3，见 `references/task-modes.md`）：
   - **S1 强约束**：给候选论文 + 预置代码库 → 抽取可验证优化面，**无需复现整篇论文**，但必须给合法可复现的 Reference Solution；
   - **S2 半开放**：给研究方向/题面种子 + 白名单 → 自行定搜索空间、Baseline、难度、评分协议；
   - **S3 全开放**：按已确认 Proposal 实现，交付格式同 S2。

3. **题目可行性四问**（任一为否就换方向，别硬做）：
   - 能否**程序化评分**？（有明确指标、可自动化、结果确定或统计可控）
   - **一次迭代能否压到 2 小时内**出分？（含训练、重载、评分全链）
   - **Reference 是否未饱和**？（归一化落在 `[0.15, 0.8]`，有提升空间且不是满分）
   - 是否仍有**题面未直接提示的合法改进空间**？（否则题目变成照抄题面）

4. **变体规则**：若做变体，每个变体按独立题目交付，必须改变模型架构/优化目标/起始代码/搜索方向之一，并引出**本质不同的 Reference Solution**。只改标题、seed 或无关参数不算变体。

> ⚠️ **阶段 1 的产出不是文档，而是「过 G01/G02/G03 的可行性判断」**。详见 `references/quality-gates.md` 的判定树。

---

### 阶段 2 · 构建 Harbor 题包

**目标**：产出可运行、可评分、边界清晰的题包骨架。按以下顺序施工（顺序本身是经验，别打乱）：

1. **先写 `task.toml` 与 `instruction.md`**：固定题目、提交接口、指标与边界。`instruction.md` 必须覆盖八部分（Goal / Task Setting / 数据与资源 / 提交契约 / 评分协议 / 允许修改范围 / 禁止事项 / 运行与预算），且**只写本题实际规则，不保留模板注释**。
2. **搭 `environment/`**：从 `starter/` 初始化 `/workspace/solution`，跑通 Public Dev 评分与反馈链路。
3. **写 `tests/`**：`test.sh` 入口 + 可信评分器 + Hidden 材料准备方式 + 合同测试 + 错误分类 + 候选执行隔离。
4. **准备镜像与 `reference/`**：Agent 与 Verifier 可复用同一镜像或分别构建；`reference/` 独立且**对 Agent 不可见**。
5. **端到端自验**：先复验 Baseline 的 Public Dev 链路，再用 Harbor 命令完成一次「Agent 结束 → 候选移交 → 独立 Verifier 出分」的完整验证。
6. **跑 Baseline 与 Reference 的正式成对证据**：真实数据、完整正式 seed、相同预算，全部放入 `optimization_evidence/`。
7. **冲突自查**：题面、配置、评分代码、提交说明四者是否互相矛盾（输入输出、允许修改范围、资源、时限、评分规则）。
8. **时限分层**：Agent 解题总时限 / 评分阶段时限 / 单次提交程序执行时限，三者分别写清由哪个配置或程序落实；题面声明的上限必须有执行机制，且机制覆盖阶段与题面一致。

> 目录结构与各文件职责见 `references/package-structure.md`；`task.toml` 与 `instruction.md` 的字段级模板见 `references/templates.md`。

---

### 阶段 3 · Agent 双轨自迭代

**目标**：用两种模型组合各自独立跑，产出可证明「优化面真实存在」的轨迹。

- **两种模型组合分别有效执行至少 10h**；各至少 7h 的例外仅适用于不涉及训练且单轮迭代很短的任务，且须满足全部例外证据条件。**两条不相加**；排队、安装、构建故障与长时间阻塞不计入。
- 每轮记录**八字段**：`round` / `policy_name` / `method_summary` / `status` / `score` / `failure_reason` / `retained_best` / `time`。失败也保留记录，未出分记 `null` 并写明原因。
- 每轮流程：Agent 改方法 → 在 Agent 环境跑 Public Dev 评分 → 据反馈继续迭代。**每次 Agent 运行结束后**：Harbor 移交最终候选 → 独立 Verifier 执行 Hidden 评分。
- **最终 Hidden 结果不得回流给 Agent 继续调优**（这是作弊边界）。
- 从两条轨迹中按**相同 Public Dev 口径**的质量门与聚合分数选出唯一最终方法，并复验成功。

> 轨迹格式与八字段模板见 `references/trajectory-schema.md`。

#### 阶段 3 的算力供给（云端 GPU 实例）

本 Skill 不绑死算力来源。需要租用云端 GPU 时，按 `references/gpu-provisioning.md` 走三步：

1. **`agent-browser` 在浏览器里选并创建实例**：独立 session（`--session`）→ 复用登录态 → `snapshot` 现找元素 → 选显存/核数/时长 → 等就绪。**不预设卡型**，按实际拿到的卡回填 `gpu_types[1]`。
2. **`remote-p2p-compute`（iroh-ssh）远程传文件与控制运行**：容器内 Web 终端用单行 Base64 注入部署 `iroh-ssh server --persist` → 本机拿 Endpoint ID 直连 → `rsync` 传题包、远程跑 Baseline/Reference。多机必须按 `<machine_tag>` 隔离密钥。
3. **跑完回传产物并校验**：拉回 `optimization_evidence/`，跑 `check_artifact_recovery.py` 与 `check_quality_gates.py` 核验。

> 云端实例只负责「算」；题目契约、评分协议与证据结构仍由本 Skill 的模板与校验器约束。

---

### 阶段 4 · 整理交付与证据回收

**目标**：把「题目确实成立」「GPU 跑完的产物确实交全」这两件事做成可审计的证据链。

1. **三目录结构**：`workspace/`（harbor_task）+ `expert_evidence/`（专家证据）+ `optimization_evidence/`（优化面证据）。
2. **专家作业说明文档**：开头依次写优化面、Baseline 方法、Reference 方法、全部正式 seed 成对跑分、G01/G02/G03 判定，随后写两条轨迹、格式与既有 21 项检查。
3. **`expert_annotation.json` / `run_summary.json` / 两条轨迹 JSON**：按 `references/trajectory-schema.md` 的字段填全。
4. **`best_method/`**：交付唯一最终方法，含源码、模型、复现说明与指纹。
5. **产物回收核验（硬）**：见下一节。
6. **提交前自查**：先跑格式自检脚本，再用 `adversarial-engineering-qa` 做深度质检，拿到 `upload_ready=true` 的凭条才可上传。

---

## 二、硬门槛一：质量判定（G01 / G02 / G03）

这是本 Skill 的核心。判定必须**可复算、可反驳**，不能只写「有提升」。

### G01 · 方法优化面

- **通过依据**：题面与实际接口允许提出并实现方法更新（目标形式、采样/更新规则、模型模块、推理策略等）。
- **不通过**：固定任务只搜索学习率、训练轮数、loss/ridge 权重的一组数字——这批次不接收。
- **必须同时检查三处**：`instruction.md` 的措辞、候选解析/guard 的实际放行范围、代码调用链的真实可改面。**不能只看题面**。
- **边界**：方法接口开放但 Reference 只改参数时，需补充「非纯调参方向 + 空间证据」，不能仅凭 diff 判整题失败。

### G02 · 合理 Baseline

- **通过依据**：可正常运行、来源可解释、数据/评测/seed/预算可比。默认取**未修改 Starter**；若 Starter 仅为 Scaffold，可不给 method，但需另交可执行朴素 Baseline 及评分锚点映射。
- **不通过**：直接证明不公平削弱（给 Baseline 减训练/减数据/禁用关键输入，而 Reference 用完整预算且这不是允许研究变量）。
- **不要误判**：简单、经典或年代较旧**不能单独判退**；「旧方法不合理」须有任务适配、资源可行、同协议可比的更强锚点与可核验来源，否则写「待补证」。

### G03 · 提升充分性

- **通过依据**：同协议全部正式成对运行有效、真实正向改善，**Reference 归一化在 `[0.15, 0.8]`**。
- **随机评估**：用 Baseline 样本标准差，改善至少 `3σ_B`；`3–5σ_B` 可接受并建议复核，`≥5σ_B` 为强证据。
- **确定性评估**：不设通用 5% 门槛；题目预先声明其他容差时同时核验。
- **必须复算**：逐 seed 值、均值、`n−1` 样本标准差、质量门、归一化。
- **红线**：**不能通过修改锚点 `U` 制造达标**。

### Baseline 训练充分性

- 看**实际训练量与停止原因**，不只看配置里的 epochs。
- 有限预算下双方按**同一规则**停止，不因未完全收敛自动判退。
- 若研究训练效率，按同计算/时间/token 预算比较，不能机械强求同 epochs。

> 完整判定树、公式与反例见 `references/quality-gates.md`。程序化校验：`scripts/check_quality_gates.py`。

---

## 三、硬门槛二：GPU 产物回收完整性

「跑完了但产物没交全」是出题阶段最隐蔽的失败。核验分三层：

### 3.1 声明层（`task.toml`）

- 顶层 `artifacts` **统一为 `["/workspace/solution"]`**；多文件实现必须放在该目录及其子目录内。
- **只传**符合提交合同的代码、模型与配置。**不传** `/logs`、`reward`、评分器、`reference/`、整个工作区。
- 训练型任务若最终依赖 checkpoint，**不能把模型留在未声明的临时路径**。
- 若调整提交路径，必须同步改题面、`task.toml` 与评分脚本三处。

### 3.2 移交层（Harbor 行为）

- Agent 结束后，Harbor 按 `artifacts` 收集提交物，在**独立 Verifier 的同名路径**恢复。
- Verifier 必须从**同一绝对路径**读取，目录结构保持一致。
- **Verifier 依赖必须在所用镜像中准备**，不能继承 Agent 临时装包、缓存或未移交文件。

### 3.3 证据层（回收后核验）

- 每个正式 seed 的训练日志、checkpoint、逐 seed 分数、汇总统计、源结果路径**全部存在且可追溯**。
- `run_summary.json` 的 `task_content_sha256` 必须与实测一致（`v4.6.0` 起硬拦截）。
- 提交物中的**符号链接、文件大小、冻结文件**由可信侧检查；出题阶段就要主动排除。

> 完整核验清单与常见漏交模式见 `references/artifact-recovery.md`。程序化校验：`scripts/check_artifact_recovery.py`。

---

## 四、推荐执行顺序（一句话版）

```
核对任务卡 → 判 S1/S2/S3 → 四问定方向
  → task.toml + instruction.md 定契约
  → environment/ 跑通 Public Dev
  → tests/ 与独立 Verifier 跑通
  → 镜像 + reference/ 就位
  → Baseline/Reference 正式成对证据
  → 双模型各 ≥10h 自迭代（八字段）
  → 选 best_method 复验
  → 三目录 + 专家说明 + 指纹
  → check_quality_gates.py + check_artifact_recovery.py
  → adversarial-engineering-qa 深度质检 → upload_ready=true → 提交
```

---

## 五、参考文件索引

| 文件 | 内容 |
|---|---|
| `references/task-modes.md` | S1/S2/S3 三种出题模式的输入、产出与责任边界 |
| `references/quality-gates.md` | G01/G02/G03 完整判定树、公式、正反例与复算方法 |
| `references/artifact-recovery.md` | artifacts 声明 / 移交 / 证据三层核验清单与漏交模式库 |
| `references/package-structure.md` | 三目录结构与各文件职责、可见性边界 |
| `references/templates.md` | `task.toml` / `instruction.md` / `run_summary.json` 字段级模板 |
| `references/trajectory-schema.md` | 双轨八字段轨迹、`expert_annotation.json`、`best_method/` 要求 |
| `references/current-policy-deltas.md` | 教程 V4 与现行验收口径的逐条差异（**开工前必读**） |
| `references/pitfalls-from-real-repairs.md` | 从四题 26 份 FIX_REPORT 提炼的常见坑 |
| `references/gpu-provisioning.md` | `agent-browser` 创建实例 + `iroh-ssh` 传输与控制（通用模式，不绑云厂商） |
| `scripts/check_quality_gates.py` | 质量门槛程序化校验（读 optimization_evidence 复算 G03） |
| `scripts/check_artifact_recovery.py` | 产物回收完整性校验（artifacts 声明 vs 实际交付 vs 证据链） |

---

## 六、与姊妹 Skill 的协作协议

1. **出题完成后**：必须跑 `adversarial-engineering-qa` 的 `local_preqa_pack.py prepare → 填卷 → finalize`，只有 `upload_ready=true` 才能上传。
2. **质检发现的缺陷**：按 `adversarial-engineering-qa` 的双轨分级修复；`P0` 必须修，`P1` 由强模型复核后决定。
3. **上传与盯盘**：交给 `autoresearch-loop`，不要在本 Skill 里直接操作飞书写入。
4. **规则同步**：`adversarial-engineering-qa` 升级版本时，本 Skill 的 `current-policy-deltas.md` 要同步复核（两仓规则必须同源）。
