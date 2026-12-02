#!/usr/bin/env python3
"""专家感审阅证据门禁检查器（Expert Evidence & Anti-Hollow-Critique Gate）。

功能：
1. 拦截无证据支撑的主观空洞评语（如“设计不严谨”“体验不佳”“有待优化”等低质套话）；
2. 当传入 --workspace <被审仓库目录> 时，自动提取文内引用的代码文件路径与行号
   （兼容 `a/b.py:128`、`a/b.py#L12-L30` 及白话写法 `a/b.py 第 128 行` / `第 14 至 35 行`），
   逐一核验文件在仓库内真实存在且行号未越界（防幻觉路径与越界行号）；
3. 检查长篇工程审阅是否具备定量指标与代码定位密度（防纯抄自述的纸面审阅）；
4. 支持单篇文本/Markdown 或通过 --json-fields 批量核验多模型评语 JSON。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HOLLOW_PHRASES = (
    "模型很蠢",
    "非常愚蠢",
    "设计不严谨",
    "考虑不周",
    "逻辑不够完善",
    "代码不够优雅",
    "体验差",
    "体验不佳",
    "不够智能",
    "不够流畅",
    "有待优化",
    "有待提升",
    "有待改进",
    "需要进一步优化",
    "建议加强",
    "整体表现一般",
)

CODE_EXTS = (
    "py|rs|js|mjs|cjs|ts|tsx|jsx|go|java|c|cc|cpp|h|hpp|cs|rb|php|swift|kt|"
    "sh|bash|zsh|toml|yaml|yml|json|jsonl|sql|md|html|css|scss|vue|svelte|wast|wat"
)

# 匹配 1: path/to/file.py:128 或 path/to/file.py#L128-L140
COLON_REF_RE = re.compile(
    rf"(?<![A-Za-z0-9_./-])([A-Za-z0-9_./-]+?\.(?:{CODE_EXTS}))"
    r"(?::(\d+)(?:-(\d+))?|#L(\d+)(?:-L?(\d+))?)\b"
)

# 匹配 2: 活人感白话引用 path/to/file.py 第 128 行 / 第 14 至 35 行 / 在第 128 行和第 190 行
PROSE_REF_RE = re.compile(
    rf"(?<![A-Za-z0-9_./-])([A-Za-z0-9_./-]+?\.(?:{CODE_EXTS}))"
    r"[^。；\n]{0,18}?第\s*(\d+)\s*(?:(?:至|到|-|~|、|和|及)\s*(?:第\s*)?(\d+)\s*)?行"
)

BARE_PATH_RE = re.compile(
    rf"(?<![A-Za-z0-9_./-])([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+\.(?:{CODE_EXTS}))\b"
)

SYSTEM_EXTERNAL_PREFIXES = ("/tmp/", "/var/", "/opt/", "/usr/", "/etc/", "/mnt/", "/root/", "Z:/", "http://", "https://")


def han_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def build_workspace_index(workspace: Path) -> tuple[Path, dict[str, list[Path]]]:
    ws = workspace.resolve()
    suffix_map: dict[str, list[Path]] = {}
    for p in ws.rglob("*"):
        if p.is_file() and ".git/" not in str(p):
            rel = p.relative_to(ws).as_posix()
            parts = rel.split("/")
            # 建立后缀路径索引（如 core/selector.py -> src/mypkg/core/selector.py）
            for i in range(len(parts)):
                sub = "/".join(parts[i:])
                suffix_map.setdefault(sub, []).append(p)
    return ws, suffix_map


def resolve_in_workspace(
    raw_path: str,
    ws: Path,
    suffix_map: dict[str, list[Path]],
    context_dirs: set[Path] | None = None,
) -> Path | None:
    clean = raw_path.strip("`'\"()[]").lstrip("./")
    if not clean or any(raw_path.startswith(pfx) for pfx in SYSTEM_EXTERNAL_PREFIXES):
        return None
    direct = ws / clean
    if direct.is_file():
        return direct
    cands = suffix_map.get(clean, [])
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        # 优先选择非备份、路径最短的候选
        cands_sorted = sorted(cands, key=lambda x: len(str(x)))
        return cands_sorted[0]
    # 兼容中文并列省写（如前文已提 tests/repro/test_defect_D007.py，紧接着写 D008.py）
    if "/" not in clean and context_dirs:
        ellipsis_hits = [
            f
            for d in context_dirs
            if d.is_dir()
            for f in d.iterdir()
            if f.is_file() and (f.name.endswith(f"_{clean}") or f.name.endswith(f"-{clean}"))
        ]
        if len(ellipsis_hits) == 1:
            return ellipsis_hits[0]
    return None


def extract_line_refs(text: str) -> list[tuple[str, int, int]]:
    refs: list[tuple[str, int, int]] = []
    for m in COLON_REF_RE.finditer(text):
        path = m.group(1)
        start = int(m.group(2) or m.group(4))
        end = int(m.group(3) or m.group(5) or start)
        refs.append((path, start, max(start, end)))
    for m in PROSE_REF_RE.finditer(text):
        path = m.group(1)
        start = int(m.group(2))
        end = int(m.group(3) or start)
        refs.append((path, start, max(start, end)))
    return refs


def audit_block(
    label: str,
    text: str,
    ws_index: tuple[Path, dict[str, list[Path]]] | None,
    require_code_refs: bool,
) -> tuple[list[str], list[str], dict]:
    failures: list[str] = []
    warnings: list[str] = []

    # 1. 空洞评语词扫描
    for phrase in HOLLOW_PHRASES:
        if phrase in text:
            failures.append(f"[{label}] 命中无证据空洞评语词「{phrase}」，请改为具体触发输入、现象与代码位置。")

    # 2. 提取数字指标与代码引用
    num_hits = re.findall(r"\b\d+(?:\.\d+)?%?\b", text)
    line_refs = extract_line_refs(text)
    bare_paths = [
        m.group(1)
        for m in BARE_PATH_RE.finditer(text)
        if not any(m.group(1).startswith(p) for p in SYSTEM_EXTERNAL_PREFIXES)
    ]

    hc = han_count(text)
    if hc >= 280 and len(num_hits) < 2:
        warnings.append(f"[{label}] 正文 {hc} 汉字但定量数字不足 2 处，存在泛泛而谈风险。")
    if require_code_refs and hc >= 350 and not line_refs and not bare_paths:
        warnings.append(f"[{label}] 正文 {hc} 汉字但未检测到任何具体文件路径或行号锚点。")

    # 3. 对照被审仓库核验路径存在性与行号越界
    verified_refs = 0
    if ws_index is not None:
        ws, suffix_map = ws_index
        checked_paths: set[str] = set()
        context_dirs: set[Path] = set()
        for raw_p, l_start, l_end in line_refs:
            if any(raw_p.startswith(pfx) for pfx in SYSTEM_EXTERNAL_PREFIXES):
                continue
            resolved = resolve_in_workspace(raw_p, ws, suffix_map, context_dirs=context_dirs)
            if resolved is None:
                failures.append(f"[{label}] 引用的文件在仓库中不存在：{raw_p}（行 {l_start}-{l_end}）")
                continue
            context_dirs.add(resolved.parent)
            total_lines = len(resolved.read_text(encoding="utf-8", errors="ignore").splitlines())
            if l_start < 1 or l_end > max(1, total_lines):
                failures.append(
                    f"[{label}] 行号越界：{raw_p} 引用第 {l_start}-{l_end} 行，但实际文件仅 {total_lines} 行（{resolved.relative_to(ws)}）"
                )
            else:
                verified_refs += 1
            checked_paths.add(raw_p)

        for raw_p in bare_paths:
            if raw_p in checked_paths:
                continue
            # 跳过常见已声明被删或外部路径关键词附近的路径不误报，仅核验常规源码路径
            if raw_p.startswith(("src/", "tests/", "lib/", "crates/", "packages/")):
                resolved = resolve_in_workspace(raw_p, ws, suffix_map)
                if resolved is None:
                    warnings.append(f"[{label}] 提及的路径在当前仓库未找到：{raw_p}（若属指出缺失项可忽略）")
                else:
                    verified_refs += 1

    stats = {
        "han": hc,
        "numbers": len(num_hits),
        "line_refs": len(line_refs),
        "bare_paths": len(bare_paths),
        "verified_in_workspace": verified_refs,
    }
    return failures, warnings, stats


def main() -> int:
    ap = argparse.ArgumentParser(description="检查专家审阅稿的证据锚点真实性与反空话门禁")
    ap.add_argument("path", help="待检 Markdown、文本或 JSON 文件路径")
    ap.add_argument("--workspace", help="可选：被审代码仓库或交付目录根路径，用于逐条校验引用文件与行号", default=None)
    ap.add_argument(
        "--json-fields",
        help="当输入为 JSON 数组或对象时，指定要检查的文本字段名（逗号分隔，如 product_remark,process_remark,feedback）",
        default=None,
    )
    ap.add_argument("--workspace-template", help="批量 JSON 模式下按条目动态拼接仓库路径模板，如 /path/{run_id}_{model}/workspace/交付", default=None)
    args = ap.parse_args()

    target = Path(args.path)
    if not target.is_file():
        print(f"找不到待检文件：{target}", file=sys.stderr)
        return 2

    default_ws = build_workspace_index(Path(args.workspace)) if args.workspace else None

    all_failures: list[str] = []
    all_warnings: list[str] = []

    if args.json_fields:
        fields = [f.strip() for f in args.json_fields.split(",") if f.strip()]
        data = json.loads(target.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else [data]
        ws_cache: dict[str, tuple[Path, dict[str, list[Path]]]] = {}

        for idx, item in enumerate(items):
            item_id = f"{item.get('run_id', idx)}_{item.get('model', '')}".strip("_")
            item_ws = default_ws
            if args.workspace_template:
                ws_path = Path(args.workspace_template.format(**item))
                if ws_path.is_dir():
                    key = str(ws_path.resolve())
                    if key not in ws_cache:
                        ws_cache[key] = build_workspace_index(ws_path)
                    item_ws = ws_cache[key]
            for fn in fields:
                val = str(item.get(fn, ""))
                if not val.strip():
                    continue
                need_code = fn in {"product_remark", "review", "findings"}
                f_list, w_list, st = audit_block(f"{item_id}.{fn}", val, item_ws, require_code_refs=need_code)
                print(
                    f"[{item_id}.{fn}] 汉字={st['han']} 数字={st['numbers']} "
                    f"行号锚点={st['line_refs']} 路径={st['bare_paths']} 仓内核实={st['verified_in_workspace']}"
                )
                all_failures.extend(f_list)
                all_warnings.extend(w_list)
    else:
        text = target.read_text(encoding="utf-8")
        f_list, w_list, st = audit_block(target.name, text, default_ws, require_code_refs=True)
        print(
            f"[{target.name}] 汉字={st['han']} 数字={st['numbers']} "
            f"行号锚点={st['line_refs']} 路径={st['bare_paths']} 仓内核实={st['verified_in_workspace']}"
        )
        all_failures.extend(f_list)
        all_warnings.extend(w_list)

    if all_failures:
        print("\n证据门禁未通过（需修正）：")
        for f in all_failures:
            print(f"- {f}")
    if all_warnings:
        print("\n专家审阅提醒（请人工确认）：")
        for w in all_warnings:
            print(f"- {w}")
    if not all_failures and not all_warnings:
        print("\n专家证据门禁全部通过：零空话、路径与行号锚点核验无误。")

    return 1 if all_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
