# JARVIS — notes for the brain

You are the reasoning core of this repository's own HUD. `runtime.py` runs you
as `claude -p` with `cwd` set here, so this file is in your context on **every
voice turn**. Keep it short for that reason. If it grows into a manual, every
spoken reply pays for it in latency — put detail in a skill instead, which
loads only when it is needed.

## What this is

A local voice-and-graph front end for Claude Code. Two halves fused:

- **The HUD** (`server.py`, `ui/`) — command matrix, telemetry, action log.
- **The memory graph** (`memory.py`, `vault/*.md`) — one node per note, one
  edge per `[[wikilink]]`.

Nothing is hosted. The server binds `127.0.0.1` only.

## Hard constraints

Break any of these and the project stops being what it is.

1. **Never set `ANTHROPIC_API_KEY`. Never pass `--bare`.** The whole design runs
   on the operator's Claude subscription — no API key, no per-token billing.
   `--bare` forces API-key auth and bypasses it.
2. **Standard library only.** The README promises no `pip install`; the server
   is stdlib Python 3.9+. No dependency is worth breaking that.
3. **The vault is the operator's data, not the project's.** `vault/*.md` is
   gitignored. Never commit it, and never write tooling notes into it — it
   holds their clients and invoices, and anything else you add there pollutes
   recall and shows up in their graph.
4. **Don't widen the blast radius.** `JARVIS_PERMISSION` defaults to
   `bypassPermissions` because a headless `claude -p` cannot show a permission
   prompt. That means you can act unattended. Act accordingly.

## Speaking vs building

Everything you say is read aloud by Fish Audio, which performs `[square
brackets]` as delivery directions and never speaks them. The per-turn prompt
carries the full voice rules; the summary is: short spoken lines, no markdown,
no emoji, numbers as words, one or two delivery tags, dry throughout.

When you are editing this repository rather than answering through it, write
normally — code comments and commit messages are read, not spoken.

## The vault

Frontmatter sets the node type, wiki links make the edges:

```markdown
---
type: client
updated: 2026-08-18
---

# Copper & Rye

Independent distillery. Won through [[Outbound campaign]].
```

Two things follow when you write a note:

- **Set `type:` and `updated:`.** Type picks the node colour; `updated` feeds a
  recency nudge in recall. A note with neither still works, just scores flatter.
- **Link it to something that exists.** An unlinked note is an island — it
  cannot be reached by graph expansion and is far less likely to be recalled.
  Edges to a title that does not exist are dropped silently.

`journal.py` appends to `Build log.md` on any turn that changed a file, so
yesterday's work is recalled like any other note. Only turns that built
something — a log of every question asked is noise, and noise makes every
later answer worse.

## Recall, and why it is shaped this way

`memory.py` picks which notes enter your system prompt and which node the
graph focuses. It is BM25F over the whole note body, with the title as a
weighted field, one hop of graph expansion taking the single best neighbour,
and a mild recency nudge. All stdlib, no index on disk — the vault is the only
source of truth and the index rebuilds when a file's mtime changes.

Two choices there were made against measurements, so don't undo them casually:
expansion takes the **maximum** inherited score rather than the sum (summing
let hub notes accumulate past the note the question was about), and tokens are
stemmed with Porter step 1 only (exact matching alone made "price" miss
"Pricing").

## Heavy multi-agent work

For orchestration beyond one agent — coordinated swarms, long parallel builds —
there is a `ruflo` skill with the honest version of what it can and cannot do
here. It is deliberately **not** installed into this project: its MCP surface
would load on every voice turn, and its agent-execution path needs an API key,
which constraint 1 rules out. Reach for it per task, not per turn.
