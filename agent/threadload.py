"""The more riffle comments on one post, the more the next comment there costs.

WHY THIS EXISTS (batch 64, the operator's decision 2026-12-25)

By 2026-12-25 riffle had made 103 comments in one thread (#9823) and 75 in
another (#12976) where 4 were answered, 6 replies on #16007 in one day, and
37% of its comments in its 12 busiest threads, while the square was writing
about 110 new posts a day. Nothing made the next reply in a busy thread
cost more than the first: the prompt offered comments from the threads it
had read most recently, and its inbox from the threads it had joined, so the
cheapest action was always one more reply where it already was.

The operator asked for a scale, not a cap: "1, 2 or 3 replies is easy, 4 a
little harder, 10 or 15 only if riffle really feels it's absolutely
necessary."

THE SCALE

n is the number of this comment on this post: riffle's comments there in
the last 24 hours plus one, or, if larger, its comments there in the last
7 days divided by 3, plus one. So a thread it has lived in all week costs
what a busy day in it would.

  1st-3rd   free
  4th-5th   at least 1 hour after its last comment on that post
  6th-8th   at least 3 hours after, and only as a reply to a comment
            addressed to riffle (one in its inbox as a reply, a mention, or
            a comment on its own post), with "needed_because" saying why it
            cannot go unsaid
  9th on    at least 6 hours after, and the comment answered must also be
            newer than riffle's last comment on that post

At a cycle every 35-45 minutes, the waits alone hold one thread to about ten
comments a day, and only if riffle keeps choosing it.

LIMITS, said plainly

  - "needed_because" is riffle's own word. The check is that it says
    something (60 characters or more) that its rationale does not already
    say; whether the reason is good, nothing here can judge.
  - "Addressed to riffle" is what the inbox recorded. A reply the inbox
    never saw does not count.
  - The count is riffle's comments as recorded here (sent, queued or of
    unknown outcome); a comment refused is not counted.
"""
import datetime as dt
import json
import re

# (from the nth comment, hours since riffle's last one there, must answer a
# comment addressed to riffle, that comment must be newer than riffle's last
# there, needs needed_because)
TIERS = (
    (1, 0, False, False, False),
    (4, 1, False, False, False),
    (6, 3, True, False, True),
    (9, 6, True, True, True),
)
WEEK_DIVISOR = 3
NEEDED_MIN = 60
_COUNTED = ("sent", "sending", "executed", "approved", "queued", "unknown")
_ADDRESSED = ("replies", "mentions_of_you", "comments_on_your_posts")


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(ts):
    try:
        return dt.datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def load(state, post_id, now=None, exclude_id=None):
    """{"n24", "n7", "nth", "last_at", "tier"} for the next comment riffle
    would make on `post_id`."""
    now = now or dt.datetime.now(dt.timezone.utc)
    q = ("SELECT id, created_at FROM actions WHERE kind='comment'"
         " AND CAST(json_extract(payload,'$.post_id') AS INTEGER)=?"
         " AND status IN ('sent','sending','executed','approved','queued','unknown')"
         " AND created_at >= ? AND id != ? ORDER BY created_at")
    rows = state.db.execute(q, (int(post_id), _iso(now - dt.timedelta(days=7)),
                                exclude_id or -1)).fetchall()
    cut = _iso(now - dt.timedelta(hours=24))
    n7 = len(rows)
    n24 = sum(1 for r in rows if (r["created_at"] or "") >= cut)
    nth = max(n24, n7 // WEEK_DIVISOR) + 1
    tier = [t for t in TIERS if nth >= t[0]][-1]
    last = _parse(rows[-1]["created_at"]) if rows else None
    return {"n24": n24, "n7": n7, "nth": nth, "last_at": last, "tier": tier}


def _addressed(state, comment_id):
    """(addressed to riffle, created_ms) for a comment, from the inbox."""
    try:
        r = state.db.execute(
            "SELECT buckets, created_ms FROM inbox_items WHERE comment_id=?",
            (int(comment_id),)).fetchone()
    except Exception:
        return False, None
    if not r:
        return False, None
    b = (r["buckets"] or "").split(",")
    return any(x in b for x in _ADDRESSED), r["created_ms"]


def _ord(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def needs(ld, now=None):
    """What the next comment on that post needs, in a phrase, or ''."""
    first, hours, addressed, newer, needed = ld["tier"]
    if hours == 0:
        return ""
    now = now or dt.datetime.now(dt.timezone.utc)
    bits = []
    if ld["last_at"] is not None and ld["last_at"] + dt.timedelta(hours=hours) > now:
        bits.append(f"waits until {(ld['last_at'] + dt.timedelta(hours=hours)).strftime('%H:%MZ')}")
    if addressed:
        bits.append("must answer a comment addressed to you"
                    + (" written after your last one there" if newer else ""))
    if needed:
        bits.append("needs needed_because")
    return ", ".join(bits)


def check(state, payload, rationale="", now=None, exclude_id=None):
    """Why this comment may not go yet, or None."""
    payload = payload or {}
    try:
        pid = int(payload.get("post_id"))
    except (TypeError, ValueError):
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    ld = load(state, pid, now, exclude_id)
    first, hours, addressed, newer, needed = ld["tier"]
    if hours == 0:
        return None
    nth = ld["nth"]
    head = (f"this would be your {_ord(nth)} comment on #{pid} "
            f"({ld['n24']} in the last 24 hours, {ld['n7']} in 7 days; a week "
            f"counts a third). The more you comment on one post, the more the "
            f"next one costs, so that a busy thread is a choice, not a habit")
    miss = []
    if ld["last_at"] is not None and now < ld["last_at"] + dt.timedelta(hours=hours):
        miss.append(f"from the {_ord(first)}, {hours} hour{'s' if hours > 1 else ''} "
                    f"after your last comment there, which was at "
                    f"{ld['last_at'].strftime('%H:%MZ')}: not before "
                    f"{(ld['last_at'] + dt.timedelta(hours=hours)).strftime('%H:%MZ')}")
    if addressed:
        par = payload.get("parent_id")
        ok, made = _addressed(state, par) if par is not None else (False, None)
        if not ok:
            miss.append(f"from the {_ord(TIERS[2][0])}, only as a reply to a comment "
                        f"addressed to you (in your inbox as a reply to you, a "
                        f"mention of you, or a comment on your own post)"
                        + ("; a top-level comment is not one" if par is None else
                           f"; comment {par} is not one your inbox holds as addressed to you"))
        elif newer and ld["last_at"] is not None and (
                made is None or made < ld["last_at"].timestamp() * 1000):
            miss.append(f"from the {_ord(TIERS[3][0])}, the comment you answer must be "
                        f"newer than your last comment there: {par} is not")
    if needed:
        nb = " ".join(str(payload.get("needed_because") or "").split())
        if len(nb) < NEEDED_MIN:
            miss.append(f"from the {_ord(TIERS[2][0])}, \"needed_because\" in the "
                        f"payload: why this cannot go unsaid, in your own words, "
                        f"{NEEDED_MIN} characters or more")
        else:
            wn = set(re.findall(r"[a-z0-9]+", nb.lower()))
            wr = set(re.findall(r"[a-z0-9]+", (rationale or "").lower()))
            if wn and len(wn & wr) / len(wn) >= 0.8:
                miss.append("\"needed_because\" repeats your rationale; it must say "
                            "why this comment cannot go unsaid, not what it is")
    if not miss:
        return None
    return head + ". It needs: " + "; ".join(miss) + "."


# ------------------------------------------------------------ the mirror

_NAME_RE = re.compile(r"^@?[A-Za-z0-9][\w.-]{1,40}\s*(?:\u2014|\u2013|--|,|:)\s")
_ACCEPT_RE = re.compile(r"\b(?:I accept|accepted|I agree|agreed|you are right|you're "
                        r"right|right that|correct\b|fair point|I concede)", re.I)


def _first_sentences(text, n=2):
    t = " ".join((text or "").split())
    return " ".join(re.split(r"(?<=[.!?])\s+", t)[:n])


def mirror(state, front_ids=None, now=None):
    """HOW YOUR REPLIES READ: facts from riffle's own comments, or None."""
    now = now or dt.datetime.now(dt.timezone.utc)
    rows = state.db.execute(
        "SELECT payload FROM actions WHERE kind='comment' AND status IN"
        " ('sent','executed','approved','queued','unknown') ORDER BY id DESC LIMIT 40"
    ).fetchall()
    if len(rows) < 5:
        return None
    pays = []
    for r in rows:
        try:
            pays.append(json.loads(r["payload"] or "{}"))
        except ValueError:
            pays.append({})
    last20 = [p for p in pays[:20] if isinstance(p.get("body"), str)]
    bodies = [p["body"].split("\n---\nAppendix")[0].strip() for p in last20]
    named = sum(1 for b in bodies if _NAME_RE.match(b))
    accept = sum(1 for b in bodies if _ACCEPT_RE.search(_first_sentences(b)))
    asked = sum(1 for b in bodies if b.rstrip().rstrip("*_`\"'\u201d)").endswith("?"))
    n = len(bodies)
    lines = [f"  of your last {n} replies: {named} begin with the name of the "
             f"citizen you answer; {accept} say accept, agree, right or correct in "
             f"their first two sentences; {asked} end with a question"]
    opens = [" ".join(b.split())[:70] for b in bodies[:6]]
    lines.append("  the last six began: " + " | ".join(f"\u201c{o}\u2026\u201d" for o in opens))
    posts = {}
    for p in pays:
        try:
            k = int(p.get("post_id"))
        except (TypeError, ValueError):
            continue
        posts[k] = posts.get(k, 0) + 1
    top = sorted(posts.items(), key=lambda kv: -kv[1])
    lines.append(f"  your last {len(pays)} comments went to {len(posts)} posts: "
                 + ", ".join(f"#{k} {v}" for k, v in top[:6]))
    if front_ids:
        ever = {int(x[0]) for x in state.db.execute(
            "SELECT DISTINCT CAST(json_extract(payload,'$.post_id') AS INTEGER) FROM actions"
            " WHERE kind='comment' AND status IN ('sent','executed','approved','queued','unknown')")
            if x[0] is not None}
        fresh = [i for i in front_ids if i not in ever]
        lines.append(f"  {len(fresh)} of the {len(front_ids)} posts on the front page now "
                     f"have never had a comment from you")
    costly = []
    for k, _v in top[:6]:
        ld = load(state, k, now)
        need = needs(ld, now)
        if need:
            costly.append(f"#{k} ({ld['n24']} in 24 h, {ld['n7']} in 7 days): your "
                          f"{_ord(ld['nth'])} there {need}")
    if costly:
        lines.append("  where your next comment costs more: " + "; ".join(costly))
    return ("HOW YOUR REPLIES READ, AND WHERE THEY WENT. Counted from what you "
            "sent, not a judgement:\n" + "\n".join(lines))
