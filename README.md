# 墨枢 (Craft Engine) · 核心技能库

`craft-engine`（墨枢）是将 **提示词与目标护栏工程（Prompt & Goal Engineering）**、**专家级取证审阅与深度研究（Expert Judgment & Forensic Review）**、**中文活人感写作与反 AI 腔改稿（Human Prose & Anti-Slop）** 整合于同一入口的总控技能库。

仓库同时遵循多端 `SKILL.md` 规范与 Antigravity / Claude Code / Codex 插件清单规范，通过**内部四协议路由**隔离格式规则冲突，避免写提示词时误删结构化冒号，或写中文评语时混入公文套话与无据空评。

仓库当前收录 **4 个技能**：

| 技能 | 定位 | 版本 |
| :--- | :--- | :--- |
| **`craft-engine`** | 四协议总控（本仓库核心）：提示词/长程任务书工程、专家取证审阅与深研、中文活人感写作、专家立骨→活人感收口串联 | 1.0.0 |
| **`g4a`** | Gemini 4 三席编排（Neon 规划验收 / Hydrogen 并行窄步 / Carbon 长程深潜）与省 Token 协议 | 1.0.0 |
| **`remote-p2p-compute`** | 云端无公网算力容器浏览器接管（`agent-browser`）+ `iroh-ssh` P2P 直连 + 远程实验执行 | 1.0.0 |
| **`autoresearch-authoring`** | AutoResearch / Harbor 题包**出题工程**：S1/S2/S3 全流程、质量门槛 G01/G02/G03、GPU 产物回收完整性校验 | 1.0.0 |

---

## 一、四协议路由总览

| 协议代号 | 触发场景 | 核心方法论与参考手册 | 出厂硬门禁 |
| :--- | :--- | :--- | :--- |
| **M1 · 提示词与出题护栏工程** | 编写/优化 System Prompt、Agent 指令、生图/视频提示词、评测题目与验收标准 | 跨工具提示词编译 + **Goal + Harness（目标与护栏分离）**、三分类边界白名单、Task 0 基线先行、红绿反证、公开要求与隐藏尺子切分（`prompt-*.md` + `goal-harness.md`） | 保留冒号、XML 标签与代码块，**不跑**散文标点禁令 |
| **M2 · 专家感审阅与深度研究** | 代码/产物评测、众测打分、架构审计、根因排障、行业/技术交叉深研 | **零信任沙箱实跑先行**、`proven / supported / hypothesis` 三级证据门禁、四要素根因链、交付洁癖反查、纵横十字交叉深研（`expert-judgment.md`） | 跑 `check_expert_evidence.py`（核验空话、路径存在性与行号边界） |
| **M3 · 活人感写作与去 AI 味改稿** | 散文、评论、叙事文章、论坛回答、报告润色、去除模型腔 | 事实与判断立骨、禁提示性冒号与破折号、禁「不是……而是……」翻案腔、禁互联网黑话与模型路标（`human-prose.md` + `prose-*.md`） | 跑 `check_prose.py`（零硬伤放行） |
| **M4 · 专家立骨 → 活人感收口串联管线** | 专家评测评语、同行评审意见、面向人类读者的深度技术报告 | **阶段 1** 按 M2 实跑取证列硬账本 → **阶段 2** 按 M3 化为自然耐读的一手工程叙述 → **阶段 3** 双脚本联合验收 | 同时跑过 `check_expert_evidence.py` + `check_prose.py` |

---

## 二、仓库目录结构

```text
08-核心技能库/
├── plugin.json                              # Antigravity 插件清单
├── .claude-plugin/
│   └── marketplace.json                     # Claude Code / Codex 插件市场清单
├── scripts/
│   ├── sync_links.sh                        # 四端全局软链接一键挂载（自动遍历 skills/*）与旧散装技能安全归档
│   └── run_self_tests.py                    # 清单、断链与双门禁正反例自动化自测
├── skills/
│   ├── craft-engine/                        # 核心四协议总控 Skill
│   │   ├── SKILL.md                         # 四协议主路由与硬约束总纲
│   │   ├── agents/
│   │   │   └── openai.yaml                  # Agent UI 展示元数据
│   │   ├── scripts/
│   │   │   ├── check_expert_evidence.py     # 专家证据门禁（反空话 + 仓内路径与行号越界核验）
│   │   │   └── check_prose.py               # 中文活人感门禁（支持单文件与 --json-fields 批量核验）
│   │   └── references/
│   │       ├── prompt-engineering.md        # [M1] 提示词工程决策树与失败模式修复
│   │       ├── prompt-templates.md          # [M1] 跨工具提示词骨架模板库
│   │       ├── prompt-patterns.md           # [M1] 高级提示词模式库
│   │       ├── goal-harness.md              # [M1] Goal+Harness 出题、基线与验收护栏协议
│   │       ├── expert-judgment.md           # [M2] 专家级沙箱取证、三级证据门禁与十字深研协议
│   │       ├── human-prose.md               # [M3] 中文活人感写作总论与模型腔清单
│   │       ├── prose-reality.md             # [M3] 现实细节、分寸与行话边界
│   │       ├── prose-formats.md             # [M3] 文体适配（论证、技术说明、教程、报告）
│   │       ├── prose-forum.md               # [M3] 社区论坛与问答回帖协议
│   │       ├── prose-fiction.md             # [M3] 叙事与小说写作协议
│   │       └── prose-revision.md            # [M3] 去 AI 味改稿四遍法与自检清单
│   ├── g4a/                                 # Gemini 4 三席省流编排技能 (Neon·Hydrogen·Carbon)
│   │   ├── SKILL.md                         # 三席路由、思考档位压降与 HTTP 400 防坑红线
│   │   ├── agents/
│   │   │   └── openai.yaml
│   │   └── references/
│   │       └── api-templates.md             # Interactions API 链式传参、长解码与 Schema 模板
│   └── remote-p2p-compute/                  # 云端算力浏览器接管与 iroh-ssh P2P 直连技能
│       ├── SKILL.md                         # agent-browser 终端接管、防坑回读与多机隔离 P2P 组网
│       └── agents/
│           └── openai.yaml
│   └── autoresearch-authoring/              # AutoResearch / Harbor 题包出题工程
│       ├── SKILL.md                         # 四阶段流程、两道硬门槛与姊妹 Skill 协作协议
│       ├── agents/
│       │   └── openai.yaml
│       ├── scripts/
│       │   ├── check_quality_gates.py       # G01/G02/G03 质量门槛程序化校验
│       │   └── check_artifact_recovery.py   # artifacts 声明/移交/证据三层回收校验
│       └── references/
│           ├── task-modes.md                # S1/S2/S3 三种出题模式
│           ├── quality-gates.md             # G01/G02/G03 判定树与公式
│           ├── artifact-recovery.md         # GPU 产物回收三层核验
│           ├── package-structure.md         # 三目录结构与可见性边界
│           ├── templates.md                 # task.toml / instruction.md 字段级模板
│           ├── trajectory-schema.md         # 双轨八字段轨迹与证据 Schema
│           ├── current-policy-deltas.md     # 教程 V4 ↔ 现行口径差异
│           └── pitfalls-from-real-repairs.md # 四题 26 份 FIX_REPORT 提炼的坑库
├── LICENSE                                  # MIT 许可证
├── NOTICE                                   # 开源上游致谢声明
└── README.md
```

---

## 三、安装与多端挂载

运行仓库自带的幂等挂载脚本，会自动将已整合的旧散装 `human-writing`、`prompt-master` 备份归档至 `~/.cache/craft-engine-archived-skills/`（可通过环境变量 `CRAFT_ENGINE_ARCHIVE_DIR` 自定义），并**遍历 `skills/` 下全部技能**（`craft-engine`、`g4a`、`remote-p2p-compute`），在以下四个全局技能目录逐一创建软链接：

- `~/.gemini/config/skills/`（Antigravity）
- `~/.zcode/skills/`（ZCode）
- `~/.claude/skills/`（Claude Code）
- `~/.agents/skills/`（Codex / 通用 Agent CLI）

```bash
git clone https://github.com/baimocn/craft-engine.git
cd craft-engine
bash scripts/sync_links.sh
```

脚本对每个技能执行相同的挂载逻辑：已存在的软链接先移除重建，实体目录则移入归档区后建链，因此可反复运行。新增技能只需放进 `skills/` 并带 `SKILL.md`，无需改脚本。

---

## 四、双门禁脚本常用命令

### 1. 专家证据与代码锚点核验 (`check_expert_evidence.py`)

```bash
# 单篇审阅稿对照被审代码仓核验
python3 skills/craft-engine/scripts/check_expert_evidence.py review.md --workspace /path/to/repo

# 多模型评测 JSON 批量对照各自交付仓核验
python3 skills/craft-engine/scripts/check_expert_evidence.py payload.json \
  --json-fields product_remark,process_remark,feedback \
  --workspace-template "/path/to/deliveries/{run_id}_{model}/workspace/交付"
```

### 2. 中文活人感与反 AI 腔检查 (`check_prose.py`)

```bash
# 单篇 Markdown / 文本检查
python3 skills/craft-engine/scripts/check_prose.py article.md

# 多模型评测 JSON 逐段 + 全量合并节奏复核
python3 skills/craft-engine/scripts/check_prose.py payload.json \
  --json-fields product_remark,process_remark,feedback
```

### 3. 运行仓库自测

```bash
python3 scripts/run_self_tests.py
```

自测覆盖三类断言：`plugin.json` 与 `marketplace.json` 元数据字段合法性、`marketplace.json` 必须声明 `skills/` 下每一个技能（防静默漏装）、全部 `SKILL.md` 与 `references/*.md` 的相对链接零断链，外加两个门禁脚本的正反例回归。

---

## 五、各技能快速调用示例

### `g4a`（Gemini 4 三席编排）

```text
用 g4a 拆这个重构任务：Neon 出 3 步计划并验收，Hydrogen 并行执行第 1 步，
Carbon 接手跨文件重构那一步。每步只给文件白名单 + 一条验收命令。
```

技能内已固化三席模型 ID、思考档位（含 `Carbon` 无 `XHIGH` 的硬限制）、`4,096+` 前缀隐式缓存与 `store=True` / `previous_interaction_id` 链式传参规则；写 SDK 代码时再查 `skills/g4a/references/api-templates.md`。

### `remote-p2p-compute`（云端算力 P2P 直连）

```text
连魔搭，把实例 8 核那台接管起来，同步本地代码过去跑实验。
```

标准三步：`agent-browser` 接管网页控制台 → `iroh-ssh` 纯用户态 P2P 建链并持久化 → `rsync` 同步与远程执行。技能内含网页终端单行 Base64 注入、防断线回读与多机防撞 ID 等实战红线。

> **安全边界**：严禁未经明确授权改动用户公网生产服务器（`nginx` / `systemd`）充当跳板。

### `autoresearch-authoring`（AutoResearch 题包出题工程）

```text
把这批论文做成 AutoResearch 题包，先判质量门槛，再核验 GPU 产物回收是否完整。
```

四阶段：领题与题目设计（S1/S2/S3）→ 构建 Harbor 题包 → Agent 双轨自迭代（八字段轨迹）→ 整理交付与证据回收。

两个出厂校验器：

```bash
# 质量门槛 G01/G02/G03（复算逐 seed 均值、n-1 标准差、归一化、3σ_B）
python3 skills/autoresearch-authoring/scripts/check_quality_gates.py <题包.zip>

# GPU 产物回收（artifacts 声明 / Verifier 读取路径 / 证据链 / 卫生项）
python3 skills/autoresearch-authoring/scripts/check_artifact_recovery.py <题包.zip>
```

> 出题完成后必须接 `adversarial-engineering-qa` 做深度质检，`upload_ready=true` 才允许上传。

---

## 六、许可证与致谢

本仓库基于 [MIT License](./LICENSE) 开源，第三方 MIT 上游项目致谢详见 [NOTICE](./NOTICE)。
