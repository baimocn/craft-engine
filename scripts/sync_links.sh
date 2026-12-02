#!/usr/bin/env bash
# 墨枢 (craft-engine) 全局软链接一键同步与旧散装技能归档脚本
# 兼容环境：Antigravity (~/.gemini/config/skills)、ZCode (~/.zcode/skills)、
#          Claude Code (~/.claude/skills)、Codex / Agents (~/.agents/skills)

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_SRC="${REPO_ROOT}/skills/craft-engine"
ARCHIVE_DIR="${CRAFT_ENGINE_ARCHIVE_DIR:-${HOME}/.cache/craft-engine-archived-skills}"
STAMP="$(date +%Y%m%d_%H%M%S)"

if [[ ! -f "${SKILL_SRC}/SKILL.md" ]]; then
  echo "[ERROR] 未找到技能入口文件: ${SKILL_SRC}/SKILL.md" >&2
  exit 1
fi

TARGET_DIRS=(
  "${HOME}/.gemini/config/skills"
  "${HOME}/.zcode/skills"
  "${HOME}/.claude/skills"
  "${HOME}/.agents/skills"
)

LEGACY_NAMES=(
  "human-writing"
  "prompt-master"
)

mkdir -p "${ARCHIVE_DIR}"

echo "=== 1. 归档并清理已整合的旧版散装技能 (human-writing / prompt-master) ==="
for dir in "${TARGET_DIRS[@]}"; do
  mkdir -p "${dir}"
  for legacy in "${LEGACY_NAMES[@]}"; do
    candidate="${dir}/${legacy}"
    if [[ -L "${candidate}" ]]; then
      echo "  [unlink] 移除旧软链接: ${candidate} -> $(readlink "${candidate}")"
      rm -f "${candidate}"
    elif [[ -e "${candidate}" ]]; then
      parent_tag="$(basename "$(dirname "${dir}")")"
      dest="${ARCHIVE_DIR}/${parent_tag}_${legacy}_${STAMP}"
      echo "  [archive] 备份实体目录: ${candidate} -> ${dest}"
      mv "${candidate}" "${dest}"
    fi
  done
done

echo "=== 2. 挂载全局软链接 craft-engine -> ${SKILL_SRC} ==="
for dir in "${TARGET_DIRS[@]}"; do
  link_path="${dir}/craft-engine"
  if [[ -L "${link_path}" ]]; then
    rm -f "${link_path}"
  elif [[ -e "${link_path}" ]]; then
    dest="${ARCHIVE_DIR}/existing_craft-engine_${STAMP}"
    mv "${link_path}" "${dest}"
  fi
  ln -s "${SKILL_SRC}" "${link_path}"
  echo "  [linked] ${link_path} -> $(readlink "${link_path}")"
done

echo "=== 3. 当前四大全局技能目录状态核验 ==="
for dir in "${TARGET_DIRS[@]}"; do
  echo "--- ${dir} ---"
  ls -la "${dir}"
done
