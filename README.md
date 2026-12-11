# JARVIS · Claude Code Memory HUD

A local voice-and-graph front end for **Claude Code**. The brain is your own
`claude` CLI, so it runs on your Claude subscription — no API key, no per-token
billing. The memory is a folder of markdown you can open in Obsidian.

Nothing is hosted. The server binds to `127.0.0.1` only.

## Quick start with Claude Code

Paste this into a fresh Claude Code session:

> Clone https://github.com/Itsme23476/jarvis-claude-code and set it up for me.
> Read SETUP-PROMPT.md in the repo first and follow it — it has the rules that
> matter. Short version: it runs on my Claude subscription so never use `--bare`
> and never set ANTHROPIC_API_KEY; ask me for my Fish Audio key and put it in
> `.env` without printing it back; help me pick a voice; then start it and verify
> it actually speaks before telling me it works.
>
> One thing to get right: Fish Audio performs `[square brackets]` as delivery
> directions and never speaks them, so write JARVIS's lines to be spoken —
> `[dry]`, `[warm]`, `[lightly amused]`, or free-form like `[the calm tone of
> someone who has done this a thousand times]`. No markdown, no emoji, numbers as
> words, deadpan throughout.

## What it is

Two things fused together:

- **The HUD** — command matrix, live telemetry, action log, reactor core.
- **The memory graph** — every note in your vault as a node, every `[[wikilink]]`
  as an edge. Click a node and only it and its neighbours light up. Shift-click a
  second node to trace the shortest path between them.

The graph is not decoration. When you ask JARVIS something, the server finds the
vault notes that answer it, injects them into Claude's system prompt, **and
focuses the graph on the note it used** — so you watch the answer come out of a
specific file.

## Run it

```bash
./setup.sh
```

One command, safe to re-run. It checks you have `python3` and the `claude` CLI,
creates `.env`, takes your Fish Audio key without echoing it, lets you pick a
voice from the real library by number, plays the result back so you can hear
that it works, then starts the server on <http://localhost:8720>.

Skip the key and it still runs — you just get the browser's robotic voice
instead of a real one.

Already set up, or want the pieces by hand:

```bash
python3 seed_vault.py     # writes a sample agency vault (skip if you have one)
./start.sh
```

Then open <http://localhost:8720>.

Requirements: Python 3.9+ and Claude Code on your PATH. No pip installs — the
whole server is standard library.

## The vault

`vault/*.md`. Frontmatter sets the type, wiki links make the edges:

```markdown
---
type: client
updated: 2026-08-18
---

# Copper & Rye

Independent distillery. Won through [[Outbound campaign]] and
qualified with [[Lead qualification]].
```

Types drive the colours in the filter legend: `client`, `project`, `call`,
`note`, `concept`, `person`, `invoice`, `proposal`, `sop`, `brief`, `campaign`.

Point it at a real Obsidian vault with `JARVIS_VAULT=~/Documents/MyVault`. The
graph reloads from disk automatically when files change, or on `/graph`.

**Your vault is not tracked by git.** `vault/*.md` is gitignored and the
sample notes are no longer committed, because tracking them meant `git pull`
could resurrect notes you had deleted and `git stash` could undo your edits —
both of which happened here — and it put real business notes one `git commit`
away from a public repository. A fresh clone has an empty vault; run
`seed_vault.py` if you want the sample.

**Clear the sample before you rely on it.** `seed_vault.py` writes an invented
agency so a fresh install has a graph worth looking at, and
`commands.context_block` puts matching notes into Claude's system prompt every
turn — so left in place, JARVIS reasons about your business with nine
fictional clients in its context and never mentions it.

```bash
python3 clear_sample_vault.py          # show what would go
python3 clear_sample_vault.py --yes    # remove it
```

It works out what to remove by running `seed_vault.py` into a temporary
directory and deleting exactly those filenames, so it cannot touch a note the
sample never created — yours, the `Build log`, anything written in Obsidian.
`python3 seed_vault.py` puts the sample back.

`seed_leadback.py` is the other half: the vault this deployment actually runs
on. It is worth reading as an example of the shape rather than copying, since
it describes one specific business. The rule it follows is the one that
matters — where something is not known, there is a note saying so rather than
a plausible number, because these notes become things Claude believes.

## How recall works

Recall decides two things at once: which notes go into Claude's system prompt,
and which node the graph focuses. So it is worth knowing what it does.

It is BM25F over the whole note body, with the title as a weighted field, one
hop of graph expansion, and a mild recency nudge from `updated:`. Standard
library, no index on disk — the vault is the only source of truth, and the
index rebuilds whenever a file's modification time changes. A full reindex of
133 notes takes about 7 ms; a lookup, well under a millisecond.

Three things follow for how you write notes:

- **Everything in the note counts.** Recall reads the whole body, not a
  preview of it, so a detail buried at the end is as findable as the first
  line.
- **Titles are the strongest signal.** Name a note what you would call it out
  loud. Asking about "pricing" focuses the note called `Pricing`, not whatever
  else mentions the word.
- **Links are part of recall, not decoration.** A note adjacent to a hit
  inherits part of its score, so asking about the ad campaign also surfaces
  `[[What is blocking revenue]]`. An unlinked note is an island and is harder
  to reach.
- **`aliases:` is how you fix a miss.** Recall matches words, so a question
  phrased in other words than the note finds nothing: "what is stopping me
  getting paid" shares no word with a note called `What is blocking revenue`,
  and "what do i charge" shares none with `Pricing`. Both recalled nothing at
  all until the notes declared what they are also called.

```markdown
---
type: note
aliases: charge, what do i charge, cost, how much, price, fees
updated: 2026-11-25
---
```

Spoken questions are the ones that miss, which matters when speaking is the
whole interface. On the fifteen questions this was tuned against, the right
note went from seven to thirteen in the four that get injected — the aliases
did that, not the scoring.

Short words work — `car`, `fee`, `ROI` — and word endings are forgiven, so
"price" finds `Pricing` and "tradie" finds `Tradies`. Function words are
ignored, so "what about the" recalls nothing rather than everything; a
question that is *entirely* function words, like "who is this for", is matched
against note names and aliases instead.

## Orchestration, and what is deliberately not installed

There is a `ruflo` skill under `.agents/skills/ruflo/` covering
[ruflo](https://github.com/ruvnet/ruflo) — rUv's multi-agent orchestration
layer — for work that genuinely needs coordinated agents.

It is not initialised into this project, for two reasons worth stating. Its
`agent_execute` path dispatches on `ANTHROPIC_API_KEY` / `OPENROUTER_API_KEY` /
`OLLAMA_API_KEY`, so swarms are metered API usage rather than subscription
work. And `ruflo init` writes `.mcp.json` and `.claude/settings.json`, which
`claude -p` would then load on every spoken turn — a large tool surface and a
hook set charged against a voice interface that is not using them. Its
coordination tools run locally and are fine; the skill says which is which.

## Commands

| command | does |
|---|---|
| `/recall <query>` | search the vault |
| `/graph` | reload memory from disk |
| `/goal`, `/profile`, `/personality` | standing context injected into every turn |
| `/mission [task]` | mission queue |
| `/status` | runtime, model, vault size |
| `/new` | fresh Claude session |

Anything else goes to Claude Code with the relevant vault notes attached.
`Esc` cancels a running turn. `/` focuses the input.

## Voice

Ships mute — the browser's own `speechSynthesis` voice, which is the robotic
default. Add a Fish Audio key to `.env` and it speaks through that instead:

```
FISH_AUDIO_API_KEY=...
FISH_AUDIO_MODEL=s2.1-pro-free
FISH_AUDIO_VOICE_ID=612b878b113047d9a770c069c8b4fdfe   # Jarvis (MCU)
```

Find voice ids with `GET https://api.fish.audio/model?title=<search>`. Check
remaining quota with `GET /wallet/self/package`. `voice_setup.py` wraps both,
and proves the result is real audio rather than a JSON error with a hopeful
content type:

```
python3 voice_setup.py voices jarvis   # search the library, print ids
python3 voice_setup.py pick <id>       # write it into .env
python3 voice_setup.py say             # writes voice-check.mp3, checks the bytes
python3 voice_setup.py wallet          # TTS balance vs ASR credit
```

It reads the key from `.env` and never prints it — only a masked fingerprint,
so you can run it on a shared screen.

The key stays server-side. The browser only ever receives mp3 bytes from
`/api/speak`, so it never appears in devtools, page source, or a screen capture.

Verified against the live API: `POST https://api.fish.audio/v1/tts` with the
model as a header, `reference_id` selecting the voice. Speech-to-text uses
`POST /v1/asr` (multipart field `audio`). The bundled skills under
`.agents/skills/` carry the full contract, including the WebSocket streaming
endpoint if you later want token-by-token speech.

Swapping voices means editing `.env` and restarting — the value is read at
startup.

## Live voice

Click **Live** next to the ask bar and it goes hands-free: talk, stop, and it
sends by itself. An utterance ends after ~950ms of silence; anything under 350ms
is ignored as a cough rather than a sentence. The trigger threshold is calibrated
from your room's own noise floor at startup rather than hardcoded, so a noisy
room does not fire constantly. A level meter under the dial shows it hearing you.

Detection is suspended while a turn is running **and** while audio is playing, so
JARVIS never transcribes its own reply and talks to itself. Use headphones
anyway — echo cancellation is on, but speaker bleed into a hot mic is still the
easiest way to confuse it.

Tune in `ui/app.js` if the pacing is wrong for you: `SILENCE_MS` (raise to ~1400
if it cuts you off while you pause), `MIN_SPEECH_MS`, `MAX_SPEECH_MS`.

## Listening

Local `whisper.cpp` is used automatically when `whisper-cli`, `ffmpeg` and a
`ggml-*.bin` model are present — offline, free, about half a second for a short
clip, and it works in any browser. Install with `brew install whisper-cpp` and
drop a model anywhere the `WHISPER_MODEL` path points.

Whisper narrates silence — feed it a silent clip and the base model reliably
returns "you" or "thank you". Those artifacts are filtered server-side so live
mode does not fire phantom turns; `yes`/`ok`/`sure` are deliberately left alone
because they are real confirmations.

Two fallbacks exist and both have a catch. Fish Audio ASR (`/v1/asr`) is billed
from a **separate API-credit balance** to TTS, so it can 402 while speaking works
fine. The browser's own recogniser relies on Google's speech service, which
Chromium builds shipped without a Google key — Brave especially — reject with a
bare `network` error.

## Demo fixtures

`JARVIS_DEMO=1` (the default) intercepts a handful of scripted questions so a
recording is deterministic: the greeting, the agency numbers, competitor
research, and the campaign-replies chain. Matching is tolerant of speech-to-text
drift. Set `JARVIS_DEMO=0` to send everything to the real Claude.

## Configuration

All optional, all in `.env` — see `.env.example`.

| var | default | notes |
|---|---|---|
| `JARVIS_PORT` | 8720 | |
| `JARVIS_VAULT` | `./vault` | point at any Obsidian vault |
| `JARVIS_MODEL` | Claude default | `opus`, `sonnet`, … |
| `JARVIS_PERMISSION` | `bypassPermissions` | full tool access, no prompts — see Security notes |
| `JARVIS_WORKDIR` | `~` | what Claude can see |
| `CLAUDE_CMD` | auto-detected | absolute path if `claude` isn't on PATH |

### What the brain can read

`JARVIS_WORKDIR` is the directory `claude -p` runs in, and `.env.example` sets
it to `~` on purpose — so JARVIS can see every project on the box, not just
this one.

That has a consequence worth knowing. Claude Code reads `CLAUDE.md` from the
working directory and its parents, and finds skills under `.claude/skills`
there. Neither walks *down* into subdirectories. So with the default workdir,
this repo's `CLAUDE.md` and `.agents/skills/` sit below where the brain is
looking and never load — JARVIS runs knowing nothing about itself, its vault,
or that an API key would bypass the subscription.

```bash
./link_context.sh          # show what it would do
./link_context.sh --yes    # link it
```

Two symlinks, git stays the single source of truth, re-running is safe, and it
will not overwrite a `CLAUDE.md` you wrote yourself — it prints the `@` import
line to add instead. `setup.sh` and `deploy/install.sh` both run it. If you
point `JARVIS_WORKDIR` at this repo instead, there is nothing to link and the
script says so.

## On your phone

JARVIS binds to loopback, so a phone cannot reach it by default. The safe way
to change that is a private network rather than a wider bind.

**Tailscale (recommended).** Install it on both machines, sign in to the same
account, then from the repo:

```bash
tailscale serve --bg 8720
```

That publishes `https://<machine>.<tailnet>.ts.net` on your tailnet and proxies
to `127.0.0.1:8720` — the server keeps its loopback binding and never touches
the wider network. Tell it which hostname to accept:

```
JARVIS_HOSTS=yourmachine.yourtailnet.ts.net
```

Restart, then open that URL on the phone. HTTPS matters for more than
tidiness: Safari and Chrome only grant microphone access in a secure context,
so Live voice works over `https://` and silently does not over `http://`.

Below 820px the three columns stack into one, and the order changes: ask bar
first, then the graph, then the action log, with the menus last. The desktop
HUD is a viewport-height flex column with each pane scrolling inside itself,
which on a phone makes panes draw over each other — so on narrow screens the
page itself becomes the thing that scrolls.

**Same Wi-Fi, no Tailscale.** Cruder, and only on a network you trust:

```
JARVIS_BIND=0.0.0.0
JARVIS_HOSTS=192.168.1.50
```

The server says so loudly at startup, because JARVIS runs `claude` with
bypassPermissions in your home directory — anything that can reach the port can
run commands as you. The per-launch token still applies, but the token is
handed to whoever loads the page. Do not do this on cafe or office Wi-Fi.

Either way the Mac has to be awake with the server running. A sleeping laptop
is a silent JARVIS; `caffeinate -s ./start.sh` keeps it up while plugged in.

## Telegram

`telegram_bridge.py` puts JARVIS in a Telegram chat. It long-polls Telegram
rather than receiving webhooks, so there is no public URL, no port forwarding
and no tunnel — the laptop dials out. It only needs `./start.sh` already
running.

```
TELEGRAM_BOT_TOKEN=123456:AA...        # @BotFather
TELEGRAM_ALLOWED_IDS=123456789         # @userinfobot, comma-separated
TELEGRAM_VOICE=1                       # also send the spoken reply as audio
TELEGRAM_ASK_TIMEOUT=900               # seconds of silence before it stops waiting
TELEGRAM_HEARTBEAT=15                  # how often the status line ticks
```

In the chat: `/cancel` drops the turn that is running, `/status` says what
JARVIS is doing right now:

```
⚙ working · 2m 14s
build the urgency ranker
  · Edit urgency.ts
  · Bash npm run build

up 4d 6h · disk 71% · mem 48% · swap 40%

Recently built:
· 2026-11-24  lead scoring endpoint
```

The machine numbers are there because they are what actually takes JARVIS off
the air — a full disk, exhausted RAM, a box that rebooted — and they were
previously only visible by SSHing in to look. `/status` warns outright above
85% disk. The "recently built" lines come from the vault's own `Build log`, so
the status view and a `/recall` of the same work cannot disagree.

A real build on a small box goes quiet for minutes at a time, and the two ways
that used to surface were both wrong. It would say **timed out** while the turn
was still running perfectly well, and then answer the next message with **HTTP
Error 409: Conflict** — which is the server correctly refusing to run two turns
at once, phrased for nobody. Now the status line ticks on its own clock so a
silent build still looks alive, `TELEGRAM_ASK_TIMEOUT` is long enough to cover
one, and both cases say what is actually happening and offer `/cancel`.

```bash
python3 telegram_setup.py     # asks for both, verifies the token, writes .env
python3 telegram_bridge.py
```

`telegram_setup.py` takes the token without echoing it and without putting it
through the shell, so it never lands in `~/.zsh_history`. It checks the token
against Telegram before saving, so a revoked one is caught here rather than
looking like a broken bridge, and it trims a token that got pasted twice.

`TELEGRAM_ALLOWED_IDS` is required and the bridge exits without it. Bot
usernames are discoverable and JARVIS runs `claude` with bypassPermissions in
your home directory, so an unrestricted bot is a shell with a search box.
Messages from any other id are dropped before they reach Claude and logged with
the sender id.

Delivery tags are stripped before the text is spoken, so `[dry]` performs
rather than being read out in the audio clip.

## Always-on

A laptop that sleeps is a JARVIS that sleeps. `deploy/install.sh` puts it on a
small Linux box as two systemd services that start at boot and restart on
crash, so the Telegram bot answers whether or not your machine is open.

```bash
./deploy/install.sh
```

`deploy/README.md` is the full walkthrough, from a bare VPS to a running bot.
Two things in it are load-bearing: run as an ordinary user, because the CLI
refuses `bypassPermissions` as root and would otherwise fail every turn; and
stop the bridge on your laptop, because two bridges on one bot take turns
stealing each other's messages.

Both services log to the journal rather than to files:

```bash
journalctl --user -u jarvis-bridge -f     # or sudo journalctl -u … on system units
```

Earlier versions pointed systemd's `append:` at `logs/*.log`, which never
rotates — on a box left running for months that is the thing that quietly fills
the disk, and a full disk is a worse failure than a crash: JARVIS keeps
answering while every write underneath it fails. The journal caps itself, the
installer caps it tighter still, and it warns if the disk is above 85%.

## Security notes

- Localhost bind, per-launch random API token, same-origin checks, bounded
  request sizes.
- **JARVIS runs with `--permission-mode bypassPermissions` by default.** A
  headless `claude -p` can't show you a permission prompt, so this is what lets
  JARVIS actually use your connected tools (Gmail, Calendar, Drive, web search)
  instead of silently failing on every one. The flip side: it can also **send
  email, delete data, and run shell commands with no confirmation**, driven by
  whatever it hears — a misheard instruction can take a real, irreversible
  action. Set `JARVIS_PERMISSION=acceptEdits` in `.env` for a tighter blast
  radius (you lose unattended tool use), and only point it at input you trust.
- `.env` and `state.json` are gitignored. Never commit them.
- **Never add `--bare` to the Claude invocation.** It forces `ANTHROPIC_API_KEY`
  auth and would bypass your subscription entirely.
- Your subscription is for you. Running this on a VPS for your own phone access
  is still one user; exposing it so other people can talk to it is account
  sharing. If you productise this, ship the code and have each person
  authenticate their own Claude Code.

## Layout

```
server.py      HTTP + NDJSON streaming, token auth
runtime.py     drives `claude -p --output-format stream-json`
memory.py      vault -> graph, recall, per-turn context
CLAUDE.md      standing context for the brain, read every turn
link_context.sh  puts CLAUDE.md + skills where the brain looks
commands.py    slash commands + demo fixtures
voice.py       Fish Audio TTS/STT (optional)
seed_vault.py  writes the sample vault
ui/            index.html · styles.css · app.js · graph.js
vault/         your markdown memory
```
