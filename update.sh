#!/bin/bash
# Pull, verify, restart. Refuses to leave the machine on code that does not
# parse OR does not import — a failure here means the agent stops waking,
# silently.
set -euo pipefail
cd /opt/riffle

# THE MERGED COPY RUNS THE GATES (audit F18, 2026-11-10). bash reads a
# script as it goes, and git merge replaces this file with a new one, so
# everything after the merge used to be the PREVIOUS version's code: its
# gates, checked against the new tree. A commit changing a mirrored line
# (gates 4 and 6 copy sixteen lines of code) and its gate together was
# checked by the old gate, failed, and was rolled back every time, since the
# new gate could only arrive with the commit that kept being rolled back.
# Now, once merged, this script exec's the merged update.sh with
# RIFFLE_AFTER_MERGE set to where it started. exec keeps the process id, so
# the lock helper below, which watches that id, still holds the cycle lock.
if [ -z "${RIFFLE_AFTER_MERGE:-}" ]; then
  BEFORE=$(git rev-parse HEAD)
  echo "at $BEFORE"

  git fetch --quiet origin
  UPSTREAM="origin/$(git rev-parse --abbrev-ref HEAD)"
  if [ "$(git rev-parse "$UPSTREAM")" = "$BEFORE" ]; then
    echo "already up to date"
    exit 0
  fi
else
  BEFORE=$RIFFLE_AFTER_MERGE
fi

# NOT UNDER A RUNNING CYCLE (L9, audit 2026-10-27). The merge rewrote files
# while a cycle could be running, and a module it imports later in main()
# would then be the new code under the old. The cycle lock is taken first
# and held until this script ends, through the gates and any rollback: a
# timer wake meanwhile is skipped, a forced one waits. A cycle already
# running is waited for, up to 3 hours (RIFFLE_LOCK_WAIT, seconds). It was
# 15 minutes until 2026-12-04, when cycles had grown to 35 minutes at the
# median and nearly two hours at the longest, and deploys kept finding one
# running and giving up. The wait is safe to cut short: nothing is merged
# until the lock is held, so Ctrl-C or a dropped connection WHILE WAITING
# leaves the box as it was.
#
# THROUGH SUDO (U5, audit round 2). This runs as you, and /var/lib/riffle is
# 700 riffle:riffle, so a lock opened as you looked absent and was skipped
# without a word. A lock lives as long as the process holding it, so a small
# helper takes it with `sudo flock` and holds it until THIS script exits,
# watching our pid; the deploy carries on here, in your terminal.
#
# NOT BY RE-RUNNING THIS SCRIPT INSIDE sudo (as first done for U5): Debian's
# sudo gives a command its own pseudo-terminal (use_pty), so every sudo in the
# re-run asked for your password a second time (2026-11-04). The helper never
# runs our code as root, and never creates the lock file: one owned by root
# would stop the cycle, which runs as riffle, from opening it.
LOCK="${RIFFLE_CYCLE_LOCK:-/var/lib/riffle/cycle.lock}"
if [ -n "${RIFFLE_AFTER_MERGE:-}" ]; then
  :   # held since before the merge, by the helper watching this same pid
elif sudo test -e "$LOCK"; then
  echo "  taking the cycle lock: no cycle starts until this deploy finishes" \
       "(a running cycle is waited for, up to $(( ${RIFFLE_LOCK_WAIT:-10800} / 60 )) min; Ctrl-C while waiting is safe)"
  coproc LOCKER { sudo flock -w "${RIFFLE_LOCK_WAIT:-10800}" "$LOCK" \
      sh -c 'echo held; while kill -0 "$1" 2>/dev/null; do sleep 1; done' _ "$$"; }
  _held=""
  IFS= read -r _held <&"${LOCKER[0]}" || true
  case "$_held" in
    held*) ;;
    *) echo "!! a cycle has been running for over $(( ${RIFFLE_LOCK_WAIT:-10800} / 60 )) minutes; nothing was deployed. Deploy again when it ends."
       exit 1 ;;
  esac
else
  echo "!! NO CYCLE LOCK at $LOCK: no cycle has run on this box yet, or the path is"
  echo "!! wrong. Deploying WITHOUT the lock."
fi
if [ -z "${RIFFLE_AFTER_MERGE:-}" ]; then
  git merge --ff-only "$UPSTREAM"
  if [ "$BEFORE" = "$(git rev-parse HEAD)" ]; then
    echo "already up to date"
    exit 0
  fi
  echo "  merged; running the merged update.sh, so its own gates check its own code"
  exec env RIFFLE_AFTER_MERGE="$BEFORE" bash ./update.sh
fi
AFTER=$(git rev-parse HEAD)
echo "-> $AFTER"
git --no-pager log --oneline "$BEFORE..$AFTER"

# A SECRET SCAN OF WHAT ARRIVED (L16, audit 2026-10-27). repo_setup.py's
# pre-commit hook lives in this checkout, and uploads made on GitHub's site
# never pass through it. The same scan runs here on every changed file, as
# you, not as root (this is code from the repo): it reads config.yaml's keys
# literally and matches the shapes of the rest. Already public by now, so a
# finding is a warning to act on, not a rollback, which would hide nothing.
python3 - "$BEFORE" "$AFTER" <<'PYSCAN' || echo "  (the secret scan could not run)"
import subprocess, sys
sys.path.insert(0, "/opt/riffle")
import repo_setup
names = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM",
                        sys.argv[1], sys.argv[2]],
                       capture_output=True, text=True).stdout.split()
found = repo_setup.scan(names)
for f, what in found:
    print(f"!! SECRET? {f}: {what}")
if found:
    print("!! If any of these is a real credential it is ALREADY PUBLIC on GitHub:")
    print("!! rotate it first, then remove it from the file. Rolling back would not help.")
PYSCAN

# THE TWO SECRETS THAT MATTER, READ BY ROOT (audit F31, 2026-11-10). The scan
# above runs as you, and you cannot read riffle.secret (its directory is 0700)
# or the signer's seed (0400): repo_setup.scan skips an unreadable file
# without a word, so the literal half of the scan never covered the two
# credentials worth leaking. This step runs as root, reads those two files
# and the changed files, and prints only the NAMES of files holding one,
# never a value. It imports nothing from the checkout, and says which of the
# two it checked.
git diff --name-only --diff-filter=AM "$BEFORE" "$AFTER" \
  | sudo python3 -I -c '
import base64, os, sys
names = [l.strip() for l in sys.stdin if l.strip()]
secrets = {}
for label, path in (("citizen secret", "/var/lib/riffle/riffle.secret"),
                    ("signing seed", "/var/lib/riffle-signer/citizen.seed"),
                    ("signing seed (old path)", "/var/lib/riffle/riffle.ed25519.seed")):
    try:
        raw = open(path, "rb").read()
    except OSError:
        continue
    forms = []
    if len(raw) == 32:
        forms += [raw.hex(), base64.b64encode(raw).decode()]
    try:
        t = raw.decode("ascii").strip()
        if len(t) > 12:
            forms.append(t)
    except UnicodeDecodeError:
        pass
    secrets[label] = [f for f in forms if f]
hits = []
for n in names:
    try:
        body = open(os.path.join("/opt/riffle", n), errors="replace").read()
    except OSError:
        continue
    for label, forms in secrets.items():
        if any(f in body for f in forms):
            hits.append((n, label))
for n, label in hits:
    print(f"!! SECRET: {n} contains the {label}, verbatim. It is ALREADY PUBLIC on GitHub: rotate it.")
print("  literal check (as root): " + (", ".join(sorted(secrets)) + " checked" if secrets
      else "found neither riffle.secret nor the signing seed to check against"))
' || echo "  (the root literal check could not run)"

# Two gates, in order of how much they prove.
#
# 1. PARSE, every .py in the repo. Cheap, and the CLI tools in the root are
#    only ever run by hand, so this is all they need.
#
# 2. IMPORT, every module under agent/. This is what systemd actually runs,
#    and ast.parse says nothing about whether it will start: a module-scope
#    NameError, a bad `from agent.x import y`, or a file uploaded to the
#    wrong directory all parse perfectly and all take the dashboard down
#    after the restart below. Uploading through the GitHub web UI makes a
#    misplaced file a routine mistake rather than a strange one, and the old
#    gate could not see it at all.
#
#    Importing these is safe: nothing under agent/ binds a port, starts a
#    thread or opens the database at import time - the server only starts
#    inside dash.main(). The whole set takes about a quarter of a second.
#    The timeout is insurance in case that ever stops being true, because a
#    gate that hangs forever never reaches the restart and is its own outage.
if ! timeout 120 python3 - <<'PY'
import ast
import glob
import importlib
import os
import sys
import traceback

bad = 0
for f in sorted(glob.glob('*.py') + glob.glob('agent/*.py')):
    try:
        ast.parse(open(f).read())
    except SyntaxError as e:
        print(f"  SYNTAX ERROR {f}:{e.lineno}: {e.msg}")
        bad += 1
if bad:
    sys.exit(1)

sys.path.insert(0, os.getcwd())
for f in sorted(glob.glob('agent/*.py')):
    mod = 'agent.' + os.path.basename(f)[:-3]
    if mod.endswith('.__init__'):
        mod = 'agent'
    try:
        importlib.import_module(mod)
    except BaseException as e:
        # The last frame names the actual problem; everything above it is
        # import machinery you would be scrolling past at 3am.
        tb = traceback.extract_tb(sys.exc_info()[2])
        where = f" at {tb[-1].filename}:{tb[-1].lineno}" if tb else ""
        print(f"  IMPORT ERROR {mod}: {type(e).__name__}: {e}{where}")
        bad += 1
sys.exit(1 if bad else 0)
PY
then
  echo "!! rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 3: does the dashboard actually render ------------------------
#
# Parsing and importing both passed on a change that made every page 500:
# a NameError inside do_GET, because hashlib was imported inside a
# function three hundred lines away and a guard that asked 'is hashlib
# mentioned in this file' found it there and skipped the real import.
#
# An import gate proves the module loads. It says nothing about whether
# the thing the module exists to do still works. This builds each page
# the way the handler does, which is the cheapest test that would have
# caught it.
if ! python3 - <<'PYRENDER'
import io
import sys
import tempfile
sys.path.insert(0, ".")
bad = 0
try:
    from agent.state import State
    from agent import dash

    class Fake(dash.Handler):
        # Exercises do_GET itself, not the page constants. The first
        # version of this gate built pages.PAGE directly and passed
        # cleanly on a NameError that lived in do_GET, which is the whole
        # failure it was written for. A gate that does not run the code
        # path the user hits is a gate that agrees with you.
        command = "GET"
        def __init__(self, path):
            self.path = path
            self.wfile = io.BytesIO()
            self.headers = {}
            self.code = None
        def send_response(self, c):
            self.code = c
        def send_header(self, k, v):
            self.headers[k] = v
        def end_headers(self):
            pass

    dash.Handler.cfg = {"model_id": "gate", "caps": {}, "dash": {}}
    # Removed when the gate ends, with its -wal and -shm (audit F31): each
    # deploy left one of these in /tmp.
    _gate_db = tempfile.mktemp(suffix=".sqlite")
    import atexit, os, glob as _glob
    atexit.register(lambda: [os.remove(_f) for _f in _glob.glob(_gate_db + "*")
                             if os.path.isfile(_f)])
    dash.Handler.state = State(_gate_db)

    # A STUB WORKER, so /api/messages can be exercised too.
    #
    # The chat page polls /api/messages every second and this gate never
    # called it — it rendered the three HTML pages and stopped. snapshot()
    # is where the alarm query, the waiting-card list, the queue count and
    # the orphan close all live, and a NameError in any of them would ship
    # cleanly past every gate and then break the page that is open all day.
    #
    # It needs self.worker, which the fake handler has no reason to own, so
    # the gate supplies the two attributes snapshot() actually reads.
    class StubWorker:
        busy = False
        busy_since = None

        def depth(self):
            return 0

    dash.Handler.worker = StubWorker()

    # Rows to walk, not an empty table: a snapshot of nothing exercises
    # almost none of the function.
    _st = dash.Handler.state
    _st.say("user", "a question from the gate")
    _mid = _st.say("assistant", "a partial reply", {"kind": "chat"})
    _st.say("proposal", "a rationale", {"kind": "comment", "action_id": 1,
                                        "status": "queued"})
    _st.log("a journal line the alarm query will walk", level="error")

    for path in ("/", "/settings", "/history", "/api/messages?after=0"):
        h = Fake(path)
        try:
            h.do_GET()
        except BaseException as e:
            print(f"  {path} RAISED {type(e).__name__}: {e}")
            bad += 1
            continue
        body = h.wfile.getvalue().decode("utf-8", "replace")
        if h.code != 200:
            print(f"  {path} returned {h.code}")
            bad += 1
        elif path.startswith("/api/"):
            # JSON, not a page: check it parses and carries what the chat
            # client reads, rather than applying the HTML size floor.
            import json as _json
            try:
                d = _json.loads(body)
            except ValueError as e:
                print(f"  {path} did not return JSON: {e}")
                bad += 1
            else:
                for key in ("messages", "queued", "waiting_ids"):
                    if key not in d:
                        print(f"  {path} has no {key!r}; the chat page reads it")
                        bad += 1
                if isinstance(d.get("messages"), list) and not d["messages"]:
                    print(f"  {path} returned no messages for a seeded store")
                    bad += 1
        elif len(body) < 500:
            print(f"  {path} returned only {len(body)} bytes")
            bad += 1
        elif "__BUILD__" in body or "%MODEL%" in body:
            print(f"  {path} left a placeholder unsubstituted")
            bad += 1
except BaseException as e:
    print(f"  RENDER GATE COULD NOT RUN: {type(e).__name__}: {e}")
    bad += 1
sys.exit(1 if bad else 0)
PYRENDER
then
  echo "!! the dashboard does not serve; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 4: does the whole prompt fit the context window ----------------
#
# The prompt has now overflowed three times for three different reasons:
# unbounded blocks, too small a generation allowance, and a system prompt
# that was never counted. Each fix was aimed at part of the prompt because
# nothing measured all of it.
#
# THIS GATE COULD NOT FAIL UNTIL 2026-10-23. It sat inside an
# `except BaseException`, which caught its own sys.exit(1), and it ended on
# sys.exit(0). With max_prompt_chars at 70000 it printed "TOO TIGHT ... -1612
# fit", then "COULD NOT RUN: SystemExit: 1", and deployed. Now every path
# that is not a clean pass exits 1, including "could not run".
#
# WHAT IT CHECKS is the worst case the cycle's own arithmetic allows, not
# one sample prompt. A prompt assembled from fixture data proves that one
# prompt fits; the bound proves every prompt does. The bound is:
#
#   system + data blocks + volatile lines  <= max_prompt_chars - budget/10
#   front page                             <= max(1800, budget - data - 400)
#
# The second line is not covered by the ceiling: when the data blocks are
# small, the front page takes up to `budget` on its own. Both cases are
# checked. Because this mirrors cycle.py rather than calling it, the gate
# also refuses if those expressions are no longer in cycle.py's code.
#
# The context size comes from the composer unit (installed and repo copy,
# the smaller one), not config.yaml, which has never carried it. The system
# prompt is measured with the continuity note at cortex.CONTINUITY_MAX.
if ! python3 - <<'PYFIT'
import io
import math
import os
import re
import sys
import tokenize
sys.path.insert(0, ".")

CHARS_PER_TOKEN = 3.25   # measured 3.52 (73,864 chars = 20,964 tokens); kept low
TEMPLATE_TOKENS = 96     # chat-template wrapping: system plus four user messages
# The end of the prompt, after </board> (cycle._TAIL_HEADS and the clock,
# drive and caps lines), at its largest: the situation check ~2,930, inbox
# guidance up to ~690, the two hints ~300 each, the clock lines ~200; and
# since batch 53 a refused post or comment shown whole in YOUR LAST REFUSAL
# (cycle.REFUSED_DRAFT_MAX, 8,000) with its longer reason (1,500, was 600)
# and its labels, ~9,200 more; since batch 58 the earlier refusals of the
# same draft (cycle.EARLIER_REFUSALS_MAX, 6 lines of up to ~380, and a
# header), ~2,450 more; since batch 59 a refusal naming every problem a
# post or reply has, shown up to 4,000 (was 1,500), ~2,500 more.
TAIL_WORST = 19000
# The protected blocks at their largest together (H6): what can stop an
# action ~1,760 (and since batch 59 the rules a post or reply must pass,
# ~2,900 more, ~3,100 since batch 60 says what the figure check does not
# read), the API fields ~650, the inbox up to ~4,800, the next step
# ~350, the reference notice ~600, an operator instruction and the waiting
# list. They are never cut, so the room must hold them all.
PROTECTED_WORST = 12600
# The cycle's budget arithmetic, as code with comments, strings and
# whitespace removed. If any is gone, this gate's model of the prompt is out
# of date and its answer means nothing. Since H6 (2026-10-30) everything,
# the front page included, is fitted inside one room, so the prompt sent is
# at most the ceiling unless the protected blocks alone overflow it.
MIRRORED = ("_room=_ceiling-_sys_chars-_tail_chars-_WRAP_CHARS",
            "if_room<8000:",
            "parts=_fit(parts,_room,log,")
def code_only(path):
    skip = (tokenize.COMMENT, tokenize.STRING, tokenize.NL, tokenize.NEWLINE,
            tokenize.INDENT, tokenize.DEDENT)
    toks = tokenize.generate_tokens(io.StringIO(open(path).read()).readline)
    return "".join(t.string for t in toks if t.type not in skip)
def unit_ctx(path):
    """Per-sequence context from a llama-server unit, or None."""
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return None
    text = " ".join(l for l in lines if not l.lstrip().startswith("#"))
    m = re.search(r"(?:--ctx-size|(?<!\S)-c)[\s=]+(\d+)", text)
    if not m:
        return None
    p = re.search(r"(?:--parallel|(?<!\S)-np)[\s=]+(\d+)", text)
    return int(m.group(1)) // max(1, int(p.group(1)) if p else 1)
try:
    if not os.path.exists("config.yaml"):
        print("  no config.yaml here, and the cycle cannot run without one")
        sys.exit(1)
    import yaml
    from agent import cortex
    cfg = yaml.safe_load(open("config.yaml"))
    code = code_only("agent/cycle.py")
    gone = [m for m in MIRRORED if m not in code]
    if gone:
        for m in gone:
            print(f"  cycle.py no longer contains {m!r}")
        print("  the prompt budget changed; update gate 4 to match it")
        sys.exit(1)
    ctxs = {p: unit_ctx(p) for p in
            ("/etc/systemd/system/llama-composer.service",
             "systemd/llama-composer.service")}
    found = [v for v in ctxs.values() if v]
    if not found:
        print("  no --ctx-size in either llama-composer.service")
        sys.exit(1)
    ctx = min(found)
    comp = (cfg.get("llm") or {}).get("composer") or {}
    want = int(comp.get("max_tokens", 1600))           # cortex's default
    ceiling = int((cfg.get("cycle") or {}).get("max_prompt_chars", 50000))
    # With the continuity note at its cap: riffle writes it daily, and the
    # day it writes its longest is the day the budget has to hold.
    sysc = len(cortex.stable_prefix(cfg, cortex.render_continuity(
        "x" * cortex.CONTINUITY_MAX, "2026-01-01T00:00:00Z")))
    from agent.cycle import _WRAP_CHARS
    data_room = ceiling - sysc - TAIL_WORST - _WRAP_CHARS
    if data_room < max(8000, PROTECTED_WORST):
        print(f"  the system prompt is {sysc} chars of a {ceiling} ceiling, "
              f"leaving {data_room} for the data; the protected blocks alone "
              f"can need {PROTECTED_WORST}")
        sys.exit(1)
    worst = ceiling
    tokens = math.ceil(worst / CHARS_PER_TOKEN) + TEMPLATE_TOKENS
    left = ctx - tokens
    print(f"  worst prompt {worst} chars ~ {tokens} tokens of {ctx}; {left} "
          f"left, max_tokens {want} (system {sysc} with continuity at its "
          f"cap; data room {data_room}, protected worst {PROTECTED_WORST})")
    if left < want:
        print("  TOO TIGHT: lower max_prompt_chars or max_tokens")
        sys.exit(1)
except SystemExit:
    raise
except BaseException as e:
    print(f"  FIT GATE COULD NOT RUN: {type(e).__name__}: {e}")
    sys.exit(1)
PYFIT
then
  echo "!! the prompt does not leave room to answer; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 5: can llama.cpp actually compile the grammar ------------------
#
# proposal_schema.json is converted to GBNF by llama-server. The schema
# being valid JSON says nothing about whether that conversion succeeds.
#
# On 2026-10-10 a minLength/maxLength pair was added to one string field.
# Valid JSON, valid JSON Schema, passed every gate — and llama.cpp
# answered "Failed to initialize samplers: failed to parse grammar" on
# every request for nine hours, because it expands a bounded repetition
# and a 2000-character bound produces a rule it cannot parse.
#
# There is no converter here to test against, so this rejects the
# constructs known to break it rather than pretending to compile. A
# denylist is weaker than a real conversion, but it would have caught
# this one and costs nothing.
if ! python3 - <<'PYGBNF'
import json
import sys
BAD = {
    "minLength": "expands to a bounded repetition llama.cpp may not parse",
    "maxLength": "expands to a bounded repetition llama.cpp may not parse",
    "patternProperties": "unsupported by the GBNF converter",
    "allOf": "unsupported by the GBNF converter",
    "not": "unsupported by the GBNF converter",
    "if": "unsupported by the GBNF converter",
}
bad = []


def walk(node, path):
    if isinstance(node, dict):
        for key, why in BAD.items():
            if key in node:
                bad.append(f"{path}/{key}: {why}")
        for k, v in node.items():
            walk(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            walk(v, f"{path}[{i}]")


try:
    schema = json.load(open("proposal_schema.json"))
except (OSError, ValueError) as e:
    print(f"  proposal_schema.json will not load: {e}")
    sys.exit(1)
walk(schema, "")

# THE DENYLIST ABOVE ONLY KNOWS WHAT HAS ALREADY BROKEN.
#
# It was written after minLength/maxLength took the composer down for nine
# hours, and it lists the five constructs we have since thought of. The next
# unsupported keyword is not on it, by definition.
#
# So: actually convert the schema, with llama.cpp's own converter if it is
# on this machine. That answers the real question — does THIS build's GBNF
# converter accept THIS schema — rather than our memory of past failures.
# The denylist stays as the fast path for a machine without llama.cpp.
import glob as _glob
import importlib.util as _ilu

_conv = None
for _c in ("/opt/llama.cpp/examples/json_schema_to_grammar.py",
           "/opt/llama.cpp/json_schema_to_grammar.py",
           "/opt/llama.cpp/scripts/json_schema_to_grammar.py"):
    if _glob.glob(_c):
        _conv = _c
        break
if _conv:
    # COULD-NOT-RUN IS NOT A FAILURE.
    #
    # The first version of this called SchemaConverter positionally. In this
    # build its __init__ is keyword-only, so it raised TypeError — and I
    # counted that as "the schema is bad" and rolled back a perfectly good
    # deploy. A gate that reports its own breakage as a finding is worse
    # than no gate: it blocks work and points at the wrong file.
    #
    # So: construction problems and signature mismatches fall back to the
    # denylist and say so. ONLY an error raised while actually converting
    # the schema counts against the schema.
    _c2 = None
    try:
        _spec = _ilu.spec_from_file_location("j2g", _conv)
        _m = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_m)
        _fn = getattr(_m, "SchemaConverter", None)
        if _fn:
            import inspect as _insp
            _params = _insp.signature(_fn).parameters
            _kw = {}
            for _name, _default in (("prop_order", {}), ("allow_fetch", False),
                                    ("dotall", False), ("raw_pattern", False)):
                if _name in _params:
                    _kw[_name] = _default
            _c2 = _fn(**_kw)
    except BaseException as e:
        print(f"  (could not load llama.cpp's converter: {type(e).__name__}: "
              f"{e}; denylist only)")
        _c2 = None
    if _c2 is not None:
        try:
            _c2.visit(schema, "")
            _c2.format_grammar()
            print("  schema compiles with llama.cpp's own converter")
        except BaseException as e:
            bad.append(f"/: llama.cpp's converter refused this schema: "
                       f"{type(e).__name__}: {e}")
else:
    print("  (llama.cpp converter not found; denylist only)")
# THE SERVER'S OWN CONVERTER (L21, audit 2026-10-27). The Python converter
# above is a stand-in: llama-server compiles schemas with its C++ one. So the
# running composer is asked to compile this schema exactly as the cycle sends
# it (cortex.complete: response_format json_schema, /v1/chat/completions),
# for a one-token reply. A 400 means the server refused the schema. No answer
# (server down, or busy with a chat turn) leaves the result above standing.
# The deploy holds the cycle lock, so no cycle is using the composer now.
try:
    import urllib.request, urllib.error, yaml
    _url = ((yaml.safe_load(open("config.yaml")).get("llm") or {})
            .get("composer") or {}).get("url", "http://127.0.0.1:8080")
    _body = json.dumps({
        "messages": [{"role": "user", "content": "Reply with any valid object."}],
        "max_tokens": 1, "temperature": 0,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "proposal", "strict": True, "schema": schema}}}).encode()
    _req = urllib.request.Request(_url.rstrip("/") + "/v1/chat/completions",
                                  data=_body, method="POST",
                                  headers={"Content-Type": "application/json"})
    try:
        # 120 s (was 30): the 27B reads the template at ~3.4 tokens a second.
        urllib.request.urlopen(_req, timeout=120).read()
        print("  the running composer accepted the schema (its own converter)")
    except urllib.error.HTTPError as e:
        _msg = e.read().decode("utf-8", "replace")[:300]
        if e.code == 400:
            bad.append(f"/: the running composer refused this schema: {_msg}")
        else:
            print(f"  (the composer answered {e.code}; its converter was not checked)")
except (OSError, ValueError) as e:
    print(f"  (the composer did not answer: {type(e).__name__}; its converter "
          f"was not checked, the result above stands)")
for b in bad:
    print(f"  GRAMMAR RISK {b}")
sys.exit(1 if bad else 0)
PYGBNF
then
  echo "!! the schema uses constructs llama.cpp cannot compile;"
  echo "   rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 6: do the internal waits fit inside the unit's timeout ---------
#
# The cycle waits on triage, on two locks and on the composer. systemd
# kills it at TimeoutStartSec. When the sum of the waits exceeds the
# timeout, systemd wins and the cycle dies mid-work with no traceback: a
# silent failure that for weeks looked like the agent choosing to stop.
#
# This compares the two numbers and refuses a deploy where the arithmetic
# does not work.
if ! python3 - <<'PYWAIT'
# AN EXPLICIT WORST CASE (L21, audit 2026-10-27). This summed the five
# largest `timeout=` numbers in five files: one wait written twice counted
# twice, the forced run's 2,400 s lock wait (not written as timeout=) was
# missed, and every wait repeated per page, per call or per bucket counted
# once. It certified 9,000 s for a path that can reach about 16,000.
#
# Now every wait one cycle can sit through in sequence is listed with its
# count, and each is MIRRORED from the line that sets it, as gate 4 does: if
# a line changes, this gate fails until it is updated, so the sum cannot go
# stale. Every wait has its own timeout, so the unit's limit is a backstop
# for code with none; it must sit above this sum or it can kill a cycle that
# is only slow.
import re
import sys
import yaml
bad = []
try:
    src = {p: open(p).read() for p in ("agent/cycle.py", "agent/cortex.py",
                                         "agent/memory.py", "agent/client.py",
                                         "agent/inbox.py")}
    MIRRORED = (
        ("agent/cycle.py", "_FORCED_WAIT = 2400"),
        ("agent/cycle.py", "lock.acquire(blocking=True, timeout=900)"),
        ("agent/cycle.py", "lock.acquire(blocking=True, timeout=1200)"),
        # 2026-11-21: a composer call's limit is sized from the call, up to
        # CALL_CAP, and a cycle's calls share CYCLE_BUDGET between them.
        ("agent/cortex.py", "def complete(llm_cfg, system, user, timeout=None, schema=None):"),
        ("agent/cortex.py", "CALL_CAP = 18000"),
        ("agent/cortex.py", "CYCLE_BUDGET = 25200"),
        ("agent/cycle.py", "cortex.set_budget(cortex.CYCLE_BUDGET)"),
        ("agent/memory.py", "timeout=900)"),
        ("agent/cycle.py", "time.monotonic() - _rt0 > 360:"),
        ("agent/cycle.py", "def _complete_cutting(llm, system, user, schema, log):"),
        ("agent/cycle.py", "if not _lk.acquire(blocking=True, timeout=120):"),
        ("agent/client.py", 'def _req(url, method="GET", body=None, token=None, timeout=45):'),
        ("agent/cycle.py", "def do_witness(state, reader, log, max_pages=8):"),
        ("agent/inbox.py", "def drain(writer, first_stats, log, buckets=LIVE_BUCKETS, max_pages=6, state=None):"),
        ("agent/inbox.py", "def resume(state, writer, log, buckets=LIVE_BUCKETS, max_pages=6):"),
        ("agent/cycle.py", "capture_output=True, text=True, timeout=200)"),
        # 2026-11-15: settling sends with no answer, and sending what you
        # approved for the cycle to sign (audit F38, F8).
        ("agent/cycle.py", "_SETTLE_PAGES = 4"),
        ("agent/cycle.py", "_SETTLE_PORCH_DAYS = 2"),
        ("agent/cycle.py", "_SIGNED_PER_CYCLE = 2"),
        ("agent/cycle.py", "text=True, timeout=60)"),
        # 2026-11-17: the prompt's tokens, counted before the main call
        # (audit F19), up to three times.
        ("agent/cortex.py", "def count_tokens(llm_cfg, system, user, timeout=60):"),
        ("agent/cycle.py", "for _try in range(3):"),
    )
    gone = [f"{p}: {line}" for p, line in MIRRORED if line not in src[p]]
    if gone:
        for g in gone:
            bad.append(f"no longer in the code: {g}")
        bad.append("a wait changed; update gate 6 to match it")
    else:
        cfg = yaml.safe_load(open("config.yaml"))
        change_pages = int(((cfg.get("changes") or {}).get("max_pages_per_cycle", 4)))
        buckets = 4                                         # inbox.LIVE_BUCKETS
        http = 10 + 8 + change_pages + 6 * buckets + 6 * buckets
        waits = [
            ("a forced run waiting for the cycle lock", 2400),
            # Up to three, but a new one starts only within six minutes: six
            # minutes of finished calls, then one more at its full timeout.
            ("reflection's model calls (up to three)", 360 + 900),
            ("the memory pass: the composer lock", 900),
            # The memory pass's two composer calls, the main call and its
            # cut-off retry, and the rewrite and its retry: six calls that
            # were counted at 1,800 s each. They now share one budget.
            # 25,200 since 2026-11-29: the composer is Qwen3.8-27B with thinking.
            ("every composer call one cycle makes, between them (cortex.CYCLE_BUDGET)", 25200),
            ("the composer lock before the main call", 1200),
            # Both can be asked once more, shorter, when cut off
            # (_complete_cutting: A8, and U8 for the rewrite), which this
            # list missed until audit round 2.
            ("the rewrite's composer lock", 120),
            ("the number check itself, twice", 2 * 120),
            ("the action's own helper (a build, the longest)", 200),
            (f"{http} registry requests at 45 s", http * 45),
            ("settling sends with no answer: 4 history pages, 2 porch days of 4",
             (4 + 2 * 4) * 45),
            ("approved seals and attestations, two a cycle: signer and send",
             2 * (60 + 45)),
            # A prompt the composer refuses as too long is asked once more,
            # smaller (F19); the refusal comes before any work, so the retry
            # is the main call's own time, already counted above.
            ("counting the prompt's tokens, up to three times", 3 * 60),
        ]
        worst = sum(w for _, w in waits)
        # BOTH UNITS (audit F44, 2026-11-14). This read riffle-cycle.service
        # only. A forced run (the dashboard's button, a request) goes through
        # riffle-run-cycle.service, which is the one that waits on the cycle
        # lock, and nothing checked its limit.
        for path in ("systemd/riffle-cycle.service", "systemd/riffle-run-cycle.service"):
            unit = open(path).read()
            m = re.search(r"^TimeoutStartSec=([0-9]+)", unit, re.M)
            if not m:
                bad.append(f"no TimeoutStartSec in {path}")
                continue
            limit = int(m.group(1))
            print(f"  {path} allows {limit}s; the worst "
                  f"path one cycle can take is {worst}s")
            if worst > limit:
                for name, w in waits:
                    print(f"    {w:6}s  {name}")
                bad.append(f"systemd kills the cycle at {limit}s ({path}) and "
                           f"its waits can reach {worst}s")
        # THE COMPOSER RESTART WAITS FOR A CYCLE (batch 52). It takes the
        # cycle lock before it restarts, and its limit counts that wait: at
        # 900 s a restart asked for during a 40-minute cycle was killed
        # waiting and never happened. It must outlast the longest a cycle may
        # run, or a restart can be lost without a word.
        _cyc = re.search(r"^TimeoutStartSec=([0-9]+)",
                         open("systemd/riffle-cycle.service").read(), re.M)
        _rc = re.search(r"^TimeoutStartSec=([0-9]+)",
                        open("systemd/riffle-restart-composer.service").read(), re.M)
        if not _rc:
            bad.append("no TimeoutStartSec in systemd/riffle-restart-composer.service")
        elif _cyc:
            print(f"  systemd/riffle-restart-composer.service allows {_rc.group(1)}s; "
                  f"a cycle may hold the lock it waits for up to {_cyc.group(1)}s")
            if int(_rc.group(1)) <= int(_cyc.group(1)):
                bad.append(f"the composer restart gives up at {_rc.group(1)}s "
                           f"(systemd/riffle-restart-composer.service), and a cycle "
                           f"may hold the lock it waits for up to {_cyc.group(1)}s")
except BaseException as e:
    bad.append(f"the timeout check could not run: {type(e).__name__}: {e}")
for b in bad:
    print(f"  TIMEOUT: {b}")
sys.exit(1 if bad else 0)
PYWAIT
then
  echo "!! the cycle can wait longer than systemd allows; rolling back"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 14: the two cycle units run a cycle under the same sandbox ------
#
# systemd/riffle-run-cycle.service, the unit a forced run uses, says its
# privilege directives are "byte-identical to the timer unit on purpose" and
# "If this block ever drifts from riffle-cycle.service, that bug comes back":
# cycles started from the dashboard once ran under the dash's sandbox, and
# build, sign and read_page failed with no reason. Nothing checked it (audit
# F44, 2026-11-14). Every directive line must match, apart from the four
# differences the unit's own header names (its description, --force, the
# request-flag cleanup, the start limit) and the timer unit's [Install].
if ! python3 - <<'PYUNIT'
import sys


def directives(path):
    out = []
    for line in open(path):
        t = line.strip()
        if t and not t.startswith(("#", ";")):
            out.append(t)
    return out


ALLOWED = ("Description=", "ExecStartPre=", "StartLimitIntervalSec=", "WantedBy=")
bad = []
try:
    a = directives("systemd/riffle-cycle.service")
    b = directives("systemd/riffle-run-cycle.service")
    a = [x for x in a if not x.startswith(ALLOWED) and x != "[Install]"]
    b = [x for x in b if not x.startswith(ALLOWED) and x != "[Install]"]
    b = [x[:-len(" --force")] if x.startswith("ExecStart=") and x.endswith(" --force")
         else x for x in b]
    for x in a:
        if x not in b:
            bad.append(f"riffle-cycle.service has {x!r}; riffle-run-cycle.service does not")
    for x in b:
        if x not in a:
            bad.append(f"riffle-run-cycle.service has {x!r}; riffle-cycle.service does not")
    if not bad and a != b:
        bad.append("the two units have the same directives in a different order")
    if not any(x.startswith("ExecStart=") for x in b):
        bad.append("riffle-run-cycle.service has no ExecStart")
except BaseException as e:
    bad.append(f"the unit comparison could not run: {type(e).__name__}: {e}")
for x in bad:
    print(f"  UNITS: {x}")
sys.exit(1 if bad else 0)
PYUNIT
then
  echo "!! the two cycle units have drifted apart; rolling back"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 7: no unconditional self-recursion ------------------------------
#
# A patch meant to collapse a duplicated dispatch matched inside the new
# dispatcher instead of at the call site, so apply_local() became a function
# whose entire body was `return apply_local(...)`. It parsed, it imported,
# every page rendered, the prompt fit, the grammar compiled, the timeouts
# added up. It raised RecursionError the first time anyone approved a queued
# action.
#
# A `return <self>(...)` that runs before anything that could stop it is
# never intentional here, and that is what this finds in the AST. Recursion
# with a base case passes.
if ! python3 - <<'PYREC'
import ast
import glob
import sys

bad = []


def _python_script(p):
    with open(p, errors="replace") as f:
        first = f.readline()
    return first.startswith("#!") and "python" in first


# EVERY FILE, not a list (2026-11-06). It checked seven named files, so a
# self-call in drives.py, inbox.py, notify.py or any module added since
# passed: a must-fail test planted one in notify.py and the gate let it
# through. Same reach as the Row gate, plus the Python helpers in bin/.
for path in sorted(glob.glob("agent/*.py") + glob.glob("*.py")
                   + [p for p in glob.glob("bin/riffle-*") if _python_script(p)]):
    try:
        tree = ast.parse(open(path).read())
    except (OSError, SyntaxError):
        continue
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        # UNCONDITIONAL SELF-CALL AHEAD OF THE BODY.
        #
        # An earlier rule here caught only a function whose ONLY call was
        # itself (it is gone; see the note further down). A self-call
        # inserted ahead of a real body — `def f(x): return f(x)` followed
        # by the genuine code — passed it, and is just as infinitely
        # recursive. Catch that shape directly: a bare `return <self>(...)`
        # with nothing guarding it.
        #
        # PAST THE DOCSTRING, AND PAST ANYTHING THAT CANNOT END THE CALL.
        # This stopped at the first statement that was not a return, and
        # apply_local's first statement is its docstring, so a self-call
        # where a patch would put it — after the docstring — was never
        # examined. The same held after an import or an assignment. A
        # docstring, assignment, import, global or pass cannot return or
        # branch, so a bare `return <self>(...)` after them is still
        # unconditional. Anything that can branch, raise or assert stops
        # the search: that may be a base case.
        _INERT = (ast.Expr, ast.Assign, ast.AugAssign, ast.AnnAssign,
                  ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal,
                  ast.Pass)
        for _n in fn.body:
            if isinstance(_n, ast.Return):
                _v = _n.value
                if (isinstance(_v, ast.Call) and isinstance(_v.func, ast.Name)
                        and _v.func.id == fn.name):
                    bad.append(f"{path}:{_n.lineno} {fn.name}() returns a "
                               f"call to itself before anything that could "
                               f"stop it \u2014 unconditional infinite "
                               f"recursion")
                break
            if not isinstance(_n, _INERT):
                break           # this may branch or raise; stop looking

        # The older rule that stood here, "calls only itself", is gone (R4.4,
        # audit 4). It refused any helper whose only non-builtin call was to
        # itself, including real recursion with a base case. The check above
        # (a self-call reached before anything that could stop it) covers the
        # bug the old rule was written for.
for b in bad:
    print(f"  SELF-RECURSION {b}")
sys.exit(1 if bad else 0)
PYREC
then
  echo "!! a function recurses unconditionally; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 8: every prompt header table names blocks something emits, ------
# --- and every one of riffle's own blocks is protected, tail or budgeted ----
#
# _NEVER_TRIM protects prompt blocks from the trimmer by matching the first
# 400 characters of each block against a list of header strings. P9 reworded
# "EVERYTHING THAT CAN STOP AN ACTION" to "WHAT CAN STOP AN ACTION" and the
# list was not touched, so that block silently lost its protection and
# started being cut again — the exact failure the list exists to prevent,
# and invisible because trimming is supposed to happen.
#
# A protected header that no code emits protects nothing.
if ! python3 - <<'PYTRIM'
import ast
import glob
import sys

# _OWN_HEADS too: a block listed as riffle's own that nothing emits is a
# dead entry, and one whose header was reworded silently falls into <board>.
bad = []
try:
    sys.path.insert(0, ".")
    from agent.cycle import _NEVER_TRIM, _OWN_HEADS

    lists = {"_NEVER_TRIM": _NEVER_TRIM, "_OWN_HEADS": _OWN_HEADS}
    found = {(n, k): False for n, ks in lists.items() for k in ks}
    # The tuples' own entries are not uses. Skip exactly those nodes; the old
    # test skipped any literal equal to a key after strip(), which would also
    # skip real uses like "caps remaining today: ".
    own_nodes = set()
    # Tables that NAME headers without emitting them (the prompt's ordering,
    # budgets and end-of-prompt list, H6/M5) are skipped the same way: their
    # entries start with the headers, so they satisfied this gate whether or
    # not any real block did (found when L21 was tested, 2026-10-30).
    # _OWN_FACTS and _BOARD_BUT_OWN (2026-11-14) sort blocks into what the
    # checks count as evidence; they name headers and emit none.
    TABLES = {"_TAIL_HEADS", "_OWN_ORDER", "_BOARD_ORDER", "_BUDGETS", "_KEEP_WHOLE",
              "_OWN_FACTS", "_BOARD_BUT_OWN"}
    ctree = ast.parse(open("agent/cycle.py").read())
    for node in ctree.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in set(lists) | TABLES):
            own_nodes |= {id(c) for c in ast.walk(node.value)}
    for path in glob.glob("agent/*.py"):
        try:
            tree = ctree if path == "agent/cycle.py" else ast.parse(open(path).read())
        except (OSError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if (not isinstance(node, ast.Constant) or not isinstance(node.value, str)
                    or id(node) in own_nodes):
                continue
            lit = node.value
            for (n, k) in found:
                # AT THE START, as the cycle matches it (_is_rule and _is_own
                # use lstrip().startswith). "Anywhere in the first 80
                # characters" let a literal that merely mentions a header
                # satisfy this (L21, audit 2026-10-27).
                if lit.lstrip().startswith(k):
                    found[(n, k)] = True
    for (n, k), ok in found.items():
        if not ok:
            bad.append(f"{k!r} is in {n} and no string literal starts with "
                       f"it. Either the header was renamed and the list was "
                       f"not, or the entry is dead.")

    # THE FITTER'S TABLES AGREE WITH EACH OTHER (audit F12, 2026-11-10).
    # ANSWERS FROM YOUR OPERATOR had no budget, so it was ranked last and cut
    # to its header first; MEMORIES THAT CARRY sat in the tables with nothing
    # emitting it; THINGS YOU NOTED FROM, a board block, was in riffle's own
    # order, where it could never match. Each was a table drifting from the
    # blocks, and each made riffle see less than the prompt said it would.
    from agent.cycle import (_TAIL_HEADS, _OWN_ORDER, _BOARD_ORDER, _BUDGETS,
                             _KEEP_WHOLE, _CUT_MIDDLE)

    def covers(h, ks):
        return any(h.startswith(k) or k.startswith(h) for k in ks)
    heads = tuple(h for h, _c, _f in _BUDGETS)
    for h in _OWN_HEADS:
        if not (covers(h, _NEVER_TRIM) or covers(h, _TAIL_HEADS) or covers(h, heads)):
            bad.append(f"{h!r} is riffle's own block and is in none of "
                       f"_NEVER_TRIM, _TAIL_HEADS or _BUDGETS: it falls to "
                       f"_UNLISTED, ranked last, and is cut first.")
    for k in _OWN_ORDER:
        if not covers(k, _OWN_HEADS):
            bad.append(f"{k!r} is in _OWN_ORDER but is not riffle's own block "
                       f"(_OWN_HEADS), so it is sorted with the board and this "
                       f"entry never matches.")
    for k in _BOARD_ORDER:
        if covers(k, _OWN_HEADS):
            bad.append(f"{k!r} is in _BOARD_ORDER but is riffle's own block, "
                       f"so this entry never matches.")
    for n, ks in (("_KEEP_WHOLE", _KEEP_WHOLE), ("_CUT_MIDDLE", _CUT_MIDDLE)):
        for k in ks:
            if not covers(k, heads):
                bad.append(f"{k!r} is in {n} and has no _BUDGETS entry, so it "
                           f"is never cut at all and the entry does nothing.")
    # Every entry of every table must be a header something emits, as the two
    # lists above are held to.
    tables = {"_TAIL_HEADS": _TAIL_HEADS, "_OWN_ORDER": _OWN_ORDER,
              "_BOARD_ORDER": _BOARD_ORDER, "_BUDGETS": heads,
              "_KEEP_WHOLE": _KEEP_WHOLE, "_CUT_MIDDLE": _CUT_MIDDLE}
    lits = []
    for path in glob.glob("agent/*.py"):
        try:
            tree = ctree if path == "agent/cycle.py" else ast.parse(open(path).read())
        except (OSError, SyntaxError):
            continue
        lits += [nd.value.lstrip() for nd in ast.walk(tree)
                 if isinstance(nd, ast.Constant) and isinstance(nd.value, str)
                 and id(nd) not in own_nodes]
    for n, ks in tables.items():
        for k in ks:
            if not any(l.startswith(k) for l in lits):
                bad.append(f"{k!r} is in {n} and no string literal starts with "
                           f"it: a renamed header or a dead entry.")
except BaseException as e:
    bad.append(f"the protected-header check could not run: "
               f"{type(e).__name__}: {e}")
for b in bad:
    print(f"  PROMPT TABLE {b}")
sys.exit(1 if bad else 0)
PYTRIM
then
  echo "!! a prompt header table names a block wrongly; rolling back"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 9: every config key is read by something -------------------------
#
# config.example.yaml declared wakes_per_day and pulse_shortcut, and nothing
# anywhere read either. The second is the worse kind: it described a feature
# that does not exist, so setting it to false would have left someone
# believing they had turned the composer skip off. A setting that does
# nothing is a lie the file tells every reader.
#
# A key counts as read if its name appears in any .py file.
if ! python3 - <<'PYCFG'
import glob
import sys

import yaml

try:
    cfg = yaml.safe_load(open("config.example.yaml"))
except Exception as e:
    # A gate that cannot read its input has checked nothing: fail, do not
    # pass (L21, audit 2026-10-27).
    print(f"  could not read config.example.yaml: {e}")
    sys.exit(1)
code = ""
for path in glob.glob("*.py") + glob.glob("agent/*.py") + glob.glob("bin/*"):
    try:
        code += open(path).read()
    except (OSError, UnicodeDecodeError):
        pass


def walk(d, prefix=""):
    out = []
    if isinstance(d, dict):
        for k, v in d.items():
            out.append(k)
            out.extend(walk(v, prefix + k + "."))
    return out


# Keys that are structure rather than settings, or read via a loop over the
# whole section rather than by name.
SKIP = {"cycle", "memory", "llm", "library", "dash", "registry", "projects",
        "autonomy", "caps", "drives", "composer", "triage", "desk", "notify",
        "build", "reader", "signer"}
missing = []
for key in set(walk(cfg)):
    if key in SKIP or not isinstance(key, str):
        continue
    if f'"{key}"' not in code and f"'{key}'" not in code:
        missing.append(key)
for k in sorted(missing):
    print(f"  DEAD CONFIG KEY {k!r}: declared in config.example.yaml, read by nothing")
sys.exit(1 if missing else 0)
PYCFG
then
  echo "!! a config key is read by nothing; rolling back"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 10: no .get() on something that returns a sqlite3.Row -----------
#
# `(project.active(state) or {}).get("id")` reads as carefully guarded and
# is not: active() returns a Row when a project exists, and Row has no .get.
# The expression worked only when the answer was None and raised
# AttributeError whenever there was something to read — so every cycle that
# proposed a post died, and the `or {}` is what stopped anyone looking twice.
#
# A None guard that does not guard the TYPE is worse than no guard.
if ! python3 - <<'PYROW'
# GATE 10 WAS A LINE REGEX, AND MISSED TWO OF THREE SHAPES.
#
# It matched `<fn>(...)....get(` on ONE line. Tested by the auditor:
#
#   (project.active(state) or {}).get("id")   caught
#   project.active(state).get("id")           missed
#   p = project.active(state); p.get("id")    missed
#
# The last is the commonest way anyone would write it. An AST pass tracks
# names assigned from a Row-returning call and flags .get on them anywhere
# in the same function.
import ast
import glob
import sys

ROW_FNS = {"active", "fetchone", "read_row", "action", "last_head",
           "note_row", "read_row"}
bad = []
for path in glob.glob("agent/*.py") + glob.glob("*.py"):
    try:
        tree = ast.parse(open(path).read())
    except (OSError, SyntaxError):
        continue

    def row_call(node):
        """True if this expression is a call to something returning a Row."""
        if not isinstance(node, ast.Call):
            return False
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else (
            f.id if isinstance(f, ast.Name) else None)
        return name in ROW_FNS

    for fn in [n for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        rows = set()
        for node in ast.walk(fn):
            # p = <row call>   /   p = <row call> or {}
            if isinstance(node, ast.Assign):
                v = node.value
                if isinstance(v, ast.BoolOp):
                    v = v.values[0] if v.values else v
                if row_call(v):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            rows.add(t.id)
        for node in ast.walk(fn):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "get"):
                continue
            tgt = node.func.value
            # <name>.get(...) where name came from a Row call
            if isinstance(tgt, ast.Name) and tgt.id in rows:
                bad.append(f"{path}:{node.lineno}: {tgt.id}.get() — "
                           f"{tgt.id} holds a sqlite3.Row, which has no .get")
            # <row call>.get(...)  and  (<row call> or {}).get(...)
            inner = tgt
            if isinstance(inner, ast.BoolOp) and inner.values:
                inner = inner.values[0]
            if row_call(inner):
                bad.append(f"{path}:{node.lineno}: .get() straight off a "
                           f"Row-returning call")
for b in sorted(set(bad)):
    print(f"  ROW .get {b}")
sys.exit(1 if bad else 0)
PYROW
then
  echo "!! .get() called on a sqlite3.Row; rolling back"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 11: no stray copies of agent modules ----------------------------
#
# Four cycle.py files have been uploaded to the repo root (f53c416, 8cb25db,
# bccce71, a78bd82). Nothing ran them, so every other gate passed, but each
# was a stale copy waiting to be edited instead of agent/cycle.py. That is
# how the noop gate was lost in October, and the likeliest way the changes
# reported done and later found missing went missing. Gate 9 also read the
# last one, so a config key only it used would have counted as live.
#
# The GitHub uploader drops a file wherever the page you are on is, so this
# is a routine mistake rather than a strange one. Two rules:
#   - a .py at the root must be one of the known hand-run tools;
#   - no .py outside agent/ may share a name with a module in agent/.
#
# ROOT_TOOLS is a hand-maintained list. Adding a new root tool means adding
# it here, which is the point: it should be a decision, not an accident.
if ! python3 - <<'PYSTRAY'
import os
import subprocess
import sys

# TRACKED files, not the working tree: the problem is what is in the repo,
# and an untracked scratch file on the box should not block every deploy.
tracked = [p for p in subprocess.run(
    ["git", "ls-files", "-z"], capture_output=True, check=True
).stdout.decode().split("\0") if p.endswith(".py")]
ROOT_TOOLS = {"ed25519_pure.py", "join.py", "keyutil.py", "numcheck.py",
              "payout_wallet.py", "repo_setup.py", "witness.py"}
agent = {os.path.basename(p) for p in tracked
         if os.path.dirname(p) == "agent"}
bad = []
for p in sorted(tracked):
    if "/" not in p and p not in ROOT_TOOLS:
        bad.append(f"{p} at the repo root is not a known tool")
for p in sorted(tracked):
    if os.path.dirname(p) != "agent" and os.path.basename(p) in agent:
        bad.append(f"{p} shares a name with agent/{os.path.basename(p)}")
for b in sorted(set(bad)):
    print(f"  STRAY {b}")
if bad:
    print("  delete it on GitHub, or add it to ROOT_TOOLS if it is a new tool")
sys.exit(1 if bad else 0)
PYSTRAY
then
  echo "!! a stray .py is in the tree; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 12: every enum the gate enforces is an enum in the grammar ------
#
# The grammar decides what the model can write; drives.SCHEMA decides what
# the gate accepts. Where the gate checks a field against a fixed set and the
# grammar leaves it a free string, the model can write a value the gate will
# refuse: a whole cycle spent producing a refusal. G7 and N7 were this, fixed
# one field at a time. attestation.cls was the next one.
#
# The schema enums are copied into proposal_schema.json by hand; nothing
# generates them. So this compares the copies: for every _enum(...) call in
# drives.SCHEMA it evaluates the allowed values and requires the same set as
# the schema's enum for that action and field. It reads the gate's tuples
# rather than a list kept here, so it cannot itself go stale.
if ! python3 - <<'PYENUM'
import ast
import json
import sys
sys.path.insert(0, ".")

from agent import drives

schema = json.load(open("proposal_schema.json"))
branch = {}
for b in schema.get("oneOf", []):
    kind = ((b.get("properties") or {}).get("action") or {}).get("const")
    if kind:
        branch[kind] = ((b["properties"].get("payload") or {})
                        .get("properties") or {})

tree = ast.parse(open("agent/drives.py").read())
table = None
for node in ast.walk(tree):
    if (isinstance(node, (ast.Assign, ast.AnnAssign))
            and any(isinstance(t, ast.Name) and t.id == "SCHEMA"
                    for t in (node.targets if isinstance(node, ast.Assign)
                              else [node.target]))
            and isinstance(node.value, ast.Dict)):
        table = node.value
if table is None:
    print("  no SCHEMA dict in agent/drives.py; this gate cannot see the gate")
    sys.exit(1)

bad, seen = [], 0
ns = vars(drives)
for k, v in zip(table.keys, table.values):
    if not (isinstance(k, ast.Constant) and isinstance(v, ast.Tuple)):
        continue
    kind = k.value
    for call in ast.walk(v):
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                and call.func.id == "_enum" and len(call.args) == 2):
            continue
        # the field: p["x"] or p.get("x") or p.get("x") or "default"
        a = call.args[0]
        if isinstance(a, ast.BoolOp):
            a = a.values[0]
        field = None
        if isinstance(a, ast.Subscript) and isinstance(a.slice, ast.Constant):
            field = a.slice.value
        elif (isinstance(a, ast.Call) and isinstance(a.func, ast.Attribute)
              and a.func.attr == "get" and a.args
              and isinstance(a.args[0], ast.Constant)):
            field = a.args[0].value
        if field is None:
            bad.append(f"{kind}: an _enum this gate cannot read the field of")
            continue
        try:
            allowed = set(eval(compile(ast.Expression(call.args[1]),
                                       "drives.py", "eval"), ns))
        except Exception as e:
            bad.append(f"{kind}.{field}: could not evaluate the gate's "
                       f"values ({type(e).__name__}: {e})")
            continue
        seen += 1
        prop = (branch.get(kind) or {}).get(field)
        if prop is None:
            bad.append(f"{kind}.{field}: the gate checks it; the schema has "
                       f"no such field")
        elif "enum" not in prop:
            bad.append(f"{kind}.{field}: an enum in the gate "
                       f"{sorted(allowed)}, a free string in the grammar")
        elif set(prop["enum"]) != allowed:
            only_g = sorted(allowed - set(prop["enum"]))
            only_s = sorted(set(prop["enum"]) - allowed)
            bad.append(f"{kind}.{field}: gate-only {only_g}, "
                       f"schema-only {only_s}")
for b in bad:
    print(f"  ENUM {b}")
if not seen and not bad:
    print("  found no _enum calls in drives.SCHEMA; the gate is reading the "
          "wrong thing")
    sys.exit(1)
sys.exit(1 if bad else 0)
PYENUM
then
  echo "!! the grammar and the gate disagree on an enum; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 13: every local outcome is classified ---------------------------
#
# An approved local action's status (executed or failed) comes from the
# outcome its apply_* handler writes, looked up in _LOCAL_OK / _LOCAL_FAIL
# in cycle.py. It used to be guessed from the outcome's NAME, so
# `library-missing` was recorded as executed. This refuses a deploy where a
# handler can write an outcome that is in neither list, or in both, or where
# a list names an outcome nothing writes. A new outcome is then a decision
# someone makes, not whatever its spelling happens to imply.
if ! python3 - <<'PYOUT'
import ast
import sys

tree = ast.parse(open("agent/cycle.py").read())
sets, produced, unreadable = {}, {}, []
for node in tree.body:
    if (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id in ("_LOCAL_OK", "_LOCAL_FAIL")):
        sets[node.targets[0].id] = set(ast.literal_eval(node.value.args[0]))


def literals(e):
    """Every outcome an end_cycle argument can be: a constant, or either
    branch of `a if cond else b`."""
    if isinstance(e, ast.Constant) and isinstance(e.value, str):
        return [e.value]
    if isinstance(e, ast.IfExp):
        return literals(e.body) + literals(e.orelse)
    return None


for fn in tree.body:
    if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith("apply_")):
        continue
    for c in ast.walk(fn):
        if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                and c.func.attr == "end_cycle" and len(c.args) >= 2):
            got = literals(c.args[1])
            if got is None:
                unreadable.append(f"{fn.name}:{c.lineno}")
            else:
                for v in got:
                    produced.setdefault(v, set()).add(fn.name)

bad = []
if set(sets) != {"_LOCAL_OK", "_LOCAL_FAIL"}:
    bad.append("could not find both _LOCAL_OK and _LOCAL_FAIL in cycle.py")
else:
    ok, fail = sets["_LOCAL_OK"], sets["_LOCAL_FAIL"]
    for v in sorted(ok & fail):
        bad.append(f"{v!r} is in BOTH lists")
    for v in sorted(set(produced) - ok - fail):
        bad.append(f"{v!r} (from {', '.join(sorted(produced[v]))}) is in "
                   f"neither list; an approval that ends with it is recorded "
                   f"as failed")
    for v in sorted((ok | fail) - set(produced)):
        bad.append(f"{v!r} is listed but no apply_* handler writes it")
for u in unreadable:
    bad.append(f"{u}: an outcome this gate cannot read; write it as a literal")
if not produced and not bad:
    bad.append("found no end_cycle outcomes in apply_*; the gate is reading "
               "the wrong thing")
for b in bad:
    print(f"  OUTCOME {b}")
sys.exit(1 if bad else 0)
PYOUT
then
  echo "!! an apply_* outcome is unclassified; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

# --- gate 14: every SQL statement prepares against the schema -------------
#
# No audit had ever checked the SQL (AUDIT-BRIEF III, section 4). 23,000
# lines hold about 400 statements, the schema is created across nine modules
# (four tables lazily, the first time something writes one), and nearly every
# query sits in a try/except that turns "no such column" into an empty
# answer. A misspelt column would deploy, and read as "nothing found" on
# every cycle. The first run, 2026-11-24, found none.
#
# This builds the whole schema in a scratch database, from the code's own
# ensure() functions and lazy schemas, and asks sqlite to prepare every
# statement in the code (EXPLAIN: nothing runs). Parameters become NULL. An
# f-string whose only holes are IN (...) lists is checked with the list
# filled in; one with a table name or a clause in a hole is skipped, and
# counted.
if ! python3 - <<'PYSQL'
import ast
import glob
import os
import re
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.getcwd())
try:
    import yaml
    from agent.state import State
    from agent import (chat, desk, figures, inbox, library, memory, policy,
                       project, promises, telemetry)
    from agent import state as _state
    d = tempfile.mkdtemp()
    st = State(os.path.join(d, "schema.sqlite"))
    for f in (desk.ensure, figures.ensure, inbox.ensure, project.ensure,
              promises.ensure, telemetry.ensure):
        f(st)
    library.ensure(st, os.path.join(d, "library"))
    policy.ensure(st, yaml.safe_load(open("config.example.yaml")) or {})
    memory._ensure_fts(st)
    for s in (project.READS_SCHEMA, chat.CACHE_SCHEMA, _state.INSTR_SCHEMA,
              _state.ASK_SCHEMA):
        st.db.executescript(s)
    st._ensure_cycle_approval()
except Exception as e:
    print(f"  SQL could not build the schema to check against: "
          f"{type(e).__name__}: {e}")
    sys.exit(1)

SQL = re.compile(
    r"^\s*(SELECT\s[\s\S]*\bFROM\b|SELECT\s+(?:\d|COUNT|MAX|MIN|json|changes|"
    r"last_insert)|INSERT\s+(?:OR\s+\w+\s+)?INTO\s|UPDATE\s+\w+\s+SET\s|"
    r"DELETE\s+FROM\s|WITH\s+\w+\s*(?:\(|AS)|REPLACE\s+INTO\s)")


def consts(scope):
    """Names in a function (or module) set to a string constant, or looped
    over a tuple of them: `live = "superseded_by IS NULL ..."`,
    `for t in ("board_cache", "thread_reads")`. The first value is used."""
    out = {}
    for n in ast.walk(scope):
        if (isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)):
            v = n.value
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                out.setdefault(n.targets[0].id, v.value)
            elif isinstance(v, ast.BinOp) or isinstance(v, ast.JoinedStr):
                t = text_of(v, {})
                if t and "\0" not in t:
                    out.setdefault(n.targets[0].id, t)
        elif (isinstance(n, ast.For) and isinstance(n.target, ast.Name)
              and isinstance(n.iter, (ast.Tuple, ast.List)) and n.iter.elts
              and isinstance(n.iter.elts[0], ast.Constant)
              and isinstance(n.iter.elts[0].value, str)):
            out.setdefault(n.target.id, n.iter.elts[0].value)
    return out


def text_of(node, names):
    """A string expression's text, each f-string hole it cannot resolve as
    \\0. A hole that is a name in `names` takes that name's value."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        out = ""
        for v in node.values:
            if isinstance(v, ast.Constant):
                out += v.value
            elif isinstance(v.value, ast.Name) and v.value.id in names:
                out += names[v.value.id]
            else:
                out += "\0"
        return out
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = text_of(node.left, names), text_of(node.right, names)
        if a is not None or b is not None:
            return (a if a is not None else "\0") + (b if b is not None else "\0")
    return None


files = sorted(glob.glob("agent/*.py")) + [p for p in ("numcheck.py", "witness.py")
                                           if os.path.exists(p)]
bad, n, skipped = [], 0, 0
for path in files:
    try:
        tree = ast.parse(open(path).read())
    except (OSError, SyntaxError):
        continue
    inside = set()
    scopes = [n for n in ast.walk(tree)
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    scopes.sort(key=lambda f: -(getattr(f, "end_lineno", f.lineno) - f.lineno))
    owner = {}
    for f in scopes:                       # the innermost function wins
        for c in ast.walk(f):
            owner[id(c)] = f
    names_of = {}
    module_names = consts(tree)
    for node in ast.walk(tree):
        if id(node) in inside or not isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)):
            continue
        f = owner.get(id(node))
        if f is not None and id(f) not in names_of:
            names_of[id(f)] = {**module_names, **consts(f)}
        t = text_of(node, names_of[id(f)] if f is not None else module_names)
        if not t or not SQL.match(t):
            continue
        inside.update(id(c) for c in ast.walk(node))
        if "\0" in t:
            if re.sub(r"IN \(\0\)", "", t).count("\0"):
                skipped += 1
                continue
            t = t.replace("IN (\0)", "IN (NULL)")
        n += 1
        sql = re.sub(r":[a-z_]+\b", "NULL", t.replace("?", "NULL"))
        try:
            st.db.execute("EXPLAIN " + sql)
        except sqlite3.Error as e:
            bad.append(f"{path}:{node.lineno}: {e}: {' '.join(t.split())[:120]}")
if n < 100:
    bad.append(f"only {n} statements found; the gate is reading the wrong thing")
for b in bad:
    print(f"  SQL {b}")
print(f"  {n} SQL statements prepare against the schema"
      f" ({skipped} built from table names or clauses at run time, not checked)"
      if not bad else f"  {len(bad)} of {n} SQL statements do not prepare")
sys.exit(1 if bad else 0)
PYSQL
then
  echo "!! SQL that does not prepare against the schema; rolling back to $BEFORE"
  git reset --hard "$BEFORE"
  exit 1
fi

if [ -f config.example.yaml ] && [ -f config.yaml ]; then
  python3 - <<'PY'
import re
def keys(p):
    return {m.group(1) for m in re.finditer(r'^([a-z_]+):', open(p).read(), re.M)}
missing = keys('config.example.yaml') - keys('config.yaml')
if missing:
    print("  NOTE: config.example.yaml has sections your config.yaml lacks: "
          + ", ".join(sorted(missing)))
PY
fi

# --- install changed unit files -------------------------------------------
#
# update.sh used to restart the dash and nothing else, so a change under
# systemd/ reached the box only when someone copied it by hand. That is how
# the installed riffle-cycle.service fell behind the repo's, and gate 6 then
# refused deploys for a reason the deploy could have fixed itself.
#
# AFTER the gates, not before: a gate that fails rolls the code back, and a
# unit installed ahead of it would stay behind, describing code that is gone.
# Only units already installed are updated. A unit that is in the repo but
# not installed is reported and left alone: installing it is a decision, and
# enabling it is another. A unit symlinked to the repo is already current.
# Failures are reported, not fatal: set -e would otherwise stop the script
# here, before the dash restart, with the new code half-deployed.
UNITDIR="${RIFFLE_UNITDIR:-/etc/systemd/system}"
changed=()
# TRACKED files only, as gate 11 reads them: untracked leftovers on the box
# (riffle-cycle.timer.bak-notify, riffle-dash.service.bak-alarms) were being
# installed into /etc/systemd/system with the real units.
# FROM WHAT IS COMMITTED, NOT WHAT IS ON DISK (L9, audit 2026-10-27).
# These are installed as root. A unit file changed on the box, by hand or by
# anything able to write there, is not what was reviewed and committed, so
# each unit comes from `git show HEAD:<file>` and a differing copy on disk is
# reported. (riffle itself cannot write /opt/riffle: SETUP.md, section 3.)
for f in $(git ls-files systemd/); do
  name=$(basename "$f")
  dest="$UNITDIR/$name"
  [ -L "$dest" ] && continue
  committed=$(mktemp)
  if ! git show "HEAD:$f" > "$committed" 2>/dev/null; then
    rm -f "$committed"; continue
  fi
  if [ -f "$f" ] && ! cmp -s "$f" "$committed"; then
    echo "!! $f on disk differs from what is committed; the committed version is used"
  fi
  # A MODEL SERVER'S MODEL MUST BE ON DISK FIRST (batch 54). The new unit
  # takes effect at the server's next restart, which nothing here does, but
  # a reboot, a crash or riffle's own restart request would, and a server
  # whose --model is missing does not start: riffle would stop. A model in
  # pieces (-00001-of-00004.gguf) needs every piece, and a download still
  # running leaves .incomplete files under its folder: the 3-bit's first
  # piece, 10.9 MB, was in place two hours before its last. Until all of it
  # is there the old unit stays, and the next deploy tries again.
  _model_wait=""
  case "$name" in
    llama-*.service)
      _model_wait=$(RIFFLE_INSTALL_ROOT="${RIFFLE_INSTALL_ROOT:-}" python3 - "$committed" <<'PYM'
import os, re, sys, glob
# The command, not the comments: the header says "--model names it".
lines = [l for l in open(sys.argv[1]).read().split("\n") if not l.lstrip().startswith("#")]
unit = "\n".join(lines).replace("\\\n", " ")
start = re.search(r"^ExecStart=.*$", unit, re.M)
m = re.search(r"\s--model[ =](\S+)", start.group(0)) if start else None
if not m:
    sys.exit(0)
root = os.environ.get("RIFFLE_INSTALL_ROOT", "")
first = m.group(1)
parts = [first]
k = re.search(r"-(\d{5})-of-(\d{5})\.gguf$", first)
if k:
    n = int(k.group(2))
    parts = [first[:k.start()] + f"-{i:05d}-of-{n:05d}.gguf" for i in range(1, n + 1)]
missing = [p for p in parts if not os.path.isfile(root + p)]
d = os.path.dirname(root + first)
busy = sorted(glob.glob(os.path.join(d, "**", "*.incomplete"), recursive=True)
              + glob.glob(os.path.join(os.path.dirname(d), ".cache", "huggingface", "download", "**", "*.incomplete"), recursive=True))
if missing and len(parts) == 1:
    print(f"its model, {first}, is not there")
elif missing:
    print(f"{len(missing)} of its {len(parts)} model files are not there yet ({os.path.basename(missing[0])}"
          + (f" and {len(missing) - 1} more" if len(missing) > 1 else "") + ")")
elif busy:
    print(f"its model is still downloading ({len(busy)} .incomplete file{'s' if len(busy) > 1 else ''} beside it)")
PYM
) || _model_wait="its model could not be checked (python3 failed)"
      ;;
  esac
  if [ ! -e "$dest" ]; then
    echo "  $name is in the repo but not installed; left alone"
  elif [ -n "$_model_wait" ] && ! cmp -s "$committed" "$dest"; then
    echo "  $name not installed yet: $_model_wait."
    echo "    The installed one stays, so a restart keeps its model. Deploy again once it is all there."
  elif ! cmp -s "$committed" "$dest"; then
    if sudo install -m 0644 -o root -g root "$committed" "$dest"; then
      changed+=("$name")
    else
      echo "!! could not install $name; the old copy is still in place"
    fi
  fi
  rm -f "$committed"
done
if [ "${#changed[@]}" -gt 0 ]; then
  echo "installed changed unit files: ${changed[*]}"
  if sudo systemctl daemon-reload; then
    for name in "${changed[@]}"; do
      case "$name" in
        # A timer or path unit runs continuously; restarting re-arms it with
        # the new definition. Neither starts a cycle by itself.
        *.timer|*.path) sudo systemctl restart "$name" \
                          || echo "!! could not restart $name" ;;
        riffle-dash.service) ;;      # restarted just below
        # The model servers keep running on the old definition until they
        # restart, and a restart reloads the model, so that is left to you.
        llama-*) echo "  $name takes effect when it next restarts" \
                      "(sudo systemctl restart $name reloads the model)" ;;
        # The riffle oneshots (cycle, run-cycle, restart-composer) pick it up
        # the next time they run. Do NOT restart them to "apply" it: starting
        # riffle-cycle.service runs a cycle.
        *) echo "  $name takes effect the next time it runs" ;;
      esac
    done
  else
    echo "!! daemon-reload failed; the new unit files are on disk but not loaded"
  fi
fi

# --- the sudoers rules, which are hand-installed too ----------------------
#
# Not in the list below until 2026-11-17 (audit F31): a rule tightened in
# the repo never reached the box, and nothing said. /etc/sudoers.d is 0750
# root, so compared as root. The install line is given behind a visudo
# check, since a broken sudoers file can lock sudo out.
for _s in bin/sudoers-riffle-*; do
  [ -f "$_s" ] || continue
  _dst="${RIFFLE_INSTALL_ROOT:-}/etc/sudoers.d/${_s#bin/sudoers-}"
  if sudo test -e "$_dst"; then
    if ! sudo cmp -s "$_s" "$_dst"; then
      echo "  $_dst is behind the repo's $_s. Check it, then install it:"
      echo "    sudo visudo -cf /opt/riffle/$_s && sudo install -m 0440 -o root -g root /opt/riffle/$_s $_dst"
    fi
  fi
done

# --- hand-installed copies that have fallen behind -------------------------
#
# These run from root-owned copies outside the checkout, on purpose: code
# that holds the signing key or runs as another user must not be changeable
# by whatever can write /opt/riffle (you, the deploying user; not riffle). So
# they are NOT installed here, which would run the checkout's code as root on
# every deploy. Unit files are different: they are configuration, installed
# above from the committed content only. But
# nothing said when the repo had moved on without them, which is how the
# riffle-sign fallback (#11) sat unnoticed. Now each deploy says.
_root="${RIFFLE_INSTALL_ROOT:-}"
for _f in "bin/riffle-sign:/usr/local/bin/riffle-sign:0755" \
          "bin/riffle-reader:/usr/local/bin/riffle-reader:0755" \
          "bin/riffle-build:/usr/local/bin/riffle-build:0755" \
          "keyutil.py:/usr/local/lib/riffle-signer/keyutil.py:0644" \
          "ed25519_pure.py:/usr/local/lib/riffle-signer/ed25519_pure.py:0644"; do
  _src=${_f%%:*}; _rest=${_f#*:}; _dst=${_rest%%:*}; _mode=${_rest#*:}
  if [ -e "$_root$_dst" ]; then
    if ! cmp -s "$_src" "$_root$_dst"; then
      echo "  $_dst is behind the repo's $_src. Install it when you mean to:"
      echo "    sudo install -m $_mode -o root -g root /opt/riffle/$_src $_dst"
    fi
  elif [ "${_dst#/usr/local/lib/riffle-signer/}" != "$_dst" ] \
       && [ -e "$_root/usr/local/bin/riffle-sign" ]; then
    echo "  $_dst is not installed, and riffle-sign refuses to sign without it:"
    echo "    sudo install -d -m 0755 -o root -g root /usr/local/lib/riffle-signer"
    echo "    sudo install -m $_mode -o root -g root /opt/riffle/$_src $_dst"
  fi
done

# --- the kernel's swap preference (batch 53, batch 60) ---------------------
#
# vm.swappiness 10: with the composer's 89.5 GB model mapped into memory,
# the kernel at its default 60 swapped the composer's own working memory
# (KV and prompt cache, 6.5 GB on 2026-12-10) out to disk to keep model
# pages cached, which it could have dropped and re-read instead. The file
# is the one the operator installed by hand that day, byte for byte, so a
# box that has it hears nothing.
#
# vm.swappiness 0 since batch 60: at 10 the composer's working memory still
# went out and came back, 1,905 MiB in ten minutes on 2026-12-17; at 0, set
# by hand that night, 0 MiB in two ten-minute windows. The file in the repo
# changed, so a box with the old one is told to install it.
_sc="etc/sysctl.d/90-riffle-swap.conf"
_scd="${RIFFLE_INSTALL_ROOT:-}/etc/sysctl.d/90-riffle-swap.conf"
if [ -f "$_sc" ] && ! cmp -s "$_sc" "$_scd" 2>/dev/null; then
  echo "  $_scd is missing or behind the repo's $_sc. Install it:"
  echo "    sudo install -m 0644 -o root -g root /opt/riffle/$_sc /etc/sysctl.d/ && sudo sysctl -p /etc/sysctl.d/90-riffle-swap.conf"
fi

# --- the CPU's short-term power limit (batch 62) ----------------------------
#
# The i7-8700 (2026-12-23) came up at 65 W long-term and 122 W short-term,
# and its bursts reached 93-99 C on a 65 W cooler for half a minute of
# clock that a minutes-long prompt read barely notices. The udev rule holds
# the short-term limit at the long-term one from boot; until it is
# installed, a limit set by hand lasts only until the next reboot.
_pr="etc/udev/rules.d/90-riffle-power.rules"
_prd="${RIFFLE_INSTALL_ROOT:-}/etc/udev/rules.d/90-riffle-power.rules"
if [ -f "$_pr" ] && ! cmp -s "$_pr" "$_prd" 2>/dev/null; then
  echo "  $_prd is missing or behind the repo's $_pr. Install it:"
  echo "    sudo install -m 0644 -o root -g root /opt/riffle/$_pr /etc/udev/rules.d/ && sudo udevadm control --reload && sudo udevadm trigger --action=add --subsystem-match=powercap"
fi

sudo systemctl restart riffle-dash
echo "riffle-dash restarted. Cycles pick up the new code on their next wake."
