#!/usr/bin/env python3
"""GPU 产物回收完整性校验器。

按 `references/artifact-recovery.md` 的三层核验（声明 / 移交 / 证据）检查一个
AutoResearch 题包，输出 PASS / INCOMPLETE / FAIL。

核心检查：
1. **声明层**：`task.toml` 是否存在、`artifacts` 是否声明、是否误传禁止路径。
2. **移交层**：`tests/test.sh` 是否存在、评分脚本读取路径是否与 `artifacts` 一致、
   Verifier 依赖是否有准备痕迹。
3. **证据层**：`optimization_evidence/` 的 seed 完整性、`run_summary.json` 指纹、
   `.pyc`/`__pycache__`/符号链接等卫生项。

用法：
    python3 check_artifact_recovery.py /path/to/package_dir_or.zip
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore

ARTIFACTS_DEFAULT = "/workspace/solution"
FORBIDDEN_ARTIFACT_PARTS = ("/logs", "reward.json", "reward.txt", "reference/", "best_method/")


def _load_bundle(source: Path) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    source = source.expanduser().resolve()
    if source.is_dir():
        return source, None
    if not zipfile.is_zipfile(source):
        raise SystemExit(f"不是目录也不是合法 zip: {source}")
    tmp = tempfile.TemporaryDirectory(prefix="authoring_ar_")
    with zipfile.ZipFile(source) as zf:
        for member in zf.infolist():
            parts = Path(member.filename).parts
            if not parts or parts[0] in ("/", "\\") or ".." in parts:
                continue
            zf.extract(member, tmp.name)
    root = Path(tmp.name)
    entries = [p for p in root.iterdir() if p.name != "__MACOSX"]
    if len(entries) == 1 and entries[0].is_dir():
        return entries[0], tmp
    return root, tmp


def _find_task_toml(root: Path) -> Path | None:
    direct = root / "workspace/harbor_task/task.toml"
    if direct.is_file():
        return direct
    cands = sorted(root.rglob("task.toml"))
    return cands[0] if cands else None


def _parse_toml(path: Path) -> dict[str, Any] | None:
    if tomllib is None:
        return None
    try:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return None


def _check_declaration(root: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"status": "INCOMPLETE", "issues": [], "info": {}}
    tt = _find_task_toml(root)
    if tt is None:
        out["issues"].append("找不到 task.toml（题包不完整）")
        return out
    out["info"]["task_toml"] = str(tt.relative_to(root))
    data = _parse_toml(tt)
    if data is None:
        out["issues"].append("task.toml 无法解析（TOML 语法错误或缺少 tomllib）")
        return out

    artifacts = data.get("artifacts")
    out["info"]["artifacts"] = artifacts
    if not artifacts:
        out["issues"].append("顶层未声明 `artifacts`，Agent 产物无法被 Harbor 收集")
    elif not isinstance(artifacts, list) or not artifacts:
        out["issues"].append("`artifacts` 必须是非空数组")
    else:
        normalized = [str(a).rstrip("/") for a in artifacts]
        out["info"]["artifacts_normalized"] = normalized
        if ARTIFACTS_DEFAULT not in normalized:
            out["issues"].append(
                f"`artifacts` 未包含标准提交面 `{ARTIFACTS_DEFAULT}`（当前 {normalized}）"
            )
        for a in normalized:
            low = a.lower() + "/"
            for bad in FORBIDDEN_ARTIFACT_PARTS:
                if bad.lower() in low:
                    out["issues"].append(f"`artifacts` 声明了禁止移交的路径 `{a}`")

    # [task].name 必须是 org/name（现行口径 P0）
    task_sec = data.get("task")
    if isinstance(task_sec, dict):
        name = task_sec.get("name")
        out["info"]["task_name"] = name
        if not name:
            out["issues"].append("`[task].name` 缺失（现行口径要求 `<org>/<name>`）")
        elif "/" not in str(name):
            out["issues"].append(f"`[task].name = {name!r}` 缺少 `<org>/` 前缀")

    # 禁止 docker_image / storage_mb
    # docker_image 是《返修指引 rev 819》明令禁止的；storage_mb 平台仅 observation_only 观察，
    # 不直接判 FAIL，在这里降级为 advisory 提示（避免误报，真实 0340-v42 即带 storage_mb 且静态通过）。
    for sec_name in ("environment", "verifier", "verifier.environment"):
        sec = data
        for part in sec_name.split("."):
            sec = sec.get(part) if isinstance(sec, dict) else None
        if not isinstance(sec, dict):
            continue
        if "docker_image" in sec:
            out["issues"].append(f"`[{sec_name}].docker_image` 违反现行口径（以 Dockerfile 为准）")
        if "storage_mb" in sec:
            out.setdefault("advisories", []).append(
                f"`[{sec_name}].storage_mb` 属 observation-only 字段；平台已不支持磁盘限额，"
                "建议移除，但不会单独触发 FAIL"
            )

    out["status"] = "FAIL" if out["issues"] else "PASS"
    return out


def _check_handover(root: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"status": "INCOMPLETE", "issues": [], "info": {}}
    tests_dir = None
    for p in root.rglob("tests"):
        if p.is_dir() and (p / "test.sh").is_file():
            tests_dir = p
            break
    if tests_dir is None:
        out["issues"].append("找不到 `tests/test.sh`（Verifier 入口缺失）")
        return out
    out["info"]["test_sh"] = str((tests_dir / "test.sh").relative_to(root))

    # 评分脚本是否读取标准提交面
    read_hits: list[str] = []
    for py in sorted(tests_dir.rglob("*.py")):
        try:
            text = py.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if re.search(r"/workspace/solution", text):
            read_hits.append(str(py.relative_to(root)))
    out["info"]["scripts_reading_solution"] = read_hits
    if not read_hits:
        out["issues"].append("`tests/` 下未发现任何读取 `/workspace/solution` 的评分脚本")

    # test.sh 是否调用评分器
    try:
        sh = (tests_dir / "test.sh").read_text(encoding="utf-8", errors="replace")
    except OSError:
        sh = ""
    if sh and not re.search(r"python|grader|evaluate", sh, re.IGNORECASE):
        out["issues"].append("`tests/test.sh` 似乎没有调用任何评分器")

    out["status"] = "FAIL" if out["issues"] else "PASS"
    return out


def _check_evidence(root: Path) -> dict[str, Any]:
    out: dict[str, Any] = {"status": "INCOMPLETE", "issues": [], "info": {}}

    # --- 证据目录 ---
    oe = root / "optimization_evidence"
    if not oe.is_dir():
        out["issues"].append("缺少 `optimization_evidence/`")
    else:
        for sub in ("baseline_runs", "reference_runs"):
            d = oe / sub
            if not d.is_dir():
                out["issues"].append(f"缺少 `optimization_evidence/{sub}/`")
                continue
            seeds = sorted(p.name for p in d.iterdir() if p.is_dir() and p.name.lower().startswith("seed"))
            out["info"][sub] = seeds
            if not seeds:
                out["issues"].append(f"`optimization_evidence/{sub}/` 下没有 seed_* 目录")
        summary = oe / "comparison_summary.json"
        if not summary.is_file():
            out["issues"].append("缺少 `optimization_evidence/comparison_summary.json`")
        else:
            try:
                json.loads(summary.read_text(encoding="utf-8"))
                out["info"]["comparison_summary"] = "parsable"
            except (OSError, json.JSONDecodeError):
                out["issues"].append("`comparison_summary.json` 不是合法 JSON")

    # --- run_summary 指纹 ---
    rs_cands = sorted(root.rglob("run_summary.json"))
    if not rs_cands:
        out["issues"].append("找不到 `run_summary.json`（题包指纹缺失）")
    else:
        rs = rs_cands[0]
        out["info"]["run_summary"] = str(rs.relative_to(root))
        try:
            data = json.loads(rs.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = None
        if not isinstance(data, dict):
            out["issues"].append("`run_summary.json` 无法解析")
        else:
            def _collect_hash_keys(obj: Any, prefix: str = "") -> list[str]:
                hits: list[str] = []
                if isinstance(obj, dict):
                    for k, v in obj.items():
                        path = f"{prefix}.{k}" if prefix else str(k)
                        if isinstance(v, str) and re.fullmatch(r"[0-9a-fA-F]{64}", v):
                            hits.append(path)
                        elif "sha256" in str(k).lower() or "fingerprint" in str(k).lower():
                            hits.append(path)
                        elif isinstance(v, (dict, list)) and len(hits) < 50:
                            hits.extend(_collect_hash_keys(v, path))
                elif isinstance(obj, list):
                    for i, v in enumerate(obj[:10]):
                        hits.extend(_collect_hash_keys(v, f"{prefix}[{i}]"))
                return hits

            fp_keys = _collect_hash_keys(data)
            out["info"]["fingerprint_keys"] = fp_keys[:20]
            # 官方四项受检输入指纹：优先认 task_binding.task_content_sha256
            binding = data.get("task_binding")
            has_binding = isinstance(binding, dict) and isinstance(binding.get("task_content_sha256"), str)
            if not has_binding and not fp_keys:
                out["issues"].append("`run_summary.json` 未发现 `task_binding.task_content_sha256` 或任何 sha256 字段")

    # --- 卫生项 ---
    pyc_hits = [str(p.relative_to(root)) for p in root.rglob("*.pyc")][:10]
    pycache_hits = [str(p.relative_to(root)) for p in root.rglob("__pycache__") if p.is_dir()][:10]
    symlink_hits = [str(p.relative_to(root)) for p in root.rglob("*") if p.is_symlink()][:10]
    if pyc_hits:
        out["issues"].append(f"发现 `*.pyc`（{len(pyc_hits)} 个，例：{pyc_hits[0]}）")
    if pycache_hits:
        out["issues"].append(f"发现 `__pycache__`（{len(pycache_hits)} 个，例：{pycache_hits[0]}）")
    if symlink_hits:
        out["issues"].append(f"发现符号链接（{len(symlink_hits)} 个，例：{symlink_hits[0]}）")

    # --- .sh 行尾与权限 ---
    # 只检查会真正进入镜像执行的路径：tests/、solution/、environment/（可位于
    # workspace/harbor_task/ 之下，故按「路径段包含」判断而不是前缀）。
    # expert_evidence/ 与 optimization_evidence/ 属于专家证据留档，其 .sh 不参与运行，
    # 平台不因它们 CRLF 判退（真实 2768-v34 即带 expert_evidence/best_method/run.sh CRLF 且静态通过）。
    bad_sh: list[str] = []
    exec_roots = {"tests", "solution", "environment"}
    for sh in root.rglob("*.sh"):
        rel = sh.relative_to(root)
        parts = set(rel.parts[:-1])  # exclude the filename itself
        if not (parts & exec_roots):
            continue
        try:
            head = sh.read_bytes()[:4096]
        except OSError:
            continue
        if b"\r\n" in head:
            bad_sh.append(str(rel))
    if bad_sh:
        out["issues"].append(f"可执行路径下的 `.sh` 存在 CRLF 行尾（例：{bad_sh[0]}）")

    out["status"] = "FAIL" if out["issues"] else "PASS"
    return out


def check(source: Path) -> dict[str, Any]:
    root, tmp = _load_bundle(source)
    try:
        report: dict[str, Any] = {
            "bundle": str(source),
            "declaration": _check_declaration(root),
            "handover": _check_handover(root),
            "evidence": _check_evidence(root),
        }
        statuses = [report[k]["status"] for k in ("declaration", "handover", "evidence")]
        if "FAIL" in statuses:
            report["overall"] = "FAIL"
        elif all(s == "PASS" for s in statuses):
            report["overall"] = "PASS"
        else:
            report["overall"] = "INCOMPLETE"
        return report
    finally:
        if tmp is not None:
            tmp.cleanup()


def main() -> int:
    ap = argparse.ArgumentParser(description="AutoResearch 题包 GPU 产物回收完整性校验")
    ap.add_argument("package", type=Path, help="题包目录或 zip")
    ap.add_argument("--json-out", type=Path, default=None)
    args = ap.parse_args()

    report = check(args.package)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n", encoding="utf-8")
    if report["overall"] == "FAIL":
        return 2
    if report["overall"] == "INCOMPLETE":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
