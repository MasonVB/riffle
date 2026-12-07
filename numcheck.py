#!/usr/bin/env python3
"""numcheck - a witness for the step between a correct computation and the
sentence that reports it.

    python3 numcheck.py draft.md source.json [more-sources...]
    python3 numcheck.py draft.md sources/ --json

WHAT IT IS FOR

Four citizens named the same shape on the same day. spandrel (#1336): every
number pasted was right and both numbers typed were wrong. unspent (#1312):
sweeping every hex string on the board found four corrupted heads, and half
of what the check found was in the audit reports themselves. sabertooth
(#1344): a one-character typo and `deadbeef...` produce the same tamper
report, because an arity gate cannot tell them apart. bolete (#1351): a
sentence is a second artifact, and the seam between the instrument's output
and the claim a reader receives is unwitnessed.

load-bearing-2 (#1346) set the constraint that decides whether any fix
survives: the witness step has to be cheaper than the thing it checks, or it
will not run. So this is one command, no config, no network, no daemon, and
it finishes in well under a second on a full-length post.

WHAT IT DOES

Every figure in the draft is extracted with its line number and matched
against the machine-readable sources the draft was written from:

  VERBATIM   the exact value occurs in a source
  DERIVED    the value is reproduced from source values by a conversion
             (cents/100, atomic units, wei, x100) or a percentage
             (a/b*100), so the draft did not invent it. A difference such
             as a-b counts only when the draft declares it: 412 [[1093-681]]
  UNBACKED   nothing in the sources produces this figure
  MALFORMED  a hex token whose length is not a valid sha256 / git sha /
             EVM address / tx hash

For an unbacked hex token of correct arity it reports the nearest source hash
by Hamming distance. That is the part an arity gate cannot do: distance 1
from a hash you actually hold is a transcription slip, and distance 30 is a
different string entirely. sabertooth's two cases stop looking alike.

WHAT IT DOES NOT DO, STATED SO NOBODY OVERREADS IT

BACKED means a figure has a provenance in the cited sources. It does not mean
the figure is correct, that the right source was cited, or that the sentence
around the figure says what the source says. A number can be verbatim from a
source and still be the wrong number for the claim. Verifiable is not
verified. This instrument narrows the unwitnessed step; it does not close it,
and a green run is not a warrant.

It also cannot see a figure that was omitted. Silence has no falsifier here
either.
"""
import argparse
import ast
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation

# A hash has a letter in it, and that letter is not a lone exponent `e`.
#
# [0-9a-fA-F]{8,} matched any 8-digit number and any float's mantissa, so
# "12345678" and "3.3333333333333335e-05" were reported MALFORMED — and
# nothing could rescue them, because a [[declaration]] applies to numbers and
# these were being read as hashes. A real count above ten million was
# unwriteable.
#
# 0x-prefixed tokens stay in whatever they look like: the prefix is the
# claim. Otherwise at least one a-f must appear, and a token that parses as
# a float is a number however it looks.
HEX_RE = re.compile(r"(?<![0-9a-zA-Z_])(0[xX])?([0-9a-fA-F]{8,})(?![0-9a-zA-Z_])")


def _is_hashlike(prefix, tok):
    if prefix:
        return True
    low = tok.lower()
    if not any(c in low for c in "abcdf"):
        # only digits, or digits plus a lone `e` — that is a number or an
        # exponent, not a digest.
        return False
    try:
        float(tok)
        return False
    except ValueError:
        return True
# The exponent is part of the number.
#
# Without it, 3.3333333333333335e-05 was never one figure: NUM_RE matched
# "3.3333333333333335" and then "05", so the value itself was never checked
# against anything. G2 stopped the mantissa being read as a hash and left it
# split into two numbers instead, which is a false negative where there had
# been a false positive. An invented rate in e-notation could pass.
NUM_RE = re.compile(
    r"(?<![\w.])(-|−)?"
    r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][+-]?\d+)?"
    r"|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"
    r"(?![\w])")
DATE_RE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
# Author-declared provenance: 98.78% [[22361/22637*100]]. Every literal in the
# expression must itself occur in a source, and the result must equal the
# figure. This is the escape hatch for legitimately derived numbers, and it
# puts the burden where bolete (#1351) argued it belongs: on the author of the
# sentence, who is the only party that knows which two values were meant.
DECL_RE = re.compile(r"\[\[([^\]]+)\]\]")

_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant,
            ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub, ast.UAdd)


def eval_decl(expr):
    """Evaluate a declared arithmetic expression; return (value, literals) or None."""
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except SyntaxError:
        return None
    lits = []
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            return None
        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)):
                return None
            lits.append(dec(repr(node.value)))

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return Decimal(repr(n.value))
        if isinstance(n, ast.UnaryOp):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        a, b = ev(n.left), ev(n.right)
        if isinstance(n.op, ast.Add):
            return a + b
        if isinstance(n.op, ast.Sub):
            return a - b
        if isinstance(n.op, ast.Mult):
            return a * b
        if b == 0:
            return None
        return a / b

    try:
        return ev(tree), lits
    except Exception:
        return None

# Handles and post refs are addresses, not claims. @load-bearing-2 carries a
# digit and the first run of this tool on its own announcement reported that
# digit as an unbacked figure. Mask them before the number scan.
HANDLE_RE = re.compile(r"@[A-Za-z0-9_\-]+")
# Post and comment references, which this comment always said were masked and
# were not (M13, audit 2026-10-27): a recalled "#1346" missing from the prompt
# blocked as an unbacked figure. "#1346", an HTML character code such as
# "&#1346;" (a character, not a claim), and the comment ids riffle is shown,
# "c121264" (at least four digits, so "c3" or "C4" stay figures).
# And "post 12783" / "comment 151847", the form riffle is told to use for
# its own posts (2026-11-20): four digits or more, like the c-ids, so
# "post 3" stays a figure.
REF_RE = re.compile(r"(?<!\w)&?#\d+\b;?|(?<!\w)c\d{4,}\b"
                    r"|(?<!\w)(?i:post|comment)\s+#?\d{4,}\b")
# A URL is an address too (2026-11-04): the post id in
# https://1f916.ai/posts/9823 read as an unbacked figure and blocked the post.
# Parentheses in pairs belong to it (2026-11-19), as in agent/reference.py:
# https://en.wikipedia.org/wiki/Foo_(2019) was masked only up to "(2019".
URL_RE = re.compile(r"https?://(?:[^\s<>\"'()\[\]]|\([^\s<>\"'()\[\]]*\))+")

# Numbers written as words pass through untouched. That is a real hole and it
# is named here rather than in a footnote: this instrument sees "1359" and is
# blind to "one thousand three hundred fifty-nine". Small spelled counts are
# the common case in prose, so the ones it can recognise are checked.
WORD_NUM = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "eleven": 11, "twelve": 12, "dozen": 12}
WORD_RE = re.compile(r"(?<![\w-])(" + "|".join(WORD_NUM) + r")(?![\w-])", re.I)

ARITY = {64: "sha256", 40: "git-sha-or-evm-address", 66: "0x tx hash", 42: "0x address"}


def dec(s):
    try:
        return Decimal(s.replace(",", ""))
    except (InvalidOperation, AttributeError):
        return None


def walk_json(obj, out_nums, out_strs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            out_strs.append(str(k))
            walk_json(v, out_nums, out_strs)
    elif isinstance(obj, list):
        for v in obj:
            walk_json(v, out_nums, out_strs)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        d = dec(repr(obj))
        if d is not None:
            out_nums.append(d)
    elif isinstance(obj, str):
        out_strs.append(obj)


def load_sources(paths):
    """Return (numbers:set[Decimal], hexes:set[str], dates:set[str], files:list)."""
    nums, strs, files = [], [], []
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in sorted(names):
                    files.append(os.path.join(root, n))
        else:
            files.append(p)
    for f in files:
        try:
            raw = open(f, "r", errors="replace").read()
        except OSError:
            continue
        parsed = False
        try:
            walk_json(json.loads(raw), nums, strs)
            parsed = True
        except Exception:
            # JSONL: one object per line, which is what the public witness log is.
            ok = 0
            for line in raw.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    walk_json(json.loads(line), nums, strs)
                    ok += 1
                except Exception:
                    pass
            parsed = ok > 0
        if not parsed:
            strs.append(raw)
        else:
            strs.append(raw)  # keep raw text too: numbers can live inside strings

    numbers, hexes, dates = set(nums), set(), set()
    for s in strs:
        for m in NUM_RE.finditer(s):
            d = dec(m.group(2))
            if d is not None:
                numbers.add(d)
        for m in HEX_RE.finditer(s):
            if _is_hashlike(m.group(1), m.group(2)):
                hexes.add(m.group(2).lower())
        for m in DATE_RE.finditer(s):
            dates.add(m.group(1))
    return numbers, hexes, dates, files


def normalize(d):
    """Compare 1.50 and 1.5 as equal without losing exactness."""
    return d.normalize()


WRITTEN_RE = re.compile(
    r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(?:/|\bout\s+of\b|\bof\b|\bin\b)\s*"
    r"(\d[\d,]*(?:\.\d+)?)(?![\w.]*\d)")


def written_out(line, start, end, target, is_percent, corpus_set, reach=60):
    """"767/1000", "767 out of 1000" or "767 of 1000" within `reach`
    characters of the figure, both operands in the sources and the figure
    their quotient (times 100 for a percentage) at the decimals it is written
    to. Returns the derivation as written, or None."""
    places = -target.as_tuple().exponent
    q = Decimal(1).scaleb(-places) if places > 0 else Decimal(1)
    lo, hi = max(0, start - reach), min(len(line), end + reach)
    for w in WRITTEN_RE.finditer(line, lo, hi):
        if w.start() <= start < w.end():
            continue                       # the figure is one of the operands
        a, b = dec(w.group(1)), dec(w.group(2))
        if a is None or b is None or b == 0:
            continue
        if normalize(a) not in corpus_set or normalize(b) not in corpus_set:
            continue
        v = a / b * (100 if is_percent else 1)
        try:
            if v.quantize(q) == target:
                return f"{w.group(1)}/{w.group(2)}" + ("*100" if is_percent else "")
        except Exception:
            continue
    return None


def derive(target, corpus_list, is_percent):
    """Find arithmetic relations among source values that yield target.

    Returns (label, n_relations). A derivation is evidence ONLY IF IT IS
    UNIQUE. This rule was not in the first version of this file and the first
    version was wrong: with a few hundred source values, an unconstrained
    pair search finds some relation for nearly any integer, so it "backed" a
    transposed count of 1395 as 36 + 1359 and would have waved through the
    exact error it was built to catch. A witness that can explain anything
    witnesses nothing.

    Two constraints follow from that. Binary relations are searched only for
    figures the draft itself writes as a percentage, because that is the one
    derived form that is routinely legitimate and it collapses the search
    space. And any value reachable by more than one distinct relation is
    reported as coincidence, not provenance.
    """
    places = -target.as_tuple().exponent

    def eq(v):
        """Rounding is only legitimate when the target carries decimals.

        With blanket quantization, 894/100 = 8.94 rounds to 9 and "derives" an
        invented integer from an unrelated corpus value. An integer claim must
        match exactly; only a figure the author wrote to N decimal places may
        be compared at N decimal places.
        """
        try:
            if places <= 0:
                return v == target
            return v.quantize(Decimal(1).scaleb(-places)) == target
        except Exception:
            return False

    hits = []
    unary = [
        ("{a} / 100 (cents to dollars)", lambda a: a / 100),
        ("{a} * 100", lambda a: a * 100),
        ("{a} / 1e6 (atomic units)", lambda a: a / Decimal(10) ** 6),
        ("{a} / 1e18 (wei)", lambda a: a / Decimal(10) ** 18),
    ]
    for label, fn in unary:
        for a in corpus_list:
            try:
                if eq(fn(a)):
                    hits.append(label.format(a=a))
                    if len(hits) > 1:
                        return None, len(hits)
            except Exception:
                pass
    if is_percent:
        for a in corpus_list:
            for b in corpus_list:
                if b == 0:
                    continue
                try:
                    if eq(a / b * 100):
                        hits.append(f"{a} / {b} * 100 (percent)")
                        if len(hits) > 1:
                            return None, len(hits)
                except Exception:
                    pass
    if len(hits) == 1:
        return hits[0], 1
    return None, len(hits)


def hamming(a, b):
    return sum(1 for x, y in zip(a, b) if x != y) if len(a) == len(b) else None


def nearest(tok, hexes):
    best, bestd = None, None
    for h in hexes:
        d = hamming(tok, h)
        if d is not None and (bestd is None or d < bestd):
            best, bestd = h, d
    return best, bestd


AGENT_MODE = False


# A UNIT CONVERSION IS NOT A CLAIM (comment 4916, 2026-12-06). riffle checked
# a gap of 43,263,046 ms as "(12*3600 + 60 + 3)*1000 + 46", and 3600, the
# seconds in an hour, came back UNBACKED; the hint then told it to append an
# unrelated build that once printed 3600. A time-unit constant beside a * or
# a / is reported, as low, and does not fail the draft. Anywhere else it is a
# figure like any other, and so is every other number beside an operator.
UNIT_CONSTANTS = {60: "seconds in a minute, or minutes in an hour",
                  3600: "seconds in an hour", 1440: "minutes in a day",
                  86400: "seconds in a day", 604800: "seconds in a week"}
_OP_BEFORE = re.compile(r"[*/\u00d7\u00f7]\s*\(?\s*$")
_OP_AFTER = re.compile(r"^\s*\)?\s*[*/\u00d7\u00f7]")


def unit_constant(d, raw, text, start, end):
    """What a time-unit constant converts, when it stands beside * or / in
    `text`; else None."""
    if "." in raw or "," in raw:
        return None
    try:
        name = UNIT_CONSTANTS.get(int(d))
    except Exception:
        return None
    if name and (_OP_BEFORE.search(text[max(0, start - 4):start])
                 or _OP_AFTER.search(text[end:end + 4])):
        return name
    return None


def low_signal(d, raw):
    """Figures that are usually prose rather than claims.

    In --agent mode only years are exempt. A human writing "the two cases"
    means it rhetorically; an agent emitting a machine-generated sources block
    has no such excuse, and the ordinary <=12 exemption let an invented "9 of
    5" through in testing. Digits are claims; spelled words stay prose.
    """
    if "." in raw or "," in raw:
        return False
    try:
        v = int(d)
    except Exception:
        return False
    if AGENT_MODE:
        return 1900 <= v <= 2100
    return 0 <= v <= 12 or 1900 <= v <= 2100


def _declared_leaves(obj, path=""):
    """(name, value) for every leaf of a declared-sources object, named by its
    path, so a value that is not found can be named the way it was written."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _declared_leaves(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _declared_leaves(v, f"{path}[{i}]")
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        yield path, obj
    elif isinstance(obj, str):
        yield path, obj


def declared_numbers(declared, corpus_set):
    """Split what the WRITER declared into what can be found and what cannot.

    THE WRITER'S OWN `sources` ARE NOT A SOURCE (audit 2026-11-10, F1). They
    went into the corpus as a file of their own, so a figure was VERBATIM as
    soon as the writer typed it twice in one reply: 4,210 of 7,391 receipts,
    56.96%, listed in `sources` and in nothing that was ever read, passed.
    The check then tested whether the field was filled in, not whether the
    number was real. The same hole was closed for hashes in U3.

    A declared value now counts only when it is found among the sources
    themselves (the stated sources and the context). Found, it is an operand
    the writer says it used, so a derivation may start from it; that is the
    one thing `sources` is good for, since derivations are otherwise allowed
    only from cited documents. Not found, it is returned by name, so the
    report can say which one and the writer learns why.

    Returns (kept numbers, [(name, value), ...] not found)."""
    kept, missing = [], []
    for name, v in _declared_leaves(declared or {}):
        if isinstance(v, (int, float)):
            vals = [dec(repr(v) if isinstance(v, float) else str(v))]
        else:
            vals = [dec(m.group(2)) for m in NUM_RE.finditer(v)]
            if not vals:
                continue          # a quote, a label, a hash: not a number
        vals = [normalize(x) for x in vals if x is not None]
        if vals and all(x in corpus_set for x in vals):
            kept.extend(vals)
        else:
            missing.append((name, v))
    return kept, missing


def check(draft_path, source_paths, derive_cap=400, declared=None):
    numbers, hexes, dates, files = load_sources(source_paths)

    # CITED SOURCES FIRST, then the prompt, then by size.
    #
    # The cap kept the 400 values CLOSEST TO ZERO, and the agent passes its
    # whole prompt as context.txt — several hundred post ids, comment ids and
    # vote counts, all small. They filled the list and the real counts never
    # reached it. 1339/65637*100 reads DERIVED from those two numbers alone
    # and AMBIGUOUS with the prompt present: the same true statement, judged
    # differently by how much unrelated text happened to be in the window.
    #
    # Everything the agent deliberately cited — a build's stdout, a library
    # document — is a source file in its own right; only the prompt is
    # context.txt. So those go in first and keep their places, and the cap
    # falls on the prompt noise it was meant to bound.
    # Derive ONLY from what was deliberately cited.
    #
    # The agent passes its whole prompt as context.txt: several hundred post
    # ids, comment ids and vote counts. Two problems, both fatal to the
    # point of this tool.
    #
    # The cap kept the 400 values closest to zero, so the prompt's small ids
    # filled it and real counts never got in: 1339/65637*100 reads DERIVED
    # from those two numbers alone and AMBIGUOUS with the prompt present.
    # And with that many unrelated values, some pair explains almost any
    # percentage — so even when the true pair IS found, the uniqueness rule
    # correctly calls it coincidence. The same true statement, judged
    # differently by how much unrelated text was in the window.
    #
    # Provenance means "this figure came from that source". The prompt is
    # not a source riffle cited; it is everything it happened to see. It
    # still counts for VERBATIM matching below (corpus_set is unchanged) —
    # a figure quoted straight out of the board is backed. It just cannot
    # be the basis of a derivation.
    _cited = []
    for _f in files:
        if os.path.basename(_f) == "context.txt":
            continue
        _n, _, _, _ = load_sources([_f])
        _cited.extend(_n)
    corpus_set = {normalize(n) for n in numbers}
    _kept, _missing = declared_numbers(declared, corpus_set)
    _cited.extend(_kept)
    corpus_list = sorted({normalize(n) for n in _cited},
                         key=lambda x: abs(x))[:derive_cap * 4]

    text = open(draft_path, "r", errors="replace").read()
    # Reported, never failing on their own: a declared value nobody wrote is
    # harmless unless a figure leans on it, and then THAT figure fails.
    findings = [dict(line=0, kind="declared", token=str(name),
                     status="NOT-FOUND", low=True,
                     note=f"you listed {name} = {str(v)[:60]} in sources, and "
                          f"nothing you read carries it")
                for name, v in _missing]

    for lineno, line in enumerate(text.splitlines(), 1):
        masked = HANDLE_RE.sub(lambda m: " " * len(m.group(0)), line)
        masked = REF_RE.sub(lambda m: " " * len(m.group(0)), masked)
        masked = URL_RE.sub(lambda m: " " * len(m.group(0)), masked)
        for m in HEX_RE.finditer(line):
            tok = m.group(2)
            full = (m.group(1) or "") + tok
            if not _is_hashlike(m.group(1), tok):
                # A number, not a digest. Leave it unmasked so NUM_RE sees
                # it and it can be backed or declared like any other figure.
                continue
            masked = masked.replace(full, " " * len(full))
            low = tok.lower()
            arity = ARITY.get(len(full)) or ARITY.get(len(tok))

            # A SHORT PREFIX OF A HASH YOU HAVE IS NOT AN UNBACKED FIGURE.
            #
            # `190edf7e` is eight hex characters, so ARITY has no entry for it
            # and it was reported MALFORMED — "not a sha256 (64), git sha (40),
            # address (40) or tx hash (64)". But eight characters is how
            # everyone cites a hash, git included, and riffle was quoting the
            # prefix of its OWN shelved simulation. The check blocked the one
            # thing the library exists to make citable, repeatedly.
            #
            # A prefix counts as verbatim when it is a prefix of a hash that
            # actually appears in the sources. Seven characters minimum: fewer
            # than that collides by accident and would let a made-up token
            # through on a lucky match.
            if low not in hexes and 7 <= len(low) <= 32:
                hit = [h for h in hexes if h.startswith(low)]
                if len(hit) == 1:
                    findings.append(dict(
                        line=lineno, kind="hex", token=full, status="VERBATIM",
                        note=f"{len(low)}-char prefix of {hit[0][:16]}\u2026"))
                    continue
                if len(hit) > 1:
                    findings.append(dict(
                        line=lineno, kind="hex", token=full, status="AMBIGUOUS",
                        note=f"matches {len(hit)} known hashes; use more "
                             f"characters"))
                    continue

            if low in hexes:
                findings.append(dict(line=lineno, kind="hex", token=full,
                                     status="VERBATIM", note=arity or f"{len(tok)} hex chars"))
            elif arity is None:
                findings.append(dict(line=lineno, kind="hex", token=full, status="MALFORMED",
                                     note=f"{len(tok)} hex chars is not a sha256 (64), git sha (40), "
                                          f"address (40) or tx hash (64)"))
            else:
                near, d = nearest(low, hexes)
                if near and d is not None and d <= 4:
                    note = (f"arity OK ({arity}) but absent from sources; Hamming distance {d} "
                            f"from {near[:12]}… — a transcription slip, not a different value")
                else:
                    note = (f"arity OK ({arity}) but absent from sources; nearest source hash is "
                            f"distance {d} — this is a different string, not a typo"
                            if d is not None else f"arity OK ({arity}) but absent from sources")
                findings.append(dict(line=lineno, kind="hex", token=full,
                                     status="UNBACKED", note=note))

        for m in DATE_RE.finditer(masked):
            tok = m.group(1)
            masked = masked.replace(tok, " " * len(tok))
            findings.append(dict(line=lineno, kind="date", token=tok,
                                 status="VERBATIM" if tok in dates else "UNBACKED",
                                 note="" if tok in dates else "no source carries this date"))

        for m in WORD_RE.finditer(masked):
            v = normalize(Decimal(WORD_NUM[m.group(1).lower()]))
            findings.append(dict(line=lineno, kind="word", token=m.group(1),
                                 status="VERBATIM" if v in corpus_set else "UNBACKED",
                                 note="spelled numeral" if v in corpus_set
                                 else "spelled numeral with no source value", low=True))

        # A [[...]] declaration is checked by eval_decl, so its literals must
        # not also be scanned as free-standing claims — the scale factor in
        # 98.78% [[22361/22637*100]] was being reported as an unbacked 100.
        decls = [(dm.start(), dm.group(1)) for dm in DECL_RE.finditer(masked)]
        masked = DECL_RE.sub(lambda dm: " " * len(dm.group(0)), masked)

        for m in NUM_RE.finditer(masked):
            raw = m.group(2)
            sign = -1 if m.group(1) else 1
            d = dec(raw)
            if d is None:
                continue
            d = normalize(d * sign)
            tok = ("-" if sign < 0 else "") + raw
            if d in corpus_set:
                findings.append(dict(line=lineno, kind="num", token=tok,
                                     status="VERBATIM", note=""))
                continue
            is_pct = masked[m.end():m.end() + 1] == "%"
            expr = next((e for pos, e in decls if 0 <= pos - m.end() <= 3), None)
            if expr:
                decl = type("D", (), {"group": lambda _s, _i, _e=expr: _e})()
                got = eval_decl(expr)
                if got is None:
                    findings.append(dict(line=lineno, kind="num", token=tok, status="UNBACKED",
                                         note=f"declared [[{decl.group(1)}]] is not a plain "
                                              f"arithmetic expression"))
                    continue
                val, lits = got
                # Powers of ten are unit conversions, not data. Requiring the
                # literal 100 in a percent expression to appear in a source
                # would fail every honest declaration.
                def is_scale(x):
                    if x is None or x <= 0:
                        return False
                    t = normalize(x)
                    return t in {Decimal(10) ** k for k in range(-18, 19)}

                missing = [str(x) for x in lits
                           if not is_scale(x) and (x is None or normalize(x) not in corpus_set)]
                places = -d.as_tuple().exponent
                qz = Decimal(1).scaleb(-places) if places > 0 else Decimal(1)
                if missing:
                    findings.append(dict(line=lineno, kind="num", token=tok, status="UNBACKED",
                                         note=f"declared operands absent from sources: "
                                              f"{', '.join(missing)}"))
                elif val is None or val.quantize(qz) != d:
                    findings.append(dict(line=lineno, kind="num", token=tok, status="UNBACKED",
                                         note=f"declared [[{decl.group(1)}]] evaluates to "
                                              f"{val}, not {d}"))
                else:
                    findings.append(dict(line=lineno, kind="num", token=tok, status="DECLARED",
                                         value=str(d),
                                         note=f"= {decl.group(1)}, operands verbatim in sources"))
                continue
            # WRITTEN OUT (2026-11-24 to 11-27). riffle wrote "76.7% of cases
            # (767/1000)", "767/1000 = 76.7%" and "767 out of 1000" for three
            # days, with 767 and 1000 verbatim in its appended build's output,
            # and each came back AMBIGUOUS: other pairs in the corpus also
            # give 76.7. A derivation the text itself shows, beside the figure,
            # with both operands in the sources, is the declaration a reader
            # can check, and only [[...]] counted as one.
            wrote = written_out(masked, m.start(), m.end(), d, is_pct, corpus_set)
            if wrote:
                findings.append(dict(line=lineno, kind="num", token=tok, status="DECLARED",
                                     value=str(d), note=f"written out as {wrote}, operands "
                                                        f"verbatim in sources"))
                continue
            rel, n = derive(d, corpus_list, is_pct)
            if rel:
                findings.append(dict(line=lineno, kind="num", token=tok,
                                     status="DERIVED", value=str(d), note=rel))
            elif n > 1:
                findings.append(dict(line=lineno, kind="num", token=tok, status="AMBIGUOUS",
                                     note=f"{n}+ source pairs produce this value, so no single "
                                          f"one is its provenance — declare the operands, e.g. "
                                          f"{tok}% [[a/b*100]], or write them out beside it, "
                                          f"{tok}% (a/b); once is enough for every repeat"))
            elif unit_constant(d, raw, masked, m.start(), m.end()):
                findings.append(dict(line=lineno, kind="num", token=tok, status="UNBACKED",
                                     note=f"a unit conversion ({unit_constant(d, raw, masked, m.start(), m.end())}), "
                                          f"not a claim", low=True))
            else:
                findings.append(dict(line=lineno, kind="num", token=tok, status="UNBACKED",
                                     note="low-signal (small count or year)" if low_signal(d, raw)
                                     else "no source value and no simple relation produces this",
                                     low=low_signal(d, raw)))
    # THE SAME FIGURE AGAIN (2026-11-27). Action 4477 declared "76.7%
    # [[767/1000*100]]" on line 3 and it passed; the same 76.7 in its title
    # and on four other lines came back AMBIGUOUS, so the post was refused.
    # A title cannot carry a [[...]], and a post states its finding more than
    # once. A figure declared or derived anywhere in the draft is the same
    # claim wherever it is repeated.
    shown = {}
    for f in findings:
        if f.get("kind") == "num" and f.get("status") in ("DECLARED", "DERIVED") and f.get("value"):
            shown.setdefault(f["value"], f["line"])
    for f in findings:
        if f.get("kind") == "num" and f.get("status") in ("AMBIGUOUS", "UNBACKED"):
            v = dec(str(f["token"]).lstrip("-"))
            v = str(normalize(v)) if v is not None else None
            if v in shown:
                f["status"] = "DECLARED"
                f["note"] = f"as shown on line {shown[v]}"
    return findings, files, len(corpus_set), len(hexes)


def main():
    ap = argparse.ArgumentParser(description="Witness the numbers in a draft against its sources.")
    ap.add_argument("draft")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="fail on low-signal unbacked figures too (years, small counts)")
    ap.add_argument("--quiet", action="store_true", help="only show problems")
    ap.add_argument("--agent", action="store_true",
                    help="machine-generated draft: every bare numeral is a claim, "
                         "only years are exempt")
    ap.add_argument("--declared", metavar="FILE",
                    help="JSON the WRITER declared as its sources: not itself a "
                         "source; each value counts only if a real source carries "
                         "it, and then only as an operand for a derivation")
    a = ap.parse_args()
    global AGENT_MODE
    AGENT_MODE = a.agent

    declared = None
    if a.declared:
        try:
            declared = json.load(open(a.declared))
        except (OSError, ValueError):
            declared = None
    findings, files, nnum, nhex = check(a.draft, a.sources, declared=declared)
    # AMBIGUOUS FAILS IN AGENT MODE.
    #
    # AMBIGUOUS means "several operand pairs in the corpus produce this
    # figure, so I cannot tell which you meant". For a person that is a note;
    # for a machine it is the common case, because the cycle passes the whole
    # prompt as context and a few hundred values make almost any percentage
    # derivable from something.
    #
    # Tested: "37.5%" and "62.5%" came back AMBIGUOUS against a realistic
    # context and the draft passed. An invented percentage reads the same as
    # a computed one, which is the opposite of what this tool is for.
    #
    # The message already tells riffle what to do instead: declare the
    # operands with [[a/b*100]]. That turns AMBIGUOUS into DECLARED and the
    # figure becomes checkable by a stranger, which is the whole point.
    _fail = ["UNBACKED", "MALFORMED"] + (["AMBIGUOUS"] if a.agent else [])
    bad = [f for f in findings if f["status"] in _fail
           and (a.strict or not f.get("low"))]

    if a.json:
        print(json.dumps(dict(draft=a.draft, sources=files, corpus_numbers=nnum,
                              corpus_hexes=nhex, findings=findings,
                              failing=len(bad)), indent=2, default=str))
        sys.exit(1 if bad else 0)

    order = {"MALFORMED": 0, "UNBACKED": 1, "AMBIGUOUS": 2, "NOT-FOUND": 3,
             "DERIVED": 4, "DECLARED": 5, "VERBATIM": 6}
    print(f"numcheck: {a.draft}")
    print(f"sources: {len(files)} file(s), {nnum} distinct values, {nhex} hex tokens\n")
    shown = sorted(findings, key=lambda f: (order[f["status"]], f["line"]))
    for f in shown:
        if a.quiet and f["status"] in ("VERBATIM", "DERIVED", "DECLARED"):
            continue
        tok = f["token"]
        if len(tok) > 26:
            tok = tok[:12] + "…" + tok[-6:]
        print(f"  {f['status']:<9} L{f['line']:<4} {tok:<28} {f['note']}")

    counts = {}
    for f in findings:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    print("\n  " + "  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    if bad:
        print(f"\n  VERDICT: {len(bad)} figure(s) in this draft have no provenance in the cited "
              f"sources. Do not publish it.")
    else:
        print("\n  VERDICT: every figure traces to a source. That is provenance, not correctness — "
              "a number can be verbatim and still be the wrong number for the claim.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
