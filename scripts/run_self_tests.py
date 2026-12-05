#!/usr/bin/env python3
"""墨枢 (craft-engine) 仓库结构完整性与双门禁正反例自动化自测脚本。"""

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
CHECK_EVIDENCE = SKILL_DIR / "scripts" / "check_expert_evidence.py"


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

    # 扫描 skills/* 下全部技能的 SKILL.md 与 references/*.md 本地相对链接，确保零断链
    skill_dirs = sorted(p for p in (REPO_ROOT / "skills").iterdir() if p.is_dir())
    expected_skills = {"craft-engine", "g4a", "remote-p2p-compute", "autoresearch-authoring"}
    assert {p.name for p in skill_dirs} >= expected_skills, f"技能目录缺失: {[p.name for p in skill_dirs]}"
    # marketplace.json 必须声明 skills/ 下的每一个技能，否则插件安装时会静默漏装
    declared = {p.split("/")[-1] for p in mp_json["plugins"][0].get("skills", [])}
    missing_declared = {p.name for p in skill_dirs} - declared
    assert not missing_declared, f"marketplace.json 未声明技能: {sorted(missing_declared)}"

    md_files: list[Path] = []
    skill_roots: set[Path] = set()
    for sd in skill_dirs:
        sm = sd / "SKILL.md"
        assert sm.is_file(), f"缺少 {sm}"
        s_raw = sm.read_text(encoding="utf-8")
        s_m = re.match(r"^---\n(.*?)\n---\n", s_raw, re.DOTALL)
        assert s_m, f"{sm} 缺少 YAML frontmatter"
        assert f"name: {sd.name}" in s_m.group(1), f"{sm} name 字段与目录名 {sd.name} 不一致"
        assert "description:" in s_m.group(1), f"{sm} 缺少 description 字段"
        skill_roots.add(sm)
        md_files.append(sm)
        if (sd / "references").is_dir():
            md_files.extend(sorted((sd / "references").glob("*.md")))

    link_re = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
    checked_links = 0
    for md in md_files:
        raw = md.read_text(encoding="utf-8")
        if md not in skill_roots:
            assert not raw.startswith("---\n"), f"参考手册不应保留顶层 YAML frontmatter: {md.name}"
        for hit in link_re.finditer(raw):
            rel = hit.group(1)
            if rel.startswith(("http://", "https://", "mailto:", "file://", "customization://")):
                continue
            target = (md.parent / rel).resolve()
            assert target.exists(), f"{md.name} 存在断链: {rel} -> {target}"
            checked_links += 1
    print(f"[PASS] 元数据与相对链接完整性检查通过（共核验 {len(skill_dirs)} 个技能、{len(md_files)} 份文档、{checked_links} 处本地链接）")


def test_check_prose_gate() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        bad_md = tmp_dir / "bad.md"
        bad_md.write_text(
            "先说结论：这并不是一次简单的重构，而是一场赋能全链路的底层逻辑跃迁——值得注意。\n",
            encoding="utf-8",
        )
        res_bad = run_cmd([sys.executable, str(CHECK_PROSE), str(bad_md)])
        assert res_bad.returncode == 1, f"check_prose 应拦截 AI 腔坏样本，实际返回码 {res_bad.returncode}"
        assert "硬停词" in res_bad.stdout and "禁用翻案句" in res_bad.stdout and "黑话" in res_bad.stdout

        good_md = tmp_dir / "good.md"
        good_md.write_text(
            "我把交付包拉进干净沙箱重跑了一遍，九百多条单测在十二秒内全绿通过。"
            "翻开 `src/demo.py` 第 12 行核对分支条件，输入为空列表时函数直接返回空字典，不再抛越界异常。\n",
            encoding="utf-8",
        )
        res_good = run_cmd([sys.executable, str(CHECK_PROSE), str(good_md)])
        assert res_good.returncode == 0, f"check_prose 干净样本误报: {res_good.stdout}"
    print("[PASS] check_prose.py 正反例门禁自测通过")


def test_check_expert_evidence_gate() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        (ws / "src").mkdir(parents=True)
        (ws / "tests").mkdir(parents=True)
        (ws / "src" / "engine.py").write_text("\n".join(f"line {i}" for i in range(1, 31)) + "\n", encoding="utf-8")
        (ws / "tests" / "test_case_A01.py").write_text("\n".join(f"t {i}" for i in range(1, 21)) + "\n", encoding="utf-8")
        (ws / "tests" / "test_case_A02.py").write_text("\n".join(f"t {i}" for i in range(1, 21)) + "\n", encoding="utf-8")

        # 反例 1：空话 + 越界行号 + 幻觉文件
        bad_review = Path(tmp) / "bad_review.md"
        bad_review.write_text(
            "这份代码设计不严谨，逻辑不够完善，且 src/engine.py 第 99 行和 src/ghost.py:12 都有问题。\n",
            encoding="utf-8",
        )
        res_bad = run_cmd([sys.executable, str(CHECK_EVIDENCE), str(bad_review), "--workspace", str(ws)])
        assert res_bad.returncode == 1, "check_expert_evidence 应拦截空话、越界行号与不存在文件"
        assert "设计不严谨" in res_bad.stdout
        assert "行号越界" in res_bad.stdout
        assert "不存在" in res_bad.stdout

        # 正例：真实文件 + 合法行号 + 并列省写文件名核验
        good_payload = Path(tmp) / "payload.json"
        good_payload.write_text(
            json.dumps(
                [
                    {
                        "run_id": "1001",
                        "model": "demo",
                        "product_remark": (
                            "沙箱重跑 42 条用例全过，覆盖率 96.4%。"
                            "核对 src/engine.py 第 12 至 25 行以及 tests/test_case_A01.py 第 8 行、A02.py 第 15 行，"
                            "边界断言全部命中真实异常分支。"
                        ),
                    }
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        res_good = run_cmd(
            [
                sys.executable,
                str(CHECK_EVIDENCE),
                str(good_payload),
                "--workspace",
                str(ws),
                "--json-fields",
                "product_remark",
            ]
        )
        assert res_good.returncode == 0, f"check_expert_evidence 合法样本未通过: {res_good.stdout}"
        assert "仓内核实=3" in res_good.stdout
    print("[PASS] check_expert_evidence.py 正反例门禁（含空话拦截、行号越界与并列省写定位）自测通过")


def main() -> int:
    test_manifests_and_links()
    test_check_prose_gate()
    test_check_expert_evidence_gate()
    print("\n🎉 墨枢 (craft-engine) 全量自测 100% 通过！")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
