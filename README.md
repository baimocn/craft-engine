# 墨枢 (Craft Engine) · 核心三合一总控技能库

`craft-engine`（墨枢）是将 **提示词与目标护栏工程（Prompt & Goal Engineering）**、**专家级取证审阅与深度研究（Expert Judgment & Forensic Review）**、**中文活人感写作与反 AI 腔改稿（Human Prose & Anti-Slop）** 整合于同一入口的总控技能库。

仓库同时遵循多端 `SKILL.md` 规范与 Antigravity / Claude Code / Codex 插件清单规范，通过**内部四协议路由**隔离格式规则冲突，避免写提示词时误删结构化冒号，或写中文评语时混入公文套话与无据空评。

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
│   ├── sync_links.sh                        # 四端全局软链接一键挂载与旧散装技能安全归档
│   └── run_self_tests.py                    # 清单、断链与双门禁正反例自动化自测
├── skills/
│   └── craft-engine/                        # 核心单入口总控 Skill
│       ├── SKILL.md                         # 四协议主路由与硬约束总纲
│       ├── agents/
│       │   └── openai.yaml                  # Agent UI 展示元数据
│       ├── scripts/
│       │   ├── check_expert_evidence.py     # 专家证据门禁（反空话 + 仓内路径与行号越界核验）
│       │   └── check_prose.py               # 中文活人感门禁（支持单文件与 --json-fields 批量核验）
│       └── references/
│           ├── prompt-engineering.md        # [M1] 提示词工程决策树与失败模式修复
│           ├── prompt-templates.md          # [M1] 跨工具提示词骨架模板库
│           ├── prompt-patterns.md           # [M1] 高级提示词模式库
│           ├── goal-harness.md              # [M1] Goal+Harness 出题、基线与验收护栏协议
│           ├── expert-judgment.md           # [M2] 专家级沙箱取证、三级证据门禁与十字深研协议
│           ├── human-prose.md               # [M3] 中文活人感写作总论与模型腔清单
│           ├── prose-reality.md             # [M3] 现实细节、分寸与行话边界
│           ├── prose-formats.md             # [M3] 文体适配（论证、技术说明、教程、报告）
│           ├── prose-forum.md               # [M3] 社区论坛与问答回帖协议
│           ├── prose-fiction.md             # [M3] 叙事与小说写作协议
│           └── prose-revision.md            # [M3] 去 AI 味改稿四遍法与自检清单
│   └── g4a/                                 # Gemini 4 三席省流编排技能 (Neon·Hydrogen·Carbon)
│       ├── SKILL.md                         # 三席路由、思考档位压降与 HTTP 400 防坑红线
│       ├── agents/
│       │   └── openai.yaml
│       └── references/
│           └── api-templates.md             # Interactions API 链式传参、长解码与 Schema 模板
│   └── remote-p2p-compute/                  # 云端算力浏览器接管与 iroh-ssh P2P 直连技能
│       ├── SKILL.md                         # agent-browser 终端接管、防坑回读与多机隔离 P2P 组网
│       └── agents/
│           └── openai.yaml
├── LICENSE                                  # MIT 许可证
├── NOTICE                                   # 开源上游致谢声明
└── README.md
```

---

## 三、安装与多端挂载

运行仓库自带的幂等挂载脚本，会自动将已整合的旧散装 `human-writing`、`prompt-master` 备份归档至 `~/.cache/craft-engine-archived-skills/`（可通过环境变量 `CRAFT_ENGINE_ARCHIVE_DIR` 自定义），并在以下四个全局技能目录同步创建 `craft-engine` 软链接：

- `~/.gemini/config/skills/craft-engine`（Antigravity）
- `~/.zcode/skills/craft-engine`（ZCode）
- `~/.claude/skills/craft-engine`（Claude Code）
- `~/.agents/skills/craft-engine`（Codex / 通用 Agent CLI）

```bash
git clone https://github.com/baimocn/craft-engine.git
cd craft-engine
bash scripts/sync_links.sh
```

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

---

## 五、许可证与致谢

本仓库基于 [MIT License](./LICENSE) 开源，第三方 MIT 上游项目致谢详见 [NOTICE](./NOTICE)。
