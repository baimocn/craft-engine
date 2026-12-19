# 墨枢 (Craft Engine) · 个人多场景 AI 文本优化器

`craft-engine`（墨枢）是一个专注**中文多场景写作与改稿去 AI 味**的 Agent Skill。
它按你的真实发布场景切换语气、结构与标点尺度，并内置分级文风门禁脚本 `check_prose.py`，避免把职场周报硬改成散文，也避免把公众号长文写成公文提纲。

---

## 一、五场景路由与分级门禁

| 场景 | 适用文本 | 核心风格 | 门禁档位 |
| :--- | :--- | :--- | :--- |
| **S1 · 技术博客 / 评测 / 复盘** | 技术文章、排障复盘、实测评测、架构笔记 | 克制硬核、有证据感，保留代码/行号与必要列表 | `--profile technical` |
| **S2 · 公众号 / 知乎 / 长文观点** | 深度文章、专栏评论、行业解读、知乎长答 | 有立场有节奏，零公文腔、零提示性冒号与翻案腔 | `--profile strict` |
| **S3 · 社媒 / 论坛回帖 / 短评** | 帖子、评论、朋友圈、微博/即刻/X 短文 | 自然口语、短平快、像真人在回帖 | `--profile casual` |
| **S4 · 职场沟通 / 汇报 / 邮件 / 文档** | 周报、项目同步、工作邮件、群消息、方案文档 | 专业利落不油腻，允许清晰要点与标签冒号，严禁互联网黑话 | `--profile workplace` |
| **S5 · 叙事 / 随笔 / 故事** | 个人经历、散文随笔、人物故事、小说片段 | 细节画面感、留白克制，不靠抒情词硬拔高度 | `--profile strict` |

---

## 二、仓库结构

```text
craft-engine/
├── plugin.json                              # Antigravity 插件清单
├── .claude-plugin/
│   └── marketplace.json                     # Claude Code / Codex 插件市场清单
├── scripts/
│   ├── sync_links.sh                        # 四端全局软链接一键挂载
│   └── run_self_tests.py                    # 清单、断链与四档门禁正反例自测
├── skills/
│   └── craft-engine/
│       ├── SKILL.md                         # 五场景路由总纲与共守底线
│       ├── agents/
│       │   └── openai.yaml                  # Agent UI 展示元数据
│       ├── scripts/
│       │   └── check_prose.py               # 分级中文文风门禁（支持 --profile 与 --json-fields）
│       └── references/
│           ├── human-prose.md               # [底盘] 活人感写作总论与模型腔清单
│           ├── prose-reality.md             # [底盘] 现实细节、分寸与行话边界
│           ├── prose-revision.md            # [底盘] 去 AI 味改稿四遍法
│           ├── scene-technical.md           # [S1] 技术博客 / 评测 / 复盘
│           ├── prose-formats.md             # [S2] 公众号 / 知乎 / 长文观点换装
│           ├── prose-forum.md               # [S3] 社媒 / 论坛回帖 / 短评
│           ├── scene-workplace.md           # [S4] 职场沟通 / 汇报 / 邮件 / 文档
│           └── prose-fiction.md             # [S5] 叙事 / 随笔 / 故事
├── LICENSE
├── NOTICE
└── README.md
```

---

## 三、安装与多端挂载

运行幂等挂载脚本，会自动在以下四个全局技能目录创建 `craft-engine` 软链接：

- `~/.gemini/config/skills/`（Antigravity）
- `~/.zcode/skills/`（ZCode）
- `~/.claude/skills/`（Claude Code）
- `~/.agents/skills/`（Codex / 通用 Agent CLI）

```bash
git clone https://github.com/baimocn/craft-engine.git
cd craft-engine
bash scripts/sync_links.sh
```

---

## 四、常用命令

```bash
# 按场景运行分级文风检查
python3 skills/craft-engine/scripts/check_prose.py draft.md --profile strict
python3 skills/craft-engine/scripts/check_prose.py post.md --profile technical
python3 skills/craft-engine/scripts/check_prose.py weekly.md --profile workplace
python3 skills/craft-engine/scripts/check_prose.py reply.md --profile casual

# 从标准输入快速检查一段文本
printf '%s\n' "把缓存淘汰逻辑重写后，命中率从 62% 提到了 89%。" \
  | python3 skills/craft-engine/scripts/check_prose.py - --profile technical

# 运行仓库自测
python3 scripts/run_self_tests.py
```

---

## 五、许可证与致谢

本仓库基于 [MIT License](./LICENSE) 开源，第三方 MIT 上游项目致谢详见 [NOTICE](./NOTICE)。
