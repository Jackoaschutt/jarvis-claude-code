# Vendored: ECC

Third-party code, copied in verbatim. None of it is JARVIS's own work. Nothing
here runs on its own; 16 of the 328 skills can be opted in with
`scripts/install-ecc-skills.sh`. See [Status](#status) for what is active and
[Audit](#audit) for what was checked.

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
| `hooks/` | 9 files (upstream's 56 KB `hooks.json` was removed — see [Audit](#audit)) |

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
Code does not pick any of this up on its own.

`scripts/install-ecc-skills.sh` (added later, in #13) opts a chosen 16 of the
328 skills into `~/.claude/skills`, where they load for every project on the
machine. Those 16 are **pure markdown — no scripts, no executables**, so
installing them activates no code. Everything in the audit below concerns the
312 skills that installer does *not* touch.

## Audit

Audited 2026-12-24, at commit `e9274d2`. Scope: all 23 files in `vendor/ecc`
that carry an executable bit, read statically. **No malicious code was found** —
no pipe-to-shell, no cron/launchd/systemd/shell-rc persistence, no `sudo` or
permission widening, no `git push`/`commit`/`remote` writes, no obfuscation.
Every `rm -rf` is scoped to a lock directory or a tempfile. The
credential-shaped patterns are *redaction* logic (`_SECRET_RE` scrubs secrets
out of logs before writing), not collection.

Two findings worth acting on:

- **`hooks/hooks.json` could not work in this vendoring — now removed.** It
  registered 28 matcher blocks across 8 lifecycle events, each dispatching
  through a minified inline `node -e` to
  `scripts/hooks/lifecycle-hook-bootstrap.js`,
  `scripts/hooks/plugin-hook-bootstrap.js` or
  `scripts/hooks/posttooluse-dispatcher.js` — and `scripts/` was not vendored.
  Registered, it would have failed rather than worked, and at 53 KB of minified
  JavaScript inlined into JSON it was the least reviewable artifact in the tree.
  Deleted rather than carried. Restore it from upstream if `scripts/` is ever
  vendored too.

  **The same defect remains in four siblings**, which were left in place:
  `hooks/qoder-hooks.json`, `hooks/codex-hooks.json` and
  `hooks/memory-persistence/hooks.json` all dispatch into the same absent
  `scripts/hooks/`, and `hooks/antigravity-hooks.json` uses the same inline
  `node -e` pattern. `hooks/hooks.metadata.json` is the fingerprint index for
  the entries that `hooks.json` held, so it now describes nothing. None of these
  is loaded by anything; they are dead weight rather than a hazard.
- **`continuous-learning-v2` starts a background daemon.** Seven of the 23
  executables are its. Registered as a hook it logs every tool call to a local
  JSONL, **auto-starts a daemon on the first hook fire** (lazy-start, `nohup`),
  and that daemon periodically spawns `claude --model haiku --print` unattended,
  spending the subscription on its own schedule. Containment is real and
  deliberate — `--restricted`, `--setting-sources ""`,
  `--disallowedTools "mcp__*"`, scoped edit rules, a kill-watchdog, active-hours
  and per-project cooldown guards, secret scrubbing. Nothing sneaky; but a skill
  that silently starts a billing daemon is worth consenting to rather than
  discovering. It is not among the installer's 16.

Minor: `skills/ios-icon-gen/scripts/iconify_gen.sh` builds
`/tmp/iconify_preview_${collection}_${name}.svg` with no `mktemp`, from an
unsanitized icon id. The string does take `../` traversal, but `curl --fail`
writes nothing unless the API returns 200, which a traversal id will not — so in
practice this is a predictable-temp-name symlink nit on a shared machine, in a
macOS-only script.

Everything else read clean: both `hooks/hermes/*.py` are fail-open and careful;
`terminal-opener` uses `shell: false` and validates the executable;
`master-agreement-generator` spawns `pandoc` with argument arrays; the
`skill-stocktake` and `rules-distill` scripts are read-only JSON emitters;
`openclaw-persona-forge/gacha.py` uses `secrets`.

### What the audit did not cover

- **Nothing was executed.** Static reading only.
- **The executable bit is not the real boundary.** `vendor/ecc` holds 146
  shell/Python/JS/Swift files; only 23 carry the bit. All 146 are equally
  runnable by an agent that invokes the interpreter. The other 123 are unread.
- **752 of the 768 markdown files are unread.** For a markdown skill the risk is
  what it instructs an agent to *do*, not what it executes. The 16 that the
  installer actually activates were swept for instruction-level risk (commands
  to run, safeguard bypasses, autonomous pushes, exfiltration shapes); every hit
  was defensive teaching material. The rest have not been looked at.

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

Note that this restores `hooks/hooks.json`, which was deliberately deleted (see
[Audit](#audit)). Delete it again after re-syncing, unless `scripts/` is being
vendored this time — in which case the hook wiring would actually resolve, and
the 53 KB of minified inline JavaScript wants reading before it is registered.

Local edits to vendored files are lost on re-sync. If you need to change
something, keep the change outside `vendor/` where it will survive.
