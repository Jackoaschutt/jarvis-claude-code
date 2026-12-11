"""
Obsidian-style memory vault -> knowledge graph.

Every .md file under vault/ is one node. Frontmatter gives it a type; wiki
links ([[Another Note]]) become edges. Nothing here is a database: the memory
IS a folder of markdown you can open in Obsidian, edit by hand, or let Claude
write to. That is the whole point — the graph on screen is the real filesystem,
not a decorative animation.

Retrieval notes
---------------
Recall decides two things at once: which notes get injected into Claude's
system prompt, and which node the graph focuses on. So it is the part of this
project most worth getting right, and it used to be the weakest.

It scored word-substring hits against the title plus a 340-character snippet.
Typical notes here run three times that, so most of every note was invisible to
recall — asking about a detail in the back half of a note found nothing. Words
of three characters or less were dropped too, which in a vault about car
dealerships meant "car", "fee" and "ROI" could not be searched, while "what"
and "about" still scored.

Now: BM25F over the whole note body, with the title as a weighted field, one
hop of graph expansion so a note's neighbours inherit part of its score, and a
mild recency nudge. Still standard library, still no index on disk — the vault
is the only source of truth, and the index is rebuilt from it whenever a file
changes.
"""
import math
import os
import pathlib
import re
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent
VAULT = pathlib.Path(os.path.expanduser(os.environ.get("JARVIS_VAULT", ROOT / "vault")))

WIKILINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
TOKEN = re.compile(r"[a-z0-9]+")

# Palette mirrors the filter legend: one colour per node type.
TYPE_COLOURS = {
    "call":     "#4c9bff",
    "note":     "#e9eff7",
    "concept":  "#ffb340",
    "project":  "#5f7cff",
    "person":   "#b98cff",
    "client":   "#2ed99b",
    "invoice":  "#ff6ba6",
    "proposal": "#ffa033",
    "sop":      "#ff8c42",
    "brief":    "#cbd6e4",
    "campaign": "#dfe8f3",
}
DEFAULT_COLOUR = "#8fa3bf"

# Function words only. Nothing here can be the subject of a question, so
# dropping them costs no recall and stops "what about the pricing" from
# scoring every note that happens to contain "about".
STOPWORDS = frozenset("""
a about above after again against all am an and any are as at be because been
before being below between both but by can cant cannot could did do does doing
dont down during each few for from further had has have having he her here hers
him his how i if in into is it its itself just me more most my no nor not of
off on once only or other our out over own same she should so some such than
that the their them then there these they this those through to too under until
up very was we were what when where which while who whom why will with would
you your yours
""".split())

# BM25 knobs. Standard defaults; k1 saturates term frequency so a note that
# says "pricing" nine times does not bury one that says it twice and means it,
# and b normalises for note length.
K1 = 1.2
B = 0.75
# The title is the strongest signal a note carries, so it is indexed as its own
# field at this weight (BM25F), counted in the note's length so a long title
# cannot game the score.
TITLE_WEIGHT = 3.0
# When a query names a note, that note should win. Asking "what about pricing"
# used to focus "Risk — Performance pricing" over the note actually called
# "Pricing", because both carry the word in the title and BM25 alone cannot
# tell a name from a mention. Scaled by how much of the title the query
# accounts for, so naming a note in full beats brushing past it.
TITLE_MATCH_BOOST = 0.6
# A note adjacent to a hit inherits this fraction of it. One hop, and the
# single best neighbour rather than the sum of them — summing was measured to
# be actively harmful on a densely linked vault (133 notes, 300 links): hub
# notes accumulated a little from every weak hit and overtook the note the
# question was actually about, dropping first-place accuracy from 133/133 to
# 71/133 at this strength. "Adjacent to something relevant" is one fact about
# a note, not a tally, so take the maximum.
#
# This is what makes the graph earn its place in recall: ask about pricing and
# the linked risk note comes too. Kept low because these metrics can only
# measure what expansion costs (does the source note still rank first?) and
# never what it adds.
NEIGHBOUR_SHARE = 0.15
# Recency is a nudge, never an argument. A note touched today scores ~15% over
# an identical one from two years ago, which breaks ties without letting a
# fresh irrelevant note beat a stale relevant one.
RECENCY_BOOST = 0.15
RECENCY_HALFLIFE_DAYS = 365.0

# How much note body to hand Claude per turn. The system prompt is rebuilt on
# every voice turn, so this is a latency budget as much as a context one.
CONTEXT_PER_NOTE = 700
CONTEXT_TOTAL = 2400

_CACHE = {"at": 0.0, "data": None, "sig": None, "index": None}
_LOCK = threading.Lock()
CACHE_TTL = 2.0


def _parse_frontmatter(text):
    meta, body = {}, text
    m = FRONTMATTER.match(text)
    if m:
        body = text[m.end():]
        for line in m.group(1).splitlines():
            if ":" in line and not line.strip().startswith("#"):
                k, _, v = line.partition(":")
                meta[k.strip().lower()] = v.strip().strip('"').strip("'")
    return meta, body


def _signature():
    """Cheap change detector so the graph reloads when you edit the vault."""
    if not VAULT.exists():
        return ()
    return tuple(sorted(
        (str(p), int(p.stat().st_mtime))
        for p in VAULT.rglob("*.md")
    ))


def _readable(body):
    """Note body as prose: wikilinks become their label, headings lose the #.

    Indexing the raw markdown means "[[Risk — Performance pricing]]" never
    matches a question about performance pricing, because the brackets glue the
    words to punctuation. Readers of the vault see the label, so the index
    should too.
    """
    text = WIKILINK.sub(lambda m: m.group(1), body)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    return text


# Light stemming: Porter step 1 only (plurals and -ed/-ing, with the rules that
# restore a dropped "e"). Without it, exact token matching is strictly worse
# than the substring matching it replaced — "how should I price this" found
# "Pricing" before, because "price" is a substring of "pricing", and would
# find nothing now. Step 1 maps both to "price" and that case is the common
# one: price/pricing/priced, client/clients, objection/objections.
#
# Deliberately not the full algorithm. Steps 2-5 trade recall for precision on
# word classes a vault of working notes barely contains, and every extra rule
# is another way for two unrelated words to collide.
_VOWELS = frozenset("aeiou")


def _has_vowel(stem):
    return any(c in _VOWELS for c in stem)


def _cvc(stem):
    """Ends consonant-vowel-consonant, the shape that wants its "e" back."""
    if len(stem) < 3:
        return False
    a, b, c = stem[-3], stem[-2], stem[-1]
    return (a not in _VOWELS and b in _VOWELS and c not in _VOWELS
            and c not in "wxy")


def _restore(stem):
    if stem.endswith(("at", "bl", "iz")):
        return stem + "e"
    if len(stem) > 1 and stem[-1] == stem[-2] and stem[-1] not in "lsz":
        return stem[:-1]
    if _cvc(stem):
        return stem + "e"
    return stem


def _stem(word):
    # 1a - plurals
    if word.endswith("sses"):
        word = word[:-2]
    elif word.endswith("ies"):
        word = word[:-3] + ("ie" if len(word) <= 4 else "i")
    elif word.endswith("ss"):
        pass
    elif word.endswith("s") and len(word) > 3:
        word = word[:-1]
    # 1b - past tense and gerunds
    if word.endswith("eed"):
        return word
    for suffix in ("ing", "ed"):
        if word.endswith(suffix):
            base = word[: -len(suffix)]
            if _has_vowel(base):
                return _restore(base)
            break
    return word


def _tokens(text):
    """Scoring tokens: words of two characters or more, stopped and stemmed.

    Two characters, not four. The old floor of five made "car", "fee", "CRM"
    and "ROI" unsearchable in a vault about selling to car dealerships, while
    leaving "what" and "about" free to score.
    """
    return [_stem(t) for t in TOKEN.findall(text.lower())
            if len(t) > 1 and t not in STOPWORDS]


def _age_days(updated):
    """Days since the note's `updated:` date, or None when it has none."""
    m = re.match(r"\s*(\d{4})-(\d{2})-(\d{2})", updated or "")
    if not m:
        return None
    try:
        stamp = time.mktime((int(m.group(1)), int(m.group(2)), int(m.group(3)),
                             12, 0, 0, 0, 0, -1))
    except (ValueError, OverflowError):
        return None
    # A date in the future is a typo or a plan, not fresher than now.
    return max(0.0, (time.time() - stamp) / 86400.0)


def build_graph(force=False):
    with _LOCK:
        now = time.time()
        if not force and _CACHE["data"] and now - _CACHE["at"] < CACHE_TTL:
            return _CACHE["data"]
        sig = _signature()
        if not force and _CACHE["data"] and sig == _CACHE["sig"]:
            _CACHE["at"] = now
            return _CACHE["data"]

        nodes, by_title, edges = {}, {}, []
        # Scoring material, deliberately kept out of `data`: the graph payload
        # goes to the browser on every poll and full note bodies have no
        # business on that wire.
        docs = {}
        if VAULT.exists():
            for path in sorted(VAULT.rglob("*.md")):
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                meta, body = _parse_frontmatter(text)
                title = meta.get("title") or path.stem
                ntype = (meta.get("type") or "note").strip().lower()
                key = title.lower()
                snippet = " ".join(
                    ln.strip() for ln in body.splitlines()
                    if ln.strip() and not ln.strip().startswith("#")
                )[:340]
                nodes[key] = dict(
                    id=key, title=title, type=ntype,
                    colour=TYPE_COLOURS.get(ntype, DEFAULT_COLOUR),
                    file=str(path.relative_to(VAULT)),
                    tags=[t.strip() for t in (meta.get("tags") or "").split(",") if t.strip()],
                    updated=meta.get("updated", ""),
                    snippet=snippet, degree=0,
                )
                prose = _readable(body)
                tags = " ".join(nodes[key]["tags"])
                docs[key] = dict(
                    body=" ".join(prose.split()),
                    tf=_term_frequencies(title, prose + " " + tags),
                    title_terms=frozenset(_tokens(title)),
                    age=_age_days(meta.get("updated", "")),
                )
                by_title[key] = key
                for target in WIKILINK.findall(body):
                    edges.append((key, target.strip().lower()))

        # Keep only edges whose target actually exists; count degree both ways.
        clean, seen = [], set()
        neighbours = {key: set() for key in nodes}
        for src, dst in edges:
            if dst not in by_title or src == dst:
                continue
            pair = tuple(sorted((src, dst)))
            if pair in seen:
                continue
            seen.add(pair)
            clean.append(dict(source=src, target=dst))
            nodes[src]["degree"] += 1
            nodes[dst]["degree"] += 1
            neighbours[src].add(dst)
            neighbours[dst].add(src)

        counts = {}
        for n in nodes.values():
            counts[n["type"]] = counts.get(n["type"], 0) + 1

        hubs = sorted(nodes.values(), key=lambda n: (-n["degree"], n["title"]))[:8]
        data = dict(
            nodes=list(nodes.values()),
            links=clean,
            counts=sorted(counts.items(), key=lambda kv: -kv[1]),
            hubs=[dict(id=h["id"], title=h["title"], degree=h["degree"],
                       colour=h["colour"], type=h["type"]) for h in hubs],
            vault=str(VAULT),
            total=len(nodes),
        )
        _CACHE.update(at=now, data=data, sig=sig,
                      index=_build_index(nodes, docs, neighbours))
        return data


def _term_frequencies(title, body):
    """BM25F term counts: title tokens weighted, then folded in with the body."""
    tf = {}
    for token in _tokens(body):
        tf[token] = tf.get(token, 0.0) + 1.0
    for token in _tokens(title):
        tf[token] = tf.get(token, 0.0) + TITLE_WEIGHT
    return tf


def _build_index(nodes, docs, neighbours):
    lengths = {key: sum(doc["tf"].values()) for key, doc in docs.items()}
    total = len(docs)
    df = {}
    for doc in docs.values():
        for token in doc["tf"]:
            df[token] = df.get(token, 0) + 1
    avg_len = (sum(lengths.values()) / total) if total else 0.0
    idf = {
        token: math.log(1.0 + (total - hits + 0.5) / (hits + 0.5))
        for token, hits in df.items()
    }
    return dict(nodes=nodes, docs=docs, neighbours=neighbours,
                lengths=lengths, idf=idf, avg_len=avg_len, total=total)


def _index():
    build_graph()
    with _LOCK:
        return _CACHE["index"] or dict(nodes={}, docs={}, neighbours={},
                                       lengths={}, idf={}, avg_len=0.0, total=0)


def _bm25(idx, terms):
    """Raw relevance per note, before the graph and recency have their say."""
    scores = {}
    avg_len = idx["avg_len"] or 1.0
    for key, doc in idx["docs"].items():
        tf = doc["tf"]
        length = idx["lengths"].get(key, 0.0)
        norm = K1 * (1.0 - B + B * (length / avg_len))
        score = 0.0
        for term in terms:
            freq = tf.get(term)
            if not freq:
                continue
            score += idx["idf"].get(term, 0.0) * (freq * (K1 + 1.0)) / (freq + norm)
        if score > 0.0:
            scores[key] = score
    return scores


def _scored(message):
    """The vault notes a message is about, best first, as (score, node) pairs.

    Three passes: BM25F for what the words actually say, one hop of graph
    expansion so a hit pulls in what it links to, then a recency nudge.
    """
    idx = _index()
    terms = _tokens(message or "")
    if not terms or not idx["total"]:
        return []

    base = _bm25(idx, terms)
    if not base:
        return []

    asked = set(terms)
    for key in list(base):
        title_terms = idx["docs"][key].get("title_terms") or frozenset()
        if title_terms:
            covered = len(title_terms & asked) / len(title_terms)
            base[key] *= 1.0 + TITLE_MATCH_BOOST * covered

    # One hop, read from `base` throughout so expansion cannot feed itself: a
    # neighbour of a strong hit is interesting, a neighbour of a neighbour is
    # drift.
    final = dict(base)
    reachable = {other for key in base for other in idx["neighbours"].get(key, ())}
    for key in set(final) | reachable:
        inherited = [base[other] for other in idx["neighbours"].get(key, ())
                     if other in base and other != key]
        if inherited:
            final[key] = final.get(key, 0.0) + NEIGHBOUR_SHARE * max(inherited)

    out = []
    for key, score in final.items():
        node = idx["nodes"].get(key)
        if node is None:
            continue
        age = idx["docs"].get(key, {}).get("age")
        if age is not None:
            score *= 1.0 + RECENCY_BOOST * math.exp(-age / RECENCY_HALFLIFE_DAYS)
        out.append((score, node))
    out.sort(key=lambda pair: (-pair[0], pair[1]["title"]))
    return out


def search(query, limit=6):
    """Literal recall over the vault, for the /recall command.

    Still substring, so `/recall lost lead` means those words and not
    something adjacent — but over the whole note now, not a 340-character
    preview of it, and ranked by relevance rather than by how many links the
    note happens to have.
    """
    q = " ".join((query or "").split()).lower()
    if not q:
        return []
    idx = _index()
    ranked = {node["id"]: score for score, node in _scored(q)}
    hits = []
    for key, doc in idx["docs"].items():
        node = idx["nodes"].get(key)
        if node is None:
            continue
        if q in (node["title"] + " " + doc["body"]).lower():
            hits.append((ranked.get(key, 0.0), node))
    hits.sort(key=lambda pair: (-pair[0], -pair[1]["degree"], pair[1]["title"]))
    return [node for _, node in hits[:limit]]


def top_match(message):
    """The vault note a question most likely refers to, for graph focus."""
    hits = _scored(message)
    return hits[0][1]["id"] if hits else None


def context_for(message, limit=4):
    """Pull the most relevant vault notes so Claude answers from real memory."""
    scored = _scored(message)
    if not scored:
        return ""
    idx = _index()
    out = ["## Relevant memory from the JARVIS vault",
           "These notes come from the user's own markdown vault. Treat them as fact."]
    budget = CONTEXT_TOTAL
    for _, node in scored[:limit]:
        if budget <= 0:
            break
        doc = idx["docs"].get(node["id"]) or {}
        text = doc.get("body") or node["snippet"]
        text = text[:min(CONTEXT_PER_NOTE, budget)]
        budget -= len(text)
        out.append(f"### {node['title']} ({node['type']}) — {node['file']}\n{text}")
    return "\n\n".join(out)
