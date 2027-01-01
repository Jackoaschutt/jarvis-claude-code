# Vendored: ECC

Third-party code, copied in verbatim. Nothing here is JARVIS's own work, and
nothing here is wired into JARVIS yet — see [Status](#status).

## Upstream

| | |
|---|---|
| Source | <https://github.com/affaan-m/ecc> |
| Commit | `bf100d562a6643406a67a0ec3c63a6b68058112f` |
| Subject | `fix(commands): resolve ECC scripts from the install root (#4128)` |
| Date | 2026-12-16 |
| Version | 2.2.3 |
| License | MIT — Copyright (c) 2026 Affaan Mustafa (see `LICENSE`) |

ECC describes itself as "the agent harness operating system". It follows the
same Claude Code conventions JARVIS does — `skills/<name>/SKILL.md`,
`agents/*.md`, `commands/*.md` — which is why the payload drops in unmodified.

## What was taken

Only the agent definitions. 11 MB of ~80 MB upstream.

| Directory | Contents |
|---|---|
| `skills/` | 328 skills, 671 files |
| `agents/` | 72 agent definitions |
| `commands/` | 99 slash commands |
| `rules/` | 122 files across 22 rule sets |
| `hooks/` | 10 files, including a 56 KB `hooks.json` |

## What was left behind

`assets/` (23 MB of images), `docs/` (19 MB), `tests/` (11 MB), `scripts/`,
`docker/`, `src/`, `examples/`, `manifests/`, `schemas/`, `contexts/`,
`integrations/`, `plugins/`, `scaffolds/`, `workflows/`, the `ecc2/` and `pi/`
subprojects, every per-tool config directory (`.claude/`, `.cursor/`,
`.codex/`, `.gemini/`, and the dozen-odd others), and all package manifests.

Upstream's own `install.sh` / `install.ps1` were deliberately not taken. They
install ECC as a harness in its own right; vendoring is not installing.

## Status

**Inert.** These files sit in `vendor/` and are read by nothing. JARVIS's own
`skills/`, `.claude/skills/` and `.agents/skills/` are untouched, so Claude
Code does not pick any of this up. Wiring a skill in is a separate, deliberate
step.

Two things to check before you do wire anything up:

- **23 files are executable** — shell scripts, Python and Node under
  `skills/*/scripts/` and `skills/*/hooks/`. They were copied with their mode
  bits intact and have not been read or audited here. Read one before you run
  it.
- **`hooks/hooks.json` is upstream's hook wiring**, not JARVIS's. It assumes
  ECC's own install layout and paths. Do not merge it into a JARVIS settings
  file without reading it.

## Re-syncing

This is a flat copy, not a submodule or a subtree, so there is no merge path —
replace the directories wholesale:

```bash
git clone --depth 1 https://github.com/affaan-m/ecc /tmp/ecc-sync
rm -rf vendor/ecc/{skills,agents,commands,hooks,rules}
cp -a /tmp/ecc-sync/{skills,agents,commands,hooks,rules} vendor/ecc/
cp -a /tmp/ecc-sync/LICENSE vendor/ecc/LICENSE
```

Then update the commit, date and version in the table above, and review the
diff for anything that changed under a path JARVIS has come to depend on.

Local edits to vendored files are lost on re-sync. If you need to change
something, keep the change outside `vendor/` where it will survive.
