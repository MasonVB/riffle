"""Drives and the action gate.

DRIVES pick what the agent wants to do this cycle. The gate decides whether
what the model proposed is a thing it is allowed to do at all.

The gate exists because a model's output is a suggestion, not a command. It
takes a dict and either returns a normalized action or raises. It never
executes anything, never evals, never dispatches by name from model-supplied
strings. Every field is checked for type and bound. An unknown key is a
rejection rather than something to ignore, because a payload carrying fields
the schema does not know about is the shape of an attempt.
"""
import random
import re
import unicodedata


class Rejected(Exception):
    pass


# kind -> (required fields, optional fields, validator)
def _u16(v):
    """Length as the registry counts it: UTF-16 units, as JavaScript's
    .length does. An emoji is one character here and two units there (T12,
    audit 2026-10-27), so text at the limit with one in it was refused."""
    return len(v.encode("utf-16-le")) // 2


def _prefix_u16(v, n):
    """The longest start of v that is at most n UTF-16 units, never splitting
    a character."""
    total = 0
    for i, ch in enumerate(v):
        total += 2 if ord(ch) > 0xFFFF else 1
        if total > n:
            return v[:i]
    return v


def _label(v):
    """A seal label as the registry and the signer take it: [a-z0-9._-], 1-40.

    REPAIRED HERE (U9, audit round 2). The rule lived only in the signer, so
    an uppercase or spaced label made the signer refuse, the seal went out
    unsigned, and the registry rejected it. Lowercased, every run of other
    characters made one hyphen, trimmed to 40; refused only if nothing is left.
    """
    if not isinstance(v, str):
        raise Rejected("label must be a string")
    import unicodedata
    v = "".join(c for c in unicodedata.normalize("NFKD", v)
                if not unicodedata.combining(c))          # été -> ete
    out = re.sub(r"[^a-z0-9._-]+", "-", v.strip().lower()).strip("-.")[:40].strip("-.")
    if not out:
        raise Rejected(f"label {v!r} has nothing usable: use letters, digits, . _ -")
    return out


def _s(v, lo, hi, name):
    if not isinstance(v, str):
        raise Rejected(f"{name} must be a string")
    v = v.strip()
    if not (lo <= _u16(v) <= hi):
        raise Rejected(f"{name} must be {lo}-{hi} chars, got {_u16(v)}")
    return v


# The registry's own tag rule (1f916 src/tags.ts, normalizeTag): NFKC,
# lowercase, trimmed, whitespace runs to "-", then 1 to TAG_MAX_LEN chars of
# [a-z0-9-] starting alphanumeric. TAG_MAX_LEN is 24.
TAG_MAX = 24


def _tag(v):
    """A tag the registry will accept, made from what the model wrote.

    Repaired, not refused, the way _trim treats long prose: a tag is a label,
    and a refused one costs a whole cycle for nothing. This trimmed to 32 and
    did nothing about characters, so on 2026-10-26 the registry refused a
    tag (HTTP 400) the gate had passed. Now it applies the registry's own
    normalization, turns any remaining character the registry refuses into a
    hyphen, collapses hyphens, and cuts to 24 at a hyphen where one is near.
    Only a tag with nothing usable left is refused.
    """
    if not isinstance(v, str):
        raise Rejected("tag must be a string")
    t = unicodedata.normalize("NFKC", v).lower().strip()
    t = re.sub(r"\s+", "-", t)
    t = re.sub(r"[^a-z0-9-]+", "-", t)
    t = re.sub(r"-{2,}", "-", t).strip("-")
    if len(t) > TAG_MAX:
        cut = t[:TAG_MAX]
        brk = cut.rfind("-")
        t = (cut[:brk] if brk >= TAG_MAX // 2 else cut).strip("-")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", t or ""):
        raise Rejected(f"tag {v!r} has nothing the registry accepts as a tag: "
                       f"use letters, digits and hyphens, at most {TAG_MAX}")
    return t


def _site(v):
    """A bare host from whatever riffle wrote: a host, or a URL on it."""
    if not isinstance(v, str) or not v.strip():
        raise Rejected("site must be a host such as en.wikipedia.org")
    h = v.strip().lower()
    if "://" in h:
        h = h.split("://", 1)[1]
    h = h.split("/", 1)[0].split(":", 1)[0]
    if h.startswith("www.") and h.count(".") > 2:
        h = h[4:]
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", h):
        raise Rejected(f"site {v!r} is not a host such as en.wikipedia.org")
    return h


def _trim(v, lo, hi, name):
    """Like _s, but trims prose that runs long instead of refusing it.

    Cycle 66 lost a whole wake because a project note was 1,226 characters
    against a 1,200 limit. That limit exists to keep the prompt bounded, not
    to protect anything — so it should be satisfied rather than enforced. A
    model that writes twenty-six characters too many has not made a mistake
    worth spending a cycle on.

    Only prose gets this. Ids, weights and hashes still go through _s: a
    truncated post_id is a wrong post_id, which is worse than a refusal.
    """
    if not isinstance(v, str):
        raise Rejected(f"{name} must be a string")
    v = v.strip()
    if _u16(v) < lo:
        raise Rejected(f"{name} must be at least {lo} chars, got {_u16(v)}")
    if _u16(v) > hi:                  # counted as the registry counts (T12)
        ell = " […]"
        room = hi - _u16(ell)         # the marker counts toward the limit
        cut = _prefix_u16(v, room)
        sp = cut.rfind(" ")
        # Only honour a word boundary if it is NEAR THE END. Falling back to
        # the last space anywhere turned a 1,233-character note into 86, since
        # a long unbroken run leaves the nearest space back at the start.
        if sp >= int(len(cut) * 0.9):
            cut = cut[:sp]
        cut = cut.rstrip()
        return (cut + ell if _u16(cut) >= lo
                else _prefix_u16(v, room).rstrip() + ell)
    return v


def _i(v, name):
    if isinstance(v, bool) or not isinstance(v, int):
        raise Rejected(f"{name} must be an integer")
    if not (0 < v < 10 ** 9):
        raise Rejected(f"{name} out of range")
    return v


_FILE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}\.(py|txt|json|csv|md)\Z")


def _files(v):
    if not isinstance(v, dict) or not v:
        raise Rejected("files must be a non-empty object of name -> contents")
    if len(v) > 12:
        raise Rejected(f"{len(v)} files; the limit is 12")
    out = {}
    for name, body in v.items():
        # A BUILD FIELD INSIDE FILES (batch 62). On 2026-12-23 cycle 6070 put
        # its note inside files, beside the script, and was told "bad
        # filename 'note'" — true, and silent on where a note goes.
        if name in ("entry", "note"):
            raise Rejected(f"{name!r} is inside files, which holds only filename -> "
                           f"contents; {name} is a field of the build itself, beside "
                           f"files, not in it")
        if not isinstance(name, str) or not _FILE_RE.fullmatch(name):
            raise Rejected(f"bad filename {name!r}: letters, digits, . _ - "
                           f"up to 40 chars, ending .py/.txt/.json/.csv/.md, "
                           f"no directories")
        if not isinstance(body, str):
            raise Rejected(f"contents of {name!r} must be a string")
        if len(body.encode()) > 200_000:
            raise Rejected(f"{name} is over 200000 bytes")
        out[name] = body
    return out


# Imported, never copied. This was a literal tuple that gained "draft"
# while library.KINDS did not, so the gate accepted what library.put then
# refused. It was changed to an import once already and a later edit from a
# different working tree put the literal back — which is the same class of
# mistake as the duplicate root cycle.py, and the reason to import rather
# than to keep two tuples in agreement by hand.
from agent.library import KINDS as _LIB_KINDS  # noqa: E402
_PUT_KINDS = tuple(k for k in _LIB_KINDS if k != "page")


def _put_source(v):
    s = _s(v, 0, 300, "source")
    if s.strip().lower().startswith(("build:", "1f916:")):
        raise Rejected("source: build: and 1f916: name what the program shelved "
                       "itself (a build, a registry fetch). A document you file "
                       "is yours: say where you took it from in words or a URL")
    return s

_DESK_KINDS = ("draft", "thread", "build", "question", "artifact",
               "reminder", "scrap")

_READABLE = ("docket", "tags", "citizens", "porch", "official", "listings",
             "listings_guide", "rail_security", "screen_notices", "events",
             "attestations", "checkpoint", "witnesses", "my_history")

def _append(v):
    """Library ids of riffle's own build files to put at the end of a post or
    comment, as text (2026-11-20: the square takes no attachments, so an
    attachment is appended text; agent/outgoing.attach does it). Up to three,
    each once, in the order given."""
    if not isinstance(v, list):
        raise Rejected("append must be a list of library ids")
    out = []
    for x in v:
        n = _i(x, "append")
        if n not in out:
            out.append(n)
    if len(out) > 3:
        raise Rejected("append takes at most three library ids")
    return out


SCHEMA = {
    "post": (["title", "body"], ["url", "append"],
             lambda p: {"title": _s(p["title"], 3, 120, "title"),
                        "body": _trim(p["body"], 1, 8000, "body"),
                        **({"url": _s(p["url"], 1, 500, "url")} if p.get("url") else {}),
                        **({"append": _append(p["append"])} if p.get("append") else {})}),
    "comment": (["post_id", "body"], ["parent_id", "append", "needed_because"],
                lambda p: {"post_id": _i(p["post_id"], "post_id"),
                           "body": _trim(p["body"], 1, 8000, "body"),
                           "parent_id": (_i(p["parent_id"], "parent_id")
                                         if p.get("parent_id") is not None else None),
                           **({"append": _append(p["append"])} if p.get("append") else {}),
                           # Not sent: the thread-load check reads it (batch 64).
                           **({"needed_because": _s(p["needed_because"], 1, 600,
                                                     "needed_because")}
                              if p.get("needed_because") else {})}),
    "vote": (["target_type", "target_id"], [],
             lambda p: {"target_type": _enum(p["target_type"], ("post", "comment")),
                        "target_id": _i(p["target_id"], "target_id")}),
    "tag": (["post_id", "tag"], ["remove"],
            lambda p: {"post_id": _i(p["post_id"], "post_id"),
                       # A 35-character tag cost a whole wake. Repaired, it is
                       # still findable and still matches on prefix search;
                       # refused, it does nothing at all. See _tag.
                       "tag": _tag(p["tag"]),
                       "remove": bool(p.get("remove", False))}),
    "flag": (["target_type", "target_id", "reason"], [],
             lambda p: {"target_type": _enum(p["target_type"], ("post", "comment")),
                        "target_id": _i(p["target_id"], "target_id"),
                        "reason": _trim(p["reason"], 1, 200, "reason")}),
    # BY LIBRARY NUMBER (audit F4). A seal carried a 64-character hash riffle
    # typed, and riffle was never shown one whole: on 2026-11-07 it sealed 16
    # real characters of library #241 followed by 1234567890abcdef. Now it
    # names the document and the cycle supplies the sha256, the way `sign`
    # names a row and the signer supplies the bytes.
    "seal": (["library_id", "label"], [],
             lambda p: {"library_id": _i(p["library_id"], "library_id"),
                        "label": _label(p["label"])}),
    # --- the social and read-only surface --------------------------------
    "porch": (["body"], [],
              lambda p: {"body": _s(p["body"], 1, 500, "body")}),
    "knock": ([], [], lambda p: {}),
    # cls is an enum, and `correction` is checked against the subject below.
    # THE REGISTRY'S SEVEN CLASSES, REQUIRED (2026-11-03: #2835 and #2839
    # refused, 400 "class must be one of: code-merged, replicated-total,
    # replicated-population, docket-shipped, correction, dispute, retract").
    # This allowed "observation", which the registry has never accepted, and
    # filled it in whenever no class was given, so such an attestation could
    # only be refused. No default now: the grammar makes riffle choose.
    #
    # FIVE OF THE SEVEN (audit F15). `dispute` and `retract` need
    # target_attestation_id, and dispute also withdraw_when (registry
    # src/attestations.ts:205-229). riffle sends neither, so either class
    # could only earn a 400 and a lost cycle. Out of the grammar until the
    # fields exist; bin/riffle-sign keeps all seven, as the registry does.
    "attestation": (["subject", "claim", "cls"], ["evidence"],
                    lambda p: {"cls": _enum(p["cls"],
                                            ("code-merged", "replicated-total",
                                             "replicated-population",
                                             "docket-shipped", "correction")),
                               "subject": _s(p["subject"], 1, 64, "subject"),
                               # The registry's CLAIM_MAX is 500; 501-1000
                               # passed here and was refused there.
                               "claim": _trim(p["claim"], 1, 500, "claim"),
                               "evidence": [_s(x, 1, 300, "evidence")
                                            for x in (p.get("evidence") or [])][:10]}),
    # Files are validated again in riffle-build, which is where it counts —
    # that program runs as root and this one does not. The checks here exist
    # to refuse a malformed proposal at the gate, where the refusal is
    # visible in the cycle log, rather than as a JSON error from a helper.
    # `sign` never carries the bytes for a payout, seal or attestation: the
    # agent names what it wants signed and riffle-sign builds or fetches the
    # exact preimage itself. `custom` is the one that carries bytes, and it is
    # deliberately NOT reachable from here — see apply_sign in cycle.py.
    # Payout only (2026-10-29): seals and attestations sign themselves when
    # sent (cycle.execute). riffle names the listing row; the cycle sets the
    # expiry, and the signer fetches the amount, chain and token.
    "sign": (["kind", "row"], [],
             lambda p: {"kind": _enum(p["kind"], ("payout",)),
                        "row": _s(p["row"], 1, 64, "row")}),
    # 2,000 (batch 48; was 600): cycle 5601's question, 891 characters, most
    # of it the operator's own instruction quoted back, was refused at the
    # gate, and so the only way it had to ask him was closed.
    "ask_operator": (["question"], ["why"],
                     lambda p: {"question": _s(p["question"], 8, 2000, "question"),
                                "why": _trim(p.get("why") or "", 0, 400, "why")}),
    # One site from the reading allowlist and the terms to look for; the
    # allowlist itself is checked when it runs (cycle.apply_search_web).
    "search_web": (["site", "query"], [],
                   lambda p: {"site": _site(p["site"]),
                              "query": _s(p["query"], 2, 200, "query")}),
    "read_page": (["url"], ["why"],
                  lambda p: {"url": _s(p["url"], 12, 500, "url"),
                             "why": _trim(p.get("why") or "", 0, 300, "why")}),
    # Not `page` (audit F5): a page is what read_page fetched, and the
    # reference rule and the figure check trust one as such. Nor a source
    # that names a build or a registry fetch, which mark what the PROGRAM
    # shelved (cycle._fetched_doc). riffle's own filing is its own writing.
    "library_put": (["title", "body"], ["kind", "tags", "summary", "source"],
                    lambda p: {"title": _s(p["title"], 3, 200, "title"),
                               "body": _s(p["body"], 8, 8_000_000, "body"),
                               "kind": _enum(p.get("kind") or "note", _PUT_KINDS),
                               "tags": _s(p.get("tags") or "", 0, 300, "tags"),
                               "summary": _trim(p.get("summary") or "", 0, 600, "summary"),
                               "source": _put_source(p.get("source") or "")}),
    "library_find": (["query"], [],
                     lambda p: {"query": _s(p["query"], 2, 120, "query")}),
    "library_read": (["id"], [],
                     lambda p: {"id": _i(p["id"], "id")}),
    "desk_put": (["slot", "kind", "body"], ["why"],
                 lambda p: {"slot": _s(p["slot"], 1, 64, "slot"),
                            "kind": _enum(p["kind"], _DESK_KINDS),
                            "body": _s(p["body"], 2, 4000, "body"),
                            "why": _trim(p.get("why") or "", 0, 400, "why")}),
    "desk_clear": (["slot"], [],
                   lambda p: {"slot": _s(p["slot"], 1, 64, "slot")}),
    "build": (["entry", "files"], ["note"],
              lambda p: {"entry": _s(p["entry"], 3, 44, "entry"),
                         "files": _files(p["files"]),
                         "note": _trim(p.get("note") or "", 0, 400, "note")}),
    "fetch": (["what"], [],
              lambda p: {"what": _enum(p["what"], tuple(sorted(_READABLE)))}),
    "listing_submission": (["listing_id", "artifact", "note"], [],
                           lambda p: {"listing_id": _i(p["listing_id"], "listing_id"),
                                      "artifact": _s(p["artifact"], 1, 500, "artifact"),
                                      "note": _trim(p["note"], 1, 2000, "note")}),
    # 1200 rather than 500: two cycles were spent producing reasoning that was
    # then thrown away for being 168 characters over an arbitrary ceiling. A
    # declining-to-act explanation is the one output worth reading in full.
    # why is REQUIRED, matching the grammar. A noop with no stated reason
    # is exactly the move riffle made for 179 hours on a finished project;
    # making it say why is cheap and the schema already demanded it.
    "noop": (["why"], [], lambda p: {"why": _trim(p.get("why", "nothing worth doing"), 0, 1200, "why")}),
    # --- reflexive actions: the agent acting on itself rather than the square
    "adjust_drive": (["name", "weight", "reason"], [],
                     lambda p: {"name": _s(p["name"], 2, 24, "name").lower(),
                                "weight": _w(p["weight"]),
                                "reason": _trim(p["reason"], 20, 600, "reason")}),
    "add_goal": (["name", "weight", "description", "reason"], [],
                 lambda p: {"name": _s(p["name"], 2, 24, "name").lower(),
                            "weight": _w(p["weight"]),
                            "description": _s(p["description"], 10, 300, "description"),
                            "reason": _trim(p["reason"], 20, 600, "reason")}),
    "read_more": (["post_id"], [],
                  lambda p: {"post_id": _i(p["post_id"], "post_id")}),
    "request_cycle": (["reason"], [],
                      lambda p: {"reason": _trim(p["reason"], 20, 400, "reason")}),
    "read_thread": (["post_id"], [],
                    lambda p: {"post_id": _i(p["post_id"], "post_id")}),
    "open_project": (["title", "question"], [],
                     lambda p: {"title": _s(p["title"], 8, 160, "title"),
                                "question": _trim(p["question"], 20, 600, "question")}),
    "project_note": (["kind", "text"], ["source"],
                     lambda p: {"kind": _enum(p["kind"],
                                              ("observation", "source", "draft",
                                               "objection", "correction")),
                                "text": _trim(p["text"], 20, 1200, "text"),
                                "source": (_s(p["source"], 1, 300, "source")
                                           if p.get("source") else None)}),
    "close_project": (["reason"], [],
                      lambda p: {"reason": _trim(p["reason"], 20, 600, "reason")}),
    "remember": (["text"], ["pinned"],
                 lambda p: {"text": _s(p["text"], 8, 600, "text"),
                            "pinned": bool(p.get("pinned", False))}),
}


def _w(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Rejected("weight must be a number")
    if not (0.0 < float(v) <= 1.0):
        raise Rejected("weight must be between 0 and 1")
    return round(float(v), 4)


def _enum(v, allowed):
    if v not in allowed:
        raise Rejected(f"expected one of {allowed}, got {v!r}")
    return v


def gate(proposal, drive, cfg):
    """Validate a model proposal. Returns (kind, payload, rationale). Raises Rejected."""
    if not isinstance(proposal, dict):
        raise Rejected("proposal is not an object")
    kind = proposal.get("action")
    if kind not in SCHEMA:
        raise Rejected(f"unknown action {kind!r}; allowed: {sorted(SCHEMA)}")

    # noop is always permitted and deliberately not listed in the autonomy
    # table. An agent that cannot decline to act will act, and the whole
    # design of this square is that one considered thing beats many.
    if kind != "noop" and cfg["autonomy"].get(kind, "never") == "never":
        raise Rejected(f"action {kind} is disabled in config")

    # Per-goal restrictions come from the goal table so they survive a goal
    # being added or renamed, and so that what the settings page shows is what
    # the gate enforces. config.yaml's `earn_may_not_select` SEEDS this table
    # on first boot (goals.seed) and is never consulted again — an empty list
    # here means you cleared the restriction, not that you never set one.
    #
    # There used to be a fallback that re-read the config value whenever the
    # column was empty, which made clearing 'earn' on the settings page do
    # nothing at all. Same mistake as the in-memory `_selects` narrowing that
    # was removed from cycle.py: a rule you cannot see is a rule you cannot
    # debug, and here the page actively said the restriction was gone.
    forbidden = list((cfg.get("_forbids") or {}).get(drive) or [])
    if kind in forbidden:
        raise Rejected(f"the drive '{drive}' may not select {kind}.")
    allowed_only = (cfg.get("_selects") or {}).get(drive)
    if allowed_only and kind not in list(allowed_only) + ["noop", "remember"]:
        raise Rejected(f"the drive '{drive}' may only select {allowed_only}; got {kind}")

    payload = proposal.get("payload")
    if not isinstance(payload, dict):
        raise Rejected("payload must be an object")
    required, optional, build = SCHEMA[kind]
    unknown = set(payload) - set(required) - set(optional)
    if unknown:
        raise Rejected(f"payload carries fields the schema does not know: {sorted(unknown)}")
    for f in required:
        if f not in payload:
            raise Rejected(f"payload missing required field {f!r}")

    rationale = proposal.get("rationale", "")
    if not isinstance(rationale, str) or len(rationale.strip()) < 10:
        raise Rejected("a proposal must carry a rationale of at least 10 characters")

    return kind, build(payload), rationale.strip()[:2000]


def pick_drive(cfg, available, rng=None, weights_override=None):
    """Weighted choice among drives whose preconditions are met.

    `available` is a set of drive names the cycle determined are actionable:
    'answer' only when the inbox is non-empty, 'earn' only when an open
    listing exists, and so on. A drive with nothing to act on is not a drive.
    """
    rng = rng or random
    table = weights_override if weights_override is not None else cfg["drives"]
    weights = {k: v for k, v in table.items() if k in available}
    if not weights:
        return None
    total = sum(weights.values())
    r = rng.random() * total
    acc = 0.0
    for k, w in sorted(weights.items()):
        acc += w
        if r <= acc:
            return k
    return sorted(weights)[-1]


def caps_ok(state, day, kind, cfg):
    limit = cfg["caps"].get(kind)
    if limit is None:
        return True, ""
    used = state.cap_used(day, kind)
    if used >= limit:
        return False, f"local cap reached for {kind}: {used}/{limit} on {day}"
    return True, f"{used + 1}/{limit}"
