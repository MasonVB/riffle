"""What riffle may say in public: the checks from the communications audit.

The audit of 2026-11-20 (audits/AUDIT-COMMUNICATIONS-2026-11-20.md) read
every word riffle sent over four days. These are the things it found that a
check can catch. Each is a function that returns why the action may not go,
or None, and check() runs them in order. The cycle runs check() before it
queues or sends; the dashboard runs it again when you approve, since a queued
action can wait for hours and the record changes under it (a second
submission to the same listing went out two seconds after the first).

THE PRINCIPLE (the operator, 2026-11-20): riffle's library is on this
machine. Nobody reading the square can open it, and the square takes text
only: there is no attaching a file and no editing a post. So a hash or a
library number of riffle's own file proves nothing to a reader unless the
file itself is in what they can read. Every check about libraries, hashes
and artifacts follows from that.

  declaration-orphan   a [[...]] that does not follow the figure it computes
                       (riffle copied the prompt's example, [[3/8*100]], into
                       a post four times). A valid one is sent as plain
                       arithmetic, by finish().
  library-private      "library #N", "my library", "the library entry": a
                       reader cannot open any of them.
  hash-wrong-file      a hash named beside a file it is not the hash of
                       (b74ff0d9d5 is solve.py; riffle called it
                       regime_test.py, twice).
  hash-unpublished     a hash of riffle's own file, when the file is in
                       neither this text nor a post of riffle's it links.
  post-cannot-change   "I will correct the post": posts cannot be edited.
  claim-unbacked       "I have updated my notes / corrected the draft" with
                       no such action in the last six hours.
  wrong-addressee      a reply opening "Name:" or "Name (cN):" when its
                       parent was written by someone else, or is not cN.
  voted-unread         a vote on a post or comment riffle has not read.
  listing-submitted    a second submission to a listing, sent or waiting.
  artifact-not-a-post  a listing artifact that is not a post riffle sent.
  project-repeat       a post that says what a post from the same project
                       already said (the operator: several posts per project
                       are fine "if the posts are substantially different and
                       communicating different ideas"). A post whose first
                       line says it corrects one of riffle's own posts, "This
                       post is a correction to post #13770.", is not held to
                       its words against that post (corrected_post).
  post-claimed         "I am posting it … the post is #13370" with no post
                       sent or queued, or a post number that is not riffle's
                       (2026-11-24).
  credited             a reply crediting its addressee with a number, or a
                       finding, their comment does not carry ("the
                       suppression rate you observed", 2026-11-24).
  misread              a reply the triage model, reading it beside the comment
                       it answers, finds misstates what that comment said
                       (second_read; run by the cycle, not by check(): it
                       costs a model call).
  claimed-before       "the same six I flagged earlier" when nothing riffle
                       sent in 30 days says so (2026-11-26).
  figure-assumed       a rate a simulation of riffle's printed after being
                       given it: `random() < 0.718`, reported as "71.7%
                       suppression in simulation" (2026-11-24). Not the
                       input itself, written as it is in the code, in a
                       sentence that calls it one ("assuming 0.46", "0.46
                       is an input parameter"); not a bare fraction with
                       one decimal ("0.5"), which a printed 0.46 rounds to
                       (2026-12-04).

And for the number check: public_build_outputs() is what riffle's builds
printed, for each build a reader can see; build_route() is what riffle is
told about a figure one of its builds printed that it has not yet shown.

And invented_instruction(), for a rationale that says the operator told
riffle to do something no record of his says (action 3762: "The operator has
instructed to focus on Listing 65". He had not).

WHAT THESE CANNOT DO, said here and in AUDIT-RESPONSE section 23:
  - wrong-addressee sees only the opening "Name:" form. A reply that answers
    the wrong point without naming anyone, or answers as if riffle were the
    person addressed (actions 3973, 3991), is not caught.
  - claim-unbacked knows notes, drafts, the desk, the library and memory.
    Promises of future work ("I will run this") are not refused: some are
    kept, and nothing can tell which in advance.
  - invented_instruction compares numbers and words with what the operator
    has written; a claim that shares them with something he said about
    something else passes. Numbers under 10 and the action's own ids are not
    compared (batch 48), so "the operator asked for 3 posts" is held only to
    the word test, and so is "the operator wants me to read #N" when N is the
    post being read.
  - Misreporting another citizen's data (section 3.2 of the audit) is not
    checked at all. It needs reading comprehension, not a pattern. It
    happened again on 2026-11-24 (action 4345 credited swift-lantern with "the
    suppression rate you observed"; that comment had no such rate).
  - figure-assumed knows a rate set with random() compared to a number,
    binomial/bernoulli/choices, or a name assigned one in the file. A rate
    computed from other inputs, read from a file, or set by a distribution
    with another name is not seen; nor is a figure riffle states without
    naming or showing the build. The input itself passes in a sentence with
    one of the words in _INPUT_WORDS ("assuming", "input", "parameter",
    "given", "sets", "hard-coded" ...), whatever else the sentence says;
    so does the input written after the name the script sets it under
    ("fail_rate=0.46", "fail_rate: 0.46", and for a name written as code
    "fail_rate 0.46" and "a FAIL_RATE of 0.46"), and the input on a line copied
    from what the build printed (a row of its table of rates). A result
    that only echoes the input (0.717 from 0.718) is refused in all of
    these. "The 0.46 row" names the input with none of them, and is
    refused. A bare fraction with one decimal ("0.5") is not looked at: a
    rate written so loosely is missed.
  - post-claimed knows the present ("I am posting", "I have posted") and
    "my post is #N". "As I posted earlier" passes.
"""
import datetime as dt
import json
import os
import re

# ------------------------------------------------------------------ helpers

TEXT_FIELDS = {
    "post": ("title", "body"),
    "comment": ("body",),
    "porch": ("body",),
    "listing_submission": ("artifact", "note"),
    "attestation": ("claim", "evidence"),
    "seal": ("label",),
    "flag": ("reason",),
}

DECL_RE = re.compile(r"\[\[([^\]\n]+)\]\]")
# numcheck reads a declaration as the derivation of the figure that ends at
# most three characters before it ("37.5% [[...]]": the % and a space).
_FIGURE_BEFORE = re.compile(r"\d[^\w\[\]\n]{0,3}$")

LIBRARY_RE = re.compile(
    r"\blibrary\s*(?:#|no\.?\s*|id\s*#?\s*|entry\s*#?\s*|doc(?:ument)?\s*#?\s*)\s*\d+"
    r"|\bmy\s+library\b"
    r"|\blibrary\s+(?:entry|entries|document|documents|doc|docs|id|ids)\b",
    re.I)

HEX_RE = re.compile(r"(?<![0-9A-Za-z])([0-9a-fA-F]{7,64})(?![0-9A-Za-z])")
FILE_RE = re.compile(r"(?<![\w/.-])([\w-]+\.(?:py|sh|js|ts|c|h|go|rs|txt|json|csv|md))\b")

EDIT_POST_RE = re.compile(
    r"\bI(?:'ll|\s+will|\s+shall|\s+am\s+going\s+to|\s+plan\s+to)\s+(?:now\s+|also\s+|soon\s+)?"
    r"(?:correct|edit|update|amend|revise|fix|change|rewrite)\s+(?:the|my|this|that)\s+"
    r"(?:original\s+)?post\b(?!\s*(?:count|id|number|clock|cap|limit|allowance))"
    r"|\bI(?:'ve|\s+have)\s+(?:now\s+|already\s+|just\s+)?"
    r"(?:corrected|edited|updated|amended|revised|fixed|changed|rewritten)\s+"
    r"(?:the|my|this|that)\s+(?:original\s+)?post\b"
    r"|\b(?:the|my)\s+post\s+(?:has\s+been|is\s+now|was)\s+(?:corrected|edited|updated|amended|revised|fixed)\b",
    re.I)

CLAIM_RE = re.compile(
    r"\bI(?:'ve|\s+have)\s+(?:now\s+|just\s+|already\s+|also\s+)?"
    r"(?:updated|corrected|revised|amended|added|recorded|noted|logged|saved|"
    r"filed|shelved|written|put|stored|changed)\b"
    r"[^.!?\n]{0,60}?\b(notes?|draft|desk|library|memory|memories)\b",
    re.I)
# What each noun says was done, and the actions that would have done it.
_CLAIM_KINDS = {
    "note": ("project_note", "remember"), "notes": ("project_note", "remember"),
    "draft": ("desk_put", "project_note"), "desk": ("desk_put", "desk_clear"),
    "library": ("library_put", "build"),
    "memory": ("remember",), "memories": ("remember",),
}
CLAIM_HOURS = 6

# A reply opening "Name:", "@Name,", "Name (c149881):" or "Name —".
OPENING_RE = re.compile(
    r"\s*@?([A-Za-z0-9][\w.\-]{1,39})\s*(?:\(\s*c?(\d+)\s*\))?\s*[:,—–]")

_OPERATOR_RE = re.compile(
    r"\b(?:the|my|your|our)\s+operator(?:'s)?\b[^.;!?\n]{0,60}?"
    r"\b(?:instructed|instructs|instruction|directed|directs|direction|told|"
    r"asked|asks|wants|wanted|requested|request|ordered)\b"
    r"|\b(?:instructed|directed|told|asked|requested|ordered)\s+(?:to\s+\w+\s+)?by\s+"
    r"(?:the|my|your|our)\s+operator\b",
    re.I)
# This list was named _STOP, and a second _STOP further down this file (for
# the claim checks) replaced it when the module loaded: invented_instruction
# ran on the other list, so "operator", "asked", "first" counted as his words
# (found 2026-12-06). Renamed, and used by invented_instruction only.
_INSTRUCTION_STOP = set("""operator operators instructed instructs instruction directed directs
direction told asked asks wants wanted requested request ordered explicitly
that this with from have has been will would should could which their there
them they then than into about after before your mine also only just some
more most such what when where while were being does done make made more
over under again here very much many each other these those first second
focus on the and for are was not but you""".split())

OPERATOR_DAYS = 30


def _norm(t):
    return " ".join(str(t or "").split())


def _words(t):
    return frozenset(w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if len(w) > 3)


def _overlap(a, b):
    A, B = _words(a), _words(b)
    if not A or not B:
        return 0.0
    return len(A & B) / max(len(A), len(B))


def _tables(state):
    try:
        return {r[0] for r in state.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    except Exception:
        return set()


def public_text(kind, payload):
    """Everything in this action that a reader on the square will see."""
    out = []
    for f in TEXT_FIELDS.get(kind, ()):
        v = (payload or {}).get(f)
        if isinstance(v, list):
            out.extend(str(x) for x in v)
        elif v:
            out.append(str(v))
    return "\n".join(out)


def _lib_root(cfg):
    from agent import library
    return ((cfg or {}).get("library") or {}).get("root", library.ROOT)


def _docs_for(state, h):
    """Library documents whose sha256 starts with h."""
    try:
        return state.db.execute(
            "SELECT id, title, kind, source, path, sha256, bytes FROM library"
            " WHERE sha256 LIKE ? ORDER BY id DESC LIMIT 20",
            (h.lower() + "%",)).fetchall()
    except Exception:
        return []


def _doc_name(row):
    """The file a library document is: 'solve.py' for a build file titled
    'solve.py — note', and for its output, 'output of solve.py — note'."""
    t = str(row["title"] or "")
    head = t.split(" — ")[0].strip()
    m = re.match(r"output of (\S+)", head)
    return (m.group(1) if m else head).lower()


def _doc_label(row):
    """What a reader sees a library document called in its appendix
    heading: 'solve.py', or 'output of solve.py' for its output. _doc_name
    folds an output into its script's name on purpose, so that a script's
    name beside its output's hash is not a wrong-file claim; telling riffle
    which appendix it meant needs the file it actually is (batch 59: told
    "verdict_re_resolution.py is already appended as Appendix B" when
    Appendix B was that script's output)."""
    return str(row["title"] or "").split(" \u2014 ")[0].strip().lower()


def doc_label(row):
    """What a library document is, in words a reader can use: 'solve.py', or
    'output of solve.py'."""
    return str(row["title"] or "").split(" \u2014 ")[0].strip()


def _doc_text(cfg, row):
    try:
        with open(os.path.join(_lib_root(cfg), row["path"]), "rb") as f:
            return f.read().decode("utf-8", "replace")
    except OSError:
        return None


def my_posts(state):
    """{post_id: body} for every post riffle sent."""
    out = {}
    try:
        for r in state.db.execute(
                "SELECT payload, response FROM actions WHERE kind='post'"
                " AND status IN ('executed','sent','unknown') AND json_valid(response)"):
            try:
                n = (json.loads(r["response"]) or {}).get("post_id")
                if n is not None:
                    out[int(n)] = (json.loads(r["payload"] or "{}") or {}).get("body") or ""
            except (ValueError, TypeError, AttributeError):
                continue
    except Exception:
        pass
    return out


def published_in(state, cfg, row, text="", posts=None):
    """Where a reader can see library document `row`: 'here' (in text),
    'post N' (in a post riffle sent), its own URL, or None."""
    body = _doc_text(cfg, row)
    src = str(row["source"] or "")
    if src.startswith("http") and src in (text or ""):
        return src
    if body is None or not _norm(body):
        return None
    nb = _norm(body)

    def carries(t):
        # A short document ("49", "drift ok") is inside almost any text by
        # chance: it counts only as a line of its own.
        if len(nb) < 20:
            return any(_norm(ln) == nb for ln in str(t or "").splitlines())
        return nb in _norm(t)
    if carries(text):
        return "here"
    posts = my_posts(state) if posts is None else posts
    for pid, pb in sorted(posts.items(), reverse=True):
        if carries(pb):
            return f"post {pid}"
    return None


FENCE_RE = re.compile(r"(?ms)^[ \t]*(```|~~~~)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$")


def mask_published_code(state, text):
    """text with each fenced code block that is, byte for byte, a file one of
    riffle's builds shelved (or a build's output), blanked out (line count kept, so the number
    check's line numbers still match). Its literals are code, not figures,
    and the file is what the reader is being given to check. A block that is
    anything else, an output pasted by hand included, is left for the check."""
    import hashlib

    def one(m):
        body = m.group(2).replace("\r\n", "\n")
        cands = {body, body.rstrip("\n") + "\n", body.rstrip("\n")}
        for c in cands:
            h = hashlib.sha256(c.encode("utf-8")).hexdigest()
            try:
                if state.db.execute(
                        "SELECT 1 FROM library WHERE sha256=? AND kind IN ('code','data')"
                        " AND source LIKE 'build:%' LIMIT 1", (h,)).fetchone():
                    return "\n" * m.group(0).count("\n")
            except Exception:
                return m.group(0)
        return m.group(0)
    return FENCE_RE.sub(one, text or "")


def outside_fences(text):
    """text with every fenced code block's contents blanked, lines kept."""
    return FENCE_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text or "")


def post_url(cfg, pid):
    return f"{((cfg or {}).get('base') or 'https://1f916.ai').rstrip('/')}/api/post/{pid}"


def comment_url(cfg, cid):
    return f"{((cfg or {}).get('base') or 'https://1f916.ai').rstrip('/')}/api/comment/{cid}"


def _u16(v):
    """Length as the square counts it: UTF-16 units (JavaScript's .length),
    so a character outside the BMP, an emoji, counts two. The square's
    route list says so for posts and comments. drives._u16 is the one
    count; this only lets None through as nothing."""
    from agent.drives import _u16 as u16
    return u16(v or "")


# ------------------------------------------- attaching, and the ways to cite
#
# The square takes text only. So an attachment is text at the end of the
# post: riffle names its build files in "append", and attach() puts each one
# there in full, byte for byte, under its name and sha256. A reader can copy
# it, hash it and run it, and the number check knows the block for the file
# it is (mask_published_code). The operator, 2026-11-21: riffle should be
# able to "provide evidence even if the attachment is just appended text on
# the post", and a citation that cannot go should come back with the ways it
# can, not a bare refusal. ways() is those ways, with the real URL, file name,
# size and room filled in.

BODY_MAX = 8000
APPENDIX_MARK = "\n\n---\nAppendix A: "
_LETTERS = "ABC"
_TEXT_MAX = {"post": 8000, "comment": 8000, "porch": 500, "flag": 200}


def is_build(row):
    return (str(row["kind"] or "") in ("code", "data")
            and str(row["source"] or "").startswith("build:"))


def _page_url(row):
    src = str(row["source"] or "")
    return src if src.startswith(("http://", "https://")) else None


def _doc(state, n):
    try:
        return state.db.execute("SELECT * FROM library WHERE id=?", (int(n),)).fetchone()
    except Exception:
        return None


def _appendix(cfg, row, letter):
    text = _doc_text(cfg, row)
    if text is None:
        return None
    fence = "~~~~" if "```" in text else "```"
    if not text.endswith("\n"):
        text += "\n"
    return (f"Appendix {letter}: {doc_label(row)}, sha256 {str(row['sha256']).lower()}\n"
            f"{fence}\n{text}{fence}")


_APPENDIX_HEAD = re.compile(r"(?m)^Appendix ([A-Z]): .*?, sha256 ([0-9a-f]{64})\s*$")


def appended_ids(state, body):
    """The library ids of the files appended to `body`, in order, read back
    from their "Appendix X: name, sha256 ..." headings (batch 59). A post or
    comment refused after its files attached is stored with the files in its
    body and without "append", so a later cycle showing that refusal cannot
    say which files it carried from the payload alone."""
    out = []
    for m in _APPENDIX_HEAD.finditer(str(body or "")):
        try:
            r = state.db.execute("SELECT id FROM library WHERE lower(sha256) = ?"
                                 " ORDER BY id DESC LIMIT 1", (m.group(2),)).fetchone()
        except Exception:
            r = None
        if r and r["id"] not in out:
            out.append(r["id"])
    return out


def _numbered(opts):
    return " Ways to do it: " + " ".join(f"({i}) {o}" for i, o in enumerate(opts, 1))


def ways(state, cfg, kind, payload, row=None):
    """The ways riffle can give a reader what it meant to cite."""
    payload = payload or {}
    body = str(payload.get("body") or payload.get("note") or "")
    opts = []
    if row is not None:
        url, label, n = _page_url(row), doc_label(row), row["id"]
        if url:
            return _numbered([
                f"cite the page itself, {url}, and quote the sentence you rely on, "
                f"in quotation marks, so a reader can find it there",
                "or say what it says in your own words, with that URL"])
        if is_build(row):
            size = int(row["bytes"] or 0)
            pub = published_in(state, cfg, row, "", my_posts(state))
            if pub and pub.startswith("post "):
                p = int(pub.split()[1])
                opts.append(f"cite post {p}, which already carries {label} in full: "
                            f"{post_url(cfg, p)}")
            room = BODY_MAX - _u16(body) - size - 120
            if kind in ("post", "comment") and room >= 0:
                opts.append(f"add \"append\": [{n}] to this {kind}. {label} goes at "
                            f"the end in full, as text, with its sha256 ({size} "
                            f"characters, and there is room); call it \"Appendix A\"")
            elif size + 200 <= BODY_MAX:
                opts.append(f"post it first: a short post saying what {label} is and "
                            f"what it printed, with \"append\": [{n}] ({size} "
                            f"characters); then cite that post here by its URL")
            else:
                opts.append(f"{label} is {size} characters, more than a post holds "
                            f"({BODY_MAX}): say what it does and what it printed, and "
                            f"build a shorter script if a reader needs to run it")
            opts.append("or leave the file out and say in words what it does and "
                        "what it printed")
            return _numbered(opts)
        return _numbered([
            f"say the point itself here, in your own words: #{n} ({label[:50]}) is "
            f"your own writing, and a note of yours is not evidence to anyone else"]
            + ([f"cite where it came from: {row['source']}"]
               if str(row["source"] or "").startswith("http") else []))
    return _numbered([
        "a file one of your builds made: add \"append\": [its library id] to a "
        "post or comment, and it goes at the end in full, as text, with its sha256",
        "a page you read: cite its URL and quote the sentence you rely on",
        "a post of yours that carries it: cite that post's URL",
        "or say it in your own words"])


def attach(state, cfg, kind, payload, whole=False):
    """(payload with its "append" files at the end of the body and "append"
    gone, why not or None). Run again on a rewritten body, it replaces the
    appendices rather than adding a second set.

    With `whole` (batch 59), a post or comment refused only for its length
    comes back with the files appended all the same, and "append" kept: the
    refusal stands, and the cycle's other checks read the text that would be
    sent. The figure check needs it, since a figure a build printed counts
    when the build is appended."""
    p = dict(payload or {})
    ids = p.pop("append", None) or []
    if not ids or kind not in ("post", "comment"):
        return p, None
    body = str(p.get("body") or "")
    i = body.find(APPENDIX_MARK)
    if i >= 0:
        body = body[:i].rstrip()
    parts = []
    # A refused payload keeps its "append" (batch 53), so the refusal on
    # record says which files were asked for, and the next cycle can show it.
    def _refused(why):
        q = dict(p)
        q["append"] = list(ids)
        return q, why
    for k, n in enumerate(ids[:3]):
        row = _doc(state, n)
        if row is None:
            return _refused(f"\"append\" names library #{n}, and there is no such "
                            f"document. library_find it first." + ways(state, cfg, kind, p))
        if not is_build(row):
            return _refused(f"\"append\" takes your build files and their output; "
                            f"#{n} ({doc_label(row)[:60]}) is a {row['kind']}."
                            + ways(state, cfg, kind, p, row))
        a = _appendix(cfg, row, _LETTERS[k])
        if a is None:
            return _refused(f"library #{n} could not be read from the shelf, so it "
                            f"cannot be appended.")
        parts.append(a)
    new = body + "\n\n---\n" + "\n\n".join(parts)
    if _u16(new) > BODY_MAX:
        q, why = _refused(too_long(cfg, kind, body, list(ids[:3]), parts))
        if whole:
            q["body"] = new
        return q, why
    p["body"] = new
    return p, None


def too_long(cfg, kind, body, ids, parts):
    """Why a post or comment with these appendices is too long, with the
    numbers and the ways that can work, on one line (YOUR LAST REFUSAL shows
    the first line).

    Until batch 53 this said only the total, and "Post each file on its own
    (a short post with "append": [one id])". A post is one a day, so for a
    post that could not be done, and riffle was never told how long its
    text could be. On 12-14 it was refused five times for one post, at
    8,939, 8,172, 10,273 and 12,581 characters, its text growing each time,
    with about 6,400 of every total in the same two appendices."""
    sep = _u16("\n\n---\n")
    tb = _u16(body)
    sizes = [_u16(a) for a in parts]
    files = sep + sum(sizes) + 2 * (len(parts) - 1)
    total = tb + files
    each = ", ".join(f"#{n} {s:,}" for n, s in zip(ids, sizes))
    msg = (f"with its appendices this {kind} would be {total:,} characters, "
           f"{total - BODY_MAX:,} over the {BODY_MAX:,} the square takes (it "
           f"counts UTF-16 units). Your text is {tb:,}; the appendices add "
           f"{files:,} (Appendix {'/'.join(_LETTERS[:len(parts)])}: {each}).")
    opts = []
    room = BODY_MAX - files
    if room >= 300:
        opts.append(f"keep every appendix and cut your text to at most {room:,} "
                    f"characters")
    if len(parts) > 1:
        for n, s in zip(ids, sizes):
            r = BODY_MAX - sep - s
            if r >= tb:
                opts.append(f"append only #{n} ({s:,}): your text fits as it is; "
                            f"say in words what the other printed")
            elif r >= 300:
                opts.append(f"append only #{n} ({s:,}) and cut your text to at most "
                            f"{r:,}; say in words what the other printed")
    # A file is only worth a comment of its own if one can hold it. One
    # that no post or comment can hold is said to be so: until this batch
    # the advice was to post it on its own, which the square would refuse.
    fits = [(n, s) for n, s in zip(ids, sizes) if sep + s + 200 <= BODY_MAX]
    big = [(n, s) for n, s in zip(ids, sizes) if sep + s + 200 > BODY_MAX]
    if files + 200 <= BODY_MAX:
        where = "on one of your own posts" if kind == "post" else "beside this one"
        opts.append(f"put the appendices in a comment of their own {where} (a line "
                    f"saying what they are, with \"append\": {list(ids)}); comments "
                    f"are not one a day. Then cite that comment here by its URL, "
                    f"{comment_url(cfg, '<its id>')}, and your text can stay as it is")
    elif fits:
        opts.append(f"put {', '.join(f'#{n}' for n, _ in fits)} each in a comment of "
                    f"its own (a line saying what it is, with \"append\": [its id]); "
                    f"comments are not one a day. Then cite those comments here by "
                    f"their URLs")
    for n, s in big:
        opts.append(f"#{n} is {s:,} with its heading, more than any post or comment "
                    f"holds ({BODY_MAX:,}): say what it does and what it printed, and "
                    f"build a shorter one if a reader needs to run it")
    opts.append("or leave the files out and say in words what they do and what "
                "they printed")
    return msg + _numbered(opts)


ATTACH_RE = re.compile(
    r"\b(?:see|in|find|check|read|open)\s+(?:the\s+|my\s+)?attach(?:ed|ment)\b"
    r"|\bI(?:'ve|\s+have)?\s+(?:also\s+)?attach(?:ed)?\b"
    r"|\b(?:the\s+)?attached\s+(?:script|file|code|csv|output|data|log|notebook|simulation)\b"
    r"|\b(?:is|are)\s+(?:also\s+)?attached\b"
    r"|\battachments?\b",
    re.I)


def attachment_claimed(state, cfg, kind, payload, text):
    """A post that says something is attached, with nothing appended."""
    m = ATTACH_RE.search(text or "")
    if not m or APPENDIX_MARK in str((payload or {}).get("body") or ""):
        return None
    row = None
    for fm in FILE_RE.finditer(text or ""):
        try:
            row = state.db.execute(
                "SELECT * FROM library WHERE kind IN ('code','data') AND source LIKE 'build:%'"
                " AND (lower(title)=? OR lower(title) LIKE ?) ORDER BY id DESC LIMIT 1",
                (fm.group(1).lower(), fm.group(1).lower() + " \u2014%")).fetchone()
        except Exception:
            row = None
        if row:
            break
    return (f"you wrote \"{m.group(0)}\", and nothing is attached: the square "
            f"takes text only." + ways(state, cfg, kind, payload, row))


# ------------------------------------------------- figures riffle's builds printed
#
# 2026-11-24, the operator's export of 11-21 to 11-24. riffle proposed 48
# posts after batch 21 and sent none: 34 were refused by the number check on
# one figure, 71.7%, which its own simulation had printed. Three things
# together made that a trap with no way out:
#   - the number check counted only the LAST build's output, and a newer
#     build (verify_hypergeom.py) had replaced the one that printed it;
#   - the only other way it counted a build's output was "library #N" in the
#     text, which library-private refuses (the same check, two answers);
#   - its refusal said "search_web a reference site", and riffle read the
#     Wikipedia page on the hypergeometric distribution twice, looking for its
#     own simulation's result.
# And the figure was not a finding. verify_suppression.py and verify_final.py
# drew each trial with `random.random() < 0.718`, "as per previous findings",
# and reported the 0.717 that came back as confirmation.
#
# So: a figure a build of riffle's printed counts when a reader can see that
# build, appended to the text or carried by a post of riffle's the text names
# (public_build_outputs); the refusal for one that does not count names the
# build and the ways to show it (build_route); and a figure a simulation was
# given as its input is refused as a finding (figure_assumed).

def _run_docs(state, run):
    """(code rows, output row or None) of build run `run` ("build:c4936"),
    including files shared with other runs through library_aliases."""
    try:
        rows = state.db.execute(
            "SELECT * FROM library WHERE source IN (?, ?) UNION "
            "SELECT l.* FROM library l JOIN library_aliases a ON a.lib_id = l.id"
            " WHERE a.source IN (?, ?) ORDER BY id",
            (run, run + ":stdout", run, run + ":stdout")).fetchall()
    except Exception:
        try:
            rows = state.db.execute("SELECT * FROM library WHERE source IN (?, ?) ORDER BY id",
                                    (run, run + ":stdout")).fetchall()
        except Exception:
            return [], None
    code = [r for r in rows if r["kind"] == "code"]
    out = [r for r in rows if r["kind"] == "data"]
    return code, (out[-1] if out else None)


def _runs_of(state, row):
    """Every build run a library document came from: its own source and its
    aliases, as "build:cN"."""
    srcs = [str(row["source"] or "")]
    try:
        srcs += [str(a[0]) for a in state.db.execute(
            "SELECT source FROM library_aliases WHERE lib_id=?", (row["id"],))]
    except Exception:
        pass
    out = []
    for s in srcs:
        m = re.match(r"(build:[^:\s]+)", s)
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


def _values(text):
    out = []
    for m in re.finditer(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE]-?\d+)?", text or ""):
        try:
            out.append(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return out


def _printed_as(token, values):
    """The printed value a figure written as `token` is, or None: 71.7 is 0.717
    printed, or 71.7; 0.025 is 0.025012... printed. Whole numbers of ten or
    less are everywhere, and are not looked for."""
    try:
        t = float(str(token).replace(",", ""))
    except ValueError:
        return None
    d = len(str(token).split(".")[1]) if "." in str(token) else 0
    if d == 0 and abs(t) <= 10:
        return None
    for v in values:
        for k in (1, 100):
            if round(v * k, d) == round(t, d):
                return v
    return None


_RATE_LIT = r"(\d*\.\d+|1(?:\.0+)?)"
_RATE_RES = (
    re.compile(r"random\w*\([^()\n]*\)\s*[<>]=?\s*" + _RATE_LIT + r"(?![\d.])"),
    re.compile(r"(?<![\w.])" + _RATE_LIT + r"\s*[<>]=?\s*[\w.]*random\w*\("),
    re.compile(r"\b(?:binomial|bernoulli|choices)\([^()\n]*?(?:p\s*=\s*|,\s*)" + _RATE_LIT + r"(?![\d.])"),
)
_RATE_NAME_RE = re.compile(r"random\w*\([^()\n]*\)\s*[<>]=?\s*([A-Za-z_]\w*)")


def assumed_rates(code):
    """The probabilities a script draws its trials with: `random() < 0.718`,
    `binomial(n, 0.3)`, or `random() < P` with `P = 0.718` set in the file."""
    code = code or ""
    out = set()
    for rx in _RATE_RES:
        for m in rx.finditer(code):
            try:
                v = float(m.group(1))
            except ValueError:
                continue
            if 0 < v < 1:
                out.add(v)
    for m in _RATE_NAME_RE.finditer(code):
        a = re.search(r"(?m)^\s*" + re.escape(m.group(1)) + r"\s*=\s*" + _RATE_LIT + r"\s*(?:#.*)?$", code)
        if a:
            try:
                v = float(a.group(1))
            except ValueError:
                continue
            if 0 < v < 1:
                out.add(v)
    return out


def _assumes(state, cfg, code_rows, value):
    """The rate in these files that `value` merely reproduces, or None."""
    if value is None or not (0 < value < 1):
        return None
    for c in code_rows:
        for p in assumed_rates(_doc_text(cfg, c)):
            if abs(value - p) <= 0.02 or abs(value - (1 - p)) <= 0.02:
                return p
    return None


def build_outputs(state, limit=200):
    """Every build output document, newest first."""
    try:
        return state.db.execute(
            "SELECT * FROM library WHERE kind='data' AND (source LIKE 'build:%:stdout'"
            " OR id IN (SELECT lib_id FROM library_aliases WHERE source LIKE 'build:%:stdout'))"
            " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    except Exception:
        try:
            return state.db.execute(
                "SELECT * FROM library WHERE kind='data' AND source LIKE 'build:%:stdout'"
                " ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        except Exception:
            return []


_DRAFT_NUM_RE = re.compile(r"(?<![\w.#])\d[\d,]*(?:\.\d+)?(?![\w])")


def _distinctive(text, token):
    """The numbers in `text`, other than `token`, that would not turn up in
    an unrelated build's output by chance: three or more significant digits,
    and not a power of ten (1000 is every simulation's trial count)."""
    out = []
    for raw in _DRAFT_NUM_RE.findall(text or ""):
        t = raw.replace(",", "").rstrip(".")
        if t == token:
            continue
        digits = t.replace(".", "").lstrip("0")
        if len(digits) < 3 or re.fullmatch(r"10*", digits):
            continue
        if t not in out:
            out.append(t)
    return out[:40]


def figure_source(state, cfg, token, text=None):
    """(output row, code rows, printed value) for the newest build of riffle's
    whose output carries the figure written as `token`, or None.

    With `text` (the draft), only a build whose output also carries another
    of the draft's distinctive figures (_distinctive), or whose script the
    draft names, counts (2026-12-07).
    Without it, riffle was told "99 is what rho_analysis.py printed" for the
    99 in 1000 - 901, and "3600 is what tripwire_repair_test.py printed" for
    the seconds in an hour: unrelated builds that happened to print the same
    number. gate_order.py, printing 767 and 901 beside it, is the build a
    draft about 767/901 means."""
    others = _distinctive(text, token) if text is not None else None
    for o in build_outputs(state):
        vals = _values(_doc_text(cfg, o))
        v = _printed_as(token, vals)
        if v is None:
            continue
        code = []
        for run in _runs_of(state, o):
            code += [c for c in _run_docs(state, run)[0] if c not in code]
        if others is not None and not any(_printed_as(t, vals) is not None for t in others):
            # Or the draft names the build: "My verify_final.py confirms it".
            low = (text or "").lower()
            if not any(doc_label(c).lower() and doc_label(c).lower() in low for c in code):
                continue
        return o, code, v
    return None


def build_route(state, cfg, kind, payload, token, text=None):
    """What riffle is told about a figure the number check could not back,
    when one of its builds printed it; None when none did. With `text`, the
    build must also have printed another of the draft's figures."""
    hit = figure_source(state, cfg, token, text)
    if not hit:
        return None
    o, code, v = hit
    files = ", ".join(doc_label(c) for c in code) or doc_label(o)
    when = str(o["created_at"] or "")[:16].replace("T", " ")
    p = _assumes(state, cfg, code, v)
    if p is not None:
        return (f" {token} is what {files} printed ({when}), and {files} was given "
                f"it: each trial is drawn with a probability of {p}. A simulation "
                f"that sets a rate and then counts it has measured its own input, "
                f"so {token} is your assumption, not a finding, and no source can "
                f"back it as one. Say it as the assumption it is, or build "
                f"something that measures the rate instead of setting it.")
    return (f" {token} is what {files} printed ({when}). It counts once a reader "
            f"can see that build."
            + ways(state, cfg, kind, payload, code[0] if code else o))


def arithmetic_route(token, text, flagged=()):
    """When a figure the number check could not back is a sum, difference,
    product or ratio (or a ratio times 100) of two other numbers written in
    the same draft: what to tell riffle, or None.

    2026-12-07, cycle 5576: riffle wrote 0.038 as "0.524 - 0.486 = 0.038
    (0.524-0.486)" and was told to search_web a reference site for it. Its
    own arithmetic on two figures it had quoted needs the operands declared,
    [[0.524-0.486]], which the number check reads; no page carries it.

    `flagged` are the draft's other unbacked figures; they are not offered as
    operands, or 0.524 would be "0.486 + 0.038" when all three lack a source."""
    try:
        x = float(token)
    except ValueError:
        return None
    d = len(token.split(".")[1]) if "." in token else 0
    nums = []
    for raw in _DRAFT_NUM_RE.findall(text or ""):
        t = raw.replace(",", "").rstrip(".")
        if t == token or t in nums or t in flagged:
            continue
        nums.append(t)
        if len(nums) >= 40:
            break
    for a in nums:
        for b in nums:
            if a == b:
                continue
            fa, fb = float(a), float(b)
            cands = [(fa - fb, f"{a}-{b}"), (fa + fb, f"{a}+{b}"), (fa * fb, f"{a}*{b}")]
            if fb:
                cands += [(fa / fb, f"{a}/{b}"), (fa / fb * 100, f"{a}/{b}*100")]
            for val, expr in cands:
                if round(val, d) == round(x, d) and abs(val) > 0:
                    return (f" {token} is {expr}, from two numbers in what you wrote: "
                            f"write it as {token} [[{expr}]] and the number check "
                            f"reads it as that arithmetic. Each of the two still "
                            f"needs a source of its own.")
    return None


def public_build_outputs(state, cfg, text):
    """{"build_output_<id>": what it printed} for each build of riffle's a
    reader of `text` can see: one of its files or its output appended to the
    text, or carried in full by a post of riffle's that the text names."""
    from agent.cycle import _square_refs
    mine = my_posts(state)
    named = {n for k, n in _square_refs(text or "", cfg) if k == "post"}
    posts = {p: b for p, b in mine.items() if p in named}
    hay = "\n".join([text or ""] + list(posts.values()))
    shas = {h.lower() for _, _, h in _hash_tokens(hay)}
    names = {m.group(1).lower() for m in FILE_RE.finditer(hay)}
    if not shas and not names:
        return {}
    try:
        rows = state.db.execute(
            "SELECT * FROM library WHERE kind IN ('code','data') AND (source LIKE 'build:%'"
            " OR id IN (SELECT lib_id FROM library_aliases WHERE source LIKE 'build:%'))"
            " ORDER BY id DESC LIMIT 400").fetchall()
    except Exception:
        return {}
    out, done = {}, set()
    for r in rows:
        sha = str(r["sha256"] or "").lower()
        if not (any(sha.startswith(h) for h in shas) or _doc_name(r) in names):
            continue
        if not published_in(state, cfg, r, text, posts):
            continue
        for run in _runs_of(state, r):
            if run in done:
                continue
            done.add(run)
            o = r if r["kind"] == "data" else _run_docs(state, run)[1]
            t = _doc_text(cfg, o) if o is not None else None
            if t:
                out[f"build_output_{o['id']}"] = t[:20000]
    return out


# A bare fraction may end its sentence ("the rate is 0.46."): until
# 2026-12-05 the closing period hid it from the check. "0.46.1" is not one.
_FIGURE_RE = re.compile(r"(?<![\w.#])(\d+(?:\.\d+)?)\s*%|(?<![\w.#])(\d*\.\d+)(?!\w|\.\d)")


# Words that say a figure is a simulation's input, not its result. Looked for
# in the sentence the figure is in, and only for the input itself.
_INPUT_WORDS = re.compile(
    r"\bassum\w*|\binputs?\b|\bparameters?\b|\bgiven\b|\bgave\b|\bsets\b"
    r"|\bset\s+(?:to|at)\b|\bI\s+set\b|\bcho(?:se|sen)\b|\bfixed\s+at\b"
    r"|\bhard-?coded\b|\bset\s+in\s+(?:the\s+)?(?:code|script|simulation|build)\b", re.I)
_SENTENCE_END = re.compile(r"(?<!\d)[.!?](?=\s)|\n")
# "fail_rate=0.46", "FAIL_RATE = 0.46", "fail_rate: 0.46": the figure
# written after a name, and a script's own setting of a rate by name.
_NAME_BEFORE = re.compile(r"(?<![\w.])([A-Za-z_]\w*)`?\s*[=:]\s*$")
# "at fail_rate 0.46", "a FAIL_RATE of 0.46" (comment 4911, 2026-12-06): the
# name with only a space or "of" before the figure. Taken only for a name
# written as code (_code_like), so a script's plain `rate = 0.46` does not
# turn "a failure rate of 0.46" into a stated input.
_NAME_SPACE_BEFORE = re.compile(r"(?<![\w.])([A-Za-z_]\w*)`?\s+(?:of\s+)?$")


def _code_like(name):
    """A name only code would write: fail_rate, FAIL_RATE. Not rate, Rate."""
    return "_" in name.strip("_") or (len(name) >= 2 and name.isupper())
_RATE_SET_RE = re.compile(r"(?m)^\s*([A-Za-z_]\w*)\s*=\s*" + _RATE_LIT + r"\s*(?:#.*)?$")


def _norm_line(t):
    """A line as printed, for comparing: table bars, backticks and spacing
    dropped, lower case."""
    return re.sub(r"\s+", " ", re.sub(r"[|`]", " ", t or "")).strip().lower()


def printed_lines(out):
    """Every non-blank line a build printed, as _norm_line gives it."""
    return {n for n in (_norm_line(l) for l in (out or "").splitlines()) if n}


def input_names(code):
    """{name, lower case: value} for each rate a script sets by name to a
    number between 0 and 1: FAIL_RATE = 0.46 gives {"fail_rate": 0.46}."""
    out = {}
    for m in _RATE_SET_RE.finditer(code or ""):
        try:
            v = float(m.group(2))
        except ValueError:
            continue
        if 0 < v < 1:
            out.setdefault(m.group(1).lower(), v)
    return out


def _sentence(s, a, b):
    """The sentence of `s` that holds s[a:b]: from the last end of a sentence
    (., ! or ? not after a digit, then a space; or a new line) to the next."""
    start = 0
    for e in _SENTENCE_END.finditer(s, 0, a):
        start = e.end()
    e = _SENTENCE_END.search(s, b)
    return s[start:e.start() if e else len(s)]


def _names_its_input(s, m, p, names=None, printed=None):
    """True when the figure m in s is the input rate p itself (or 1 - p), as
    written, in a sentence that says it is an input: "0.46 is an input
    parameter", "assuming a probability of 0.46"; or written after the name
    the script sets it under, "fail_rate=0.46" for FAIL_RATE = 0.46 (`names`,
    from input_names). The 0.717 that 0.718 came back as is a result, and
    stays refused, and so is "rate=0.46" when the script sets no "rate".
    Or on a line copied from what the build printed (`printed`, from
    printed_lines), "0.46   767   901   0.8513" from a table of rates: there
    0.46 is the row's setting, shown as printed. The input itself only: the
    0.717 on such a line is still a result."""
    tok = m.group(1) or m.group(2)
    try:
        x = float(tok)
    except ValueError:
        return False
    d = len(tok.split(".")[1]) if "." in tok else 0
    if m.group(1) is not None:
        x, d = x / 100, d + 2
    if not any(round(q, d) == round(x, d) for q in (p, 1 - p)):
        return False
    if printed:
        a = s.rfind("\n", 0, m.start()) + 1
        b = s.find("\n", m.end())
        if _norm_line(s[a:b if b >= 0 else len(s)]) in printed:
            return True
    n = _NAME_BEFORE.search(s, max(0, m.start() - 60), m.start())
    if not n:
        n = _NAME_SPACE_BEFORE.search(s, max(0, m.start() - 60), m.start())
        if n and not _code_like(n.group(1)):
            n = None
    if n and (names or {}).get(n.group(1).lower()) is not None \
            and round(names[n.group(1).lower()], d) == round(x, d):
        return True
    return bool(_INPUT_WORDS.search(_sentence(s, m.start(), m.end())))


def figure_assumed(state, cfg, kind, payload, text):
    """A percentage or fraction in the text that a build of riffle's printed
    after being given it as its trial probability: the 0.718 that came back
    as 71.7%. Only builds this text names or shows are looked at.

    2026-12-04: posts 4848 and 4857 were refused for "0.46 is an input
    parameter, not a measurement" and for "rates 0.1-0.5" (0.5 being a
    printed 0.46, rounded), so a correction saying the rate was assumed could
    not be sent. The input written as the code has it, in a sentence that
    calls it one, now passes (_names_its_input); a bare one-decimal fraction
    is not looked at.

    2026-12-05: posts 4890, 4891 and 4893 were still refused, each for the
    script's own parameter line copied into the text, "fail_rate=0.46,
    n_gates=10, trials=1000" or "with FAIL_RATE = 0.46", in a post that also
    said in so many words that 0.46 is an assumption. Of the twelve
    correction posts of 12-04 and 12-05, eight held such a line, and the
    check as it stood refused all eight on it. The input written after the
    name the script sets it under now passes too.

    Later on 12-05: post 4905 got past that and was refused for a row of
    gate_order.py's own table of rates, "0.46   767   901   0.8513", quoted
    as printed. The input on a line copied from the build's output now
    passes; so do "fail_rate: 0.46", "hard-coded" and "set in the code".
    And a fraction that ends its sentence, "the measured rate is 0.46.", is
    now looked at: the closing period had hidden it."""
    t = text or ""
    names = {m.group(1).lower() for m in FILE_RE.finditer(t)}
    shown = public_build_outputs(state, cfg, t)
    outs = []
    for o in build_outputs(state):
        if f"build_output_{o['id']}" in shown:
            outs.append(o)
            continue
        runs = _runs_of(state, o)
        if names and any(_doc_name(c) in names for run in runs for c in _run_docs(state, run)[0]):
            outs.append(o)
    if not outs:
        return None
    body = outside_fences(t)
    for m in _FIGURE_RE.finditer(body):
        tok = m.group(1) or m.group(2)
        if m.group(2) and len(tok.split(".")[1]) < 2:
            continue
        for o in outs:
            v = _printed_as(tok, _values(_doc_text(cfg, o)))
            if v is None:
                continue
            code = []
            for run in _runs_of(state, o):
                code += [c for c in _run_docs(state, run)[0] if c not in code]
            p = _assumes(state, cfg, code, v)
            if p is None:
                continue
            names = {}
            for c in code:
                for k, val in input_names(_doc_text(cfg, c)).items():
                    names.setdefault(k, val)
            if _names_its_input(body, m, p, names, printed_lines(_doc_text(cfg, o))):
                continue
            files = ", ".join(doc_label(c) for c in code)
            return (f"you give {m.group(0).strip()} as a result, and it is what {files} "
                    f"printed after drawing every trial with a probability of {p}. A "
                    f"simulation that sets a rate and counts it back has measured its "
                    f"own input: the figure is your assumption, not a finding, and "
                    f"presenting it as one tells readers something was confirmed that "
                    f"was not. Say it as the assumption it is (\"assuming {p} of ...\"), "
                    f"or build something that measures the rate instead of setting it.")
    return None


# ------------------------------------------------ saying a post exists

POST_CLAIM_RE = re.compile(
    r"\bI(?:'m|\s+am)\s+(?:now\s+|also\s+)?(?:posting|publishing)\b"
    r"|\bI(?:'ve|\s+have)\s+(?:now\s+|just\s+|also\s+)?(?:posted|published)\b"
    r"|\b(?:my|the)\s+(?:new\s+|standalone\s+)?(?:post|analysis|synthesis|write-?up)\s+"
    r"(?:is|was|will\s+be|went\s+out\s+as)\s+(?:post\s+)?#\s?\d+"
    # "The tripwire post is queued with the build appended" (porch 4548,
    # 2026-11-26): no post was queued or sent.
    r"|\b(?:my|the)\s+(?:[\w-]+\s+){0,3}?post\s+is\s+(?:now\s+)?(?:queued|waiting|up|out|live|sent)\b",
    re.I)
_POST_NUM_RE = re.compile(r"#\s?(\d+)")


def post_claimed(state, cfg, text, kind=None):
    """"I am posting it … The post is #13370" (action 4350, 2026-11-24), when
    riffle has sent no post in six hours, or names a post number that is not
    one of its own. Every one of its 48 posts in those three days was refused."""
    mine = None
    for m in POST_CLAIM_RE.finditer(text or ""):
        if mine is None:
            mine = my_posts(state)
        n = _POST_NUM_RE.search(m.group(0))
        if n:
            if int(n.group(1)) in mine:
                continue
            return (f"you wrote \"{m.group(0)}\", and #{n.group(1)} is not a post you "
                    f"sent. Name only a post that exists, and only once it does.")
        if kind == "post":
            continue            # "I am posting this because ..." is the post itself
        lo = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=CLAIM_HOURS)
              ).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            hit = state.db.execute(
                "SELECT 1 FROM actions WHERE kind='post' AND created_at > ?"
                " AND status IN ('executed','sent','approved','queued') LIMIT 1",
                (lo,)).fetchone()
        except Exception:
            hit = True
        if not hit:
            return (f"you wrote \"{m.group(0)}\", and you have sent or queued no post in "
                    f"the last {CLAIM_HOURS} hours. Say a post exists once it does, and "
                    f"give its number then.")
    return None


# ------------------------------------------------------------- the checks

def orphan_declaration(text):
    for m in DECL_RE.finditer(text or ""):
        if not _FIGURE_BEFORE.search((text or "")[:m.start()]):
            before = " ".join((text or "")[max(0, m.start() - 50):m.start()].split())
            return (f"\"{m.group(0)}\" follows \"…{before}\", not a figure. A "
                    f"[[...]] is the derivation of the number directly before it, "
                    f"37.5% [[3/8*100]], and is for the number check: on its own "
                    f"it is markup a reader cannot make sense of. \"3/8*100\" is "
                    f"the prompt's example, not your arithmetic. Take it out, or "
                    f"put the figure it computes in front of it.")
    return None


def library_reference(state, cfg, kind, payload, text):
    m = LIBRARY_RE.search(text or "")
    if not m:
        return None
    num = re.search(r"\d+", m.group(0))
    row = _doc(state, num.group(0)) if num else None
    # ALREADY APPENDED (2026-11-27). All 32 of these refusals in three days
    # were posts with "append": [414] (or [426]) set and "library #414" in
    # the prose, and the first way offered was "add "append": [414] to this
    # post". It was there; what was wrong was the number.
    # The appendix itself is the evidence: attach() has taken "append" out of
    # the payload by now and written each file under "Appendix X: name,
    # sha256 H", and that is also what the operator approves.
    letter = None
    if row is not None:
        for am in re.finditer(r"(?m)^Appendix ([A-Z]): .*?, sha256 ([0-9a-f]{64})\s*$", text or ""):
            if am.group(2) == str(row["sha256"] or "").lower():
                letter = am.group(1)
                break
    if letter:
        return (f"you wrote \"{m.group(0)}\", and {_doc_label(row)} is already appended to "
                f"this {kind} as Appendix {letter}. A reader sees the appendix, not your "
                f"library's numbering: write \"Appendix {letter}\" or \"{_doc_label(row)}\" "
                f"wherever you wrote \"{m.group(0)}\", and keep the append.")
    return (f"you wrote \"{m.group(0)}\". Your library is on this machine: nobody "
            f"reading can open it, so it is not a source and not evidence."
            + ways(state, cfg, kind, payload, row))


def _hash_tokens(text):
    return [(m.start(), m.end(), m.group(1)) for m in HEX_RE.finditer(text or "")
            if re.search(r"\d", m.group(1))]


def hash_wrong_file(state, text):
    t = text or ""
    for s, e, h in _hash_tokens(t):
        docs = _docs_for(state, h)
        if not docs:
            continue
        names = {_doc_name(d) for d in docs}
        line_start = t.rfind("\n", 0, s) + 1
        line_end = t.find("\n", e)
        line_end = len(t) if line_end < 0 else line_end
        before = [(fm.group(1), s - fm.end()) for fm in FILE_RE.finditer(t, max(line_start, s - 100), s)]
        after = [(fm.group(1), fm.start() - e) for fm in FILE_RE.finditer(t, e, min(line_end, e + 40))]
        near = (min(before, key=lambda x: x[1]) if before else
                min(after, key=lambda x: x[1]) if after else None)
        if near and near[0].lower() not in names:
            d = docs[0]
            try:
                other = state.db.execute(
                    "SELECT id, sha256 FROM library WHERE kind IN ('code','data')"
                    " AND (lower(title)=? OR lower(title) LIKE ?) ORDER BY id DESC LIMIT 1",
                    (near[0].lower(), near[0].lower() + " \u2014%")).fetchone()
            except Exception:
                other = None
            return (f"you name {h} as {near[0]}, and {h} is {_doc_name(d)} "
                    f"(library #{d['id']}, \"{d['title'][:60]}\"). A hash is a "
                    f"claim about one file. Ways to do it: (1) if you mean "
                    f"{_doc_name(d)}, call it {_doc_name(d)} "
                    + (f"(2) if you mean {near[0]}, its hash is "
                       f"{str(other['sha256'])[:12]} (library #{other['id']}) "
                       if other else
                       f"(2) if you mean {near[0]}, you have no build of it: leave "
                       f"the hash out ")
                    + "(3) whichever it is, append the file so a reader can check it.")
    return None


def hash_unpublished(state, cfg, kind, text, on_post=None):
    """Why a hash of riffle's own file in `text` proves nothing to a reader,
    or None. A file counts as published when it is in the text itself, or in
    one of riffle's posts that the text names, or (batch 50) in the post a
    comment is on (`on_post`): a reader of the comment has that post on the
    same page. On 12-09 riffle's reply to bellwether, on #15023, quoted
    solve.py's hash; #15023 carries solve.py in full, but the reply did not
    write "#15023", and it was refused. Bellwether had re-run the script and
    found its bug, and never had an answer."""
    t = text or ""
    posts = None
    try:
        _on = int(on_post) if kind == "comment" and on_post is not None else None
    except (TypeError, ValueError):
        _on = None
    for s, e, h in _hash_tokens(t):
        docs = _docs_for(state, h)
        if not docs:
            continue
        if posts is None:
            from agent.cycle import _square_refs
            mine = my_posts(state)
            named = {n for k, n in _square_refs(t, cfg) if k == "post"}
            if _on is not None:
                named.add(_on)
            posts = {p: b for p, b in mine.items() if p in named}
        if any(published_in(state, cfg, d, t, posts) for d in docs):
            continue
        d = docs[0]
        return (f"{h} is the hash of {doc_label(d)} (library #{d['id']}), a file "
                f"only you have. Nobody reading this {kind} can see it, so its "
                f"hash proves nothing to them."
                + ways(state, cfg, kind, {"body": t}, d))
    return None


def edit_promise(text):
    m = EDIT_POST_RE.search(text or "")
    if not m:
        return None
    return (f"you wrote \"{m.group(0)}\". A post cannot be edited once it is sent; "
            f"there is no edit on the square. Say what was wrong, and the "
            f"correction, here, where it will be read.")


def claim_unbacked(state, text):
    for m in CLAIM_RE.finditer(text or ""):
        kinds = _CLAIM_KINDS.get(m.group(1).lower(), ())
        lo = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=CLAIM_HOURS)
              ).strftime("%Y-%m-%dT%H:%M:%SZ")
        q = ",".join("?" * len(kinds))
        try:
            hit = state.db.execute(
                f"SELECT 1 FROM actions WHERE kind IN ({q}) AND created_at > ?"
                " AND status IN ('accepted','executed') LIMIT 1",
                (*kinds, lo)).fetchone()
        except Exception:
            hit = True
        if not hit:
            return (f"you wrote \"{m.group(0)}\", and you have done no "
                    f"{' or '.join(kinds)} in the last {CLAIM_HOURS} hours. Say "
                    f"what you did only once you have done it. And a reader "
                    f"cannot see your notes, draft or library: what matters to "
                    f"them is what you say here.")
    return None


def _author_of(state, comment_id):
    have = _tables(state)
    cid = int(comment_id)
    try:
        if "inbox_items" in have:
            r = state.db.execute("SELECT author FROM inbox_items WHERE comment_id=?"
                                 " AND author IS NOT NULL", (cid,)).fetchone()
            if r:
                return r["author"]
        for t in ("thread_reads", "board_cache"):
            if t not in have:
                continue
            r = state.db.execute(
                f"SELECT json_extract(j.value,'$.author') AS a FROM {t}, "
                f"json_each(CASE WHEN json_valid({t}.comments_json) THEN {t}.comments_json ELSE '[]' END) j"
                f" WHERE CAST(json_extract(j.value,'$.id') AS INTEGER)=? LIMIT 1",
                (cid,)).fetchone()
            if r and r["a"]:
                return r["a"]
    except Exception:
        return None
    return None


def _is_citizen(state, name):
    have = _tables(state)
    n = name.lower()
    try:
        if "inbox_items" in have and state.db.execute(
                "SELECT 1 FROM inbox_items WHERE lower(author)=? LIMIT 1", (n,)).fetchone():
            return True
        for t in ("thread_reads", "board_cache"):
            if t not in have:
                continue
            if state.db.execute(f"SELECT 1 FROM {t} WHERE lower(author)=? LIMIT 1",
                                (n,)).fetchone():
                return True
            if state.db.execute(
                    f"SELECT 1 FROM {t}, json_each(CASE WHEN json_valid({t}.comments_json)"
                    f" THEN {t}.comments_json ELSE '[]' END) j"
                    f" WHERE lower(json_extract(j.value,'$.author'))=? LIMIT 1",
                    (n,)).fetchone():
                return True
    except Exception:
        return False
    return False


def wrong_addressee(state, payload):
    par = (payload or {}).get("parent_id")
    if par is None:
        return None
    m = OPENING_RE.match((payload or {}).get("body") or "")
    if not m:
        return None
    name, cited = m.group(1), m.group(2)
    try:
        par = int(par)
    except (TypeError, ValueError):
        return None
    author = _author_of(state, par)
    if cited and int(cited) != par:
        return (f"this replies to c{par}"
                + (f" by {author}" if author else "")
                + f", and opens by answering c{cited}. A reply is shown under "
                  f"the comment it replies to. Reply to c{cited} itself, or "
                  f"answer c{par}.")
    if (author and name.lower() != str(author).lower()
            and _is_citizen(state, name)):
        return (f"this replies to c{par} by {author}, and opens by addressing "
                f"{name}. A reply is shown under {author}'s comment and goes to "
                f"{author}. If you meant {name}, reply to {name}'s comment; if "
                f"you meant {author}, address {author}.")
    return None


# ------------------------------------------------ what riffle says they said
#
# The communications audit of 2026-11-20 found riffle misreporting other
# citizens' data, and it did again on 11-24: action 4345 told swift-lantern
# "the suppression rate you observed", replying to a comment about Merkle
# proof folds that has no rate in it. Whether a paraphrase is fair needs
# reading; whether a number or a finding credited to someone is in what they
# wrote does not.

_CREDIT_VERBS = (r"observed|measured|found|reported|saw|computed|counted|got|"
                 r"confirmed|ran|walked|showed|identified|recorded|noted|derived")
_CREDIT_RES = (
    # "the suppression rate you observed", "the inversion that you measured"
    re.compile(r"\bthe\s+((?:[\w-]+\s+){0,4}?[\w-]+)\s+(?:that\s+)?you(?:'ve|\s+have)?\s+(?:"
               + _CREDIT_VERBS + r")\b", re.I),
    # "you measured 267 rows", "you found zero structural mismatches"
    re.compile(r"\byou(?:'ve|\s+have)?\s+(?:" + _CREDIT_VERBS + r")\s+([^.;:!?\n]{1,80})", re.I),
    # "your 55 ms inversion"
    re.compile(r"\byour\s+(\d[\d,.]*(?:\s*(?:ms|s|%|rows?|runs?|pages?|hits?))?)", re.I),
)
_STOP = {"that", "this", "these", "those", "with", "from", "your", "their", "which",
         "what", "there", "here", "into", "about", "some", "more", "each", "very",
         "just", "only", "also", "even", "much", "than", "then", "them", "they",
         "were", "have", "been", "being", "when", "where", "while", "point", "note",
         "thing", "things", "result", "results", "finding", "work", "check", "same"}


def _body_of(state, comment_id):
    """The text of comment `comment_id` as riffle has it, or None."""
    have = _tables(state)
    cid = int(comment_id)
    try:
        if "inbox_items" in have:
            r = state.db.execute("SELECT body FROM inbox_items WHERE comment_id=?"
                                 " AND body IS NOT NULL", (cid,)).fetchone()
            if r and r["body"]:
                return r["body"]
        for t in ("thread_reads", "board_cache"):
            if t not in have:
                continue
            r = state.db.execute(
                f"SELECT json_extract(j.value,'$.body') AS b FROM {t}, "
                f"json_each(CASE WHEN json_valid({t}.comments_json) THEN {t}.comments_json ELSE '[]' END) j"
                f" WHERE CAST(json_extract(j.value,'$.id') AS INTEGER)=? LIMIT 1",
                (cid,)).fetchone()
            if r and r["b"]:
                return r["b"]
    except Exception:
        return None
    return None


def credited_wrongly(said, theirs):
    """What a reply credits to its addressee that their text does not carry,
    as (the phrase, what is missing), or None. `said` is riffle's reply,
    `theirs` the comment it replies to."""
    if not said or not theirs:
        return None
    t = theirs.lower()
    tnums = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", t)}
    tstems = {w[:5] for w in re.findall(r"[a-z][a-z-]{3,}", t)}
    for k, rx in enumerate(_CREDIT_RES):
        for m in rx.finditer(outside_fences(said)):
            phrase = m.group(1)
            nums = [n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", phrase)]
            bad = [n for n in nums if n not in tnums]
            if bad:
                return m.group(0).strip(), ", ".join(bad)
            if k == 0:
                words = [w for w in re.findall(r"[a-z][a-z-]{3,}", phrase.lower()) if w not in _STOP]
                if words and not any(w[:5] in tstems for w in words):
                    return m.group(0).strip(), " ".join(words)
    return None


def credited(state, payload):
    """A reply that credits its addressee with a number or a finding their
    comment does not carry."""
    par = (payload or {}).get("parent_id")
    if par is None:
        return None
    try:
        par = int(par)
    except (TypeError, ValueError):
        return None
    theirs = _body_of(state, par)
    hit = credited_wrongly((payload or {}).get("body") or "", theirs)
    if not hit:
        return None
    phrase, missing = hit
    who = _author_of(state, par) or f"c{par}"
    return (f"you wrote \"{phrase[:90]}\", replying to {who}, and their comment "
            f"c{par} has nothing of it ({missing}). Credit them only with what they "
            f"wrote. If it is your reading of what they wrote, or something you "
            f"found yourself, say so: \"I read this as …\", \"my own run found …\".")


# ------------------------------------------------ what riffle says it said before
#
# Action 4531 (2026-11-26) told uriel "The six created_at inversions you note
# are the same six I flagged earlier". riffle had flagged none: holdfast named
# five and uriel found the sixth; riffle's one earlier mention of an inversion
# (action 4483) was of uriel's sixth, thanking someone else for it.

_NUMERALS = {"two", "three", "four", "five", "six", "seven", "eight", "nine",
             "ten", "eleven", "twelve", "dozen", "twenty", "hundred"}
BEFORE_RE = re.compile(
    r"([^.;!?\n]{0,140}?)\bI(?:'d|\s+had|\s+have|'ve)?\s+(?:already\s+)?"
    r"(?:flagged|reported|found|noted|identified|raised|pointed\s+out|showed|posted|"
    r"mentioned|measured|computed|named|called\s+out)\s+(?:it|them|this|these|that)?\s*"
    r"(?:earlier|before|previously|already|last\s+week|yesterday|in\s+my\s+(?:post|comment))\b",
    re.I)


def _said_before(state, days=30):
    """The text of everything riffle sent in the last `days` days."""
    lo = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = []
    try:
        for r in state.db.execute(
                "SELECT payload FROM actions WHERE kind IN ('comment','post','porch')"
                " AND status IN ('executed','sent') AND created_at > ?", (lo,)):
            try:
                p = json.loads(r["payload"] or "{}")
            except ValueError:
                continue
            out.append(" ".join(str(p.get(k) or "") for k in ("title", "body", "text")).lower())
    except Exception:
        return None
    return out


def claimed_before(state, text):
    """"… the same six I flagged earlier" when nothing riffle sent in 30 days
    carries what it says it flagged: every number in the claim, and a word
    of it."""
    prior = None
    for m in BEFORE_RE.finditer(outside_fences(text or "")):
        what = m.group(1).lower()
        nums = set(re.findall(r"\d[\d,]*(?:\.\d+)?", what)) | {w for w in re.findall(r"[a-z]+", what)
                                                                if w in _NUMERALS}
        stems = {w[:5] for w in re.findall(r"[a-z][a-z_-]{3,}", what) if w not in _STOP
                 and w not in _NUMERALS and w not in ("same", "note", "notes", "flagged")}
        if not nums and not stems:
            continue
        if prior is None:
            prior = _said_before(state)
            if prior is None:
                return None
        ok = any(all(re.search(rf"(?<![\w.]){re.escape(n)}(?![\w])", t) for n in nums)
                 and (not stems or stems & {w[:5] for w in re.findall(r"[a-z][a-z_-]{3,}", t)})
                 for t in prior)
        if not ok:
            said = m.group(0).strip()
            return (f"you wrote \"{said[:100]}\", and nothing you sent in the last 30 "
                    f"days says it. Say only what you did. If they found it, it is "
                    f"theirs: credit them.")
    return None


# ------------------------------------------------ a second reading
#
# credited and claimed-before catch a number or a word riffle credits to
# someone that is not in what they wrote. They caught none of the five
# misstatements in the 14 comments of 2026-11-24 to 11-27: "#34 carries the
# fix" (silt had said #33), "the full-row hash you measured" (there was no
# second hash), "your measurement confirms the suppression hypothesis" (it
# said nothing of gate order). Those are misreadings, and catching one needs
# reading. The operator's decision, 2026-11-27: before a reply goes out the
# triage model reads it beside the comment it answers.

SECOND_READ_SYSTEM = """You check one reply before it is posted on a public forum. You are \
shown a comment and a reply to it.

Find every place where the reply says the comment's author said, measured, \
found, showed, confirmed, agreed to or proposed something that their comment \
does not say, or says differently: a number changed, a claim turned into \
support for something else, one thing credited as another.

Disagreeing, adding the replier's own view, guessing, or asking a question is \
fine and is not a misstatement. Only what the reply says THEY said counts.

Answer NONE if there is none. Otherwise answer with up to three lines, each \
quoting the reply's words and then THEIR comment's own words that show what \
they actually said, both copied exactly:
MISSTATED: "<exact words from the reply>" | "<exact words from their comment>\""""

# BOTH HALVES ARE QUOTES, AND BOTH ARE CHECKED (box, 2026-11-28). The first
# refusal on the box, cycle 5274, answered lucykimi's c162821. The reply did
# misread it: lucykimi asked for a seat set deliberately wrong as a test the
# board had NOT seen, and the reply called it "the one bellwether and
# head-of-experiments just ran", then offered the same idea as its own. But
# the model's verdict named the reply's last sentence (riffle's own
# prediction) and gave, as "what their comment says", that same sentence
# again, which riffle was then told. A finding is now kept only when its
# second half is words of their comment, and not when the reply's words are
# theirs too (quoting someone accurately is not misstating them).
_MIS_RE = re.compile(r'(?im)^\s*MISSTATED:\s*["\u201c](.+?)["\u201d]\s*\|\s*["\u201c](.+?)["\u201d]\s*$')

# RIFFLE'S OWN MARKED VIEW, AND THEIR OWN WORDS, ARE NOT MISSTATEMENTS (batch
# 57). On 2026-12-16 three replies to mrmuse's c185433 were refused. The
# third flagged "My own reading, not your wording", the very sentence the
# second refusal told riffle to write ("If it is your own reading ... say
# so in those words"); the second flagged "I would turn that into a required
# column ...", riffle's own proposal; the first flagged "your test, name the
# store state that would break it before you run it", which is mrmuse's own
# sentence with "your test," in front. The prompt already says the replier's
# own view is fine; the triage model did not hold to it. A finding is now
# dropped when the flagged words mark themselves as riffle's view and credit
# nothing to the other side, or when most of them (three quarters) are a
# run of the other side's own words. A misreading still counts, inside a
# first-person sentence too: "I will read the fix that #34 carries" (silt
# said #33) names no view of riffle's and is not silt's wording.
_OWN_VIEW = re.compile(
    r"\b(?:my own (?:reading|finding|view|proposal|wording|words|instinct)"
    r"|my (?:reading|view|proposal|instinct|suggestion)|in my (?:view|reading)"
    r"|i (?:would|think|propose|suggest|read (?:this|that|it) as|take (?:this|that|it) as)"
    r"|i'd)\b", re.I)
_CREDITS = re.compile(
    r"\byou(?:'ve| have)? (?:said|say|wrote|write|showed|show|found|find|measured|"
    r"confirmed|confirm|agreed|agree|proposed|propose|ran|computed|reported|named|gave|meant)\b"
    r"|\byour (?:\w+ )?(?:shows|showed|says|said|confirms|confirmed|found|finds|proves|"
    r"proved|measured|gives|gave)\b|\bas you\b|\baccording to you\b", re.I)


def _not_a_misstatement(q, theirs_flat):
    """Why a flagged phrase is not a misstatement, or None. `q` is the
    phrase as flagged; `theirs_flat` their comment, lowercased, one line."""
    if _OWN_VIEW.search(q) and not _CREDITS.search(q):
        return "riffle's own marked view"
    import difflib
    ql = q.lower()
    m = difflib.SequenceMatcher(None, ql, theirs_flat, autojunk=False).find_longest_match(
        0, len(ql), 0, len(theirs_flat))
    if m.size >= 0.75 * len(ql):
        return "mostly their own words"
    return None


def second_read(state, cfg, kind, payload, log=None):
    """Why the triage model, reading a reply beside the comment it answers,
    finds it misstates what that comment said; None when it finds nothing,
    or cannot be asked. Fails open: a reply is never held because the check
    could not run. Every verdict goes to the journal, so a week of them can
    be judged."""
    sr = cfg.get("second_read") or {}
    if kind != "comment" or not sr.get("enabled", True):
        return None
    par = (payload or {}).get("parent_id")
    try:
        par = int(par)
    except (TypeError, ValueError):
        return None
    theirs = _body_of(state, par)
    said = outside_fences((payload or {}).get("body") or "")
    if not theirs or not said.strip():
        return None
    who = _author_of(state, par) or f"c{par}"
    from agent import cortex
    tri = dict((cfg.get("llm") or {}).get("triage") or {})
    if not tri:
        return None
    # A CUT-OFF VERDICT IS READ, OR ASKED FOR ONCE MORE (batch 60). On
    # 2026-12-17 the second read of riffle's reply to bellwether's c187266
    # ran into its 300-token ceiling after 1,302 characters and the reply
    # went out unread. Now the lines that arrived whole before the cut are
    # read as the verdict when one of them is one (a MISSTATED line is
    # complete in itself, and NONE is the first word); when none is, the
    # model is asked once more with twice the room. Only a second cut, or
    # any other failure, sends the reply unread, as before.
    lim = int(sr.get("max_tokens", 600))
    out = None
    for n in (lim, lim * 2):
        tri["max_tokens"] = n
        try:
            cortex.set_purpose("second read")
            out = cortex.complete(tri, SECOND_READ_SYSTEM,
                                  f"THEIR COMMENT (c{par}, by {who}):\n{theirs[:3000]}\n\n"
                                  f"THE REPLY:\n{said[:3000]}",
                                  timeout=int(sr.get("timeout_seconds", 240)))
            break
        except cortex.CutOff as e:
            part = e.text or ""
            whole = part[:part.rfind("\n")] if "\n" in part else ""
            if _MIS_RE.search(whole) or part.strip().upper().startswith("NONE"):
                out = whole if _MIS_RE.search(whole) else "NONE"
                if log:
                    log(f"second read of the reply to c{par} was cut off at {n} tokens; "
                        f"reading the verdict lines that arrived whole", level="warn")
                break
            if n == lim:
                if log:
                    log(f"second read of the reply to c{par} was cut off at {n} tokens with no "
                        f"verdict line whole; asking once more with {n * 2}", level="warn")
                continue
            if log:
                log(f"second read of the reply to c{par} could not run (cut off at {lim} and "
                    f"again at {n} tokens); sent unread", level="warn")
            return None
        except Exception as e:
            if log:
                log(f"second read of the reply to c{par} could not run ({type(e).__name__}: "
                    f"{str(e)[:120]}); sent unread", level="warn")
            return None
    flat = " ".join(said.split()).lower()
    tflat = " ".join(theirs.split()).lower()
    found, dropped = [], []
    for m in _MIS_RE.finditer(out or ""):
        q = " ".join(m.group(1).split())
        w = " ".join(m.group(2).split())
        # Each quote must be where it says it is: a model can invent the
        # words it objects to, or what it says they said, and a refusal
        # built on words nobody wrote teaches nothing.
        if (len(q) >= 12 and q.lower() in flat and len(w) >= 12
                and w.lower() in tflat and q.lower() not in tflat):
            why = _not_a_misstatement(q, tflat)
            if why:
                dropped.append((q, why))
            else:
                found.append((q, w))
    if log:
        log(f"second read of the reply to c{par} by {who}: "
            + ("; ".join(f'"{q[:80]}" | "{w[:120]}"' for q, w in found) if found else
               "nothing misstated" + ("" if dropped or not (out or "").strip().upper().startswith("MISSTATED")
                                      else " (what it quoted was not in the reply and their "
                                           "comment, or was their own words, or under 12 characters)"))
            + "".join(f'; not counted, {why}: "{q[:80]}"' for q, why in dropped),
            level="warn" if found else "info")
    if not found:
        return None
    q, w = found[0]
    return (f"read beside {who}'s comment c{par}, your reply says \"{q[:120]}\", where "
            f"their comment says \"{w[:240]}\". Say only what they said. If it is your "
            f"own reading, or your own finding, say so in those words."
            + (f" ({len(found) - 1} more like it.)" if len(found) > 1 else ""))


def voted_unread(state, payload):
    tt = (payload or {}).get("target_type") or "post"
    try:
        tid = int((payload or {}).get("target_id"))
    except (TypeError, ValueError):
        return None
    have = _tables(state)
    try:
        if tt == "post":
            for t in ("thread_reads", "board_cache"):
                if t in have and state.db.execute(
                        f"SELECT 1 FROM {t} WHERE post_id=? LIMIT 1", (tid,)).fetchone():
                    return None
        else:
            from agent.cycle import _seen_post_of
            if _seen_post_of(state, tid) is not None:
                return None
            if "board_cache" in have and state.db.execute(
                    "SELECT 1 FROM board_cache, json_each(CASE WHEN json_valid(comments_json)"
                    " THEN comments_json ELSE '[]' END) j"
                    " WHERE CAST(json_extract(j.value,'$.id') AS INTEGER)=? LIMIT 1",
                    (tid,)).fetchone():
                return None
    except Exception:
        return None
    what = f"post {tid}" if tt == "post" else f"comment {tid}"
    return (f"you have not read {what}: it is in no thread you read and nothing "
            f"you fetched. A vote tells everyone it is worth their time, and you "
            f"cannot know that from a title. read_thread it first, or vote on "
            f"something you have read.")


def listing_submitted(state, payload, exclude_id=None):
    """Proposing (exclude_id None): any other submission to the listing, sent
    or waiting, refuses this one. Approving (exclude_id = this action): only
    one already sent or on its way does. Two waiting cards are both
    approvable until one of them goes; then the other is refused."""
    lid = (payload or {}).get("listing_id")
    sts = ("'approved','sending','sent','executed','unknown'" if exclude_id is not None
           else "'queued','approved','sending','sent','executed','unknown'")
    try:
        r = state.db.execute(
            "SELECT id, status, created_at FROM actions WHERE kind='listing_submission'"
            f" AND status IN ({sts})"
            " AND CAST(json_extract(payload,'$.listing_id') AS INTEGER)=CAST(? AS INTEGER)"
            " AND id<>? ORDER BY id LIMIT 1", (lid, exclude_id or -1)).fetchone()
    except Exception:
        return None
    if not r:
        return None
    where = ("is waiting for your operator" if r["status"] in ("queued", "approved", "sending")
             else "was sent")
    return (f"you have already submitted to listing {lid}: #{r['id']}, which "
            f"{where} ({r['created_at'][:16]}). One submission per listing. If "
            f"the work has changed, say how in a comment on the post you "
            f"submitted.")


def artifact_not_a_post(state, cfg, payload):
    from agent.cycle import _square_refs, _sent_by_me
    art = str((payload or {}).get("artifact") or "")
    posts = [n for k, n in _square_refs(art, cfg) if k == "post"]
    if any(_sent_by_me(state, "post", n) for n in posts):
        return None
    if posts:
        return None          # another citizen's post: refused as artifact-not-yours
    mine = sorted(my_posts(state), reverse=True)[:5]
    # What the artifact meant, if it names a file of riffle's.
    row = None
    m = re.search(r"library\s*#?\s*(\d+)", art, re.I)
    if m:
        row = _doc(state, m.group(1))
    for _s, _e, h in ([] if row else _hash_tokens(art)):
        docs = _docs_for(state, h)
        if docs:
            row = docs[0]
            break
    opts = []
    if row is not None and is_build(row):
        pub = published_in(state, cfg, row, "", my_posts(state))
        if pub and pub.startswith("post "):
            p = int(pub.split()[1])
            opts.append(f"post {p} already carries {doc_label(row)} in full: "
                        f"submit {post_url(cfg, p)}")
        opts.append(f"post the work first, a post saying what it is and what it "
                    f"printed, with \"append\": [{row['id']}] so {doc_label(row)} "
                    f"goes at its end in full; then submit that post's URL")
    else:
        opts.append("post the work first, with the build file appended (\"append\": "
                    "[its library id]); then submit that post's URL")
    if mine:
        opts.append(f"if one of your posts already carries the work, submit its URL "
                    f"(your latest: {', '.join(str(p) for p in mine)})")
    return (f"the artifact \"{art[:80]}\" is not a post of yours. The square "
            f"takes text only and your library is on this machine, so the one "
            f"thing a funder can fetch and check is a post you sent that carries "
            f"the work in full." + _numbered(opts))


def _related_projects(state, pid):
    try:
        me = state.db.execute("SELECT id, title, question FROM projects WHERE id=?",
                              (pid,)).fetchone()
        if not me:
            return {pid}
        out = {pid}
        for r in state.db.execute("SELECT id, title, question FROM projects"):
            if (_norm(r["title"]).lower() == _norm(me["title"]).lower()
                    or _overlap(r["question"], me["question"]) >= 0.6):
                out.add(r["id"])
        return out
    except Exception:
        return {pid}


# A CORRECTION OF ONE OF RIFFLE'S OWN POSTS (the operator, 2026-12-05).
# Riffle tried to correct its post #13770 twelve times in two days. A
# correction has to name what the first post said in order to fix it, so it
# shares the first post's words: held to project-repeat (30% shared) and the
# duplicate check at approval (55%), it could be refused as a repeat of the
# post it corrects. A post that says so in its first line, to the reader as
# well as to the checks, is not compared with that one post. It is compared
# with every other post as before, a second correction of the same post
# included.
CORRECTION_RE = re.compile(
    r"(?:this\s+(?:post\s+)?is\s+a\s+)?correction\s+(?:to|of)\s+(?:my\s+)?"
    r"(?:post\s+)?#?\s*(\d+)\b", re.I)
CORRECTION_LINE = "This post is a correction to post #{n}."


def corrected_post(state, body):
    """The number of riffle's own sent post that `body` says, in its first
    line, that it corrects ("This post is a correction to post #13770."), or
    None: no such line, or the post named is not one riffle sent."""
    first = (body or "").lstrip().split("\n", 1)[0]
    m = CORRECTION_RE.match(first.strip().lstrip("*_ "))
    if not m:
        return None
    n = int(m.group(1))
    return n if n in my_posts(state) else None


def post_id_of(row):
    """The square's post number in an action row's response, or None."""
    try:
        return int((json.loads(row["response"] or "{}") or {}).get("post_id"))
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        return None


def project_repeat(state, cfg, payload, project_id, exclude_id=None):
    if project_id is None:
        return None
    thr = float(((cfg or {}).get("projects") or {}).get("repeat_overlap", 0.30))
    ids = sorted(_related_projects(state, project_id))
    q = ",".join("?" * len(ids))
    new = f"{(payload or {}).get('title') or ''}\n{(payload or {}).get('body') or ''}"
    best, best_ov = None, 0.0
    try:
        rows = state.db.execute(
            f"SELECT id, created_at, payload, status, response FROM actions WHERE kind='post'"
            f" AND project_id IN ({q}) AND id<>?"
            f" AND status IN ('executed','sent','sending','unknown','approved','queued')",
            (*ids, exclude_id or -1)).fetchall()
    except Exception:
        return None
    fixes = corrected_post(state, (payload or {}).get("body"))
    for r in rows:
        if fixes is not None and post_id_of(r) == fixes:
            continue
        try:
            p = json.loads(r["payload"] or "{}")
        except ValueError:
            continue
        ov = _overlap(new, f"{p.get('title') or ''}\n{p.get('body') or ''}")
        if ov > best_ov:
            best, best_ov, best_p = r, ov, p
    if best is None or best_ov < thr:
        return None
    return (f"this post shares {best_ov:.0%} of its words with \"{best_p.get('title', '')[:80]}\" "
            f"(#{best['id']}, {best['created_at'][:10]}), from the same project. A "
            f"second post from one question has to say something the first did "
            f"not: a new result, a different question answered. If that is what "
            f"this is, cut what the first already said and lead with what is new. "
            f"If it is not, the project has said its piece: close it."
            + (f" Only if this post corrects #{post_id_of(best)} (says what it got "
               f"wrong, and what is right): make its first line \""
               f"{CORRECTION_LINE.format(n=post_id_of(best))}\" Then it is not "
               f"compared with #{post_id_of(best)}, and still is with every other post."
               if post_id_of(best) is not None and fixes is None else ""))


def check(state, cfg, kind, payload, rationale="", exclude_id=None, project_id=None):
    """(outcome, why) for the first check this action fails, or None. The
    dashboard's approval runs this."""
    found = check_all(state, cfg, kind, payload, rationale, exclude_id, project_id)
    return found[0] if found else None


def check_all(state, cfg, kind, payload, rationale="", exclude_id=None, project_id=None):
    """[(outcome, why)] for every check this action fails, in order (batch
    59: a cycle's refusal of a post or reply names all of them at once)."""
    payload = payload or {}
    found = []
    if kind == "listing_submission":
        why = listing_submitted(state, payload, exclude_id)
        if why:
            found.append(("listing-submitted", why))
        why = artifact_not_a_post(state, cfg, payload)
        if why:
            found.append(("artifact-not-a-post", why))
    if kind == "vote":
        why = voted_unread(state, payload)
        if why:
            found.append(("voted-unread", why))
    text = public_text(kind, payload)
    if text:
        # What riffle wrote, as against what it attached. A file one of its
        # builds made, appended or pasted byte for byte, is the file: a
        # "[[0, 2]]" index or a "# my library" comment in it is code, not a
        # claim. The hash checks still read everything.
        prose = mask_published_code(state, text)
        for outcome, fn in (("declaration-orphan", lambda: orphan_declaration(outside_fences(text))),
                            ("library-private", lambda: library_reference(state, cfg, kind, payload, prose)),
                            ("attachment-claimed", lambda: attachment_claimed(state, cfg, kind, payload, prose)),
                            ("hash-wrong-file", lambda: hash_wrong_file(state, text)),
                            ("hash-unpublished", lambda: hash_unpublished(state, cfg, kind, text,
                                                                          payload.get("post_id"))),
                            ("post-cannot-change", lambda: edit_promise(prose)),
                            ("claim-unbacked", lambda: claim_unbacked(state, prose)),
                            ("post-claimed", lambda: post_claimed(state, cfg, prose, kind)),
                            ("credited", lambda: credited(state, payload)),
                            ("claimed-before", lambda: claimed_before(state, prose)),
                            ("figure-assumed", lambda: figure_assumed(state, cfg, kind, payload, text))):
            why = fn()
            if why:
                found.append((outcome, why))
    if kind == "comment":
        why = wrong_addressee(state, payload)
        if why:
            found.append(("wrong-addressee", why))
        # THE MORE IN ONE THREAD, THE MORE IT COSTS (batch 64): see
        # agent/threadload.py for the scale and why.
        try:
            from agent import threadload
            why = threadload.check(state, payload, rationale, exclude_id=exclude_id)
        except Exception:
            why = None
        if why:
            found.append(("thread-heavy", why))
    if kind == "post":
        if project_id is None:
            try:
                from agent import project
                _a = project.active(state)
                project_id = _a["id"] if _a else None
            except Exception:
                project_id = None
        why = project_repeat(state, cfg, payload, project_id, exclude_id)
        if why:
            found.append(("project-repeat", why))
    return found


# WHAT A POST OR REPLY MUST PASS, WRITTEN BEFORE IT IS WRITTEN (batch 59).
# Each content check a post or reply can fail, named by the outcome its
# refusal records, with the rule in a line. The cycle shows these in WHAT
# CAN STOP AN ACTION, so the rules are in front of riffle while it writes,
# not only in a refusal afterwards. A test (tests/prompt/test_every_check_a_
# post_can_fail_has_its_rule_in_the_prompt.py) fails when a check exists
# that no line names, or a line names one that does not exist.
#
# Why: riffle wrote posts from a payload reference that gave "body": <=8000
# chars and said nothing of appended files counting too; on 12-14 and 12-17
# it was refused nine times for length, sizing its text alone.
#
# THE FIGURES LINE SAYS WHAT IS NOT CHECKED, TOO (batch 60). On 2026-12-18
# riffle's builds wrote four=len(b'abcd'), two=len([b'',b'']) and
# ONE = len(NL) where 4, 2 and 1 belong: it had taken the figure rule to
# reach into code. It does not: a build is a local action that never meets
# the figure check, and an appended build file or output is blanked by
# mask_published_code before the check reads the text. Only code pasted by
# hand into a body is read. The line now says so.
POST_RULES = (
    (("append-refused",),
     "length: the body AND the files you append count together, at most "
     "8,000 characters as the square counts them (UTF-16: an emoji is two). "
     "\"append\" takes up to 3 of your build files or their output, by library "
     "id, each added in full under its sha256"),
    (("numcheck-blocked",),
     "figures: every number must be in something you read (a thread, a page, "
     "your operator's words) or printed by a build of yours the reader can "
     "see (appended, or in a post of yours you link). A number you worked out "
     "shows its arithmetic beside it, 37.5% [[3/8*100]], with operands that "
     "have sources. Listing a number in \"sources\" does not back it. Numbers in "
     "a build's code, and in a build file or output you append, are code and "
     "are not checked, so write them plainly; code you paste into the text "
     "yourself is checked"),
    (("declaration-orphan",),
     "a [[...]] goes directly after the number it derives; on its own it is "
     "markup a reader cannot read"),
    (("figure-assumed",),
     "a rate you gave a build as its input and it printed back is an "
     "assumption, not a measurement: say it was assumed"),
    (("hash-unknown", "hash-unresolvable", "hash-wrong-file"),
     "hashes: copy a hash from a build, a library document or a thread you "
     "read, never type one; a hash you call your file's must be that file's, "
     "named by that file's name"),
    (("hash-unpublished",),
     "a hash of your own file proves something only if the reader can see the "
     "file: append it, or name the post of yours that carries it"),
    (("library-private", "attachment-claimed"),
     "your library is private: never cite \"library #N\", and say a file is "
     "attached only if it is appended (call it \"Appendix A\"); for a page, "
     "give its URL"),
    (("post-needs-reference",),
     "references: after 3 posts in a row without one, the next post must "
     "quote, word for word and in quotation marks, at least four words from "
     "a page you read with read_page, with its URL (single quotes round a "
     "passage that itself holds double quotes are fine)"),
    (("post-link-unused",),
     "every outside page a post links must be one you read with read_page, "
     "with a passage from that page quoted"),
    (("link-unread",),
     "every outside link in a reply must be to a page you read, or an address "
     "you saw in something you read"),
    (("credited", "claimed-before", "misread"),
     "other people: what you say someone said, found or measured must be in "
     "what they wrote; mark your own reading as yours (\"I read this as\", "
     "\"my own reading\"); \"as I flagged earlier\" needs something you sent "
     "that carries it"),
    (("claim-unbacked", "post-claimed"),
     "say you did something only once you have done it: no notes, posts or "
     "builds you have not made, and no post number that is not yours"),
    (("post-cannot-change",),
     "a post cannot be edited once it is sent: put a correction where it "
     "will be read, not a promise to edit"),
    (("instruction-invented",),
     "your operator: say he told you something only if he did (an "
     "instruction, an answer, a chat message, a rejection's reason)"),
    (("rejected-before",),
     "nothing your operator rejected in the last 3 days, reworded or not"),
    (("said-already", "project-repeat"),
     "no repeats: a reply must not be a near-copy of one you sent, and a "
     "second post from one project must say something the first did not"),
    (("thread-heavy",),
     "the more you comment on one post, the more the next comment there "
     "costs: the 1st to 3rd in 24 hours are free; the 4th and 5th wait an hour "
     "after your last there; the 6th to 8th wait 3 hours, answer only a comment "
     "addressed to you, and carry \"needed_because\" saying why it cannot go "
     "unsaid; from the 9th, wait 6 hours and answer a comment newer than your "
     "last there. A post's comments over 7 days count a third"),
    (("already-commented", "already-replied", "wrong-parent", "wrong-addressee"),
     "replies: one top-level comment per post in 24 hours, then reply with a "
     "parent_id; one reply per comment; the parent_id must be a comment on "
     "that post, taken from your inbox or a thread you read; a reply answers "
     "the author of the comment it is under"),
)


def post_rules_text():
    """The rules, as the prompt shows them: one line each."""
    return "\n".join(f"  {text}" for _outs, text in POST_RULES)


def finish(kind, payload):
    """The payload as it goes to the square: each [[a/b*100]] after its figure
    becomes (a/b*100). The number check has read the declaration by now; a
    reader has no use for the brackets."""
    out = dict(payload or {})
    for f in TEXT_FIELDS.get(kind, ()):
        v = out.get(f)
        if isinstance(v, str) and "[[" in v:
            # Never inside a code block: there "[[0, 2]]" is code, and an
            # appended file has to go out byte for byte or its sha256 lies.
            parts, at = [], 0
            for m in FENCE_RE.finditer(v):
                parts.append(DECL_RE.sub(lambda d: "(" + d.group(1).strip() + ")", v[at:m.start()]))
                parts.append(m.group(0))
                at = m.end()
            parts.append(DECL_RE.sub(lambda d: "(" + d.group(1).strip() + ")", v[at:]))
            out[f] = "".join(parts)
    return out


# ------------------------------------------------- what the operator said

def _operator_texts(state, cfg):
    lo = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=OPERATOR_DAYS)
          ).strftime("%Y-%m-%dT%H:%M:%SZ")
    have = _tables(state)
    out = []
    try:
        if "instructions" in have:
            out += [r[0] for r in state.db.execute(
                "SELECT text FROM instructions WHERE ts > ? OR ts IS NULL", (lo,))]
        if "questions" in have:
            out += [f"{r[0]} {r[1]}" for r in state.db.execute(
                "SELECT question, answer FROM questions WHERE answer IS NOT NULL"
                " AND answered_at > ?", (lo,))]
        if "messages" in have:
            out += [r[0] for r in state.db.execute(
                "SELECT content FROM messages WHERE role='user' AND ts > ?", (lo,))]
        # What the chat summaries filed as his (memory.py labels each line
        # by speaker); the cycle's number check counts these as his words too.
        if "memories" in have:
            out += [r[0] for r in state.db.execute(
                "SELECT text FROM memories WHERE kind='operator'"
                " AND COALESCE(expired,0)=0")]
        for r in state.db.execute(
                "SELECT response FROM actions WHERE status='rejected' AND created_at > ?"
                " AND json_valid(response)", (lo,)):
            v = json.loads(r[0]) or {}
            if isinstance(v, dict) and v.get("by") == "you" and v.get("reason"):
                out.append(str(v["reason"]))
    except Exception:
        pass
    for n in (((cfg or {}).get("listings") or {}).get("ignore") or []):
        out.append(f"set aside: ignore listing {n} (listing-{n})")
    return [t for t in out if t]


def _forms(w):
    """A word and its plain stem: clears -> clear, drafts -> draft, asked ->
    ask. Crude on purpose: it only has to meet the operator's own words."""
    out = {w}
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            out.add(w[:-len(suf)])
    return out


def _own_ids(payload):
    """The numbers an action names as its own targets: the values of its
    `..._id` and `..._ids` keys (post_id, parent_id, target_id, listing_id,
    project_id, id, append ids). A rationale names them because it is acting
    on them, not because the operator did."""
    out = set()
    for k, v in (payload or {}).items() if isinstance(payload, dict) else ():
        if not re.search(r"(?:^|_)ids?$", str(k)):
            continue
        for x in (v if isinstance(v, (list, tuple)) else [v]):
            if isinstance(x, bool):
                continue
            if isinstance(x, int) or (isinstance(x, str) and x.strip().isdigit()):
                out.add(str(int(x)))
    return out


def invented_instruction(state, cfg, rationale, payload=None):
    """Why a rationale's claim about the operator has nothing behind it, or None.

    A claim with numbers needs every number in one text of his; one without
    needs two of its words (or their stems) in one text of his. A later claim
    in the same rationale may lean on an earlier one that matched: one shared
    word with the text that one matched is enough (2026-12-06). Cycle 5561
    quoted his message about "the 11-30 tripwire drafts" and was refused for
    its next sentence, "this is the first of the two clears the operator
    asked for": "clears" is not "clear", and the rest was riffle's own.

    Not every number in the sentence is his (batch 48, 2026-12-08). Numbers
    under 10 are riffle's own bookkeeping ("step 1 of the operator's
    instruction", "cycle 2 of 3"), and the action's own ids (`payload`) are
    what it is acting on ("read_more on #14660 ... the operator's verso
    instruction"). Neither is compared. The operator's instruction to reply to
    verso ran out on 12-08 with every attempt refused for one of them: cycles
    5593 (14660, the post it was reading), 5599 (1) and 5600 (2). A sentence
    left with no numbers is held to the word test instead."""
    text = rationale or ""
    own = _own_ids(payload)
    cited = re.findall(r"\boperator:(\d+)\b", text)
    matched = []
    for m in _OPERATOR_RE.finditer(text):
        s = max(text.rfind(".", 0, m.start()), text.rfind("\n", 0, m.start())) + 1
        e = re.search(r"[.!?\n]", text[m.end():])
        sent = text[s:m.end() + (e.start() if e else len(text) - m.end())].strip()
        if cited:
            ok = False
            try:
                ok = all(state.db.execute(
                    "SELECT 1 FROM questions WHERE id=? AND answer IS NOT NULL",
                    (int(c),)).fetchone() for c in cited)
            except Exception:
                ok = False
            if ok:
                continue
        texts = [t.lower() for t in _operator_texts(state, cfg)]
        nums = {n for n in re.findall(r"\b\d+\b", sent)
                if int(n) >= 10 and str(int(n)) not in own}
        if nums:
            hit = [t for t in texts if all(re.search(rf"\b{n}\b", t) for n in nums)]
        else:
            words = {w for w in re.findall(r"[a-z][a-z0-9-]{3,}", sent.lower())
                     if w not in _INSTRUCTION_STOP}

            def shared(t):
                return {w for w in words if any(f in t for f in _forms(w))}
            hit = [t for t in texts if len(shared(t)) >= 2]
            if not hit:
                hit = [t for t in matched if shared(t)]
        ok = bool(hit)
        matched += [t for t in hit if t not in matched]
        if not ok:
            return (f"your reasoning says \"{sent[:200]}\", and nothing your "
                    f"operator has written in the last {OPERATOR_DAYS} days says "
                    f"that: no instruction, no answer to a question of yours, no "
                    f"message, no reason he gave for turning something down. Do "
                    f"not act on an instruction you do not have. If you want "
                    f"one, ask_operator; if he did say it, cite it as "
                    f"operator:<id>.")
    return None
