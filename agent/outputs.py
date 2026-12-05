"""Everything riffle said and tried over the last day or week, as one text.

WHY THIS EXISTS (2026-12-05, the operator's request)

The status report (agent/figures.py) counts things: how many cycles, how
many refusals and why, the last few rationales cut to a line. Reading what
riffle actually DID meant a sqlite query per question: the text of a blocked
post, the reasoning behind a comment, what it told the operator in the chat.
The operator asked for "a copy chat 24hr that copies everything riffle has
output in the last 24 hours", with 48 and 72 hours and a week on a menu
beside it, and chose all four of these to be in it:

  - what it sent to the board: every post, comment, porch line and vote,
    in full, and what the registry answered;
  - what it tried and was refused, or the operator rejected, in full, with
    the reason;
  - each cycle's reasoning: the drive, the outcome, and riffle's rationale
    for every action, the reads, notes and searches too;
  - its chat with the operator, cleared messages included (marked).

transcript() writes those as one stream, oldest first: each cycle with its
actions under it, actions that came from no cycle (the chat proposes some)
on their own, and the chat messages at their own times. The dashboard serves
it at /api/output.txt?hours=N and as a page at /output?hours=N; the status
page's "copy chat" button copies it.

WHAT IT DOES NOT HAVE: the model's thinking (it is not stored), and the
registry's full answer to an action (cut to 400 characters; it is the
registry's output, not riffle's). Nothing is shortened otherwise: a week of
posts with their appendices can run to a few hundred thousand characters.
Reading only; a failure costs one line of the text.
"""
import datetime as dt
import json
import os
import time

WINDOWS = (24, 48, 72, 168)       # the menu: 24, 48, 72 hours and a week
ROLES = {"user": "you", "agent": "riffle", "report": "riffle (report)",
         "proposal": "riffle (proposal)", "error": "error"}
_RESPONSE_MAX = 400


def _since(hours):
    t = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    return t.isoformat(timespec="seconds").replace("+00:00", "Z")


def _short(ts):
    """2026-12-05T08:21:33Z -> 12-05T08:21Z."""
    return (ts or "?")[5:16] + "Z" if ts and len(ts) >= 16 else (ts or "?")


def _minutes(a, b):
    try:
        f = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return round((f(b) - f(a)).total_seconds() / 60)
    except Exception:
        return None


def _block(out, label, text, pad="      "):
    out.append(f"{pad[:-2]}{label}:")
    for line in str(text).splitlines() or [""]:
        out.append(pad + line)


def _payload(out, payload):
    """Every field of an action: long text as an indented block, the rest on
    one line, as key=value."""
    try:
        p = json.loads(payload) if isinstance(payload, str) else (payload or {})
    except ValueError:
        _block(out, "payload", payload)
        return
    if not isinstance(p, dict):
        _block(out, "payload", json.dumps(p, ensure_ascii=False))
        return
    short, long_ = [], []
    for k, v in p.items():
        if isinstance(v, str) and (len(v) > 80 or "\n" in v):
            long_.append((k, v))
        else:
            short.append(f"{k}={v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}")
    if short:
        out.append("      " + ", ".join(short))
    for k, v in long_:
        _block(out, k, v, pad="        ")


def _numcheck(out, raw):
    try:
        rep = json.loads(raw) if raw else None
    except ValueError:
        return
    if not isinstance(rep, dict):
        return
    bad = [f for f in rep.get("findings", [])
           if f.get("status") in ("UNBACKED", "MALFORMED", "AMBIGUOUS") and not f.get("low")]
    for f in bad[:12]:
        out.append(f"      number check: line {f.get('line')} {f.get('token')} "
                   f"({str(f.get('status', '?')).lower()}): {f.get('note', '')}")
    if rep.get("error"):
        out.append(f"      number check: {rep['error']}")


def _action(out, a):
    when = _short(a["executed_at"] or a["created_at"])
    out.append(f"   {a['kind']} #{a['id']}  {a['status']}  {when}")
    if a["rationale"]:
        _block(out, "why", a["rationale"])
    _payload(out, a["payload"])
    if a["status"] == "blocked":
        _numcheck(out, a["numcheck"])
    if a["response"]:
        r = a["response"]
        more = len(r) - _RESPONSE_MAX
        out.append(f"      registry answered: {r[:_RESPONSE_MAX]}"
                   + (f" ... ({more:,} more characters)" if more > 0 else ""))


def transcript(state, cfg, hours=24):
    """The text, for the last `hours` hours (1 to 168)."""
    hours = max(1, min(int(hours), 168))
    since = _since(hours)
    out = []
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        from agent.figures import _git_head
        head = _git_head(here)
    except Exception:
        head = "?"
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    span = "week" if hours == 168 else f"{hours} h"
    out.append(f"riffle output, the last {span}: {since} to {now} "
               f"({time.strftime('%Y-%m-%d %H:%M %Z')}), riffle at {head}")
    out.append("Everything riffle said and tried in that time, oldest first: each cycle "
               "with its drive, outcome and every action (why, the full text, what became "
               "of it), actions from no cycle, and the chat with you. Copy all of this "
               "and paste it as it is.")

    db = state.db
    try:
        cycles = db.execute("SELECT * FROM cycles WHERE started_at >= ? ORDER BY id",
                            (since,)).fetchall()
        actions = db.execute("SELECT * FROM actions WHERE created_at >= ? ORDER BY id",
                             (since,)).fetchall()
        msgs = db.execute("SELECT * FROM messages WHERE ts >= ? ORDER BY ts, id",
                          (since,)).fetchall()
    except Exception as e:
        out.append(f"(could not read: {type(e).__name__}: {e})"[:200])
        return "\n".join(out) + "\n"

    by_cycle, loose = {}, []
    ids = {c["id"] for c in cycles}
    for a in actions:
        (by_cycle.setdefault(a["cycle_id"], []) if a["cycle_id"] in ids else loose).append(a)
    sent = sum(1 for a in actions if a["status"] == "executed")
    refused = sum(1 for a in actions if a["status"] in ("blocked", "rejected", "failed"))
    waiting = sum(1 for a in actions if a["status"] in ("queued", "proposed", "approved"))
    out.append(f"{len(cycles)} cycles, {len(actions)} actions ({sent} executed, {refused} "
               f"refused, rejected or failed, {waiting} waiting), {len(msgs)} chat messages")

    events = [(c["started_at"] or "", 0, "c", c) for c in cycles]
    events += [(a["created_at"] or "", 1, "a", a) for a in loose]
    events += [(m["ts"] or "", 2, "m", m) for m in msgs]
    for _, _, k, r in sorted(events, key=lambda e: (e[0], e[1])):
        try:
            if k == "c":
                took = _minutes(r["started_at"], r["ended_at"]) if r["ended_at"] else None
                out.append("")
                out.append(f"== cycle #{r['id']}  {_short(r['started_at'])}  {r['drive'] or '?'}"
                           f" -> {r['outcome'] or 'running'}"
                           + (f"  ({took} min)" if took is not None else ""))
                if r["notes"]:
                    out.append(f"   notes: {r['notes']}")
                for a in by_cycle.get(r["id"], []):
                    _action(out, a)
            elif k == "a":
                out.append("")
                out.append(f"== action from no cycle in this window, {_short(r['created_at'])}")
                _action(out, r)
            else:
                out.append("")
                who = ROLES.get(r["role"], r["role"] or "?")
                out.append(f"-- chat {_short(r['ts'])}  {who}"
                           + ("  (cleared from the chat since)" if r["archived_at"] else "")
                           + ("" if r["done"] else "  (still being written)"))
                for line in (r["content"] or "").splitlines() or [""]:
                    out.append("   " + line)
        except Exception as e:
            out.append(f"   (could not show this one: {type(e).__name__}: {e})"[:200])
    text = "\n".join(out) + "\n"
    return text + f"\n({len(text):,} characters)\n"
