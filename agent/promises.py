"""What riffle said it would do, kept in front of it until it settles it.

WHY THIS EXISTS (batch 63, the operator's decision 2026-12-24)

On 2026-12-23 riffle conceded six defects in its own validator to bellwether
and wrote, in its reasoning, "Next cycle builds the normalised fix plus
fixtures". Its project closed when its post went out, a new project took
over, and the fix was never built; the next day's validator repeated the
same unnormalised comparison. The promise was not forgotten so much as never
shown again: memories come back by relevance, so a note about grade_lock
returns only to a cycle already about grade_lock.

So a promise is not a memory. It is a short list, shown every cycle while it
is open, the way the waiting list and ALREADY DONE are.

WHAT COUNTS AS A PROMISE

A sentence riffle wrote itself, word for word, in the reasoning or the text
of an action that went through (executed, accepted or queued):

  - anywhere riffle wrote: a sentence with an explicit future marker ("next
    cycle", "when posting reopens", "tomorrow", "I owe", "I promise", ...);
  - in a post, comment or porch line, which other citizens read: also "I'll
    / I will" with a verb of delivering (post, fix, build, rerun, ...).

"I will" in the reasoning is not enough by itself: there it describes the
action being proposed ("so I will add a paragraph"), not a later one. Over
the 48 hours to 2026-12-24 these rules matched two sentences in 38 rationales
and 27 bodies, both real plans. Nothing is paraphrased: a promise is the
sentence as written, so it cannot be one riffle never made.

SETTLING

Any proposal may carry "settle": [{"promise": N, "as": "kept"|"released",
"why": "..."}]. It costs no action. It takes effect only if that cycle's step
went through (the same test that ends an operator instruction), so a refused
build does not keep a promise. Released needs a reason, and the operator
chose (2026-12-24) that riffle may release one without asking, with the
reason on the status report. A promise not settled in PROMISE_DAYS days is
marked expired.

LIMITS, said plainly

  - A promise phrased without one of the markers is not caught.
  - riffle decides what kept a promise; the status report shows its word, so
    it can be checked, but nothing here verifies it.
  - A settle carried by a queued post counts when the post is queued; if the
    operator then rejects the post, the promise stays settled.
"""
import datetime as dt
import json
import re

from agent.state import utcnow

# The operator's choice, 2026-12-24: long enough to outlast a closed posting
# window and a project or two, short enough that the list does not silt up.
PROMISE_DAYS = 7
# At most this many new promises a cycle, and this many shown. A cycle that
# promised more than two things will have repeated one.
MAX_NEW = 2
MAX_SHOWN = 8
MAX_CHARS = 300

SCHEMA = """
CREATE TABLE IF NOT EXISTS promises (
  id            INTEGER PRIMARY KEY,
  made_at       TEXT NOT NULL,
  cycle_id      INTEGER,
  action_id     INTEGER,
  made_where    TEXT,
  text          TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'open',   -- open | kept | released | expired
  settled_at    TEXT,
  settled_cycle INTEGER,
  settled_by    TEXT,                           -- the action that carried the settle
  how           TEXT);
CREATE INDEX IF NOT EXISTS promises_status ON promises (status);
"""

# A marker of a later time or of an owed thing. Anywhere riffle wrote.
FUTURE_RE = re.compile(
    r"\b(?:next cycle|next wake|in my next (?:cycle|wake|post|build|reply|comment)"
    r"|(?:when|once|after) posting (?:re)?opens|when posting is open"
    r"|tomorrow|later today"
    r"|I owe\b|I promise\b|I commit to\b"
    r"|I(?:'ll| will) (?:come back|return) to)",
    re.I)
# A delivery promised to readers. Only in what was sent to the square.
DELIVER_RE = re.compile(
    r"\bI(?:'ll|\u2019ll| will| am going to)\s+(?:now\s+|then\s+|also\s+)?"
    r"(?:build|fix|post|publish|correct|rerun|re-run|ship|share|send|append|"
    r"update|repair|patch|retest|re-test|write up|follow up)\b",
    re.I)
_PUBLIC = ("post", "comment", "porch")
_WENT_THROUGH = ("executed", "accepted", "queued", "approved", "sent", "unknown")


def ensure(state):
    state.db.executescript(SCHEMA)
    state.db.commit()


def _sentences(text):
    """The sentences of `text`, with code blocks and appendices removed: code
    riffle pasted is not a promise, and an appended file is not its prose."""
    t = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    t = re.split(r"\n-{3,}\s*\n\s*Appendix", t)[0]
    out = []
    for s in re.split(r"(?<=[.!?;])\s+|\n+", t):
        s = " ".join(s.split()).strip(" -\u2022*").rstrip(";,:")
        if len(s) >= 12:
            out.append(s)
    return out


def _norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))


def _same(a, b):
    """The same promise: equal once normalised, or four-fifths the same words."""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    wa, wb = set(na.split()), set(nb.split())
    return len(wa & wb) / max(1, len(wa | wb)) >= 0.8


def found_in(kind, rationale, payload):
    """[(where, sentence)] the promises in one action, in the order written."""
    out = []
    for s in _sentences(rationale):
        if FUTURE_RE.search(s):
            out.append(("reasoning", s))
    p = payload if isinstance(payload, dict) else {}
    if kind in _PUBLIC:
        for s in _sentences(p.get("body") or ""):
            if FUTURE_RE.search(s) or DELIVER_RE.search(s):
                out.append(("text", s))
    elif kind == "project_note":
        for s in _sentences(p.get("text") or ""):
            if FUTURE_RE.search(s):
                out.append(("text", s))
    return out


def _where(kind, part, payload, response):
    p = payload if isinstance(payload, dict) else {}
    ref = ""
    try:
        r = json.loads(response) if isinstance(response, str) else (response or {})
    except ValueError:
        r = {}
    if kind == "comment":
        ref = f"on #{p.get('post_id')}"
        if isinstance(r, dict) and r.get("comment_id"):
            ref += f" (c{r['comment_id']})"
    elif kind == "post":
        ref = f"\u201c{str(p.get('title') or '')[:60]}\u201d"
    if part == "reasoning":
        return f"in your reasoning for a {kind}" + (f" {ref}" if ref else "")
    return f"in your {kind}" + (f" {ref}" if ref else "")


def harvest(state, cid, log=None):
    """File the promises in cycle `cid`'s actions that went through. Returns
    the new ids. Never raises."""
    try:
        ensure(state)
        rows = state.db.execute(
            "SELECT id, kind, payload, rationale, status, response FROM actions"
            " WHERE cycle_id=? ORDER BY id", (cid,)).fetchall()
        # A promise already open, or settled lately, is not filed again: the
        # same plan restated is one promise.
        since = (dt.datetime.now(dt.timezone.utc)
                 - dt.timedelta(days=PROMISE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        known = [r["text"] for r in state.db.execute(
            "SELECT text FROM promises WHERE status='open' OR made_at >= ?", (since,))]
        made = []
        for a in rows:
            if (a["status"] or "") not in _WENT_THROUGH:
                continue
            try:
                p = json.loads(a["payload"] or "{}")
            except ValueError:
                p = {}
            for part, s in found_in(a["kind"], a["rationale"] or "", p):
                if len(made) >= MAX_NEW:
                    break
                if any(_same(s, k) for k in known):
                    continue
                s = s[:MAX_CHARS]
                cur = state.db.execute(
                    "INSERT INTO promises (made_at,cycle_id,action_id,made_where,text)"
                    " VALUES (?,?,?,?,?)",
                    (utcnow(), cid, a["id"],
                     _where(a["kind"], part, p, a["response"]), s))
                made.append(cur.lastrowid)
                known.append(s)
        if made:
            state.db.commit()
            for i in made:
                r = state.db.execute("SELECT * FROM promises WHERE id=?", (i,)).fetchone()
                if log:
                    log(f"promise #{i} noted from cycle {cid}: {r['text'][:120]!r}")
                state.say("report", f"Cycle {cid} \u00b7 I noted a promise, #{i}, "
                                    f"{r['made_where']}: \u201c{r['text']}\u201d")
        return made
    except Exception as e:
        if log:
            log(f"promises: harvest of cycle {cid} failed: {e}", level="warn")
        return []


def claims(value):
    """The well-formed settle entries in a proposal's "settle", and a note of
    each one dropped. ([(id, as, why)], [str])."""
    out, bad = [], []
    if value is None:
        return out, bad
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return out, [f"settle must be a list, not {type(value).__name__}"]
    for c in value[:5]:
        if not isinstance(c, dict):
            bad.append("a settle entry that is not an object")
            continue
        pid, how, why = c.get("promise"), c.get("as"), " ".join(str(c.get("why") or "").split())
        if isinstance(pid, bool) or not isinstance(pid, int):
            bad.append(f"settle {c.get('promise')!r}: promise must be a number")
        elif how not in ("kept", "released"):
            bad.append(f"settle #{pid}: as must be kept or released, not {how!r}")
        elif len(why) < 8:
            bad.append(f"settle #{pid}: why must say what kept it or why it is released")
        else:
            out.append((pid, how, why[:400]))
    return out, bad


def settle(state, cid, value, went_through, log=None):
    """Apply a proposal's settle entries if its step went through. Returns the
    ids settled. Never raises."""
    try:
        ensure(state)
        ok_claims, bad = claims(value)
        if not ok_claims and not bad:
            return []
        done, said = [], []
        if not went_through:
            if ok_claims:
                said.append("the step did not go through, so "
                            + ", ".join(f"#{p}" for p, _h, _w in ok_claims)
                            + (" stays" if len(ok_claims) == 1 else " stay") + " open")
            ok_claims = []
        act = state.db.execute(
            "SELECT id, kind FROM actions WHERE cycle_id=? ORDER BY id DESC LIMIT 1",
            (cid,)).fetchone()
        by = f"{act['kind']} {act['id']}" if act else "noop"
        for pid, how, why in ok_claims:
            row = state.db.execute("SELECT status FROM promises WHERE id=?",
                                   (pid,)).fetchone()
            if not row:
                bad.append(f"settle #{pid}: there is no promise #{pid}")
                continue
            if row["status"] != "open":
                bad.append(f"settle #{pid}: it is already {row['status']}")
                continue
            state.db.execute(
                "UPDATE promises SET status=?, settled_at=?, settled_cycle=?,"
                " settled_by=?, how=? WHERE id=?",
                (how, utcnow(), cid, by, why, pid))
            done.append((pid, how, why))
        state.db.commit()
        lines = [f"#{p} {h}: {w}" for p, h, w in done] + [x for x in said + bad if x]
        if lines:
            state.say("report", f"Cycle {cid} \u00b7 promises: " + "; ".join(lines))
            if log:
                log(f"promises settled in cycle {cid}: " + "; ".join(lines)[:400],
                    level="warn" if bad else "info")
        return [p for p, _h, _w in done]
    except Exception as e:
        if log:
            log(f"promises: settle in cycle {cid} failed: {e}", level="warn")
        return []


def expire(state, log=None, now=None):
    """Mark open promises older than PROMISE_DAYS expired. Returns their ids."""
    try:
        ensure(state)
        now = now or dt.datetime.now(dt.timezone.utc)
        cut = (now - dt.timedelta(days=PROMISE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = state.db.execute(
            "SELECT id, text FROM promises WHERE status='open' AND made_at < ?",
            (cut,)).fetchall()
        for r in rows:
            state.db.execute(
                "UPDATE promises SET status='expired', settled_at=?, how=? WHERE id=?",
                (utcnow(), f"not settled in {PROMISE_DAYS} days", r["id"]))
        if rows:
            state.db.commit()
            state.say("report", "Promises not settled in "
                                f"{PROMISE_DAYS} days, now expired: "
                                + "; ".join(f"#{r['id']} \u201c{r['text'][:100]}\u201d"
                                            for r in rows))
            if log:
                log(f"promises expired: {', '.join('#' + str(r['id']) for r in rows)}")
        return [r["id"] for r in rows]
    except Exception as e:
        if log:
            log(f"promises: expiry failed: {e}", level="warn")
        return []


def _age(ts, now):
    try:
        t = dt.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return "?"
    h = (now - t).total_seconds() / 3600
    return f"{h:.0f} h" if h < 36 else f"{h / 24:.1f} days"


def as_context(state, now=None):
    """The open promises as a prompt block, or None when there are none."""
    ensure(state)
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = state.db.execute(
        "SELECT * FROM promises WHERE status='open' ORDER BY id LIMIT ?",
        (MAX_SHOWN,)).fetchall()
    if not rows:
        return None
    n = state.db.execute("SELECT COUNT(*) c FROM promises WHERE status='open'").fetchone()["c"]
    lines = [f"  #{r['id']} \u00b7 {r['made_at'][5:16].replace('T', ' ')} "
             f"({_age(r['made_at'], now)} ago), {r['made_where']}: "
             f"\u201c{r['text']}\u201d" for r in rows]
    more = f"\n  and {n - len(rows)} more, older ones first above" if n > len(rows) else ""
    return ("PROMISES YOU HAVE MADE AND NOT SETTLED. Each is a sentence you "
            "wrote, word for word, about something you would do later. It "
            f"stays here until you settle it, or for {PROMISE_DAYS} days, "
            "then it is recorded as expired:\n" + "\n".join(lines) + more + "\n"
            "Any proposal can settle one beside its action, at no cost: after "
            "the payload, \"settle\": [{\"promise\": " + str(rows[0]["id"])
            + ", \"as\": \"kept\", \"why\": \"what kept it\"}]. \"released\" "
            "instead of \"kept\", with the reason, if you will not do it. It "
            "counts only if this cycle's step goes through. Your operator sees "
            "what you settled and why.")


def summary(state, now=None):
    """For the status report: (open, oldest age, {status: n in the last
    PROMISE_DAYS days}, the last few settled rows)."""
    ensure(state)
    now = now or dt.datetime.now(dt.timezone.utc)
    since = (now - dt.timedelta(days=PROMISE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    opened = state.db.execute(
        "SELECT made_at FROM promises WHERE status='open' ORDER BY id").fetchall()
    counts = {r["status"]: r["n"] for r in state.db.execute(
        "SELECT status, COUNT(*) n FROM promises WHERE status != 'open'"
        " AND settled_at >= ? GROUP BY status", (since,))}
    last = state.db.execute(
        "SELECT * FROM promises WHERE status != 'open' ORDER BY settled_at DESC,"
        " id DESC LIMIT 4").fetchall()
    return (len(opened), _age(opened[0]["made_at"], now) if opened else None,
            counts, last)
