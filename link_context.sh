#!/usr/bin/env bash
# Put JARVIS's standing context where JARVIS will actually read it.
#
#     ./link_context.sh            # show what it would do
#     ./link_context.sh --yes      # do it
#
# Why this is needed at all:
#
# `runtime.py` runs `claude -p` with cwd set to JARVIS_WORKDIR, and
# .env.example sets that to ~ — deliberately, so JARVIS can see every project
# on the box rather than only this one. But Claude Code reads CLAUDE.md from
# the working directory and its parents, and finds project skills under
# `.claude/skills` there. Neither walks *down* into subdirectories. So with the
# default workdir, this repo's CLAUDE.md and `.agents/skills/` sit below the
# working directory and never load: JARVIS runs with no idea what it is.
#
# Two symlinks fix it, and leave git as the single source of truth. Re-running
# is safe, and it will not overwrite a CLAUDE.md you wrote yourself.
set -u

cd "$(dirname "$0")" || exit 1
REPO="$(pwd)"
WRITE=0
[ "${1:-}" = "--yes" ] && WRITE=1

ok()   { printf "  \033[32m✓\033[0m %s\n" "$1"; }
bad()  { printf "  \033[31m✗\033[0m %s\n" "$1"; }
note() { printf "    %s\n" "$1"; }
act()  { printf "  \033[33m→\033[0m %s\n" "$1"; }

# Where JARVIS will actually be running. .env wins, then the example's default.
WORKDIR="$(sed -n 's/^JARVIS_WORKDIR=//p' .env 2>/dev/null | head -1)"
[ -z "$WORKDIR" ] && WORKDIR="$HOME"
WORKDIR="$(eval echo "$WORKDIR")"

echo
printf "\033[1m%s\033[0m\n" "JARVIS standing context"
echo
ok "repo     $REPO"
ok "workdir  $WORKDIR"

if [ ! -d "$WORKDIR" ]; then
  bad "workdir does not exist — check JARVIS_WORKDIR in .env"
  exit 1
fi

# Already in scope? Then Claude Code finds everything on its own.
case "$REPO/" in
  "$WORKDIR"/) ok "workdir is the repo — nothing to link"; echo; exit 0 ;;
esac

link() {  # link <target> <linkname> <label>
  local target="$1" name="$2" label="$3"
  if [ -L "$name" ]; then
    if [ "$(readlink "$name")" = "$target" ]; then
      ok "$label already linked"
      return
    fi
    act "$label points elsewhere — repointing"
    [ "$WRITE" -eq 1 ] && ln -sfn "$target" "$name"
    return
  fi
  if [ -e "$name" ]; then
    bad "$label exists and is not ours — leaving it alone"
    note "add this line to $name instead, which imports ours:"
    note "    @$target"
    return
  fi
  act "link $label"
  if [ "$WRITE" -eq 1 ]; then
    mkdir -p "$(dirname "$name")"
    ln -sfn "$target" "$name"
  fi
}

echo
link "$REPO/CLAUDE.md" "$WORKDIR/CLAUDE.md" "CLAUDE.md"

for dir in "$REPO"/.agents/skills/*/; do
  [ -d "$dir" ] || continue
  skill="$(basename "$dir")"
  link "${dir%/}" "$HOME/.claude/skills/$skill" "skill: $skill"
done

echo
if [ "$WRITE" -eq 1 ]; then
  ok "done — restart JARVIS, then ask it what it knows about the vault"
else
  note "Dry run. To apply:  ./link_context.sh --yes"
fi
echo
