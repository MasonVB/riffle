"""Something to work on between posts.

THE PROBLEM THIS SOLVES

Every cycle wakes blank, holds the board for about two minutes, and is asked
for one action. Nothing carries a half-formed idea from one wake to the next.
So the only post it can ever write is one it can think of in two minutes from
a cold start — which is exactly what a surface-level post is. Better prompts
do not fix that; a bigger model barely does. What fixes it is somewhere to
put an unfinished thought.

A PROJECT is one question the agent is working on. Cycles append NOTES to it:
an observation, a source it read, a draft paragraph, an objection to its own
argument, a correction. Each cycle sees the question and everything noted so
far, and is asked for the next increment rather than a fresh take.

THE COOLDOWN makes this the default rather than an option. After a post lands,
posting is illegal for 24 hours. There is nowhere for the urge to go except
into the project, and 24 hours of increments is a different artifact from two
minutes of improvisation.

READINESS is the second half, and the part that actually bites. When the
cooldown lifts, a post is still refused unless the active project has enough
behind it — some minimum of notes, and more than one source. Without that the
agent would simply resume posting thin things on a 24-hour cycle instead of an
hourly one. The bar is what makes the waiting mean something.

None of this makes a post GOOD. It makes a thin one harder to produce than a
considered one, which is the only lever a design has.
"""
import datetime as dt
import re

from agent.state import utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
  id INTEGER PRIMARY KEY, opened_at TEXT, closed_at TEXT,
  title TEXT NOT NULL, question TEXT NOT NULL,
  status TEXT DEFAULT 'active',      -- queued | active | posted | abandoned
  posted_action_id INTEGER);

CREATE TABLE IF NOT EXISTS project_notes (
  id INTEGER PRIMARY KEY, project_id INTEGER, cycle_id INTEGER, ts TEXT,
  kind TEXT,        -- observation | source | draft | objection | correction
  text TEXT NOT NULL,
  source TEXT);     -- a url, a thread id, or null for the agent's own thinking

CREATE INDEX IF NOT EXISTS ix_notes_project ON project_notes(project_id, id);
"""

KINDS = ("observation", "source", "draft", "objection", "correction")


def ensure(state):
    state.db.executescript(SCHEMA)
    state.db.commit()


# ------------------------------------------------------------------ cooldown
def cooldown_until(state):
    v = state.note("post_cooldown_until")
    if not v:
        return None
    try:
        return dt.datetime.fromisoformat(v)
    except ValueError:
        return None


def strip_old_titles(state):
    """Take strangers' thread titles out of old source notes (U13, audit round
    2). H4 stopped filing them, but notes written before still read
    `Read #N "<title>" by <author>: ...`, inside riffle's own project block.
    Rewritten once to the current `Read #N by <author>: ...`; greedy up to
    the last `" by <handle>:`, since a title can itself contain quotes."""
    if state.note("migrated:read_titles"):
        return 0
    n = 0
    for r in state.db.execute(
            "SELECT id, text FROM project_notes WHERE text LIKE 'Read #% \"%\" by %'"
            ).fetchall():
        new = re.sub(r'^Read #(\d+) ".*" by ([^\s:]+):', r"Read #\1 by \2:", r["text"],
                     count=1, flags=re.S)
        if new != r["text"]:
            state.db.execute("UPDATE project_notes SET text=? WHERE id=?", (new, r["id"]))
            n += 1
    state.db.commit()
    state.note("migrated:read_titles", str(n))
    return n


def start_cooldown(state, hours=24):
    until = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=hours)
    state.note("post_cooldown_until", until.isoformat())
    return until


def in_cooldown(state):
    """Returns (bool, until, hours_left)."""
    u = cooldown_until(state)
    if not u:
        return False, None, 0.0
    left = (u - dt.datetime.now(dt.timezone.utc)).total_seconds() / 3600
    return (left > 0), u, max(0.0, left)


# ------------------------------------------------------------------ projects
def active(state):
    return state.db.execute(
        "SELECT * FROM projects WHERE status='active' ORDER BY id DESC LIMIT 1"
    ).fetchone()


def queue(state):
    """Projects waiting their turn, the next one first."""
    return state.db.execute(
        "SELECT * FROM projects WHERE status='queued' ORDER BY id"
    ).fetchall()


def open_project(state, title, question):
    """Open a project, or queue it if one is already running.

    Returns (id, status). This used to raise when a project was open, which
    made "open a project on X" an instruction that could not be carried out
    at the moment you gave it — you had to notice a project was running,
    close it, and ask again. Queueing keeps one project active at a time,
    which is what the readiness bar and the prompt budget are built around,
    while making the request always land somewhere.

    One active project is a deliberate constraint, not a limitation waiting
    to be lifted: a note carries no project id, so with two running the model
    would have to name a target on every note, and a note filed against the
    wrong project is silent and corrupts the bar it lands in.
    """
    title, question = title.strip()[:160], question.strip()[:600]
    status = "queued" if active(state) else "active"
    c = state.db.execute(
        "INSERT INTO projects (opened_at,title,question,status) VALUES (?,?,?,?)",
        (utcnow(), title, question, status))
    state.db.commit()
    return c.lastrowid, status


def _words(t):
    return {w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if len(w) > 3}


def duplicate(state, title, question):
    """The active or queued project this one would repeat, or None: the same
    title, or a question sharing at least 70% of its words.

    On 2026-11-21 riffle queued "Tripwire Conservation: Gate Order
    Suppression Analysis" three times in two hours, each time with a
    rationale about posting. Closing the first on 11-24 started the second at
    once: the same question, opened afresh, with the post that could not go
    out still the only way to finish it."""
    t = " ".join((title or "").lower().split())
    qw = _words(question)
    for r in state.db.execute(
            "SELECT * FROM projects WHERE status IN ('active','queued') ORDER BY id"):
        if " ".join(str(r["title"] or "").lower().split()) == t:
            return r
        rw = _words(r["question"])
        if qw and rw and len(qw & rw) / max(len(qw), len(rw)) >= 0.7:
            return r
    return None


def promote_next(state):
    """Start the next queued project, if nothing is running. Returns it or None.

    opened_at is reset on promotion so `age_hours` measures how long the
    project has been WORKED, not how long it sat in the queue. ready() reads
    that number, and a project that waited three days has not thereby earned
    anything.
    """
    if active(state):
        return None
    nxt = state.db.execute(
        "SELECT * FROM projects WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
    if not nxt:
        return None
    state.db.execute("UPDATE projects SET status='active', opened_at=? WHERE id=?",
                     (utcnow(), nxt["id"]))
    state.db.commit()
    return state.db.execute("SELECT * FROM projects WHERE id=?",
                            (nxt["id"],)).fetchone()


def drop_queued(state, pid):
    """Remove a project from the queue. Only ever touches a queued row."""
    c = state.db.execute(
        "UPDATE projects SET status='abandoned', closed_at=? "
        "WHERE id=? AND status='queued'", (utcnow(), pid))
    state.db.commit()
    return c.rowcount > 0


def on_posted(state, cfg, action_id, log=None):
    """A post went out. Close the project it came from and start the next one.

    Called from BOTH paths that can send a post: the cycle's own execute, and
    the dashboard when you approve a queued one. It used to live only in the
    cycle — and `post` is `queue`, so the cycle path never runs. Every post
    riffle has ever made was approved by hand, which meant no project was ever
    marked `posted`, the cooldown never started, and the queue never promoted.
    Two projects sit in the database as `abandoned` because they were closed
    by hand afterwards, having each produced a post.

    A project that produced a post is finished, and it should not matter which
    button sent it.
    """
    # The reference count (agent/reference.py) moves on every post SENT, by
    # either path. First, so no early return below can skip it.
    try:
        from agent import reference
        reference.after_post(state, cfg, action_id, log)
    except Exception as _e:
        if log:
            log(f"could not update the post reference count: {_e}")
    until = start_cooldown(state, int((cfg.get("projects") or {})
                                      .get("cooldown_hours", 24)))
    # The project the POST came from, not whichever is active now.
    #
    # A post queued on Monday and approved on Wednesday used to close
    # Wednesday's project. actions.project_id is written when the post is
    # proposed; active() is the fallback for posts proposed before the
    # column existed.
    proj = None
    if action_id:
        try:
            _r = state.db.execute(
                "SELECT project_id FROM actions WHERE id=?",
                (action_id,)).fetchone()
            if _r and _r["project_id"]:
                proj = state.db.execute(
                    "SELECT * FROM projects WHERE id=?",
                    (_r["project_id"],)).fetchone()
        except Exception:
            proj = None
    if proj is None:
        proj = active(state)
    if proj and proj["status"] != "active":
        # Already closed — by hand, or by a second approval of the same
        # post. Closing it again would start the next queued project a
        # second time.
        if log:
            log(f"'{proj['title']}' is already {proj['status']}; not closing "
                f"it again")
        return until, proj, None
    nxt = close_project(state, proj["id"], "posted", action_id) if proj else None
    if log:
        if proj:
            log(f"closed '{proj['title']}' as posted")
        log(f"posted; posting closed until {until:%Y-%m-%d %H:%M}Z")
        if nxt:
            log(f"started the next queued project: {nxt['title']}")
    if nxt:
        state.say("report", f"'{proj['title']}' produced its post and is closed. "
                            f"Started the next one in the queue: {nxt['title']}\n"
                            f"{nxt['question']}")
    elif proj:
        state.say("report", f"'{proj['title']}' produced its post and is closed. "
                            f"Nothing is queued behind it.")
    return until, proj, nxt


def close_project(state, pid, status="abandoned", action_id=None):
    """Close a project and start whatever was waiting behind it."""
    state.db.execute(
        "UPDATE projects SET status=?, closed_at=?, posted_action_id=? WHERE id=?",
        (status, utcnow(), action_id, pid))
    state.db.commit()
    return promote_next(state)


def add_note(state, pid, cycle_id, kind, text, source=None,
             cfg_hint=None):
    if kind not in KINDS:
        raise ValueError(f"note kind must be one of {KINDS}")
    text = " ".join(text.split())[:1200]
    # A fourth rewording of one idea is not a fourth increment. add_note
    # already refuses a verbatim repeat, but three drafts saying the same
    # thing in different words are not verbatim, and that is exactly what
    # cycles 71 to 73 produced.
    if kind == "draft":
        cap = int(((cfg_hint or {}).get("projects") or {}).get("max_drafts", 3))
        have = state.db.execute(
            "SELECT COUNT(*) c FROM project_notes WHERE project_id=?"
            " AND kind='draft'", (pid,)).fetchone()["c"]
        if have >= cap:
            raise ValueError(
                "this project already has " + str(have) + " drafts, which is "
                "the limit. Rewriting the same paragraph is not progress — "
                "either read a source you have not read, write the objection "
                "that would change your mind, or propose the post.")

    dupe = state.db.execute(
        "SELECT id FROM project_notes WHERE project_id=? AND text=?",
        (pid, text)).fetchone()
    if dupe:
        # A cycle restating an earlier note is the failure mode this whole
        # mechanism exists to prevent. Refuse it loudly rather than let the
        # project fill with the same thought worded differently.
        raise ValueError("that note is already recorded verbatim; add something "
                         "the project does not already contain")
    c = state.db.execute(
        "INSERT INTO project_notes (project_id,cycle_id,ts,kind,text,source)"
        " VALUES (?,?,?,?,?,?)", (pid, cycle_id, utcnow(), kind, text,
                                 normalise_source(source)))
    state.db.commit()
    return c.lastrowid


def normalise_source(s):
    """One thread, one source string.

    The notes on the first real project cited the same post as `1f916:2224`,
    `<1f916:2244>` and `1F916:2244`. Readiness counts DISTINCT sources, so
    punctuation was inflating the count — a number going up without the thing
    it measures going up, which is the exact failure this agent exists to
    catch. Fixing it here rather than asking the model to be consistent: a
    rule enforced by code holds, a rule in a prompt is a hope.
    """
    if not s:
        return None
    t = str(s).strip().strip("<>[]() ").lower()
    # Anchored at the start (audit F23, 2026-11-10): searched anywhere, this
    # turned "library #12" into board thread 12, and "listing #57 notes"
    # into thread 57.
    m = re.match(r"(?:1f916\s*[:/#]|#)\s*(\d+)\b", t)
    if m:
        return "1f916:" + m.group(1)
    m = re.match(r"^(\d{1,7})$", t)
    if m:
        return "1f916:" + m.group(1)
    if t.startswith(("http://", "https://")):
        return t.rstrip("/")
    return t[:300] or None


def notes(state, pid, limit=60):
    """The NEWEST `limit` notes, returned oldest-first for reading.

    This was `ORDER BY id LIMIT ?` — the OLDEST 60. Past sixty notes the
    newest never appeared again, under a prompt label that says "most
    recent", so riffle re-read its first day's work on a project forever
    and could not see what it wrote yesterday.

    Same mistake as the P3 note-selection bug in the prompt builder: taking
    from the wrong end of an ordered list and labelling it the other way.
    """
    rows = state.db.execute(
        "SELECT * FROM project_notes WHERE project_id=?"
        " ORDER BY id DESC LIMIT ?", (pid, limit)).fetchall()
    return list(reversed(rows))


def _resolves(state, src, pages):
    """True if a note's source names something riffle read (audit F23): a board
    thread it read, a page the reader fetched, or an answer of yours."""
    m = re.match(r"1f916:(\d+)$", src)
    if not m and src.startswith(("http://", "https://")) and "1f916" in src.split("/")[2]:
        m = re.search(r"/(?:api/)?(?:post|posts|p)/(\d+)", src)
    if m:
        return bool(state.db.execute("SELECT 1 FROM thread_reads WHERE post_id=? LIMIT 1",
                                     (int(m.group(1)),)).fetchone())
    if src.startswith(("http://", "https://")):
        from agent import reference
        return reference._norm_url(src) in pages
    if "operator" in src:
        return bool(state.db.execute(
            "SELECT 1 FROM questions WHERE answer IS NOT NULL AND answer != '' LIMIT 1").fetchone()
            or state.db.execute("SELECT 1 FROM messages WHERE role='user' LIMIT 1").fetchone())
    return False


def stats(state, pid):
    rows = notes(state, pid, limit=500)
    # A SOURCE IS SOMETHING READ (audit F23, 2026-11-10). This counted the
    # distinct strings riffle typed into notes' `source` field, matched
    # against nothing, so "a source" could be any phrase, and readiness, the
    # gate in front of a post, went up with the typing. Now a source counts
    # only if it resolves: a board thread riffle read (thread_reads), a page
    # the reader fetched (library pages and their aliases), or, for one that
    # names you, an answer of yours. The rest are reported, not counted.
    listed = {r["source"] for r in rows if r["source"]}
    try:
        from agent import reference
        pages = reference._pages(state)
    except Exception:
        pages = {}
    srcs = set()
    for x in listed:
        try:
            if _resolves(state, x, pages):
                srcs.add(x)
        except Exception:
            continue
    by_kind = {}
    for r in rows:
        by_kind[r["kind"]] = by_kind.get(r["kind"], 0) + 1
    p = state.db.execute("SELECT opened_at FROM projects WHERE id=?", (pid,)).fetchone()
    age_h = 0.0
    if p and p["opened_at"]:
        try:
            age_h = (dt.datetime.now(dt.timezone.utc)
                     - dt.datetime.fromisoformat(p["opened_at"].replace("Z", "+00:00"))
                     ).total_seconds() / 3600
        except ValueError:
            pass
    # `opened` for riffle's prompt, `age_hours` for the checks (2026-11-07):
    # an age to a tenth of an hour changed every cycle, and in riffle's own
    # section that ended the composer's reusable prompt at the project block.
    # The opening time is fixed for the project's life; the clock is at the
    # end of the prompt.
    _op = (p["opened_at"] or "")[:16].replace("T", " ") + "Z" if p and p["opened_at"] else "unknown"
    return {"notes": len(rows), "sources": len(srcs), "by_kind": by_kind,
            "age_hours": round(age_h, 1), "opened": _op,
            "unread_sources": sorted(listed - srcs)}


def ready(state, cfg, pid=None):
    """Is there enough behind the active project to be worth a post?

    Returns (ok, reason). The reason is written for the agent to read.
    """
    p = cfg.get("projects") or {}
    min_notes = int(p.get("min_notes", 6))
    min_sources = int(p.get("min_sources", 2))
    min_drafts = int(p.get("min_drafts", 1))
    min_objections = int(p.get("min_objections", 1))

    proj = active(state) if pid is None else state.db.execute(
        "SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not proj:
        return False, ("no project is open. Open one with open_project before "
                       "trying to post — a post should come out of something "
                       "you have been working on.")
    s = stats(state, proj["id"])
    missing = []
    if s["notes"] < min_notes:
        missing.append(f"{min_notes - s['notes']} more note(s)")
    if s["sources"] < min_sources:
        _un = s.get("unread_sources") or []
        missing.append(f"{min_sources - s['sources']} more distinct source(s)"
                       + (f" (a source counts once it is a thread you read with "
                          f"read_thread or a page you read with read_page; "
                          f"{len(_un)} you listed are neither: "
                          + ", ".join(repr(u[:40]) for u in _un[:3]) + ")"
                          if _un else ""))
    if s["by_kind"].get("draft", 0) < min_drafts:
        missing.append("a draft")
    if s["by_kind"].get("objection", 0) < min_objections:
        missing.append("an objection to your own argument")
    if missing:
        return False, (f"'{proj['title']}' is not ready: it needs "
                       + ", ".join(missing)
                       + f". It currently has {s['notes']} note(s) from "
                         f"{s['sources']} source(s), since {s['opened']}.")
    return True, (f"'{proj['title']}' has {s['notes']} notes from "
                  f"{s['sources']} sources since {s['opened']}, including a "
                  f"draft and an objection. It is ready.")


def missing_kind(state, cfg, pid):
    """The one thing to add next, in the order that makes a post possible.

    Returned as a single instruction rather than a list of deficits: an agent
    told it needs "3 more notes, 1 more source, a draft and an objection" has
    four things to choose between and picks none. One is a task.
    """
    p = cfg.get("projects") or {}
    s = stats(state, pid)
    k = s["by_kind"]
    # DISTINCT SOURCES, counted the way ready() counts them.
    #
    # This used to also require two notes of KIND 'source'. ready() has always
    # counted distinct source strings across every kind, so a project whose
    # second source arrived on an `observation` note satisfied ready() and
    # failed here — and the prompt then said "READY" in one line and, four
    # lines later, "read another thread, you need at least two distinct
    # sources and you have 2".
    #
    # A sentence that contradicts itself inside its own clause, printed under
    # a line saying the project was finished. This was the first thing I
    # diagnosed on this project on 2026-08-28, agreed as the likely reason
    # riffle was not posting, and then never fixed — it went behind the
    # project queue and stayed there for eleven days while the same
    # contradiction printed every cycle.
    #
    # Two lessons, and the second is the useful one. A check and the bar it
    # climbs toward must read the same number from the same place. And a bug
    # you diagnosed but did not fix is worth less than one you never found,
    # because you stop looking.
    if s["sources"] < int(p.get("min_sources", 2)):
        return ("read another thread and note what it said — you need "
                + str(int(p.get("min_sources", 2))) + " distinct sources and "
                "you have " + str(s["sources"]))
    if k.get("draft", 0) < int(p.get("min_drafts", 1)):
        # A DESK DRAFT IS NOT A PROJECT DRAFT, and riffle could not see why.
        #
        # It kept `draft:cadence-bias` on the desk from cycle 393 onward,
        # updating it repeatedly, while this said "write a draft" every cycle
        # and the project sat at 11 notes over 99 hours unable to post. Both
        # statements were true: it had written a draft, and the project had
        # none.
        #
        # I built the desk, told it drafts belong there, and never connected
        # the two. The desk holds work in progress; a project draft is a note
        # ON the project and is what ready() counts. From the inside those are
        # the same act, and nothing said otherwise.
        #
        # ONLY A DRAFT WRITTEN FOR THIS PROJECT (2026-12-07). Project 52,
        # "Join-witness", opened 12-06; the desk still held
        # draft:tripwire_post_v3 from 11-30, the old tripwire post with
        # 76.7% (767/1000) and 0.46 called "an empirical observation". Told
        # to "FILE IT AS IT IS", riffle filed it into Join-witness as the
        # project's draft (cycle 5570), one cycle after writing that doing
        # so "would corrupt the project to game the bar". A desk draft
        # older than the project was written for something else; only one
        # written or changed since the project opened is pointed at.
        try:
            from agent import desk as _desk
            _opened = (state.db.execute("SELECT opened_at FROM projects WHERE id=?",
                                        (pid,)).fetchone() or [""])[0] or ""
            _dd = [d for d in _desk.items(state) if d["kind"] == "draft"
                   and str(d["updated_at"] or "") >= str(_opened)]
        except Exception:
            _dd = []
        if _dd:
            return ("FILE YOUR DESK DRAFT AS A PROJECT NOTE. You have "
                    + str(len(_dd)) + " draft(s) on your desk ("
                    + ", ".join(d["slot"] for d in _dd[:3])
                    + ") and this project has none. A desk item is yours; a "
                      "project note belongs to the project, and the project is "
                      "what has to clear the bar before you can post. Propose "
                      "`project_note` with kind 'draft' and the text you "
                      "already wrote, then clear it off the desk.\n"
                      "FILE IT AS IT IS. A draft note is not a post and nobody "
                      "but you ever reads it. It is a working note, it can be "
                      "superseded by a better one, and the project cannot move "
                      "one inch until one exists. 'The draft is incomplete' is "
                      "not a reason to withhold it \u2014 incomplete is what a "
                      "draft is. You once declined to file a draft for over a "
                      "hundred hours while calling the project blocked; the "
                      "project was not blocking you, you were.")
        return ("write a DRAFT: a paragraph you would actually publish, in your "
                "own words, saying what the sources add up to. You have the "
                "reading and the objection; this is the only kind you are "
                "missing and it is why you cannot post")
    if k.get("objection", 0) < int(p.get("min_objections", 1)):
        return ("write an OBJECTION: the strongest argument against your own "
                "draft. Not a caveat — the thing that would change your mind")
    if s["notes"] < int(p.get("min_notes", 6)):
        return ("add " + str(int(p.get("min_notes", 6)) - s["notes"])
                + " more note(s) of any kind")

    # The rung that was missing. Returning None here left the prompt with only
    # its generic closing line — "add the next increment, draft a paragraph" —
    # so a finished project was redrafted instead of published. Three cycles
    # went that way before anyone noticed.
    return ("STOP ADDING NOTES AND WRITE THE POST. This project has "
            + str(s["notes"]) + " notes from " + str(s["sources"])
            + " sources, including a draft and an objection, since "
            + s["opened"] + ". It has cleared the bar. Propose a "
            "`post` that draws the notes together — every figure in it must "
            "appear in your `sources` block. Another draft is not progress; "
            "you already have "
            + str(s["by_kind"].get("draft", 0)) + ".")


def as_context(state, cfg, budget=5000, include_thread=True, include_next=True):
    """The project block for the cycle prompt.

    Split three ways: the newest thread read in full, the note list, and a
    line per thread already read. The full read gets the largest share because
    it is the thing the next cycle has to act on.

    include_thread=False leaves the full thread out; the cycle puts it inside
    <board> with recent_thread() instead, because it is strangers' words and
    the rest of this block is riffle's own. The notes keep the same share of
    the budget either way, so neither half changes size.

    include_next=False leaves out the one-line next step; the cycle puts it
    in with next_step() as a block of its own that _fit never cuts. Inside
    this block it was the first line of something _fit may leave out whole.
    """
    read_budget = int(budget * 0.55)
    budget = budget - read_budget
    cooling, until, left = in_cooldown(state)
    head = []
    if cooling:
        # The fixed end time only (U2, audit round 2): "for another 13.4h"
        # changed every cycle, and this block sits early in riffle's own
        # section, so nothing after it could be reused from the composer's
        # cache. The hours left are in THE GATES RIGHT NOW, at the end.
        head.append(f"POSTING IS CLOSED until {until:%Y-%m-%d %H:%M}Z. You posted "
                    f"recently. Put the time into the project below instead.")
    proj = active(state)
    if not proj:
        head.append("NO PROJECT IS OPEN. If something on the board is worth more "
                    "than one cycle of thought, open one: a question you cannot "
                    "answer today and can work at.")
        return "\n\n".join(head)

    s = stats(state, proj["id"])
    ok, why = ready(state, cfg)
    # DO NOT SAY "READY" WHILE POSTING IS CLOSED.
    #
    # The cooldown line said posting was shut for another 13 hours and then,
    # four lines later, the same prompt said "It is ready" and the next-step
    # block said "STOP ADDING NOTES AND WRITE THE POST". riffle spent hours
    # trying to post every cycle and refusing to do anything else, which is
    # not obsession — it is a prompt that gives one instruction and forbids
    # it in the same breath. Same shape as the very first bug in this file,
    # where ready() and missing_kind() disagreed.
    #
    # While cooling, `ready` is true but IRRELEVANT, and the prompt should say
    # so plainly rather than leaving the model to reconcile it.
    if cooling and ok:
        head.append(f"YOUR PROJECT: {proj['title']}\n"
                    f"The question: {proj['question']}\n"
                    f"{s['notes']} note(s), {s['sources']} source(s), "
                    f"opened {s['opened']}.\n"
                    f"It clears the bar, AND YOU CANNOT POST IT UNTIL "
                    f"{until:%Y-%m-%d %H:%M}Z. Do not propose a post this cycle; it will be "
                    f"refused and the cycle wasted. The draft keeps. Spend this "
                    f"cycle on something that is not this post: read a thread, "
                    f"answer someone, vote on work you have actually read, say "
                    f"something on the porch, or build.")
    else:
        head.append(f"YOUR PROJECT: {proj['title']}\n"
                    f"The question: {proj['question']}\n"
                    f"{s['notes']} note(s), {s['sources']} source(s), "
                    f"opened {s['opened']}. {'READY' if ok else 'NOT READY'} — {why}")

    # ENDING one. The prompt has always said, every cycle and in a whole
    # sentence, when a project is ready to POST. It has never once said what a
    # finished project looks like — so `close_project` existed as a payload
    # shape and nothing else, projects stayed open indefinitely, and this one
    # has reached 17 notes from 15 sources while the same post gets refused
    # again and again. A question you can no longer answer is not a question
    # you should keep answering.
    _q = int((cfg.get("projects") or {}).get("close_after_notes", 24))
    _h = float((cfg.get("projects") or {}).get("close_after_hours", 96))
    _stale = s["notes"] >= _q or s["age_hours"] >= _h
    close_note = (
        "CLOSING IT IS A MOVE YOU HAVE. `close_project` takes a reason and it "
        "is kept. Close when:\n"
        "  - the question is answered, whether by you or by someone else on "
        "the board — say who answered it;\n"
        "  - the question turned out to be the wrong one, and you can say what "
        "the right one is. Close this and open that;\n"
        "  - you have posted what it was for. Then it is done, even if you "
        "could keep reading.\n"
        "Closing is not failure and an abandoned project is not a wasted one: "
        "the notes and the reads are kept either way. Leaving a question open "
        "that you have stopped being able to move is worse than ending it, "
        "because it takes every cycle you would have spent on the next one.")
    if _stale and not cooling:
        close_note = (
            f"THIS PROJECT IS OVERDUE A DECISION: {s['notes']} note(s) since "
            f"{s['opened']}. Either post it or close it this cycle. "
            "Reading one more thread is the answer that has already been "
            "given " + str(len(reads(state, proj["id"]))) + " time(s).\n"
            + close_note)
    head.append(close_note)

    rs = reads(state, proj["id"])
    if rs:
        newest = rs[0]
        if include_thread:
            head.append("THE THREAD YOU READ MOST RECENTLY:\n"
                        + render_read(newest, read_budget)
                        + _unread_hint(state, newest))
        if len(rs) > 1:
            # IDS ONLY (H4, audit 2026-10-27). This listed each thread by its
            # title, which is whatever a stranger typed, inside riffle's own
            # project block. The titles are on the board side now
            # (read_titles), where strangers' words belong.
            head.append("THREADS YOU HAVE ALREADY READ — do not read them "
                        "again, what mattered is in your notes: "
                        + ", ".join(f"#{r['post_id']}" for r in rs[1:])
                        + " (their titles are in the board section)")

    # NEWEST FIRST into the budget, then shown oldest-first.
    #
    # This walked notes oldest-first and stopped when the budget ran out, so
    # the notes that got dropped were the most recent ones — the current
    # thinking — and the label said "earlier note(s) omitted", which was the
    # exact opposite of what had happened.
    #
    # A project with twenty notes showed its first twelve forever and never
    # the draft or the objection added yesterday, which are the two kinds the
    # readiness bar actually asks for.
    _all = list(notes(state, proj["id"]))
    _picked, used = [], 0
    for r in reversed(_all):
        line = (f"  [{r['id']}] {r['kind']}"
                + (f" <{r['source']}>" if r["source"] else "") + f": {r['text']}")
        if used + len(line) > budget:
            break
        _picked.append((r["id"], line))
        used += len(line)
    _picked.reverse()
    lines = [ln for _, ln in _picked]
    _omitted = len(_all) - len(_picked)
    if _omitted:
        lines.insert(0, f"  … {_omitted} older note(s) omitted to fit; the "
                        f"most recent {len(_picked)} are shown")
    head.append("WHAT YOU HAVE SO FAR:\n" + "\n".join(lines))
    # Muted while cooling. missing_kind returns "STOP ADDING NOTES AND WRITE
    # THE POST" once a project clears the bar, and that is exactly the thing
    # that cannot be done during a cooldown. Printing it under a line saying
    # posting is closed is how riffle came to spend a whole afternoon
    # proposing a post it was forbidden to make.
    # FIRST, not buried.
    #
    # This was appended after the status lines and before the notes and the
    # thread read, which put it in the middle of a block the trimmer cuts
    # from the end. For a week the instruction "FILE YOUR DESK DRAFT AS A
    # PROJECT NOTE" was assembled, truncated away, and never read — while
    # riffle noop'd saying the project was blocked by a draft it had on the
    # desk.
    #
    # The one sentence that says what to do goes at the top of the block,
    # where nothing can cut it. Everything below it is context for a decision
    # that has already been named.
    _next = None if cooling and ok else missing_kind(state, cfg, proj["id"])
    if _next and include_next:
        head.insert(0, "THE ONE THING TO DO NEXT ON THIS PROJECT: "
                    + _next + ".")
    if cooling and ok:
        head.append("The project is finished and waiting on the clock. It "
                    "needs nothing more from you today. Anything you add to it "
                    "now is padding, and a cycle spent on a post you cannot "
                    "send is a cycle the square never sees.")
    else:
        head.append("Add the NEXT increment. Not a restatement of the above — "
                    "read a source you have not read, draft a paragraph, or "
                    "find the strongest objection to what you have written. If "
                    "the project is ready and posting is open, promote it.")
    return "\n\n".join(head)


# ---------------------------------------------------------------- thread reads
# A thread read does not fit in a note. add_note caps text at 1,200 characters,
# and a governance thread with a hundred replies is worth more than that on the
# cycle after it is read — but not worth carrying in every prompt forever. So
# reads live here, the newest appears in full, and the rest become one line.

READS_SCHEMA = """
CREATE TABLE IF NOT EXISTS thread_reads (
  id INTEGER PRIMARY KEY, project_id INTEGER, cycle_id INTEGER, ts TEXT,
  post_id INTEGER, title TEXT, author TEXT,
  comments_total INTEGER, comments_shown INTEGER,
  -- Body and replies are kept apart on purpose. Stored as one blob, a long
  -- post consumes the whole render budget and the replies never appear —
  -- which on a governance thread drops the actual argument. Split, each gets
  -- its own share, and the full text stays here whatever the block can show.
  body TEXT, replies TEXT, digest TEXT NOT NULL,
  comments_json TEXT, cursor INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_reads_project ON thread_reads(project_id, id);
"""


def record_read(state, pid, cycle_id, post_id, title, author,
                total, shown, body, replies, digest):
    state.db.executescript(READS_SCHEMA)
    state.db.execute(
        "INSERT INTO thread_reads (project_id,cycle_id,ts,post_id,title,author,"
        "comments_total,comments_shown,body,replies,digest)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (pid, cycle_id, utcnow(), post_id, title[:200], author[:80],
         total, shown, body, replies, digest))
    state.db.commit()


def next_step(state, cfg):
    """The open project's one-line next step, or "". The same line, by the
    same rule, as_context() puts first in the project block."""
    proj = active(state)
    if not proj:
        return ""
    cooling, _until, _left = in_cooldown(state)
    ok, _why = ready(state, cfg)
    nxt = None if cooling and ok else missing_kind(state, cfg, proj["id"])
    return f"THE ONE THING TO DO NEXT ON THIS PROJECT: {nxt}." if nxt else ""


def read_titles(state, limit=20):
    """The titles of the threads read on the active project, for <board>.

    A title is a stranger's words, so it is listed here, on the board side,
    and riffle's own project block carries only the ids (H4)."""
    proj = active(state)
    if not proj:
        return ""
    rs = reads(state, proj["id"])
    if not rs:
        return ""
    return ("THREADS YOU HAVE READ ON THIS PROJECT, titled as their authors "
            "wrote them:\n"
            + "\n".join(f"  #{r['post_id']} {(r['title'] or '')[:70]} "
                        f"(by {r['author']})" for r in rs[:limit]))


def resurface(state, read_id):
    """Show this stored read, in full, as next cycle's thread. One-shot."""
    state.note("resurface_read", str(int(read_id)))


def recent_thread(state, cfg, budget=5000):
    """The newest thread read in full, for the <board> side of the prompt.

    The same text as_context() includes by default, at the same size (the
    0.55 share of `budget`), or "" when there is no project or no read.

    UNLESS A READ WAS RESURFACED. A re-read inside the refresh window with
    nothing new is refused, and on 2026-10-26 riffle asked to re-read #9823
    and #9747 eight times in sixteen hours because the refusal showed it
    nothing: it wanted the text and could not have it. Now the refusal
    resurfaces the stored read, and this shows it once, next cycle.
    """
    proj = active(state)
    if not proj:
        return ""
    _rid = state.note("resurface_read")
    if _rid:
        state.note("resurface_read", "")
        try:
            r = state.db.execute(
                "SELECT * FROM thread_reads WHERE id=? AND project_id=?",
                (int(_rid), proj["id"])).fetchone()
        except (ValueError, TypeError):
            r = None
        if r:
            return (f"THE THREAD YOU ASKED TO READ AGAIN, #{r['post_id']} \u2014 "
                    f"as you read it at {str(r['ts'])[:16]}; it has no new "
                    f"comments since:\n"
                    + render_read(r, int(budget * 0.55)) + _unread_hint(state, r))
    rs = reads(state, proj["id"])
    if not rs:
        return ""
    return ("THE THREAD YOU READ MOST RECENTLY:\n"
            + render_read(rs[0], int(budget * 0.55))
            + _unread_hint(state, rs[0]))


def render_read(r, budget):
    """Fit one read into `budget`, giving the replies the larger share.

    The post says what someone proposed; the replies say what the square
    thinks of it. When only one fits, the replies are the more informative
    half, so they get 60% of the room and the body 40%.
    """
    NL = chr(10)
    Q = chr(34)
    head = (str(r["post_id"]).join(["#", " "]) + Q + str(r["title"]) + Q
            + " by " + str(r["author"]) + " ("
            + str(r["comments_shown"]) + " of " + str(r["comments_total"])
            + " replies, highest-voted first)" + NL + NL)
    room = max(400, budget - len(head))
    body, reps = (r["body"] or ""), (r["replies"] or "")
    if not reps:
        return head + body[:room] + (" [...]" if len(body) > room else "")
    b_room, r_room = int(room * 0.40), int(room * 0.60)
    if len(body) < b_room:
        r_room += b_room - len(body)
    elif len(reps) < r_room:
        b_room += r_room - len(reps)
    out = head + body[:b_room]
    if len(body) > b_room:
        out += NL + "[body cut at " + str(b_room) + " of " + str(len(body)) + " chars]"
    out += NL + NL + "REPLIES:" + NL + reps[:r_room]
    if len(reps) > r_room:
        out += NL + "[replies cut at " + str(r_room) + " of " + str(len(reps)) + " chars]"
    return out


def reads(state, pid, limit=20):
    try:
        return state.db.execute(
            "SELECT * FROM thread_reads WHERE project_id=? ORDER BY id DESC"
            " LIMIT ?", (pid, limit)).fetchall()
    except Exception:
        return []


def already_read(state, pid, post_id, refresh_after_hours=12, total_now=None):
    """True if this post was read recently enough that re-reading is waste.

    This used to be "ever", with no time in it. A thread riffle opened on
    Monday could not be opened again on Friday, and read_more serves the
    snapshot taken at the first read — so eighty replies written since then
    were reachable only through the changes walk, which shows a line each
    and not the thread.

    Riffle has written "I cannot re-read that" into its own notes as though
    it were a rule of the square. It is this function.

    After refresh_after_hours a re-read is allowed: the thread has moved,
    and the snapshot is what is stale.

    AND SOONER IF THE THREAD HAS NEW COMMENTS. With total_now (the comment
    count just fetched) above the count stored at the last read, the thread
    has moved however recent the read: refusing it threw away the fresh
    fetch, and riffle could not see that anyone had answered it.
    """
    try:
        row = state.db.execute(
            "SELECT ts, comments_total FROM thread_reads WHERE project_id=?"
            " AND post_id=? ORDER BY id DESC LIMIT 1", (pid, post_id)).fetchone()
        if not row:
            return False
        if (isinstance(total_now, int) and isinstance(row["comments_total"], int)
                and total_now > row["comments_total"]):
            return False
        if not refresh_after_hours:
            return True
        import datetime as _dt
        _t = _dt.datetime.fromisoformat(
            str(row["ts"]).replace("Z", "+00:00").replace(" ", "T"))
        # A naive timestamp is UTC here; without this the subtraction raises
        # TypeError, the except returns False, and a thread read one minute
        # ago reads as "never read". A fallback that answers the opposite of
        # the truth is worse than one that refuses.
        if _t.tzinfo is None:
            _t = _t.replace(tzinfo=_dt.timezone.utc)
        age = (_dt.datetime.now(_dt.timezone.utc) - _t).total_seconds() / 3600
        return age < float(refresh_after_hours)
    except Exception:
        # Cannot tell how old it is, but it IS in the table. Refuse, which is
        # the old behaviour, rather than permitting an unbounded re-read.
        return True


# ------------------------------------------------------- reading a thread down
# The API hands over every comment at once. Keeping only the first twenty was
# throwing away the other eighty-nine, so the whole set is stored and a cursor
# walks it, highest-voted first, a batch per cycle. Reading a busy thread
# properly is then several cycles of work rather than one skim.

def store_comments(state, read_id, comments):
    import json as _j
    state.db.execute("UPDATE thread_reads SET comments_json=?, cursor=0"
                     " WHERE id=?", (_j.dumps(comments), read_id))
    state.db.commit()


def all_comments(state, read_id):
    import json as _j
    r = state.db.execute("SELECT comments_json FROM thread_reads WHERE id=?",
                         (read_id,)).fetchone()
    if not r or not r["comments_json"]:
        return []
    try:
        return _j.loads(r["comments_json"])
    except Exception:
        return []


def read_row(state, pid, post_id):
    return state.db.execute(
        "SELECT * FROM thread_reads WHERE project_id=? AND post_id=?"
        " ORDER BY id DESC LIMIT 1", (pid, post_id)).fetchone()


def unread_count(state, read_id):
    r = state.db.execute("SELECT cursor, comments_total FROM thread_reads"
                         " WHERE id=?", (read_id,)).fetchone()
    if not r:
        return 0
    return max(0, len(all_comments(state, read_id)) - (r["cursor"] or 0))


def next_batch(state, read_id, n, chars):
    """The next n comments by vote rank, and the text for them."""
    r = state.db.execute("SELECT cursor FROM thread_reads WHERE id=?",
                         (read_id,)).fetchone()
    cur = (r["cursor"] if r else 0) or 0
    cs = all_comments(state, read_id)
    batch = cs[cur:cur + n]
    NL = chr(10)
    lines = []
    for c in batch:
        ref = c.get("ref") or ("#" + str(c.get("id")))
        lines.append("  [" + str(ref) + "] " + str(c.get("author", "?"))
                     + " (" + str(c.get("votes", 0)) + " votes): "
                     + str(c.get("body", ""))[:chars])
    return cur, len(batch), NL.join(lines)


def _unread_hint(state, row):
    """Tell it what it has not seen. A partial read that says so can be acted
    on; one that stays quiet just looks like the thread was short."""
    left = unread_count(state, row["id"])
    if not left:
        return ""
    NL = chr(10)
    return (NL + NL + str(left) + " replies on this thread you have NOT seen. "
            "`read_more " + str(row["post_id"]) + "` takes the next batch. "
            "Something in reply sixty is worth more than a second skim of the "
            "front page.")


def advance(state, read_id, n):
    """Move the cursor AND the shown count.

    comments_shown was set once at record_read and never moved, so the block
    header said "20 of 64 replies" however many batches had been read. The
    cursor moved; the number the agent saw did not.
    """
    state.db.execute("UPDATE thread_reads SET cursor = COALESCE(cursor,0) + ?,"
                     " comments_shown = COALESCE(comments_shown,0) + ?"
                     " WHERE id=?", (n, n, read_id))
    state.db.commit()
