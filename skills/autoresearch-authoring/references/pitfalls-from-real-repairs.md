# 真实返修踩坑库（出题阶段就该避开）

> 来源：四题（0340 / 2001 / 0823 / 2768）共 26 份 `FIX_REPORT` 与多轮官方质检报告的归因。
> 用法：出题时逐条对照，把「返修才发现的坑」前移到「出题时就避开」。

---

## 一、配置与元数据类

### 1. `task.toml` 的 `[task].name` 缺失或格式错

| 项 | 内容 |
|---|---|
| 症状 | 终检报 `task.name Field required` 或「name 缺 org/ 前缀」 |
| 根因 | 只写了 `title`，漏了原生要求的 `name`；或 `name="long-tailed-image-classification"` 没有 `org/` |
| 修法 | `name = "autoresearch/<task-name>"` |
| 真实案例 | 0340 终检、0823 终检 |

### 2. `gpu_types` 与实测卡不一致

| 项 | 内容 |
|---|---|
| 症状 | 静态质检报「声明卡型与实际运行卡不符」 |
| 根因 | `task.toml` 写 `["H20","L20"]`，但正式 B/R `result.json` 的 `hardware.nvidia_smi_gpu_names` 是 `RTX 4080 SUPER` |
| 修法 | `gpu_types = ["H20", "<实际运行卡>"]`，第二项必须与 `result.json` 一致 |
| 真实案例 | 0340 曾用 `["H20","L20"]`，实测 `RTX 4080 SUPER` |

### 3. `storage_mb` 声明

| 项 | 内容 |
|---|---|
| 症状 | 可能被提示，但通常不单独判 FAIL |
| 根因 | 内场不支持磁盘限额 |
| 修法 | 建议移除；至少不能把磁盘限额作为研究或评分必要条件 |
| 真实案例 | 0340-v42 带 `storage_mb` 但静态通过（observation-only） |

### 4. 多份 `task.toml`

| 项 | 内容 |
|---|---|
| 症状 | `prepare` 判「多任务根」拒收 |
| 根因 | 备份或子目录里也放了 `task.toml` |
| 修法 | 全包只能有一份 `workspace/harbor_task/task.toml` |

---

## 二、题面披露类（最容易漏）

### 5. 未披露的跨成员结构硬门

| 项 | 内容 |
|---|---|
| 症状 | 官方 QA11 FAIL：「对所有 readout 类型强制 views 数量相等，但题面未公开」 |
| 根因 | 硬门在 `submission_contract.py:689`，题面只写了「members × views ≤ 24」的预算，没写「必须等视图数」 |
| 修法 | `instruction.md` 默认模式段落明文写「所有 members 必须声明相同数量的 views」 |
| 真实案例 | 0823-v56（本地预检误判 P1 放行，官方判 FAIL） |

### 6. 公开 Dev 与正式 Verifier 不同构

| 项 | 内容 |
|---|---|
| 症状 | 合法候选在公开 Dev 崩溃（`AttributeError`），但正式评分能跑 |
| 根因 | `starter/evaluate.py:87-91` 重建 `model_cfg` 时用固定白名单，丢 `seq_len` 与自定义字段 |
| 修法 | 公开 Dev 的配置构造必须与正式 Verifier 完全同构（`**dims` 透传 + 协议键注入） |
| 真实案例 | 2001-v65 |

### 7. 容量上限只写在代码里

| 项 | 内容 |
|---|---|
| 症状 | 「评测脚本定义容量硬上限但题面未检出对应披露」 |
| 根因 | `MAX_FROZEN_SOURCE_BYTES=1048576` 等常量在 `tests/` 里，题面没写 |
| 修法 | 所有参与拒收的数值上限，必须在 `instruction.md` 写清数值与单位 |

---

## 三、评分与奖励类

### 8. `reward.json` 多键

| 项 | 内容 |
|---|---|
| 症状 | 终检报「评分文件仅一个数值」 |
| 根因 | 写了 `{"reward": 0.85, "macro_f1": 0.8, ...}` |
| 修法 | `reward.json` 只写 `{"reward": <数值>}`；诊断写 `reward_detail.json` |

### 9. 双 reward 文件并存

| 项 | 内容 |
|---|---|
| 症状 | 「同目录并存 reward.json 与 reward.txt」 |
| 根因 | 两套输出逻辑都留着 |
| 修法 | 只保留一种；归档目录中的历史双 reward 要标注 |

### 10. 可信故障写 0 分

| 项 | 内容 |
|---|---|
| 症状 | 评分脚本崩溃时写 `reward=0.0` |
| 根因 | 错误分支没有区分「候选违约」与「可信侧故障」 |
| 修法 | 可信故障必须独立诊断、不写假 0；候选违约才写 `-10` |

---

## 四、打包与卫生类

### 11. `__pycache__` / `*.pyc` 混入

| 项 | 内容 |
|---|---|
| 症状 | 官方四项指纹失配（P0） |
| 根因 | 打包前没清 `__pycache__` |
| 修法 | 打包前 `find -name "__pycache__" -o -name "*.pyc"` 清零 |
| 真实案例 | 0340-v42 曾混入 `tests/__pycache__/evaluate_verify.cpython-314.pyc` |

### 12. `.sh` CRLF

| 项 | 内容 |
|---|---|
| 症状 | 容器内 `bad interpreter` |
| 根因 | Windows 编辑器保存为 CRLF |
| 修法 | 统一 LF；打包前用 `file` 检查 |
| 真实案例 | 2768 终检 |

### 13. `.dockerignore` 权限异常

| 项 | 内容 |
|---|---|
| 症状 | 构建准备阶段直接失败 |
| 根因 | `0444` 等异常权限 |
| 修法 | 必须 `0644` |
| 依据 | rev 819 构建 #10 |

---

## 五、环境与沙箱类

### 14. Landlock 在 Linux 5.4 不可用

| 项 | 内容 |
|---|---|
| 症状 | `landlock_create_ruleset` 返回 `ENOSYS 38` |
| 根因 | 内场内核 5.4 不支持 Landlock |
| 修法 | 改用 `unshare(CLONE_NEWUSER\|CLONE_NEWNS)` + `pivot_root` + `umount2(MNT_DETACH)` + `capset(0)` |
| 真实案例 | 2001 终检 |

### 15. H20 禁新挂 `/proc`

| 项 | 内容 |
|---|---|
| 症状 | 挂新 procfs 被拒绝 |
| 根因 | H20 明确拒绝 |
| 修法 | 不挂新 procfs；需要 `/proc` 时递归 bind 现有 |

### 16. `RLIMIT_NPROC` 低值 + 共享 UID + BLAS 多线程

| 项 | 内容 |
|---|---|
| 症状 | `BlockingIOError [Errno 11]` |
| 根因 | 低 `RLIMIT_NPROC` + 共享 UID + numpy/torch 多线程 |
| 修法 | 专用 UID + 在 `import numpy` 前锁 `OMP/OPENBLAS/MKL_NUM_THREADS=1` + `setrlimit` 放到候选进程自身 |

### 17. `Popen(PIPE)` 死锁

| 项 | 内容 |
|---|---|
| 症状 | 大输出时假超时 |
| 根因 | `.wait()` / `while .poll()` 早于 `.communicate()`，管道缓冲区满 |
| 修法 | 先并发排空再 wait，或用 `.communicate()` |

---

## 六、证据与血统类

### 18. B/R 锚点与正式协议不同源

| 项 | 内容 |
|---|---|
| 症状 | 静态质检 G03 报「Reference 校准与正式评分协议不一致」 |
| 根因 | 旧锚点用 seed 恒为 1000，正式评分用 `1000+seed`；或旧 15k 环形缓冲 vs 现全量扩容 |
| 修法 | 锚点必须与正式评分协议同源；不同源时如实登记为未认证范围 |
| 真实案例 | 0340 的 G03 |

### 19. `best_method` 与 `best_selection` 身份不符

| 项 | 内容 |
|---|---|
| 症状 | 「声明的 winner 方法实现与代码不一致」 |
| 根因 | `best_selection.json` 声明的 SHA 与 `best_method/` 实际文件对不上 |
| 修法 | 保证 `method_source_sha256` 可复算；方法选择依据与实际代码同源 |

### 20. 用重算值冒充原始结果

| 项 | 内容 |
|---|---|
| 症状 | 「把重算值标为该次正式入口原始结果」 |
| 根因 | 用算术重算的分数替换了历史 verifier.log 记录 |
| 修法 | 如实记录原始结果；重算值单独标注来源 |

---

## 七、出题阶段的自查顺序

按此顺序自查，效率最高：

```
1. task.toml 全字段核对（第 1/2/3/4 条）
2. instruction.md 披露完整性（第 5/6/7 条）
3. 评分与 reward（第 8/9/10 条）
4. 打包卫生（第 11/12/13 条）
5. 环境与沙箱（第 14/15/16/17 条）
6. 证据与血统（第 18/19/20 条）
```

> 更高效的做：直接跑 `adversarial-engineering-qa` 的 `local_preqa_pack.py prepare`，上述大部分项会被程序化检查。
