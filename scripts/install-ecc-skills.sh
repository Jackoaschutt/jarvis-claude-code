#!/usr/bin/env bash
# Install the shortlisted ECC skills into ~/.claude/skills, where Claude Code
# loads them for every project on this machine.
#
#   bash scripts/install-ecc-skills.sh            # install them
#   bash scripts/install-ecc-skills.sh --list     # show them, change nothing
#   bash scripts/install-ecc-skills.sh --remove   # take them out again
#
# Safe to re-run. It only ever touches the skills named below; anything else
# already in ~/.claude/skills is left alone.
#
# Why a subset: vendor/ecc holds 328 skills. Claude Code loads every skill's
# name and description into context at the start of EVERY session on this
# machine -- including the JARVIS server and any scheduled job. All 328 cost
# about 26,700 tokens a session. These 16 cost about 1,300.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
SRC="$REPO/vendor/ecc/skills"
DEST="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"

SKILLS=(
  codebase-onboarding
  verification-loop
  git-workflow
  conventional-commit-review
  security-review
  llm-trading-agent-security
  python-patterns
  python-testing
  fastapi-patterns
  react-patterns
  postgres-patterns
  latency-critical-systems
  eval-harness
  config-gc
  workspace-surface-audit
  safety-guard
)

MODE="${1:-install}"

if [ "$MODE" = "--list" ]; then
  printf '%s\n' "would install into $DEST:"
  for s in "${SKILLS[@]}"; do
    [ -d "$SRC/$s" ] && printf '  %s\n' "$s" || printf '  %s  (NOT FOUND in vendor/ecc)\n' "$s"
  done
  exit 0
fi

if [ "$MODE" = "--remove" ]; then
  removed=0
  for s in "${SKILLS[@]}"; do
    if [ -d "$DEST/$s" ]; then rm -rf "${DEST:?}/$s"; printf '  removed %s\n' "$s"; removed=$((removed+1)); fi
  done
  printf '\n%s skill(s) removed from %s\n' "$removed" "$DEST"
  exit 0
fi

[ -d "$SRC" ] || {
  printf 'vendor/ecc/skills is not in this checkout.\n  Run: git -C %s pull\n' "$REPO" >&2
  exit 1
}

mkdir -p "$DEST"
installed=0
missing=0
for s in "${SKILLS[@]}"; do
  if [ -d "$SRC/$s" ]; then
    rm -rf "${DEST:?}/$s"
    cp -R "$SRC/$s" "$DEST/$s"
    printf '  %s\n' "$s"
    installed=$((installed+1))
  else
    printf '  %s  SKIPPED - not in vendor/ecc\n' "$s" >&2
    missing=$((missing+1))
  fi
done

printf '\n%s skill(s) installed into %s\n' "$installed" "$DEST"
[ "$missing" -gt 0 ] && printf '%s skipped.\n' "$missing"
printf 'They load in every project on this machine from your next session.\n'
printf 'To undo: bash scripts/install-ecc-skills.sh --remove\n'
