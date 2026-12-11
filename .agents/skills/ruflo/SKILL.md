---
name: ruflo
description: Decide whether and how to use ruflo (ruvnet/ruflo, published as ruflo / claude-flow / @claude-flow/cli) for multi-agent orchestration from inside the JARVIS project — coordinated swarms, sub-agents, persistent vector memory, hooks and background workers, SPARC workflows, and its 30+ plugin catalogue. Use when a task is genuinely too large for one agent, when the operator asks for swarms or parallel agents, or when they ask what ruflo can do here. Also covers what ruflo cannot do on a Claude subscription, why it is not installed into this project, and how to run it per task without taxing every voice turn.
---

# ruflo, from inside JARVIS

`ruflo` is rUv's cross-agent orchestration layer — the claude-flow v3 lineage.
It is real and substantial: a Rust and TypeScript monorepo, 60+ agent roles,
hierarchical and mesh swarm topologies, an HNSW-indexed memory store, hooks,
background workers, and a plugin catalogue. Invoked as `npx ruflo <command>`.

This skill exists because the interesting question is not what ruflo does. It
is what ruflo can do **here**, on a subscription, without wrecking a voice
loop. Two findings decide that, and ruflo's own documentation does not lead
with either.

## Finding 1 — its agent execution needs an API key

`agent_execute` routes through `callAnthropicMessages()`, which dispatches on
`ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY` or `OLLAMA_API_KEY` and errors with
"no provider configured" when none is set. Its own user guide lists
`ANTHROPIC_API_KEY` as required for Claude models.

JARVIS exists to run on the operator's subscription. `CLAUDE.md` constraint 1
and the header of `runtime.py` both forbid an API key. So:

- **Swarms, `agent_spawn` and `agent_execute` are per-token billing**, not
  subscription work. Do not present them as free, and do not set a key to make
  them run. If the operator wants them, say plainly that it is metered API
  usage and let them decide.
- **The coordination tools are fine.** Memory, hooks, task and workflow tools
  run locally; the thinking still happens in the `claude` CLI on the
  subscription. That half costs nothing extra.
- A local Ollama model is the third option and costs nothing per token, but it
  is not Claude. Worth mentioning only if the operator raises it.

## Finding 2 — installing it would tax every voice turn

`runtime.py` runs `claude -p` with `cwd` set to the project root, so anything
in `.mcp.json` or `.claude/settings.json` loads on **every** spoken turn.
`npx ruflo init` writes exactly those files. A 40-to-300 tool MCP surface and
a hook set on each "hey JARVIS" buys latency and context for capability the
turn is not using, against a 180-second idle timeout.

So ruflo is deliberately **not** initialised in this project. Reach for it per
task instead.

## Running it per task

From a terminal in the project, or ask JARVIS to run it. Nothing is installed
and nothing persists into the voice loop:

```bash
npx ruflo doctor          # environment check; needs Node 20+
npx ruflo plugins list    # the catalogue, with descriptions
npx ruflo mcp list        # the full tool surface, before committing to it
```

If a task genuinely warrants orchestration, prefer a **separate working
directory** so its `.mcp.json` and hooks never reach the HUD's `cwd`:

```bash
npx ruflo init            # run this in a scratch dir, not the project root
```

Then let that directory be its own Claude Code session. JARVIS keeps answering
on the subscription; the swarm is a thing you visit.

## When it is worth it — and for LeadBack, right now, it is not

Check the vault before reaching for this, because the answer is currently no.
`What is blocking revenue` says it plainly: "Not engineering. Every remaining
blocker is administrative, cheap, and measured in minutes." `Traction` puts
the product at zero paying clients and no stranger having ever used it, after
two months of building.

An orchestration framework multiplies engineering throughput. LeadBack does
not have an engineering throughput problem — it has a Stripe account that
takes twenty minutes, a mailbox costing a few dollars, thirty drafted emails
unsent and a finished ad campaign that is paused. Spinning up a swarm against
that is the comfortable move and it buys nothing. Say so rather than installing
anything.

So if the operator asks for swarms, answer in this order: what the vault says
is actually blocking revenue, then that swarms are metered API usage, then how
to run it anyway if they still want to. Their call, not yours — but they should
hear the first part.

It becomes worth considering if that changes: a build with genuinely parallel
independent tracks, a long refactor across many files where a reviewer agent
earns its keep, or work to run unattended and audit afterwards. ruflo's own
skill is blunt on the floor — "do NOT suggest ruflo for one-shot edits, simple
bug fixes, or tasks a single agent can complete in one turn." That applies
doubly where the overhead lands on a voice interface.

## What not to borrow

- **Do not swap the vault for ruflo's memory store.** SQLite plus HNSW vectors
  would retrieve well and would stop the memory being a folder of markdown the
  operator can open in Obsidian, which is the point of the project. `memory.py`
  already does BM25F with graph expansion on stdlib alone. Where recall does
  miss, it is a synonym problem, and the fix is an `aliases:` line in the note
  rather than a vector database — see `CLAUDE.md`.
- **Do not copy its `CLAUDE.md` conventions.** Theirs is ~72 KB. Ours is read
  on every spoken turn.
- **Do not install its hook set.** The published POSIX hooks shell out to `jq`
  and `xargs` on every Bash and Edit call, and the manifest itself flags them
  as legacy, unaudited and broken on Windows.

## Sources

Checked against the repository at `ruvnet/ruflo` v3.87.0, December 2026:
`SKILL.md`, `package.json`, `.claude-plugin/plugin.json`,
`.claude-plugin/hooks/hooks.json`, `docs/USERGUIDE.md`,
`scripts/smoke-agent-execute-providers.mjs`, and
`v3/@claude-flow/cli/src/commands/init.ts`. Version numbers drift — re-check
`npx ruflo doctor` rather than trusting this page on specifics.
