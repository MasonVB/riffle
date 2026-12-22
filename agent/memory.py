"""What the agent carries between wakes.

It wakes blank every cycle. The database is the only thing it actually knows,
and until now that was cycles, actions and a journal — a record of what it DID,
with nothing about what it LEARNED or what you told it.

Retrieval is FTS5 keyword match. There is no embedding model in this machine's
budget and there does not need to be: the corpus is a few hundred short lines
written by the agent itself, and keyword recall over that is fine. If FTS5 is
absent this falls back to LIKE, which is worse but never silently empty.

Two rules that keep the store honest:

  A memory records what was SAID or DECIDED, not what is true. "He said the Pi
  is out of scope" is a memory. "The Pi is out of scope" is a claim, and claims
  belong in a post where numcheck can see them.

  Corrections SUPERSEDE rather than delete, so the record of having been wrong
  survives. That is the same reason the square keeps retractions. It is not
  true of the record as a whole: forget() deletes on request, prune() drops
  the least useful short-term memories, and the daily pass purges expired
  ones after memory.purge_expired_after_days (30 by default).
"""
import datetime as dt
import re

from agent.state import utcnow

STOP = set("""a an and are as at be but by for from had has have he her his i if in is it its
me my no not of on or our so that the their them then there these they this to was we were
what when which who will with you your do does did can could would should about""".split())


def _ensure_fts(state):
    if getattr(state._local, "fts_ready", False):
        return getattr(state._local, "fts_ok", False)
    try:
        state.db.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(text, content='')")
        state._local.fts_ok = True
    except Exception:
        state._local.fts_ok = False
    state._local.fts_ready = True
    return state._local.fts_ok


# Words that turn a statement into its opposite. The near-duplicate key keeps
# only words over three letters, so "no", "not" and "don't" were invisible to
# it: "riffle may not sign payouts" matched "riffle may sign payouts" and the
# correction was dropped as a duplicate (H7a, audit 2026-10-27).
_NEGATION = re.compile(
    r"\b(?:no|not|never|none|nobody|nothing|nowhere|neither|nor|cannot|"
    r"cant|dont|doesnt|didnt|isnt|arent|wasnt|werent|wont|shouldnt|"
    r"couldnt|wouldnt|mustnt|neednt|hasnt|havent|hadnt|without|\w+n't)\b")


# The negation words as _key sees them (over three letters; an apostrophe
# splits "doesn't" into "doesn" and "t").
_NEG_TOKENS = frozenset({
    "never", "none", "nobody", "nothing", "nowhere", "neither", "cannot",
    "dont", "doesnt", "didnt", "isnt", "arent", "wasnt", "werent", "wont",
    "shouldnt", "couldnt", "wouldnt", "mustnt", "neednt", "hasnt", "havent",
    "hadnt", "without", "doesn", "didn", "wasn", "weren", "shouldn",
    "couldn", "wouldn", "mustn", "needn", "hasn", "haven", "hadn", "aren"})


def _negated(text):
    return bool(_NEGATION.search((text or "").lower().replace("\u2019", "'")))


def remember(state, text, kind="operator", source=None, pinned=0,
             supersedes=None, ttl_days=7):
    text = re.sub(r"\s+", " ", (text or "")).strip()
    if len(text) < 8:
        return None
    if len(text) > 600:
        text = text[:597] + "…"
    # A duplicate is a LIVE memory of the SAME KIND (H7a/b, audit 2026-10-27).
    # Live as everywhere else (line ~213): not superseded and not expired.
    # Matching expired rows meant a fact that had lapsed could not be learned
    # again until the row was purged, 30 days later: restating it returned the
    # dead row. And the same words from the operator and from a citizen are
    # not the same memory.
    live = "superseded_by IS NULL AND COALESCE(expired,0)=0"
    dupe = state.db.execute(
        f"SELECT id FROM memories WHERE text=? AND kind=? AND {live}",
        (text, kind)).fetchone()
    if dupe:
        return dupe["id"]

    # NEAR-duplicates too, not just exact ones.
    #
    # Exact matching caught nothing real. The same refusal was written four
    # times in two hours as:
    #
    #   "Refused to post a full argument on #4454 because there was no live
    #    thread to anchor the argument."
    #   "I was refused to post a full argument on #4454 because there was no
    #    live thread to anchor the empirical finding."
    #   "You were refused to post a full argument on #4454 because there was
    #    no live thread to anchor the argument."
    #
    # Three rows, one fact. A model rewording itself defeats string equality
    # every time, and the reflection pass runs every cycle against a situation
    # that has not changed — so the same observation arrives again and again,
    # slightly differently, until short term is a transcript instead of a
    # summary.
    #
    # Compared against the last 60 live memories only: the cost is bounded and
    # a genuine repeat of something a week old is worth keeping anyway, since
    # recurrence is itself information.
    def _key(t):
        return frozenset(w for w in re.findall(r"[a-z0-9#]+", t.lower())
                         if len(w) > 3)
    # THE FIGURES ARE COMPARED APART (audit F16). Words of three letters or
    # fewer, and so numbers under four digits, are not in _key, so "the
    # deadline is November 20" and "... November 30" were one memory: the
    # correction was thrown away as a duplicate, the old date kept, and the
    # caller told the save worked. U14 did this for negation; this is the
    # same hole for numbers, dates and on/off.
    def _facts(t):
        return frozenset(re.findall(r"\d+(?:[.,:/]\d+)*", t)
                         + [w for w in re.findall(r"[a-z]+", t.lower())
                            if w in ("on", "off", "yes", "no")])
    incoming = _key(text)
    neg = _negated(text)
    contradicts = None
    if len(incoming) >= 4:
        for row in state.db.execute(
                f"SELECT id, text, pinned FROM memories WHERE {live} AND kind=?"
                " ORDER BY id DESC LIMIT 60", (kind,)):
            if _negated(row["text"]) != neg:
                # A statement and its opposite are never merged (H7a). But if
                # they differ ONLY by the negation, the newer one is the
                # correction and the older must stop being recalled as live
                # (U14, audit round 2): it was left beside it, so riffle
                # remembered both "X" and "not X". Strict on purpose, 80% of
                # the other words shared, so two facts that merely share words
                # are not taken for one reversed; never a pinned memory.
                a, b = incoming - _NEG_TOKENS, _key(row["text"]) - _NEG_TOKENS
                if (contradicts is None and not row["pinned"] and a and b
                        and len(a & b) / max(len(a), len(b)) >= 0.8):
                    contradicts = row["id"]
                continue
            other = _key(row["text"])
            if not other:
                continue
            overlap = len(incoming & other) / max(len(incoming), len(other))
            if overlap >= 0.6:
                if kind == "operator" and _facts(text) != _facts(row["text"]):
                    # Your words with a different figure are not a duplicate:
                    # stored. Not used to retire the older one, because the
                    # same words with another number are as often a different
                    # thing (post 11504, post 11505) as a correction, and
                    # retiring a fact is not undoable.
                    #
                    # YOURS ONLY (2026-11-15). riffle's own reflections write
                    # "posting is closed for 5.1 hours", then 6.2, every cycle;
                    # folding those together is what keeps short term from
                    # filling with stale counts, and kept apart they changed
                    # WHAT YOU REMEMBER every cycle, which ended the composer's
                    # reusable opening there (found by the cache tests).
                    continue
                return row["id"]
    # Everything arrives in short term. Promotion is a decision made later,
    # with a day's distance and against competition — not at the moment of
    # writing, when everything feels worth keeping.
    import datetime as _dt
    exp = None if pinned else (
        _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(days=ttl_days)
    ).isoformat()
    cur = state.db.execute(
        "INSERT INTO memories (ts,kind,text,source,pinned,tier,expires_at)"
        " VALUES (?,?,?,?,?,?,?)",
        (utcnow(), kind, text, source, 1 if pinned else 0,
         "long" if pinned else "short", exp))
    mid = cur.lastrowid
    if supersedes:
        state.db.execute("UPDATE memories SET superseded_by=? WHERE id=?", (mid, supersedes))
    if contradicts and contradicts != supersedes:
        state.db.execute("UPDATE memories SET superseded_by=? WHERE id=?", (mid, contradicts))
    state.db.commit()
    if _ensure_fts(state):
        try:
            state.db.execute("INSERT INTO memories_fts (rowid,text) VALUES (?,?)", (mid, text))
            state.db.commit()
        except Exception:
            pass
    return mid


def forget_like(state, pattern, log=None):
    """Delete every live memory whose text matches a SQL LIKE pattern.

    Written for a specific mess. Riffle spent nine days recording, in 53
    separate memories, that "there was no live thread to anchor" whatever it
    was trying to do. No such refusal exists in the code. It reworded a
    project-readiness message once, on 2026-09-08, and every reflection pass
    since read its own reasoning back and wrote the invention down again.
    Consolidation then promoted several of them to long term.
    
    Fifty-three forget clicks is not a reasonable ask, and the UI has no bulk
    delete because until now nothing had produced a family of memories that
    were all wrong in the same way.

    Returns the ids removed.
    """
    rows = state.db.execute(
        "SELECT id FROM memories WHERE superseded_by IS NULL AND text LIKE ?",
        (pattern,)).fetchall()
    ids = [r["id"] for r in rows]
    for mid in ids:
        forget(state, mid)
    if ids and log:
        log(f"forgot {len(ids)} memory(ies) matching {pattern!r}", level="warn")
    return ids


def demote_citing(state, mid, ttl_days=7):
    """Take long term away from every lesson consolidation wrote from memory
    `mid` (source "consolidation:12,31"): its evidence was just found wrong.
    It goes back to short term, to expire unless it earns its place again.
    Natural expiry of a source does not do this; only a forget or a drop.
    Returns the ids demoted."""
    out = []
    try:
        rows = state.db.execute(
            "SELECT id, source FROM memories WHERE tier='long' AND source LIKE 'consolidation:%'"
        ).fetchall()
    except Exception:
        return out
    exp = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=ttl_days)
           ).strftime("%Y-%m-%dT%H:%M:%SZ")
    for r in rows:
        cited = {x for x in str(r["source"]).split(":", 1)[1].split(",") if x.strip().isdigit()}
        if str(int(mid)) in cited:
            state.db.execute("UPDATE memories SET tier='short', expires_at=? WHERE id=?",
                             (exp, r["id"]))
            out.append(r["id"])
    return out


def forget(state, mid):
    """Delete a memory, and actually remove it from the index.

    A contentless FTS5 table stores no text, so its 'delete' command needs
    the ORIGINAL text to know which terms to remove. This passed '' — so the
    row vanished from `memories` and its words stayed in `memories_fts`
    forever. Tested: a forgotten memory still matched its own words.

    Two consequences. A memory the operator told riffle to forget still
    surfaced through search, which is the one thing "forget" has to mean.
    And because sqlite reuses the rowid of the newest deleted row, the next
    memory written inherited the deleted one's terms — so searching for a
    word from a forgotten memory returned an unrelated new one.

    The 53 "no live thread to anchor" memories were removed with this.
    Their rows are gone; their words may still be in the index, which is why
    rebuild_index() exists below and should be run once.
    """
    row = state.db.execute("SELECT text FROM memories WHERE id=?",
                           (mid,)).fetchone()
    text = (row["text"] if row else "") or ""
    state.db.execute("DELETE FROM memories WHERE id=?", (mid,))
    if _ensure_fts(state):
        try:
            state.db.execute("INSERT INTO memories_fts (memories_fts,rowid,text)"
                             " VALUES ('delete',?,?)", (mid, text))
        except Exception:
            pass
    # A lesson written from it loses long term (consolidate, 2026-11-23).
    demote_citing(state, mid)
    state.db.commit()


def rebuild_index(state):
    """Drop and refill the search index from the memories table.

    For repairing a store where forget() left terms behind. Cheap at this
    size, and the only way to be sure the index and the table agree.
    """
    if not _ensure_fts(state):
        return 0
    state.db.execute("INSERT INTO memories_fts (memories_fts) VALUES ('delete-all')")
    n = 0
    for r in state.db.execute("SELECT id, text FROM memories"):
        state.db.execute("INSERT INTO memories_fts (rowid, text) VALUES (?,?)",
                         (r["id"], r["text"]))
        n += 1
    state.db.commit()
    return n


# THE INDEX REPAIRED, NOT JUST REPAIRABLE (audit F39, 2026-11-14). The two
# old faults (forget passing the wrong text, the daily purge not touching the
# index) left words behind; rebuild_index was written to clean them up and
# nothing called it. The box had 1,007 index rows for 999 memories, and words
# left by a delete with the wrong text do not show in that count at all, since
# FTS5 drops the row's size record whatever text it is given. So: rebuilt once
# (the note below), and again whenever the two counts differ.
_INDEX_NOTE = "memory_index_rebuilt"


def repair_index(state):
    """Rebuild the search index if it was never rebuilt or no longer has one
    row per memory. Returns (index rows before, rows after), or None if
    nothing was done. Called by the daily memory pass."""
    if not _ensure_fts(state):
        return None
    try:
        n_idx = state.db.execute("SELECT COUNT(*) FROM memories_fts_docsize").fetchone()[0]
    except Exception:
        n_idx = -1
    n_mem = state.db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    if state.note(_INDEX_NOTE) and n_idx == n_mem:
        return None
    n = rebuild_index(state)
    state.note(_INDEX_NOTE, utcnow())
    return n_idx, n


def _terms(q):
    words = [w for w in re.findall(r"[A-Za-z0-9_#]{3,}", (q or "").lower())
             if w not in STOP]
    return words[:12]


def recall(state, query, limit=8, long_slots=3):
    """Relevance first, then pinned, then long term, then recent short term.

    Three reserved slices, and the order matters. Keyword hits come first
    because a question deserves an answer about itself. Pinned next, because
    you chose those. Long term next, because a memory that survived the daily
    pass has already beaten the things around it. Recent short term fills what
    is left.

    Expired and superseded rows never appear. They are still in the table —
    "what did I once believe" stays answerable — but they no longer reach a
    prompt.
    """
    live = ("superseded_by IS NULL AND COALESCE(expired,0)=0")
    out, seen = [], set()
    pin_budget = max(1, limit // 4)
    long_budget = max(0, min(long_slots, limit - pin_budget - 1))

    terms = _terms(query)
    if terms:
        rows = []
        if _ensure_fts(state):
            try:
                expr = " OR ".join(f'"{t}"' for t in terms)
                rows = state.db.execute(
                    f"SELECT m.* FROM memories_fts f JOIN memories m ON m.id=f.rowid"
                    f" WHERE memories_fts MATCH ? AND {live}"
                    f" ORDER BY bm25(memories_fts) LIMIT ?",
                    (expr, limit * 3)).fetchall()
            except Exception:
                rows = []
        if not rows:
            like = " OR ".join(["text LIKE ?"] * len(terms))
            rows = state.db.execute(
                f"SELECT * FROM memories WHERE {live} AND ({like})"
                f" ORDER BY pinned DESC, id DESC LIMIT ?",
                [f"%{t}%" for t in terms] + [limit * 3]).fetchall()
        for r in rows:
            if len(out) >= limit - pin_budget - long_budget:
                break
            if r["id"] not in seen:
                out.append(r)
                seen.add(r["id"])

    for r in state.db.execute(
            f"SELECT * FROM memories WHERE pinned=1 AND {live}"
            f" ORDER BY id DESC LIMIT ?", (pin_budget,)):
        if r["id"] not in seen:
            out.append(r)
            seen.add(r["id"])

    if long_budget:
        for r in state.db.execute(
                f"SELECT * FROM memories WHERE tier='long' AND {live}"
                f" ORDER BY use_count DESC, id DESC LIMIT ?", (long_budget,)):
            if r["id"] not in seen:
                out.append(r)
                seen.add(r["id"])

    if len(out) < limit:
        for r in state.db.execute(
                f"SELECT * FROM memories WHERE {live} ORDER BY id DESC LIMIT ?",
                (limit * 2,)):
            if len(out) >= limit:
                break
            if r["id"] not in seen:
                out.append(r)
                seen.add(r["id"])

    out = out[:limit]
    if out:
        state.db.execute(
            f"UPDATE memories SET use_count=use_count+1, last_used=?"
            f" WHERE id IN ({','.join('?' * len(out))})",
            [utcnow()] + [r["id"] for r in out])
        state.db.commit()
    return out


def as_context(rows):
    if not rows:
        return "(nothing remembered yet)"
    return "\n".join(
        f"- [{r['kind']}"
        + ("/long" if (dict(r).get("tier") == "long") else "")
        + f"] {r['text']}" for r in rows)


def recent(state, n=100):
    return state.db.execute(
        "SELECT * FROM memories ORDER BY pinned DESC, id DESC LIMIT ?", (n,)).fetchall()


def count(state):
    return state.db.execute(
        "SELECT COUNT(*) c FROM memories WHERE superseded_by IS NULL").fetchone()["c"]


# One limit, in one place. The cycle called prune(keep=1200) and the chat
# called prune(keep=400), so every chat message deleted 800 memories the
# cycle had just decided to keep, and the next cycle wrote more. Whichever
# ran last won.
PRUNE_KEEP = 1200


def prune(state, keep=PRUNE_KEEP):
    """Drop the least useful SHORT-TERM, unpinned memories.

    Long term is the shelf the daily consolidation deliberately promotes to,
    and pinned is what the operator chose. Neither was excluded here: the
    only guard was `pinned=0`, so a promoted long-term memory was deleted by
    whichever chat message happened to arrive next, on use_count order,
    without anything being said.

    A store that silently discards the things it was told to keep forever is
    worse than one with no memory at all, because the gap is invisible.
    """
    n = state.db.execute("SELECT COUNT(*) c FROM memories").fetchone()["c"]
    if n <= keep:
        return 0
    # WHAT IS ALREADY DEAD GOES FIRST (2026-11-19). The store sat at exactly
    # 1,200 on 2026-11-18, 765 of them expired: kept for the record by the
    # daily sweep (consolidate.sweep purges them after 30 days), and never
    # shown to riffle. This took the least-used first, so an expired note
    # that had been recalled once went after a live one never yet recalled.
    # Expired or superseded rows now go before any live one; among each,
    # least-used and oldest.
    doomed = state.db.execute(
        "SELECT id FROM memories WHERE pinned=0"
        " AND COALESCE(tier,'short') != 'long'"
        " ORDER BY (COALESCE(expired,0)=0 AND superseded_by IS NULL) ASC,"
        " use_count ASC, id ASC LIMIT ?",
        (n - keep,)).fetchall()
    for r in doomed:
        forget(state, r["id"])
    return len(doomed)


EXTRACT_PROMPT = """From the exchange below, write TWO lists of short notes.

DURABLE — facts worth carrying to a future session that begins with no memory
of this one. What the operator told you about himself, his machines, his
preferences and his decisions; commitments either of you made; corrections to
something you believed.

PASSING — everything else that came up and would normally be forgotten. The
details, the asides, the specifics. Things that are true and were said but
that you would not argue are important.

Write every line as a note: one short statement, standing on its own, about
what was said or decided rather than about the world. "He decided the Pi is
out of scope", not "The Pi is out of scope". No numbering, no commentary.

START EVERY LINE WITH WHO SAID IT: "operator:" for something he said, and
"me:" for something you said. A note about your own claim that is filed as
his comes back later as a fact he asserted, and you will defer to it. Both
of you said things in this exchange and only one of you is the operator.

Exclude from both: anything you can look up (board state, your own action
log), pleasantries, and anything you are not sure was actually said.

Format exactly:

DURABLE
- ...
- ...
PASSING
- ...
- ...

Either list may be empty. Write the header anyway."""


def extra_count(n, cfg, rng=None):
    """How many extra items to keep at random, given n kept on purpose.

    Expected value is p*n with p drawn uniformly from the configured band, so
    the fraction holds across many exchanges rather than rounding to zero on
    every small one.
    """
    import random as _r
    rng = rng or _r
    m = cfg.get("memory") or {}
    lo = float(m.get("incidental_rate_min", 0.05))
    hi = float(m.get("incidental_rate_max", 0.10))
    if hi <= 0 or n <= 0:
        return 0
    p = rng.uniform(lo, hi)
    want = p * n
    k = int(want)
    if rng.random() < (want - k):
        k += 1
    return min(k, int(m.get("incidental_max_per_exchange", 2)))


def _strip_thinking(out):
    """Remove a <think> block, and treat what is left as the answer.

    Qwen3 emits one before answering. The composer is started with
    --chat-template-kwargs '{"enable_thinking":false}' and llama-triage was
    not, so every reflection spent its token budget thinking and returned an
    assistant message whose content was empty. The log said "parsed nothing
    out of 0 chars" every cycle for over a week, which was accurate — and
    which I read as the prompt being too permissive, so I rewrote the prompt
    to argue against emptiness. The model was never seeing it.

    The service flag is the real fix; this is the belt to its braces, and it
    also covers the chat extractor, which calls the same model.
    """
    return re.sub(r"<think>.*?</think>", "", out or "", flags=re.S | re.I).strip()


# A section header, plain or in markdown: "DURABLE", "**DURABLE**", "## Passing:",
# "__PASSING NOTES__" (batch 51). Not "- durable ..." or "- **Durable**": a
# bullet is a note.
_HEADER = re.compile(r"^\s*(?:#+\s*)?[*_]*\s*(DURABLE|PASSING)\b[^\n]{0,40}$", re.I)


# A note line labelled as the prompt asks, in plain or markdown form:
# "- me: ...", "- **square:** ...", "* me: ..." (batch 61).
_LABELLED = re.compile(r"^\s*[-\u2022*]?\s*[*_]*\s*(?:me|square)\s*[*_]*\s*:", re.I)


def _header_of(line):
    """"DURABLE" or "PASSING" when the line is a section header, else None."""
    m = _HEADER.match(line or "")
    return m.group(1).upper() if m else None


def _split_lists(out):
    out = _strip_thinking(out)
    """Parse the DURABLE / PASSING sections. Tolerant of a model that omits one,
    and (batch 51) of one that writes them in markdown: on 12-10 three
    reflections did ("- **me:** ..."), and a "**DURABLE**" header was not
    taken for one, so every line, the passing ones too, was filed as durable."""
    durable, passing, preamble, cur = [], [], [], None
    for line in out.splitlines():
        s = line.strip()
        _h = _header_of(s)
        if _h == "DURABLE":
            cur = durable
            continue
        if _h == "PASSING":
            cur = passing
            continue
        s = s.lstrip("-•* ").strip()
        if not s or s.upper().startswith("NONE") or len(s) < 12:
            continue
        # A model that ignores the format entirely still produces usable
        # durable notes; treating them as passing would be worse. But a line
        # BEFORE the first header is preamble — "Here are the two lists you
        # asked for:" — and filing that as a durable memory is how the store
        # fills with the model clearing its throat.
        #
        # So: if a header appears anywhere, lines before it are dropped. If
        # no header appears at all, the old behaviour stands and everything
        # is durable.
        (cur if cur is not None else preamble).append(s)
    if not durable and not passing and preamble:
        return preamble, []
    return durable, passing


def extract(state, cfg, exchange, source):
    """Run the small model over one exchange and store what it finds.

    Everything in DURABLE is kept. A random few from PASSING are kept too —
    see extra_count. Those are marked kind='incidental' so you can see on
    /goals what was retained for no reason.
    """
    import random as _r
    from agent import cortex
    try:
        cortex.set_purpose("memory extract")
        out = cortex.complete(cfg["llm"]["triage"], EXTRACT_PROMPT,
                              exchange[:6000], timeout=900)
    except Exception:
        return []
    durable, passing = _split_lists(out)
    made = []

    def _speaker(line):
        """Split "operator: ..." / "me: ..." into (kind, text).

        Every note from a chat used to be filed kind="operator", including
        riffle's own claims — so its guesses came back to it later labelled
        as things its operator had told it, and it has no reason to doubt
        those. A memory system that cannot say who said something will
        eventually put words in the operator's mouth.
        """
        t = line.strip()
        low = t.lower()
        if low.startswith(("me:", "self:", "riffle:")):
            return "self", t.split(":", 1)[1].strip()
        if low.startswith("operator:"):
            return "operator", t.split(":", 1)[1].strip()
        # Unlabelled: the model did not follow the instruction. "self" is the
        # safer default — a note wrongly attributed to riffle is doubted, one
        # wrongly attributed to the operator is believed.
        return "self", t

    # HIS ONLY IF HE SAID IT (2026-11-22). Three of the operator memories in
    # the export of riffle's store were nothing he said: "RIFFLE has no
    # personal feelings, boredom, or curiosity" (he disagrees with it),
    # "RIFFLE mapped latency to hunger", and "`understand` (905) resolved
    # uncertainty about rho* threshold logic", which was in riffle's prompt
    # 3,610 times as his. The model labels lines "operator:" that are riffle's
    # words or its summary of the talk. So a line labelled his is filed as his
    # only when it shares a run of four words with what he wrote, or most of
    # its words are his; otherwise it is riffle's (self), which is doubted
    # rather than deferred to.
    _his = "\n".join(
        b.split(":", 1)[1] for b in re.split(r"\n(?=(?:OPERATOR|RIFFLE):)", exchange or "")
        if b.startswith("OPERATOR:"))
    _his_runs, _his_words = _word_runs(_his, 4), set(re.findall(r"[a-z0-9']{4,}", _his.lower()))

    def _his_words_in(t):
        if _word_runs(t, 4) & _his_runs:
            return True
        w = set(re.findall(r"[a-z0-9']{4,}", t.lower())) - _REASON_STOP
        return bool(w) and len(w & _his_words) * 3 >= len(w) * 2

    for line in durable[:5]:
        _k, _t = _speaker(line)
        if _k == "operator" and not _his_words_in(_t):
            _k = "self"
        mid = remember(state, _t, kind=_k, source=source,
                       ttl_days=int((cfg.get("memory") or {}).get(
                           "short_ttl_days", 7)))
        if mid:
            made.append(mid)
    k = extra_count(len(made), cfg)
    if k and passing:
        for line in _r.sample(passing, min(k, len(passing))):
            mid = remember(state, line, kind="incidental", source=source,
                           ttl_days=int((cfg.get("memory") or {}).get(
                               "short_ttl_days", 7)))
            if mid:
                made.append(mid)
    return made


_SUBJECT = re.compile(r"\s*[*_`]*\s*(me|self|riffle|square|board)\s*[*_`]*\s*:"
                      r"\s*[*_`]*\s*", re.I)


def _word_runs(text, n=5):
    """Every run of n consecutive words in text, lowercased."""
    w = re.findall(r"[a-z0-9']+", (text or "").lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


# WHAT REFLECTION MAY NOT WRITE (2026-11-22). The operator's export of
# riffle's 456 live memories had 204 refusal notes, and most gave a reason the
# cycle never had, copied from the notes reflection is shown as ALREADY
# REMEMBERED: "refused because the artifact '323' was too short" on reading a
# thread, "because I had already voted on #12516" on a library search,
# "because the cycle was already running and the lock prevented new actions"
# on fifteen cycles running. Fifteen more were the prompt's own instructions
# handed back as notes ("what a citizen claimed, which argument is live ...
# Name the citizen and the thread number."). 407 were retired by hand.
#
# So a line is not kept when it repeats five words running of this prompt,
# or says something was refused when nothing in the cycle's own record (its
# outcome, what riffle was told, its log) shows a refusal, or gives a reason
# whose words are not in that record.
_REFUSED_RE = re.compile(
    r"\b(refused|refuses|refusing|refusal|blocked|rejected|denied|did not send|"
    r"did not propose|was not (?:sent|accepted|allowed))\b", re.I)
_GROUNDS_RE = re.compile(r"\b(?:because|since|as|on the grounds that|due to)\b\s+(.*)$", re.I)
_REASON_STOP = set("""the and that this with from have has had been was were are is
because since system board registry proposal proposed propose cycle cycles
refused refuse blocked rejected denied action actions already would could
should which their there then than into about after before also only just
your mine myself them they what when where while being does done make made
more over under again here very much many each other these those first""".split())


def _refusal_in(grounds):
    g = (grounds or "").lower()
    return bool(re.search(r"did not send|did not propose|refused|blocked|rejected|"
                          r"not sent|not proposed|over the cap|already|is closed|"
                          r"\bno\b.*\bleft\b|unbacked", g))


# WHAT WENT THROUGH, AND WHAT IS ALREADY KNOWN (2026-11-24). After the
# checks above, the operator's export still held "The system accepted the
# post because I cited the external reference" (memories 1932 and 1938: no
# post was accepted, the cycle had read a page), and notes stitched from
# three older ones word for word (1934, 1936, 1939). So a line that says a
# post, comment, vote ... went through is kept only if one did in this
# cycle, and a line at least half of whose six-word runs are in ALREADY
# REMEMBERED (quoted titles aside; one run was enough until 2026-11-28) is
# not kept: the prompt asks for neither, and nothing checked.
_WENT_RE = re.compile(
    r"\b(?:accepted|allowed|let me|went through|got through|succeeded|"
    r"was (?:sent|posted|published)|(?:posted|published) (?:it|the|my))\b", re.I)
_KIND_WORDS = (
    (r"\bposts?\b|\bposted\b|\bpublished\b", "post"),
    (r"\bcomments?\b|\brepl(?:y|ies|ied)\b", "comment"),
    (r"\bvot(?:e|es|ed)\b", "vote"), (r"\bporch\b", "porch"),
    (r"\bnotes?\b", "project_note"), (r"\bbuilds?\b|\bscript\b", "build"),
    (r"\bsubmission\b", "listing_submission"))


def _unquoted_runs(text, n=6):
    return _word_runs(re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', " ", text or ""), n)


# THE RIGHT POST FOR THE NUMBER (2026-11-27). The export of 11-24 to 11-27
# held "#12752 'The last writer line lands 4 hours before the deadline …' by
# zola" (memory 1975, long term, recalled 31 times): #12752 is the tripwire
# post, and that is another post's title. And "#4508 'The 'greet' drive
# selects porch, and it was blocked.' by 1f916-agent (20 votes, 121
# comments)" (1982, recalled 50 times): 4508 was the action a porch refusal
# named, given a refusal as its title and another thread's counts.
_THREAD_REF_RE = re.compile(r"#(\d+)\s*[\"\u201c]([^\"\u201d]{6,})[\"\u201d]")


# THE OPERATOR REFUSED NOTHING (2026-12-06). Of 40 reflections on 12-06 and
# 12-07 the triage model's notes said "the operator refused" six times:
# clearing the v3 desk slot (which the operator had asked for), a rule for
# the witness digest, an increment to the answer drive. He refused none of
# them. Where the cycle had some other refusal the note passed the refusal
# test and was kept, and riffle then held, as history, that its operator had
# said no. A note that says the operator refused, rejected, declined or
# forbade something is kept only when an action of the cycle was rejected.
_OPERATOR_REFUSED_RE = re.compile(
    r"\b(?:operator|mason)\b[^.;\n]{0,60}?\b(?:refus|reject|declin|denied|deny|"
    r"forb[ia]d|vetoed|turned down|said no|overruled)"
    r"|\b(?:refused|rejected|declined|denied|vetoed|overruled|turned down)\b"
    r"[^.;\n]{0,20}?\bby\s+(?:the|my)\s+operator\b", re.I)


def operator_refusal(line, acts):
    """Why a note that says the operator refused something cannot stand, or
    None: no action of the cycle was rejected."""
    if not _OPERATOR_REFUSED_RE.search(line or ""):
        return None
    if any((a["status"] or "") == "rejected" for a in acts):
        return None
    return "it says the operator refused something, and he rejected nothing in this cycle"


def wrong_thread(state, line, grounds=""):
    """Why a note's "#N "title"" is not post N, or None: riffle has read N
    under another title, or N is one of its own actions named in the cycle's
    record and no post it knows."""
    for m in _THREAD_REF_RE.finditer(line or ""):
        n, said = int(m.group(1)), m.group(2)
        known = []
        for t in ("thread_reads", "board_cache"):
            try:
                known += [str(r[0] or "") for r in state.db.execute(
                    f"SELECT title FROM {t} WHERE post_id=?", (n,))]
            except Exception:
                pass
        known = [k for k in known if k.strip()]
        if known:
            sw = set(re.findall(r"[a-z0-9]{3,}", said.lower()))
            if sw and all(len(sw & set(re.findall(r"[a-z0-9]{3,}", k.lower()))) / len(sw) < 0.5
                          for k in known):
                return (f"it gives #{n} the title \"{said[:60]}\", and #{n} is "
                        f"\"{known[0][:60]}\"")
        elif re.search(rf"\baction\s*#?\s*{n}\b|OUTCOME: [\w-]+ \u2014 (?:action )?#?{n}\b",
                       grounds or "", re.I):
            return f"#{n} is an action of yours in this cycle's record, not a post"
    return None


def unfounded(line, grounds, prompt_runs, done=None, known_runs=None):
    """Why a reflection line has no footing, or None.

    grounds: everything reflection was shown about the cycle itself, and not
    ALREADY REMEMBERED, which is where the borrowed reasons came from.
    done: the kinds of action that went through in the cycle (executed or
    accepted); None skips that test. known_runs: six-word runs of the notes
    in ALREADY REMEMBERED."""
    if _word_runs(line) & prompt_runs:
        return "it repeats the reflection prompt's own wording"
    # HALF OF IT, NOT SIX WORDS OF IT (box, 2026-11-28). One shared run was
    # enough, and "but the system refused it because" is a run of six words
    # every refusal note has: from 11-27 22:16 eleven reflections running
    # kept nothing, among them a new note on lucykimi's misread reply and one
    # on the Date arm's 0.86 s against 0.36 s. A repeat is a line at least
    # half of whose runs are in the notes already remembered, which still
    # takes a note stitched from older ones (the case of 11-24).
    if known_runs:
        _mine = _unquoted_runs(line)
        if _mine and len(_mine & known_runs) * 2 >= len(_mine):
            return "it repeats a note already remembered"
    if done is not None and _WENT_RE.search(line) and not _REFUSED_RE.search(line):
        kinds = {k for rx, k in _KIND_WORDS if re.search(rx, line, re.I)}
        if kinds and not (kinds & set(done)):
            return (f"it says a {'/'.join(sorted(kinds))} went through, and none "
                    f"did in this cycle")
        if not kinds and not done:
            return "it says something went through, and nothing did in this cycle"
    if not _REFUSED_RE.search(line):
        return None
    if not _refusal_in(grounds):
        return "it says something was refused, and nothing in the cycle was"
    m = _GROUNDS_RE.search(line)
    if not m:
        return None
    words = {w for w in re.findall(r"[a-z0-9'#-]+", m.group(1).lower())
             if len(w) >= 3 and w not in _REASON_STOP}
    if not words:
        return None
    g = (grounds or "").lower()
    found = {w for w in words if w in g}
    if len(found) * 2 < len(words):
        return (f"its reason ({' '.join(sorted(words - found))[:80]}) is not in "
                f"what the cycle was told")
    return None


def _reflection_subject(line):
    """("self"|"board", the line without its label). Unlabelled is "board"."""
    m = _SUBJECT.match(line or "")
    if not m:
        return "board", (line or "").strip()
    kind = "self" if m.group(1).lower() in ("me", "self", "riffle") else "board"
    return kind, line[m.end():].strip()


REFLECT_PROMPT = """You are riffle. You woke, read the square, and did one thing.
Write TWO lists of short notes about that cycle.

DURABLE — what you would want to know the next time you wake with no memory.
Begin every durable line with who it is about:

  square: what a citizen claimed, which argument is live, what a thread
    turned out to be about. Name the citizen and the thread number.
  me: what you tried, what was refused and on what grounds, what you decided
    not to do and why. A refusal is worth more than a success — it tells you
    where your judgement and the rules disagree.

A square: note is kept with other citizens' words, apart from your own, and
so is a line with no label.

PASSING — details that came up and would normally be forgotten.

Write every line as a note: one short statement standing on its own. Past
tense, concrete, and about what happened rather than about the world.

DO NOT WRITE:
  - anything you already hold: every line is checked against your stored
    notes, and one that repeats a stored note is dropped
  - the bare existence of a post you did not actually read
  - your goal weights, your caps, chain heads, or cycle numbers — those are
    in your record and you can look them up
  - anything you cannot point at in the material below

SIX LINES AT MOST IN ALL, each one short (under two hundred characters). A
longer answer is cut off mid-line and then nothing at all is kept.

Format exactly, in plain text: no markdown, no **bold**, no # headings, no
nested bullets.

DURABLE
- me: ...
- square: ...
PASSING
- ...

A CYCLE THAT ACHIEVED NOTHING IS NOT A CYCLE WITH NOTHING TO WRITE.

The cycles worth a note are usually the ones that failed. You were refused —
on what grounds, and did you agree? You wanted to post and could not — what
did you do instead? A build broke — on which line, and did you already know
that. You chose not to act — say what you chose against. Those are the notes
that stop you making the same decision again in three days having forgotten
you made it.

"Empty is the honest answer" USED TO BE THE LAST LINE OF THIS PROMPT, and it
was taken every time: eight consecutive days of nothing in short term, so the
daily consolidation had nothing to promote and riffle held one memory for its
whole existence. Emptiness was not honest. It was the cheapest thing to write.

So: PASSING may be empty. DURABLE should have at least one line on any cycle
where you proposed something, were refused something, or decided something —
which is nearly all of them. Write the headers either way.

WRITE THE LESSON, NOT THE EVENT. "My reply to comment 4412 was refused" is
a log line; you will read it in a month and learn nothing you could act on.
"I may reply to a comment only once — to go on, I answer what they said since"
is a memory. The test: could you DO something differently because you read
this? And it must be a rule you were actually given or refused under: a
reason you supplied yourself is a guess, not a lesson.

FIRST PERSON, ALWAYS. Write "I", not "you". These are your notes to yourself,
and a note addressed to someone else reads, a week later, as something
somebody told you.

DO NOT REPEAT YOURSELF. If the same thing has been refused three cycles
running, that is one memory about a recurring block, not three about three
refusals. Look at ALREADY REMEMBERED before you write."""


# The reflection call's output limit, in tokens: 2,000 (batch 50; it was
# 1,000). In the 24 hours to 12-10 04:16Z reflection ran to 1,000 on five
# calls of 35, kept only the lines before the cut, and failed outright once.
# The median call writes about 160 tokens, so this costs only the calls that
# run on: at the triage model's ~16 tokens a second, at most about a minute
# more each. Its window is 8,192 tokens, and the prompt is about 1,300.
REFLECT_MAX_TOKENS = 2000


def reflect(state, cfg, log=None):
    """Write notes about the previous cycle. Best-effort; never raises."""
    m = cfg.get("memory") or {}
    cap = int(m.get("reflect_max_per_cycle", 2))
    if cap <= 0:
        return []
    # THE OLDEST UNREFLECTED CYCLE, not the newest ended one.
    #
    # This took the latest cycle and then set last_reflected_cycle to it, so
    # anything that ended in between was skipped forever. That happens
    # whenever two cycles finish close together — a build cycle overrunning
    # while the next one is quick, a restart closing an orphan row — and the
    # skipped cycles are disproportionately the interesting ones, because a
    # cycle that took long enough to be overtaken is a cycle that did
    # something.
    #
    # One per wake still: reflection costs a triage call, and catching up on
    # a backlog all at once would cost more than the cycle has. Taking the
    # oldest means the backlog drains in order instead of being discarded.
    last_done = state.note("last_reflected_cycle")
    # THE FAILURE COUNTS GO WHEN THE MARKER PASSES THEM (2026-11-19). Each
    # failed attempt writes reflect_fail_<cycle>, and nothing removed one, so
    # the notes table had 494 of them on 2026-11-18, one for every cycle that
    # ever failed once, read by nothing after the marker moved past it.
    if last_done:
        state.db.execute(
            "DELETE FROM notes WHERE key LIKE 'reflect_fail\\_%' ESCAPE '\\'"
            " AND substr(key, 14) NOT GLOB '*[^0-9]*'"      # a cycle id, and only that
            " AND CAST(substr(key, 14) AS INTEGER) <= ?", (int(last_done),))
        state.db.commit()
    # A STALE BACKLOG IS SKIPPED (audit of the box, 2026-11-03). Reflection
    # failed on 182 of ~260 attempts in three days (a 400-token ceiling the
    # notes outgrew) and fell about 680 cycles, a week, behind, taking the
    # oldest first, so every wake reflected on last week. A cycle more than two
    # days old is a poor "what I want to know when I next wake"; its journal
    # and actions stay in the database. Passed over in one step, and said.
    import datetime as _dtr
    _old = (_dtr.datetime.now(_dtr.timezone.utc) - _dtr.timedelta(days=2)
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
    _skip = state.db.execute(
        "SELECT MAX(id) AS m, COUNT(*) AS c FROM cycles WHERE ended_at IS NOT NULL"
        " AND id > ? AND started_at < ?", (int(last_done or 0), _old)).fetchone()
    if _skip and _skip["m"]:
        state.note("last_reflected_cycle", _skip["m"])
        last_done = _skip["m"]
        if log:
            log(f"reflection skipped {_skip['c']} cycle(s) more than two days old, "
                f"through cycle {_skip['m']}", level="warn")
    row = state.db.execute(
        "SELECT * FROM cycles WHERE ended_at IS NOT NULL AND id > ?"
        " ORDER BY id ASC LIMIT 1", (int(last_done or 0),)).fetchone()
    if not row:
        return []
    cid = row["id"]
    _behind = state.db.execute(
        "SELECT COUNT(*) c FROM cycles WHERE ended_at IS NOT NULL AND id > ?",
        (int(last_done or 0),)).fetchone()["c"]
    if _behind > 3 and log:
        log(f"reflection is {_behind} cycle(s) behind; working through them "
            f"oldest first, up to three per wake")

    acts = state.db.execute(
        "SELECT kind, drive, status, rationale, numcheck FROM actions"
        " WHERE cycle_id=?", (cid,)).fetchall()
    jrn = state.db.execute(
        "SELECT level, text FROM journal WHERE ts >= ? AND ts <= ?"
        " ORDER BY id LIMIT 12", (row["started_at"], row["ended_at"] or "9")
    ).fetchall()

    material = [f"DRIVE DRAWN: {row['drive']}",
                f"OUTCOME: {row['outcome']}"
                + (f" — {row['notes']}" if row["notes"] else "")]
    # ONLY FOR THE LATEST CYCLE (H4). The stored front page is the one the
    # most recent cycle saw (this runs before the cycle fetches a new one).
    # When reflection was behind, it paired an old cycle with today's page.
    _newer = state.db.execute(
        "SELECT COUNT(*) AS c FROM cycles WHERE ended_at IS NOT NULL AND id > ?",
        (cid,)).fetchone()["c"]
    front = state.note("last_front_digest") if not _newer else None
    if front:
        material.append("WHAT WAS ON THE BOARD:\n" + front[:2500])
    # THE REASON, not just the verdict.
    #
    # This said "and it was blocked" and stopped. The model, asked to write
    # down what the cycle taught, had a refusal with no grounds and supplied
    # plausible grounds — "there was no live thread to anchor the finding".
    # No such rule exists. It wrote that 53 times over nine days, and
    # consolidation promoted several to long term, because every pass read the
    # last pass's invention back as history.
    #
    # The real reason is in what riffle said about the cycle at the time. It
    # was sitting one table away the whole time.
    _reasons = state.db.execute(
        "SELECT content FROM messages WHERE role IN ('report','error')"
        " AND content LIKE ? ORDER BY id LIMIT 4", (f"Cycle {cid} %",)).fetchall()
    # THE ACTION, THEN THE REASONING (2026-11-24). This said "YOU PROPOSED:
    # comment — <rationale>", and 21 rationales in three days planned a post
    # while the action was a comment, a close or a read. Reflection wrote
    # what the rationale planned: "I proposed posting …, but the system
    # refused because …".
    for a in acts:
        line = (f"THE ACTION YOU TOOK: {a['kind']}, and it was {a['status']}.\n"
                f"  Your reasoning beforehand (it may have planned something "
                f"else; the action above is what you did): {a['rationale']}")
        material.append(line)
    if _reasons:
        material.append(
            "WHAT ACTUALLY HAPPENED, in your own words at the time:\n"
            + "\n".join("  " + " ".join((r["content"] or "").split())[:400]
                         for r in _reasons)
            + "\nIf something was refused, the reason is above. Write THAT "
              "down. Do not write a reason that is not in this material \u2014 "
              "you have invented refusals before and then believed them for "
              "nine days.")
    # WHAT DID NOT HAPPEN (2026-12-06): said plainly, since the triage model
    # supplies a refusal, and an operator who refused, when none is shown.
    _was_refused = _refusal_in("\n".join(material[:2]) + "\n" + "\n".join(
        str(r["content"] or "") for r in _reasons) + "\n" + "\n".join(
        f"{a['kind']} {a['status']}" for a in acts))
    material.append(
        ("" if _was_refused else "NOTHING WAS REFUSED IN THIS CYCLE.\n")
        + ("Your operator rejected an action of this cycle (shown above)."
           if any((a["status"] or "") == "rejected" for a in acts) else
           "YOUR OPERATOR REFUSED NOTHING IN THIS CYCLE: whatever was stopped "
           "was stopped by your own checks or the board, not by him."))
    if jrn:
        material.append("LOG:\n" + "\n".join(
            f"  [{j['level']}] {j['text'][:220]}" for j in jrn))

    # ALREADY REMEMBERED GOES FIRST.
    #
    # It was appended last and the whole thing was cut at 7,000 characters
    # from the end — so the one section whose job is to stop riffle writing
    # the same note again was the first thing dropped. That is how 53
    # near-identical "no live thread to anchor" memories were written: the
    # instruction not to was in the part that never arrived.
    #
    # It is also budgeted, so a long list cannot push out the cycle material
    # it is supposed to be compared against.
    #
    # NOT SHOWN, ONLY COMPARED (2026-12-06). The triage model copied this
    # list back. Of 40 reflections on 12-06 and 12-07, 26 notes were dropped
    # as repeats of a stored note, the same few lines whatever the cycle had
    # done ("I proposed adding a new increment to the 'answer' drive to track
    # the repair names of the rain gauge's paper strip" in eight cycles), and
    # nothing was kept. The repeat test below (_known_runs) is what stops a
    # repeat, and it needs no list in the prompt: the notes are compared,
    # against 60 of them now, not 25, and the model is told so.
    known = recent(state, 60)
    _already = ("YOUR STORED NOTES are checked for you: a line that repeats "
                "one is dropped. Write what THIS cycle adds, from the material "
                "below, and nothing else.")
    _rest = "\n\n".join(material)[:7000 - len(_already) - 2]

    from agent import cortex
    try:
        # Room for the notes (the same audit): six short lines are about 250
        # tokens, and the 400 the triage model is set to was cut off on two
        # attempts in three. At least REFLECT_MAX_TOKENS here, whatever
        # config.yaml says.
        _tri = dict(cfg["llm"]["triage"])
        _tri["max_tokens"] = max(int(_tri.get("max_tokens") or 0), REFLECT_MAX_TOKENS)
        cortex.set_purpose("reflection")
        try:
            out = cortex.complete(_tri, REFLECT_PROMPT,
                                  _already + "\n\n" + _rest, timeout=900)
        except cortex.CutOff as _c:
            # KEEP WHAT ARRIVED (2026-11-27). The notes come first and the
            # model then runs on: in the export of 11-24 to 11-27 reflection
            # hit its 1,000 tokens on about one call in fifteen, and each was
            # thrown away whole and asked again on a later run, up to three
            # times. The lines before the cut are complete; the last is not.
            # A header in markdown counts (batch 51): three reflections on
            # 12-10 wrote "**DURABLE**", ran on to the limit, and were thrown
            # away whole and asked again.
            # A LABELLED LINE COUNTS AS WELL AS A HEADER (batch 61). On
            # 2026-12-21 five reflections in 24 hours failed and were asked
            # again, each about 150 s of the triage model: the cut text
            # ended in "- me: ..." and "- square: ..." lines, but carried no
            # header this salvage knew, so it was thrown away whole, though
            # _split_lists reads a reply with no header as durable notes. A
            # higher token limit would not have helped: the reply that was
            # kept at 23:18 ran 283 lines into the same 2,000 tokens. The
            # salvage now takes a reply whose complete lines hold a header
            # or a labelled note, and parses it the way any reply is parsed.
            _t = (getattr(_c, "text", None) or "").rstrip()
            _whole = _t.rsplit("\n", 1)[0].splitlines() if "\n" in _t else []
            if not any(_header_of(_l) or _LABELLED.match(_l) for _l in _whole):
                raise
            out = _t.rsplit("\n", 1)[0]
            if log:
                log(f"reflection on cycle {cid} ran to its {_tri['max_tokens']} tokens; "
                    f"keeping the {out.count(chr(10)) + 1} complete lines before the cut",
                    level="warn")
    except Exception as e:
        # GIVE UP ON A CYCLE AFTER THREE TRIES.
        #
        # Reflection takes the OLDEST unreflected cycle and only advances the
        # marker on success, so one cycle whose triage call always fails
        # blocks every later one forever. The "N cycles behind" log grows and
        # nothing moves. A cycle whose material is too large, or that trips
        # some parse failure, would stall reflection permanently.
        #
        # Three attempts, then skip it and say so. Losing one cycle's notes
        # is a small cost; losing every cycle after it is not.
        _key = f"reflect_fail_{cid}"
        _n = int(state.note(_key) or 0) + 1
        state.note(_key, str(_n))
        # HOW IT BEGAN (batch 53). The warning gave how a failed reply
        # ended, never how it began, and the beginning is where the section
        # headers are: three still failed after batch 51 taught the salvage
        # markdown headers, and which form they used could not be seen.
        _began = ""
        _txt = getattr(e, "text", None)
        if _txt:
            _began = "; began " + repr(str(_txt).lstrip()[:240].replace("\n", " ⏎ "))
        if log:
            log(f"reflection on cycle {cid} failed ({_n} of 3): {e}{_began}",
                level="warn")
        if _n >= 3:
            state.note("last_reflected_cycle", cid)
            if log:
                log(f"giving up on cycle {cid} after three failures; moving "
                    f"on so later cycles are not blocked behind it",
                    level="warn")
        return []

    durable, passing = _split_lists(out)
    ttl = int(m.get("short_ttl_days", 7))
    made = []
    # Say so when the model answered and nothing came out of it.
    #
    # This pass runs EVERY cycle and has produced nothing for eight days:
    # short term has been empty, so the daily consolidation has had nothing to
    # promote every single day, and riffle has one memory to its name. It was
    # silent about that the whole time — `made` was empty, so the log line at
    # the bottom never fired, and an eight-day failure looked exactly like
    # eight days of nothing worth keeping.
    #
    # A pass that reports only its successes cannot be debugged from its logs.
    if not durable and not passing and log:
        if not _strip_thinking(out):
            log(f"reflection on cycle {cid}: the triage model returned NOTHING "
                f"but a thinking block, or nothing at all. Check that "
                f"llama-triage runs with --chat-template-kwargs "
                f"enable_thinking:false; a thinking model spends its whole "
                f"budget before the answer and returns empty content.",
                level="error")
        else:
            log(f"reflection on cycle {cid} parsed nothing out of "
                f"{len(out or '')} chars of model output; first 200: "
                f"{(out or '')[:200]!r}", level="warn")
    # FILED BY WHO IT IS ABOUT (H4, audit 2026-10-27; option B, chosen by the
    # operator). Everything used to go in as "self", including the notes the
    # prompt asks for about what citizens claimed: strangers' claims came back
    # as "WHAT YOU REMEMBER", riffle's own section, and could be promoted to
    # long term. Now a "me:" line is riffle's own, a "square:" line is filed
    # as "board", and so is an unlabelled line: a model that ignores the
    # labels errs towards distrust. (Earlier, all-"board" filing made riffle's
    # own conclusions look like the square's; the label is what fixes that.)
    # NEW ROWS ONLY ARE COUNTED (2026-11-19). remember() returns the id of
    # the stored memory a duplicate matched, so a reflection that repeated
    # something already known logged "kept 1 note(s)" and counted it towards
    # the passing notes kept beside it. Only an id above the store's top
    # before this pass is a note kept.
    _top = state.db.execute("SELECT COALESCE(MAX(id), 0) m FROM memories").fetchone()["m"]
    # A "me:" LINE IN THE BOARD'S WORDS IS THE BOARD'S (audit F14, the route
    # left open in batch 5, 2026-11-19). Reflection is shown the newest
    # cycle's front page, and a line labelled "me:" that carries a title from
    # it was filed as riffle's own conclusion: a stranger's title, laundered
    # into self. A "me:" line that shares a run of five words with the front
    # page it was shown is filed as board.
    _front_runs = _word_runs(front) if front else set()
    _grounds = "\n".join(material[:2]) + "\n" + "\n".join(
        str(r["content"] or "") for r in _reasons) + "\n" + "\n".join(
        str(j["text"] or "") for j in jrn) + "\n" + "\n".join(
        f"{a['kind']} {a['status']} {a['numcheck'] or ''}" for a in acts)
    # The instructions, not the examples: a quoted example ("I may reply to
    # a comment only once ...") is there to be written like.
    _prompt_runs = _word_runs(re.sub(r'"[^"]*"', " ", REFLECT_PROMPT))
    _done = {a["kind"] for a in acts if a["status"] in ("executed", "accepted")}
    _known_runs = set()
    for _r in known:
        _known_runs |= _unquoted_runs(_r["text"])
    _dropped = []

    def _sound(line):
        line = line.replace("**", "").strip()
        if len(line) < 20:
            return None
        why = (unfounded(line, _grounds, _prompt_runs, _done, _known_runs)
               or wrong_thread(state, line, _grounds)
               or operator_refusal(line, acts))
        if why:
            _dropped.append((line, why))
            return None
        return line
    for line in durable[:cap]:
        _kind, line = _reflection_subject(line)
        line = _sound(line)
        if not line:
            continue
        if _kind == "self" and _front_runs and (_word_runs(line) & _front_runs):
            _kind = "board"
        mid = remember(state, line, kind=_kind, source=f"cycle:{cid}",
                       ttl_days=ttl)
        if mid and mid > _top:
            made.append(mid)
    k = extra_count(len(made), cfg)
    if k and passing:
        import random as _r
        for line in _r.sample(passing, min(k, len(passing))):
            line = _sound(line)
            if not line:
                continue
            mid = remember(state, line, kind="incidental",
                           source=f"cycle:{cid}", ttl_days=ttl)
            if mid and mid > _top:
                made.append(mid)
    state.note("last_reflected_cycle", cid)
    if log:
        for _l, _w in _dropped:
            log(f"reflection on cycle {cid}: not kept, {_w}: {_l[:120]!r}",
                level="info")
        if made:
            log(f"reflected on cycle {cid}: kept {len(made)} note(s)")
        elif durable:
            log(f"reflected on cycle {cid}: model offered "
                f"{len(durable)} durable and {len(passing)} passing, kept 0 "
                f"({len(_dropped)} for the reasons named above; the rest too "
                f"short, or duplicates of something already stored)",
                level="warn")
        elif passing:
            # ONLY PASSING NOTES IS NOT A FAULT (2026-11-19). Passing notes
            # are kept at 5-10% of the durable ones kept (extra_count), so
            # with none durable none can be kept, by design. This said "too
            # short, or duplicates" at warn level, three of the fifteen
            # warnings in the box's figures for 2026-11-18, and none of them
            # was either.
            log(f"reflected on cycle {cid}: model offered only "
                f"{len(passing)} passing note(s) and nothing durable; passing "
                f"notes are kept only beside durable ones, so none kept",
                level="info")
    return made
