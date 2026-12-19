#!/usr/bin/env python3
"""墨枢 (craft-engine) 仓库结构完整性与分场景文风门禁自动化自测脚本。"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "craft-engine"
CHECK_PROSE = SKILL_DIR / "scripts" / "check_prose.py"


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def test_manifests_and_links() -> None:
    skill_md = SKILL_DIR / "SKILL.md"
    assert skill_md.is_file(), f"缺少 {skill_md}"
    content = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", content, re.DOTALL)
    assert m, "SKILL.md 缺少 YAML frontmatter"
    fm = m.group(1)
    assert "name: craft-engine" in fm, "SKILL.md name 字段不匹配 craft-engine"
    assert "description:" in fm, "SKILL.md 缺少 description 字段"

    # 校验 plugin.json 与 marketplace.json 合法性及字段白名单
    plugin_json = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
    allowed_plugin_keys = {
        "name",
        "description",
        "logo",
        "suggestedPrompts",
        "displayName",
        "version",
        "author",
        "homepage",
        "repository",
        "disabled",
    }
    extra_keys = set(plugin_json.keys()) - allowed_plugin_keys
    assert not extra_keys, f"plugin.json 存在未知顶层字段: {extra_keys}"
    assert len(plugin_json.get("suggestedPrompts", [])) == 3, "plugin.json suggestedPrompts 应为 3 条"

    mp_json = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert mp_json["plugins"][0]["name"] == "craft-engine"
    assert mp_json["plugins"][0]["skills"] == ["./skills/craft-engine"]

    # 扫描 SKILL.md 与 references/*.md 本地相对链接，确保零断链
    md_files = [skill_md] + sorted((SKILL_DIR / "references").glob("*.md"))
    link_re = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
    checked_links = 0
    for md in md_files:
        raw = md.read_text(encoding="utf-8")
        if md != skill_md:
            assert not raw.startswith("---\n"), f"参考手册不应保留顶层 YAML frontmatter: {md.name}"
        for hit in link_re.finditer(raw):
            rel = hit.group(1)
            if rel.startswith(("http://", "https://", "mailto:", "file://", "customization://")):
                continue
            target = (md.parent / rel).resolve()
            assert target.exists(), f"{md.name} 存在断链: {rel} -> {target}"
            checked_links += 1
    print(f"[PASS] 元数据与相对链接完整性检查通过（共核验 {len(md_files)} 份文档、{checked_links} 处本地链接）")


def test_check_prose_profiles() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # 1. strict 档：拦截 AI 腔、冒号、翻案句、黑话
        bad_md = tmp_dir / "bad.md"
        bad_md.write_text(
            "先说结论：这并不是一次简单的重构，而是一场赋能全链路的底层逻辑跃迁——值得注意。\n",
            encoding="utf-8",
        )
        res_bad = run_cmd([sys.executable, str(CHECK_PROSE), str(bad_md), "--profile", "strict"])
        assert res_bad.returncode == 1, f"strict 档应拦截 AI 腔坏样本，实际返回码 {res_bad.returncode}"
        assert "硬停词" in res_bad.stdout and "禁用翻案句" in res_bad.stdout and "黑话" in res_bad.stdout

        # 2. strict 档干净样本通过
        good_strict = tmp_dir / "good_strict.md"
        good_strict.write_text(
            "我把交付包拉进干净沙箱重跑了一遍，九百多条单测在十二秒内全绿通过。"
            "翻开缓存模块核对边界条件，输入为空列表时函数直接返回空字典，不再抛越界异常。\n",
            encoding="utf-8",
        )
        res_good = run_cmd([sys.executable, str(CHECK_PROSE), str(good_strict), "--profile", "strict"])
        assert res_good.returncode == 0, f"strict 档干净样本误报: {res_good.stdout}"

        # 3. technical 档：放行技术冒号（如 file:line），但依然拦截黑话与翻案句
        tech_good = tmp_dir / "tech_good.md"
        tech_good.write_text(
            "排查 src/cache.py:42 发现连接池未复用。调整参数：max_conn=32 后，P99 延迟从 180ms 降到 34ms。\n",
            encoding="utf-8",
        )
        res_tech_good = run_cmd([sys.executable, str(CHECK_PROSE), str(tech_good), "--profile", "technical"])
        assert res_tech_good.returncode == 0, f"technical 档不应误报技术冒号: {res_tech_good.stdout}"

        res_tech_strict = run_cmd([sys.executable, str(CHECK_PROSE), str(tech_good), "--profile", "strict"])
        assert res_tech_strict.returncode == 1, "同一份带技术冒号的稿件在 strict 档应触发冒号拦截"

        tech_bad = tmp_dir / "tech_bad.md"
        tech_bad.write_text(
            "排查 src/cache.py:42 后，这次改动不是简单的调参，而是赋能全链路的架构升级。\n",
            encoding="utf-8",
        )
        res_tech_bad = run_cmd([sys.executable, str(CHECK_PROSE), str(tech_bad), "--profile", "technical"])
        assert res_tech_bad.returncode == 1, "technical 档仍必须拦截翻案句和黑话"

        # 4. workplace 档：放行结构标签冒号，依然拦截黑话
        work_good = tmp_dir / "work_good.md"
        work_good.write_text(
            "背景：支付回调接口本周出现三次超时。\n"
            "进展：已完成重试队列改造，并在测试环境跑完压测。\n"
            "需要确认：请运维同学周四下午三点前协助放开灰度流量。\n",
            encoding="utf-8",
        )
        res_work_good = run_cmd([sys.executable, str(CHECK_PROSE), str(work_good), "--profile", "workplace"])
        assert res_work_good.returncode == 0, f"workplace 档不应误报结构冒号: {res_work_good.stdout}"

        work_bad = tmp_dir / "work_bad.md"
        work_bad.write_text("进展：本周拉通了上下游抓手，形成了价值闭环。\n", encoding="utf-8")
        res_work_bad = run_cmd([sys.executable, str(CHECK_PROSE), str(work_bad), "--profile", "workplace"])
        assert res_work_bad.returncode == 1, "workplace 档必须拦截职场黑话"

        # 5. casual 档：冒号仅作提醒不硬失败，黑话和破折号仍拦截
        casual_ok = tmp_dir / "casual_ok.md"
        casual_ok.write_text("试了一下午，感受很直接：新版本响应快了不少，但设置页还是太绕。\n", encoding="utf-8")
        res_casual_ok = run_cmd([sys.executable, str(CHECK_PROSE), str(casual_ok), "--profile", "casual"])
        assert res_casual_ok.returncode == 0, f"casual 档冒号应降级为提醒而非失败: {res_casual_ok.stdout}"
        assert "需要人工判断" in res_casual_ok.stdout

    print("[PASS] check_prose.py 四档场景门禁（strict / technical / workplace / casual）正反例自测通过")


def main() -> int:
    test_manifests_and_links()
    test_check_prose_profiles()
    print("\n🎉 墨枢 (craft-engine) v2.0.0 全量自测 100% 通过！")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
