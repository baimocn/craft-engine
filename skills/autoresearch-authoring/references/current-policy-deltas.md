# 教程 V4 ↔ 现行验收口径差异清单

> **用途**：出题时按本表执行，不要照抄教程 V4。
> **维护**：`adversarial-engineering-qa` 每次升级版本，本表必须同步复核，两仓规则同源。

---

## 一、版本坐标

| 项 | 值 |
|---|---|
| 教程依据 | 《AutoResearch 专家线下标注教程 V4》（2026-10-26，对应审阅 Skill `0.3.10`） |
| 现行静态质检 | `0.5.6-current.2`（unified-qa `v0.5.0` 底座，2026-11-07 起为最终版） |
| 现行终检规范 | 《返修指引 rev 819》 |
| 本 Skill 适配版本 | `autoresearch-authoring v1.0.0` |

---

## 二、必须改写的差异（按严重度排序）

### P0 · 不改就会被直接打回

#### 1. `task.toml` 的 `[task].name` 必须是 `org/name`

| 项 | 内容 |
|---|---|
| 教程 V4 | 未强调该字段 |
| 现行 | **必填**，格式 `<org>/<name>`，如 `autoresearch/auto0340` |
| 真实案例 | 0340 终检「task.name Field required」、0823 终检「name 缺 org/ 前缀」 |

#### 2. `reward.json` 只写单键

| 项 | 内容 |
|---|---|
| 教程 V4 | 「可写数值键值对象」，诊断另放 `result.json` |
| 现行 | **只写 `{"reward": <数值>}`**，不得有其他键；诊断写 `reward_detail.json` |
| 依据 | 《返修指引 rev 819》执行 #4 |

#### 3. `gpu_types` 必须与实测卡对齐

| 项 | 内容 |
|---|---|
| 教程 V4 | 「含 H20/L20 即可」 |
| 现行 | **`["H20", "<专家实际运行卡>"]`**，第二项必须与正式 B/R `result.json` 的 `hardware.nvidia_smi_gpu_names` 一致 |
| 真实案例 | 0340 曾在 `task.toml` 写 `["H20","L20"]`，但实测卡是 `RTX 4080 SUPER` |

#### 4. `.dockerignore` 权限必须 0644

| 项 | 内容 |
|---|---|
| 教程 V4 | 未提 |
| 现行 | **0644**；`0444` 等异常权限在构建准备阶段直接失败 |
| 依据 | rev 819 构建 #10 |

#### 5. 禁止 `__pycache__` / `*.pyc`

| 项 | 内容 |
|---|---|
| 教程 V4 | 未提 |
| 现行 | **硬拦截**，会污染官方四项指纹 |
| 真实案例 | 0340-v42 曾混入 `tests/__pycache__/evaluate_verify.cpython-314.pyc` |

#### 6. Landlock 在 Linux 5.4 不可用

| 项 | 内容 |
|---|---|
| 教程 V4 | 未提 |
| 现行 | 内场内核 5.4 **无 Landlock**（`ENOSYS 38`），必须用 `unshare(CLONE_NEWUSER\|CLONE_NEWNS)` + `pivot_root` + `UMOUNT(MNT_DETACH)` |
| 真实案例 | 2001 终检因此打回 |

---

### P1 · 不改会踩坑但可能不阻断

#### 7. 公开 Dev 与正式 Verifier 必须同构

| 项 | 内容 |
|---|---|
| 教程 V4 | 强调「公开 Dev 给 Agent 迭代」，但未强调同构 |
| 现行 | 公开 Dev 的配置透传（`**dims`）、协议锁定键（`seq_len`/`enc_in`/`num_class`）、模块发现顺序、`strict` 加载必须与正式 Verifier **完全一致** |
| 真实案例 | 2001-v65 `starter/evaluate.py:87-91` 丢 `seq_len`，官方 FAIL |

#### 8. 题面必须明文披露所有无条件硬门

| 项 | 内容 |
|---|---|
| 教程 V4 | 未强调披露口径 |
| 现行 | `tests/` 中 `scope == "unconditional"` 的拒绝分支，必须在 `instruction.md` 同一段（±160 字符）内有对应的结构名词 + 量化口径 |
| 真实案例 | 0823-v56 `submission_contract.py:689` 等视图数未披露，官方 FAIL |

#### 9. `.sh` 必须 LF + 0755

| 项 | 内容 |
|---|---|
| 教程 V4 | 未提 |
| 现行 | **LF 行尾 + 0755**；CRLF 会导致容器内 `bad interpreter` |
| 真实案例 | 2768 终检 `.sh` CRLF |

#### 10. `cpus` / `memory_mb` 不写

| 项 | 内容 |
|---|---|
| 教程 V4 | 示例写了 `cpus = 16`、`memory_mb = 65536` |
| 现行 | **不写**，平台默认 32 核 / 64GB；写了反而可能被警告 |
| 依据 | rev 819 执行 #6 |

#### 11. `storage_mb` 不写

| 项 | 内容 |
|---|---|
| 教程 V4 | 未明确禁止 |
| 现行 | **不写**；内场不支持磁盘限额，本批不接收以磁盘限额为必要条件的题目 |

#### 12. 禁 `docker_image` 与 Compose

| 项 | 内容 |
|---|---|
| 教程 V4 | 示例写了 `docker_image` |
| 现行 | `task.toml` **禁写 `docker_image`**（以 `environment/Dockerfile` 为准）；正式运行不依赖 Compose，`environment/` 与 `tests/` 直属位置禁 4 种 Compose 文件 |

---

## 三、保持不变的口径（教程 V4 仍然有效）

| 项 | 内容 |
|---|---|
| 三目录结构 | `workspace/` + `expert_evidence/` + `optimization_evidence/` |
| 四阶段流程 | 领题 → 构建 → 自迭代 → 交付 |
| 双轨 ≥10h | 两种模型组合分别有效执行至少 10h；例外 ≥7h 仅限不涉及训练且单轮很短的任务 |
| 八字段轨迹 | `round` / `policy_name` / `method_summary` / `status` / `score` / `failure_reason` / `retained_best` / `time` |
| G01/G02/G03 | 方法优化面 / 合理 Baseline / 提升充分性 |
| 归一化范围 | `[0.15, 0.8]`（注意：不是 0.20） |
| 3σ_B | 随机评估改善至少 3σ_B；3–5σ_B 可接受；≥5σ_B 强证据 |
| separate sandbox | Solver 与 Verifier 必须不同 sandbox，可复用镜像 |
| 单容器 | 每个环境单容器，禁 Docker-in-Docker / sibling Docker / 远程 GPU 服务 |
| 资源上限 | 完整单轮 ≤7200s、≤8 张 H20/L20、≤64 核 CPU |

---

## 四、口径冲突时的裁决顺序

当教程 V4、群公告、返修指引出现冲突时，按以下优先级采信：

```
《返修指引》最新修订版（rev 819）
  > 结算政策（最新正式文档）
    > unified-qa 0.5.6 规则（11-07 最终版）
      > 群公告（按时间取最新）
        > 教程 V4（基础流程，不代表最新验收口径）
```

**理由**：返修指引与结算政策是平台正式发布的最新文档，群公告是过程通知，教程 V4 是教学材料。

---

## 五、自查触发点

出题过程中，以下节点必须回看本表：

1. 写完 `task.toml` 后 → 检查第 1、3、10、11、12 条
2. 写完 `instruction.md` 后 → 检查第 8 条（披露完整性）
3. 写完 `tests/` 后 → 检查第 2、7 条
4. 打包前 → 检查第 4、5、9 条
5. 提交前 → 跑 `adversarial-engineering-qa` 的 `local_preqa_pack.py prepare`，它会程序化检查上述大部分项
