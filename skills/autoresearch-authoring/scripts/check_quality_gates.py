#!/usr/bin/env python3
"""质量门槛程序化校验器（G01 / G02 / G03）。

读入一个已构建的 AutoResearch 题包（目录或 zip），按 `references/quality-gates.md`
的判据复算质量门槛，输出 PASS / INCOMPLETE / FAIL。

设计原则：
1. **缺证据 = 没证据**：任何必需证据缺失都输出 INCOMPLETE，绝不默认 PASS。
2. **复算优先**：不听 `comparison_summary.json` 的自报值，从逐 seed `result.json`
   重新计算均值 / n-1 标准差 / 归一化，再与申报值比对。
3. **只做确定性可判的部分**：G01 的「题面措辞」和 G02 的「公平性」需要人工/模型判断，
   脚本只做结构化检查并明确标注 `manual_review_required`。

用法：
    python3 check_quality_gates.py /path/to/package_dir_or.zip
    python3 check_quality_gates.py /path/to/pkg.zip --json-out report.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

# ---- 期望的证据布局 -------------------------------------------------------------
BASELINE_DIR = "optimization_evidence/baseline_runs"
REFERENCE_DIR = "optimization_evidence/reference_runs"
SUMMARY_FILE = "optimization_evidence/comparison_summary.json"
UPPER_BOUND_KEYS = ("upper_bound_raw", "upper", "upper_bound")
NORMALIZED_BAND = (0.15, 0.8)
MIN_SIGMA_B = 3.0


def _load_bundle(source: Path) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    """Return (root, cleanup_tmp). Accepts a directory or a zip."""
    source = source.expanduser().resolve()
    if source.is_dir():
        return source, None
    if not zipfile.is_zipfile(source):
        raise SystemExit(f"不是目录也不是合法 zip: {source}")
    tmp = tempfile.TemporaryDirectory(prefix="authoring_qg_")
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


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None


def _seed_metric(result: dict[str, Any]) -> float | None:
    """Pull the primary metric out of a per-seed result.json, tolerating real-world naming drift.

    AutoResearch packages in the wild use several schemas:
      * 0340/2001 family: `episode_reward_mean`
      * 0823 family: `metrics.primary.value` (with `metrics.metric` naming the metric)
      * 2768 family: `metrics` may be nested or absent; falls back to `evaluation`/`score`
      * generic: plain `score` / `metric` / `value`
    """
    def _num(v: Any) -> float | None:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            f = float(v)
            if math.isfinite(f):
                return f
        return None

    # 1) Direct numeric fields, most task-specific first.
    for key in (
        "episode_reward_mean", "macro_f1", "accuracy", "val_accuracy",
        "score", "metric", "value", "reward", "window_mean", "eval_mean",
    ):
        got = _num(result.get(key))
        if got is not None:
            return got

    # 2) `metrics.primary.value` (0823 schema) -> `metrics.metric` names the primary.
    metrics = result.get("metrics")
    if isinstance(metrics, dict):
        primary = metrics.get("primary")
        if isinstance(primary, dict):
            got = _num(primary.get("value"))
            if got is not None:
                return got
        for key in (
            "overall", "score", "value", "macro_f1", "accuracy",
            "episode_reward_mean", "window_mean",
        ):
            got = _num(metrics.get(key))
            if got is not None:
                return got

    # 3) 2768 family: `training.per_dataset.<dataset>.hidden_test_acc` -> average across datasets
    training = result.get("training")
    if isinstance(training, dict):
        per_ds = training.get("per_dataset")
        if isinstance(per_ds, dict) and per_ds:
            vals: list[float] = []
            for ds, payload in per_ds.items():
                if not isinstance(payload, dict):
                    continue
                for key in ("hidden_test_acc", "test_acc", "val_acc", "accuracy", "score"):
                    got = _num(payload.get(key))
                    if got is not None:
                        vals.append(got)
                        break
            if vals:
                return sum(vals) / len(vals)

    # 4) Other common nests.
    for nest in ("results", "summary", "evaluation", "eval", "final"):
        sub = result.get(nest)
        if isinstance(sub, dict):
            for key in (
                "episode_reward_mean", "macro_f1", "accuracy", "score", "metric", "value",
            ):
                got = _num(sub.get(key))
                if got is not None:
                    return got
            inner = sub.get("primary")
            if isinstance(inner, dict):
                got = _num(inner.get("value"))
                if got is not None:
                    return got
    return None


def _collect_seed_runs(root: Path, subdir: str) -> tuple[list[float], list[str]]:
    """Collect per-seed metric values from `<subdir>/seed_*/result.json`."""
    base = root / subdir
    values: list[float] = []
    issues: list[str] = []
    if not base.is_dir():
        issues.append(f"缺少目录 `{subdir}`")
        return values, issues
    seed_dirs = sorted(p for p in base.iterdir() if p.is_dir() and p.name.lower().startswith("seed"))
    if not seed_dirs:
        issues.append(f"`{subdir}` 下没有 `seed_*` 目录")
        return values, issues
    for sd in seed_dirs:
        rp = sd / "result.json"
        if not rp.is_file():
            issues.append(f"`{sd.relative_to(root)}/result.json` 缺失")
            continue
        data = _read_json(rp)
        if data is None:
            issues.append(f"`{sd.relative_to(root)}/result.json` 不是合法 JSON")
            continue
        val = _seed_metric(data)
        if val is None:
            issues.append(f"`{sd.relative_to(root)}/result.json` 里找不到可识别的数值指标")
            continue
        values.append(val)
    return values, issues


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def _stdev_n_minus_1(values: list[float]) -> float:
    if len(values) < 2:
        return float("nan")
    mu = _mean(values)
    var = sum((v - mu) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(var)


def _find_upper_bound(summary: dict[str, Any]) -> tuple[float | None, str]:
    """Locate the normalization upper bound across the real schema variants.

    Observed shapes:
      * 0340: top-level `upper` (raw metric units)
      * 2001: `anchor.upper_bound` (normalized 1.0) with `anchor.baseline` as B
      * generic: `upper_bound_raw` / `normalization.upper_bound_raw`
    """
    containers = [
        ("top", summary),
        ("hidden_split", summary.get("hidden_split")),
        ("normalization", summary.get("normalization")),
        ("anchor", summary.get("anchor")),
    ]
    for label, container in containers:
        if not isinstance(container, dict):
            continue
        for key in UPPER_BOUND_KEYS:
            v = container.get(key)
            if isinstance(v, (int, float)) and math.isfinite(float(v)):
                return float(v), f"{label}.{key}"
            # 2768 family: `upper_bound: {"raw_value": 75.1333, ...}`
            if isinstance(v, dict):
                rv = v.get("raw_value")
                if isinstance(rv, (int, float)) and math.isfinite(float(rv)):
                    return float(rv), f"{label}.{key}.raw_value"
        norm = container.get("normalization")
        if isinstance(norm, dict):
            for key in UPPER_BOUND_KEYS:
                v = norm.get(key)
                if isinstance(v, (int, float)) and math.isfinite(float(v)):
                    return float(v), f"{label}.normalization.{key}"
    return None, "未找到 upper bound"


def _declared_means(summary: dict[str, Any]) -> tuple[float | None, float | None, float | None]:
    """Extract declared B/R means and optional sigma_B from the summary's schema variants."""
    declared_b = declared_r = declared_sigma = None
    containers = [summary, summary.get("hidden_split") or {}, summary.get("anchor") or {}]
    for container in containers:
        if not isinstance(container, dict):
            continue
        bsec = container.get("baseline")
        if isinstance(bsec, dict):
            if declared_b is None and isinstance(bsec.get("mean"), (int, float)):
                declared_b = float(bsec["mean"])
            if declared_sigma is None:
                for k in ("sigma_b", "std_ddof1", "sigma_B", "sample_std"):
                    if isinstance(bsec.get(k), (int, float)):
                        declared_sigma = float(bsec[k])
                        break
        elif isinstance(bsec, (int, float)) and declared_b is None:
            # 2001 `anchor.baseline` is a raw number.
            declared_b = float(bsec)
        rsec = container.get("reference")
        if isinstance(rsec, dict) and declared_r is None and isinstance(rsec.get("mean"), (int, float)):
            declared_r = float(rsec["mean"])

    # 0823 family: `statistics.baseline_mean` / `statistics.reference_mean`
    stats = summary.get("statistics")
    if isinstance(stats, dict):
        if declared_b is None and isinstance(stats.get("baseline_mean"), (int, float)):
            declared_b = float(stats["baseline_mean"])
        if declared_r is None and isinstance(stats.get("reference_mean"), (int, float)):
            declared_r = float(stats["reference_mean"])
        if declared_sigma is None and isinstance(stats.get("baseline_sample_std"), (int, float)):
            declared_sigma = float(stats["baseline_sample_std"])
    return declared_b, declared_r, declared_sigma


def _summary_upper_from_anchors(root: Path) -> tuple[float | None, str]:
    """Fallback: read the upper bound from `tests/private/anchors.json` (0823 family)."""
    for cand in root.rglob("anchors.json"):
        try:
            data = json.loads(cand.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        for key in ("upper", "upper_bound", "U", "upper_raw"):
            v = data.get(key)
            if isinstance(v, (int, float)) and math.isfinite(float(v)):
                return float(v), f"{cand.relative_to(root)}:{key}"
        for sub_key in ("normalization", "anchors", "score_contract"):
            sub = data.get(sub_key)
            if isinstance(sub, dict):
                for key in ("upper", "upper_bound", "U", "upper_raw"):
                    v = sub.get(key)
                    if isinstance(v, (int, float)) and math.isfinite(float(v)):
                        return float(v), f"{cand.relative_to(root)}:{sub_key}.{key}"
    return None, "anchors.json 未找到 upper"


def check(source: Path) -> dict[str, Any]:
    root, tmp = _load_bundle(source)
    report: dict[str, Any] = {
        "bundle": str(source),
        "gates": {},
        "overall": "PASS",
        "manual_review_required": [],
    }
    try:
        # ---------- 证据收集 ----------
        b_vals, b_issues = _collect_seed_runs(root, BASELINE_DIR)
        r_vals, r_issues = _collect_seed_runs(root, REFERENCE_DIR)
        summary = _read_json(root / SUMMARY_FILE)

        # ---------- G03 · 提升充分性（可确定性复算） ----------
        g03: dict[str, Any] = {"gate": "G03", "name": "提升充分性", "status": "INCOMPLETE", "issues": []}
        g03["issues"].extend(b_issues + r_issues)
        if summary is None:
            g03["issues"].append(f"缺少或无法解析 `{SUMMARY_FILE}`")
        if len(b_vals) >= 2 and len(r_vals) >= 2:
            b_mean, r_mean = _mean(b_vals), _mean(r_vals)
            sigma_b = _stdev_n_minus_1(b_vals)
            delta = r_mean - b_mean
            g03.update(
                {
                    "baseline_seeds": len(b_vals),
                    "reference_seeds": len(r_vals),
                    "baseline_mean": round(b_mean, 6),
                    "reference_mean": round(r_mean, 6),
                    "sigma_b": round(sigma_b, 6) if math.isfinite(sigma_b) else None,
                    "delta": round(delta, 6),
                }
            )
            # Baseline 与 Reference 的 seed 数必须一致（成对）
            if len(b_vals) != len(r_vals):
                g03["issues"].append(
                    f"Baseline ({len(b_vals)} seeds) 与 Reference ({len(r_vals)} seeds) 数量不一致，无法成对比较"
                )
            # 方向
            if delta <= 0:
                g03["issues"].append(f"Reference 未正向改善：Δ={delta:.6f} ≤ 0")
            # 3σ_B
            if math.isfinite(sigma_b) and sigma_b > 0:
                ratio = delta / sigma_b
                g03["delta_over_sigma_b"] = round(ratio, 4)
                if ratio < MIN_SIGMA_B:
                    g03["issues"].append(f"Δ/σ_B = {ratio:.4f} < {MIN_SIGMA_B}，改善不显著")
                elif ratio < 5:
                    g03["note"] = f"Δ/σ_B = {ratio:.4f} 落在 3–5 区间，可接受但建议复核"
            else:
                g03["issues"].append("σ_B 为 0 或无法计算，无法判定显著性")

            # 归一化
            upper, upper_src = _find_upper_bound(summary or {})
            if upper is None:
                upper, upper_src = _summary_upper_from_anchors(root)
                if upper is not None:
                    g03["upper_bound_source"] = upper_src
            if upper is None:
                g03["issues"].append("缺少归一化上界 U，无法计算归一化")
            elif upper <= b_mean:
                g03["issues"].append(f"归一化上界 U={upper} 不大于 Baseline 均值 B={b_mean:.6f}，公式不成立")
            else:
                norm = (r_mean - b_mean) / (upper - b_mean)
                g03["upper_bound"] = upper
                g03["upper_bound_source"] = upper_src
                g03["reference_normalized"] = round(norm, 6)
                lo, hi = NORMALIZED_BAND
                if not (lo <= norm <= hi):
                    g03["issues"].append(f"Reference 归一化 {norm:.6f} 不在 [{lo}, {hi}] 内")
            # 与申报值比对（防手填）
            # 容差说明：summary 常把逐 seed 均值四舍五入到 3–6 位，故用相对容差 1e-4。
            # 若 summary 显式声明自己取自「复算链」而非 result.json，则跳过均值比对并标注来源差异。
            if isinstance(summary, dict):
                declared_b, declared_r, declared_sigma = _declared_means(summary)
                policy = str(summary.get("_recorded_value_policy") or "")
                recompute_chain = "复算链" in policy or "recompute" in policy.lower()
                if recompute_chain:
                    g03["note_value_source"] = (
                        "`comparison_summary.json` 声明其数值取自复算链（非 result.json），"
                        "均值比对跳过；G03 结论基于逐 seed result.json 的独立复算"
                    )
                else:
                    def _close(a: float, b: float) -> bool:
                        return abs(a - b) <= max(1e-4, abs(b) * 1e-4)

                    for label, declared, actual in (("Baseline", declared_b, b_mean), ("Reference", declared_r, r_mean)):
                        if isinstance(declared, (int, float)) and not _close(float(declared), actual):
                            g03["issues"].append(
                                f"{label} 申报均值 {declared} 与逐 seed 复算 {actual:.6f} 不一致（疑似手填或证据漂移）"
                            )
                if (not recompute_chain) and isinstance(declared_sigma, (int, float)) and math.isfinite(sigma_b):
                    # Only enforce when the declared sigma uses the same n-1 definition; tolerate legacy
                    # fields explicitly marked as historical (e.g. 0340 `within_seed_sd`), and skip entirely
                    # when the summary declares it comes from a recompute chain rather than result.json.
                    if abs(float(declared_sigma) - sigma_b) > max(1e-4, abs(sigma_b) * 1e-4):
                        g03["issues"].append(
                            f"申报 σ_B {declared_sigma} 与逐 seed 复算 {sigma_b:.6f} 不一致"
                            "（若为历史字段请改用当前 sigma_b）"
                        )
            g03["status"] = "FAIL" if any("不一致" in x or "≤ 0" in x or "<" in x or "不在" in x for x in g03["issues"]) else ("PASS" if not g03["issues"] else "INCOMPLETE")
            if g03["issues"] and g03["status"] == "PASS":
                g03["status"] = "INCOMPLETE"
        else:
            g03["status"] = "INCOMPLETE"
        report["gates"]["G03"] = g03

        # ---------- G01 · 方法优化面（结构检查 + 人工确认） ----------
        g01: dict[str, Any] = {"gate": "G01", "name": "方法优化面", "status": "INCOMPLETE", "issues": []}
        inst = root / "workspace/harbor_task/instruction.md"
        if not inst.is_file():
            # 容错：有些包在根或其它层级
            cands = list(root.rglob("instruction.md"))
            inst = cands[0] if cands else inst
        if not inst.is_file():
            g01["issues"].append("找不到 instruction.md，无法检查方法优化面")
        else:
            text = inst.read_text(encoding="utf-8", errors="replace")
            # 检查是否含「允许修改」类小节
            has_scope = bool(re.search(r"允许修改|allowed\s+(scope|modif)|可修改范围", text, re.IGNORECASE))
            # 检查是否只提超参
            hyperparam_only = bool(
                re.search(r"仅(允许)?(调整|修改)?(超参|学习率|训练轮数)", text)
            ) and not re.search(r"模型(结构|架构)|方法(级)?(修改|更新)|损失函数|采样(策略|规则)|推理(策略)", text)
            g01["instruction_has_allowed_scope"] = has_scope
            if not has_scope:
                g01["issues"].append("instruction.md 未找到「允许修改范围」类小节")
            if hyperparam_only:
                g01["issues"].append("instruction.md 疑似只允许超参调整，不构成方法优化面")
            # guard / 调用链需人工或 L2 审查
            g01["manual_review_required"] = [
                "候选解析/guard 是否真的放行方法级修改（新增类/函数/模块）",
                "评分器调用链是否真的执行候选方法，而非固定 best_method",
            ]
            g01["status"] = "INCOMPLETE" if g01["issues"] else "MANUAL"
        report["gates"]["G01"] = g01

        # ---------- G02 · 合理 Baseline（结构检查 + 人工确认） ----------
        g02: dict[str, Any] = {"gate": "G02", "name": "合理 Baseline", "status": "INCOMPLETE", "issues": []}
        starter_dir = root / "workspace/harbor_task/environment/starter"
        if not starter_dir.is_dir():
            g02["issues"].append("缺少 `environment/starter/`，无法确认 Baseline 来源")
        else:
            g02["starter_present"] = True
        if len(b_vals) < 2:
            g02["issues"].append(f"Baseline 有效 seed 数 {len(b_vals)} < 2，无法做统计判定")
        else:
            g02["baseline_seed_count"] = len(b_vals)
            # 检查每个 seed 是否有训练日志
            base = root / BASELINE_DIR
            missing_logs = [
                sd.name for sd in sorted(base.iterdir())
                if sd.is_dir() and sd.name.lower().startswith("seed")
                and not any(p.name.lower().startswith(("train", "run")) for p in sd.iterdir() if p.is_file())
            ] if base.is_dir() else []
            if missing_logs:
                g02["issues"].append(f"以下 seed 缺少训练日志：{missing_logs}")
        g02["manual_review_required"] = [
            "Baseline 是否被不公平削弱（减训练/减数据/禁用关键输入）",
            "Baseline 与 Reference 的数据、评测、seed、预算是否可比",
        ]
        g02["status"] = "INCOMPLETE" if g02["issues"] else "MANUAL"
        report["gates"]["G02"] = g02

        # ---------- 汇总 ----------
        statuses = [g.get("status") for g in report["gates"].values()]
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
    ap = argparse.ArgumentParser(description="AutoResearch 题包质量门槛校验（G01/G02/G03）")
    ap.add_argument("package", type=Path, help="题包目录或 zip")
    ap.add_argument("--json-out", type=Path, default=None, help="把结果写入 JSON 文件")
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
