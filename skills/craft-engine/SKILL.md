---
name: craft-engine
version: 2.0.0
description: >-
  墨枢（Craft Engine）：个人多场景中文 AI 文本优化器与写作引擎。
  当用户需要按不同场景撰写、润色、改写或去 AI 味处理中文文本时激活——覆盖技术博客/评测/复盘、公众号/知乎长文评论、社媒/论坛短评回帖、职场沟通/汇报/邮件/文档、叙事/随笔/故事五大场景，并内置按场景分级的文风门禁检查器。
  纯代码实现、终端排障与简单事实问答不激活本 Skill。
---

# 墨枢（Craft Engine）· 个人多场景 AI 文本优化器

本 Skill 专注做一件事：**根据你的真实发布场景与读者对象，把中文写得像活人、合分寸、去 AI 腔**。
支持**从零起草**与**贴入草稿改写/润色**两种入口，所有场景共享一套去 AI 腔底盘，但按场景放开或收紧标点与结构尺度，绝不把职场周报硬改成散文，也不把公众号长文写成 PPT 提纲。

---

## 第一步：判定场景，按需加载参考卷

动笔或改稿前，先确认文本属于以下哪一类场景（若用户未明说且语气跨度大，用一句话确认目标平台即可），**只读取命中场景的参考卷**，不要一次性全量加载：

| 场景 | 适用交付物 | 必读参考卷 | 风格基调与结构尺度 | 门禁档位 |
|---|---|---|---|---|
| **S1 · 技术博客 / 评测 / 复盘** | 技术文章、排障复盘、实测评测、架构笔记 | [`references/scene-technical.md`](references/scene-technical.md) + [`references/human-prose.md`](references/human-prose.md) | **克制硬核、有证据感**：用代码、命令、数字和边界说话；允许技术冒号（`file.py:42`）、代码块与必要列表 | `--profile technical` |
| **S2 · 公众号 / 知乎 / 长文观点** | 深度文章、专栏评论、行业解读、知乎长答 | [`references/human-prose.md`](references/human-prose.md) + [`references/prose-formats.md`](references/prose-formats.md)（按需补 [`prose-reality.md`](references/prose-reality.md)） | **有立场、有节奏、零机构腔**：事实与判断立骨，长短句呼吸交错，严禁提示性冒号与翻案腔 | `--profile strict` |
| **S3 · 社媒 / 论坛回帖 / 短评** | 帖子、回复、朋友圈、微博/即刻/X 短文、评论 | [`references/prose-forum.md`](references/prose-forum.md) + [`references/human-prose.md`](references/human-prose.md) | **自然口语、短平快**：像真人在聊天或回帖，第一句直奔主题，不端架子、不硬凑总结 | `--profile casual` |
| **S4 · 职场沟通 / 汇报 / 邮件 / 文档** | 周报、项目同步、工作邮件、群消息、方案文档 | [`references/scene-workplace.md`](references/scene-workplace.md) | **专业利落、不油腻**：结论与行动项前置，允许标签冒号与清晰要点，但彻底清零互联网黑话与公文套话 | `--profile workplace` |
| **S5 · 叙事 / 随笔 / 故事** | 个人经历、散文随笔、人物故事、小说片段 | [`references/prose-fiction.md`](references/prose-fiction.md) + [`references/prose-reality.md`](references/prose-reality.md) | **细节画面感、留白克制**：写动作、物件与真实变化，不靠抒情词和金句硬拔高度 | `--profile strict` |

> **改稿 / 润色 / 去 AI 味任务**：无论命中 S1–S5 哪一档，先读 [`references/prose-revision.md`](references/prose-revision.md)，保留用户原有事实、立场与核心信息，严禁擅自编造数据、案例或经历。

---

## 第二步：五场景共守的四条底线

1. **先有材料，再谈文采**：没有事实、动作、数字或具体观察时，绝不用空洞形容词、车轱辘解释或虚构「某朋友」来凑字数。
2. **主干前置，少绕弯子**：先说谁做了什么、拿到什么结果，再补前提和原因；把「进行了深度优化」「实现了显著提升」还原成直接动词。
3. **全局零容忍的 AI 腔**：无论哪个场景，一律清零——
   - 翻案腔（「不是……而是……」「与其说……不如说……」「表面……实则……」）；
   - 破折号（`——` / `—`）；
   - 硬停词与模型路标（「说白了」「先说结论」「值得注意的是」「总而言之」「综上所述」「在当今……时代」「让我们……吧」）；
   - 互联网汇报黑话（「赋能」「抓手」「拉通」「全链路」「价值闭环」「底层逻辑」「认知跃迁」「颗粒度」）。
4. **说完即止**：事情讲完、诉求落稳就停笔，删掉强行升华、首尾呼应打卡和礼貌性废话结尾。

---

## 第三步：分级门禁校验（成稿必跑）

成稿或改稿完成后，按命中场景运行对应档位的 [`scripts/check_prose.py`](scripts/check_prose.py) 检查器：

```bash
# S1 技术博客 / 评测 / 复盘
python3 <SKILL_DIR>/scripts/check_prose.py <稿件路径> --profile technical

# S2 公众号 / 知乎长文 或 S5 叙事随笔（最严）
python3 <SKILL_DIR>/scripts/check_prose.py <稿件路径> --profile strict

# S3 社媒 / 论坛回帖 / 短评
python3 <SKILL_DIR>/scripts/check_prose.py <稿件路径> --profile casual

# S4 职场沟通 / 汇报 / 邮件 / 文档
python3 <SKILL_DIR>/scripts/check_prose.py <稿件路径> --profile workplace
```

- 脚本返回非零退出码（存在「需要修改」项）时，回到原句拆改并重跑，直至退出码为 `0` 再交付。
- 「需要人工判断」项按具体语境酌情保留或微调，不必机械清零。
- 也可直接通过标准输入检查短文本：`printf '%s\n' "..." | python3 <SKILL_DIR>/scripts/check_prose.py - --profile casual`。
