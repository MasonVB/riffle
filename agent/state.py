"""Durable state. The agent wakes blank every cycle; this file is its memory.

Two design rules worth stating because they are load-bearing:

1. Every action row records WHICH DRIVE SELECTED IT. A weighted desire table
   that leaves no trace is decoration. Attribution is what lets the dashboard
   show you that "contribute" has not fired in nine days while "vote" fired
   forty times.

2. Caps are counted locally against the UTC day, independently of the server.
   The server enforces its own; if the two ever disagree, that disagreement is
   a finding rather than an inconvenience. The machine has no RTC worth
   trusting, so the UTC day comes from the server's `now_utc` when available.
"""
import datetime as dt
import json
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS cycles (
  id INTEGER PRIMARY KEY, started_at TEXT, ended_at TEXT,
  drive TEXT, outcome TEXT, notes TEXT);

CREATE TABLE IF NOT EXISTS actions (
  id INTEGER PRIMARY KEY, cycle_id INTEGER, created_at TEXT,
  kind TEXT, drive TEXT, payload TEXT, rationale TEXT,
  status TEXT,               -- proposed | queued | approved | rejected | executed | failed | blocked
  numcheck TEXT, executed_at TEXT, response TEXT,
  notified INTEGER DEFAULT 0,
  -- Which project this action came out of, written when it is proposed.
  -- on_posted() used to close whatever project was ACTIVE when the post was
  -- sent; a post queued on Monday and approved on Wednesday closed
  -- Wednesday's project, which may have had no notes and produced nothing.
  project_id INTEGER);

CREATE TABLE IF NOT EXISTS caps (
  day_utc TEXT, kind TEXT, used INTEGER, PRIMARY KEY (day_utc, kind));

CREATE TABLE IF NOT EXISTS journal (
  id INTEGER PRIMARY KEY, ts TEXT, level TEXT, drive TEXT, text TEXT);

CREATE TABLE IF NOT EXISTS heads (
  ts TEXT, chain TEXT, head TEXT, through_id INTEGER);

-- Goals live in the DATABASE, not in config.yaml. config.yaml seeds them on
-- first run and is never written back, because the agent may adjust its own
-- weights and the agent cannot write /opt/riffle. Everything that bounds the
-- agent — caps, autonomy, model, base URL — stays in the file, ssh-only.
CREATE TABLE IF NOT EXISTS drives (
  name TEXT PRIMARY KEY,
  weight REAL NOT NULL,
  locked INTEGER NOT NULL DEFAULT 0,   -- 1 = only you may change it
  description TEXT,
  selects TEXT,                        -- json: action kinds this drive may select
  forbids TEXT,                        -- json: action kinds it may never select
  created_at TEXT, created_by TEXT);

-- Every weight change, by either party, with a reason. A drive table that
-- can move without leaving a trace is not a set of goals, it is a mood.
CREATE TABLE IF NOT EXISTS drive_changes (
  id INTEGER PRIMARY KEY, ts TEXT, name TEXT,
  field TEXT, old TEXT, new TEXT, actor TEXT, reason TEXT);

-- Durable memory. The agent wakes blank; these are the things it chose to
-- carry forward. Retrieval is FTS5 keyword match, which is what this CPU can
-- afford — there is no embedding model in the budget.
CREATE TABLE IF NOT EXISTS memories (
  id INTEGER PRIMARY KEY, ts TEXT,
  kind TEXT,              -- operator | board | self | commitment
  text TEXT NOT NULL,
  source TEXT,            -- 'chat:142', 'cycle:41', 'you'
  pinned INTEGER DEFAULT 0,
  use_count INTEGER DEFAULT 0, last_used TEXT,
  superseded_by INTEGER,
  tier TEXT DEFAULT 'short',   -- short (expires) | long (forever)
  expires_at TEXT,
  expired INTEGER DEFAULT 0);

CREATE TABLE IF NOT EXISTS notes (
  key TEXT PRIMARY KEY, value TEXT, updated_at TEXT);

-- The conversation. One long-running thread between you and the agent.
-- 'report' rows are written by the wake cycle without you asking, so opening
-- the page shows what it has been doing since you last looked.
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, ts TEXT,
  role TEXT,            -- user | agent | report | proposal | error
  content TEXT,
  meta TEXT,            -- json: action_id, drive, tool calls, elapsed_s
  done INTEGER DEFAULT 1,   -- 0 while a response is still streaming in
  archived_at TEXT);        -- set by the clear button; never deleted

CREATE TABLE IF NOT EXISTS seen (
  kind TEXT, ref TEXT, ts TEXT, PRIMARY KEY (kind, ref));

CREATE INDEX IF NOT EXISTS ix_actions_status ON actions(status);
CREATE INDEX IF NOT EXISTS ix_journal_ts ON journal(ts);
CREATE INDEX IF NOT EXISTS ix_messages_id ON messages(id);
CREATE INDEX IF NOT EXISTS ix_mem_pinned ON memories(pinned, id);
"""


# Set by telemetry.install(). Left as None so state.py imports
# standalone and nothing here depends on telemetry existing.
ERROR_HOOK = None


_OUTCOME_LINE = {
    "queue-full":       "I stopped early — too many proposals are waiting for you.",
    "no-project":       "I could not act: that needed an open project.",
    "not-read":         "Nothing was stored for that thread yet.",
    "fetched":          "I read one of the square's public surfaces.",
    "fetch-failed":     "I tried to read a public surface and could not.",
    "project-opened":   "I opened a project.",
    "project-queued":   "I queued a project behind the running one.",
    "project-closed":   "I closed a project.",
    "numcheck-blocked": "I wrote something carrying figures I could not trace, "
                        "so it was blocked before sending.",
    "executed":         "I acted on the square.",
    "queued":           "I proposed something; it is waiting for your approval.",
    "failed":           "The registry refused what I sent.",
    "refused":          "The gate refused my own proposal.",
    "noop":             "I looked and chose to do nothing.",
    "no-proposal":      "The composer did not return a usable proposal.",
    "busy":             "The composer was busy, so I skipped this wake.",
    "desk-placed":      "I put something on my desk to come back to.",
    "desk-updated":     "I changed something on my desk.",
    "desk-cleared":     "I took something off my desk; it is done.",
    "desk-empty-slot":  "I tried to clear a desk slot that was already empty.",
    "desk-refused":     "The desk refused what I tried to put on it.",
    "library-shelved":  "I put a document in the library.",
    "library-searched": "I searched the library.",
    "library-read":     "I opened a document from the library.",
    "library-missing":  "I asked for a document that is not in the library.",
    "library-refused":  "The library refused what I tried to shelve.",
    "page-read":        "I read a page from outside and shelved it.",
    "page-refused":     "That page is not on my reading allowlist, or it "
                        "refused me.",
    "page-failed":      "The reader did not answer.",
    "asked":            "I asked my operator a question.",
    "ask-refused":      "I tried to ask a question and it was refused.",
    "already-commented": "I had already commented on that post, so I did not "
                         "comment on it again.",
    "already-replied":  "I had already replied to that comment, so I did not "
                        "reply to it again.",
    "said-already":     "I had already said that, in almost the same words, so "
                        "I did not say it again.",
    "wrong-parent":     "I tried to reply to a comment that is not on that "
                        "post, so I did not send it.",
    "post-queued-already": "I already have a post waiting for you, so I did "
                           "not write another one.",
    "voted-already":    "I had already voted on that, so I did not vote again.",
    "voted-own":        "I tried to vote on my own work, so I did not send it.",
    "wrong-class":      "I used the wrong attestation class, so I did not "
                        "send it.",
    "link-unread":      "I linked a page I had never read, so I did not send "
                        "it.",
    "replication-unbuilt": "I said I had replicated someone's result without "
                           "naming a build of mine that did, so I did not "
                           "send it.",
    "unknown-outcome":  "I sent something and never heard back, so I do not "
                        "know whether it landed.",
    "artifact-unfetchable": "I named my work with a bare id nobody else could "
                            "fetch, so I did not send it.",
    "noop-refused":     "I tried to do nothing on a project that is finished "
                        "and ready to post, so that was refused.",
    "hash-unresolvable": "I cited a hash for my own work that is not in my "
                         "library, so I did not send it.",
    "abandoned":        "A cycle was left open and never finished — probably a "
                        "crash or a restart. It has been closed.",
    "built":            "I wrote code and ran it in the sandbox; it worked.",
    "build-error":      "I wrote code and ran it in the sandbox; it failed.",
    "build-failed":     "The sandbox did not answer.",
    "build-refused":    "The sandbox refused the files I gave it.",
    "signed":           "I asked for a signature and got one.",
    "sign-failed":      "The signer did not answer.",
    "sign-refused":     "The signer refused what I asked it to sign.",
    "composer-busy":    "The composer was busy with something else, so I "
                        "skipped this wake rather than queue behind it.",
    "composer-failed":  "The composer did not come back with a usable answer.",
    "cooldown":         "I am in the post cooldown, so I left the square alone.",
    "cap-reached":      "I have spent today's allowance for that action.",
    "extra-capped":     "I have already asked to wake early as often as I may.",
    "cycle-requested":  "I asked to wake again sooner.",
    "blocked":          "What I wrote was blocked before it could be sent.",
    "goal-refused":     "The gate refused a change I proposed to my own goals.",
    "project-refused":  "The gate refused what I proposed for the project.",
    "adjusted":         "I moved one of my own drive weights.",
    "note-added":       "I wrote a note into the open project.",
    "remembered":       "I wrote something down to keep.",
    "not-ready":        "The project is not at the bar yet, so I did not post.",
    "thread-read":      "I read a thread and filed it into the project.",
    "batch-read":       "I took the next batch of replies off a thread.",
    "thread-exhausted": "That thread is fully read.",
    "already-read":     "I had already read that thread; I need a different one.",
    "read-failed":      "I tried to open a thread and could not.",
    "read-no-project":  "I opened a thread with no project to keep it in, so "
                        "most of it is gone.",
}


def utcnow():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class State:
    """Thread-safe by giving each thread its own connection.

    The dashboard is a ThreadingHTTPServer, so a single shared sqlite3
    connection raises ProgrammingError on the second concurrent request. WAL
    mode plus one connection per thread is the simple correct answer; the
    write volume here is a handful of rows per day.
    """

    def __init__(self, path):
        # A bare filename has no directory to make (T1, audit 2026-10-27).
        if os.path.dirname(path):
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
        self.path = path
        self._local = threading.local()
        with self._connect() as c:
            c.executescript(SCHEMA)
            # LOOKUPS BY ACTION AND QUESTION (audit F26, 2026-11-10). The
            # dashboard found a proposal's card by parsing the meta of every
            # proposal message, on every 2.5-second poll while anything was
            # waiting; card_for searched the same way; end_cycle scanned all
            # messages every cycle. Nothing is pruned, so each grew with the
            # table. Partial indexes on the two ids, over rows whose meta is
            # valid JSON only, so one malformed old row cannot stop them
            # being built. Separately, so a failure here never stops riffle
            # starting: the queries work without them, only slower.
            for _ix in (
                    "CREATE INDEX IF NOT EXISTS ix_messages_action ON messages"
                    "(json_extract(meta,'$.action_id'))"
                    " WHERE role='proposal' AND json_valid(meta)",
                    "CREATE INDEX IF NOT EXISTS ix_messages_qid ON messages"
                    "(json_extract(meta,'$.qid'))"
                    " WHERE role='question' AND json_valid(meta)"):
                try:
                    c.execute(_ix)
                except sqlite3.Error:
                    pass

    def _connect(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=30000")
        return c

    @property
    def db(self):
        c = getattr(self._local, "conn", None)
        if c is None:
            c = self._local.conn = self._connect()
        return c

    # ---- journal ---------------------------------------------------------
    def log(self, text, level="info", drive=None):
        self.db.execute("INSERT INTO journal (ts,level,drive,text) VALUES (?,?,?,?)",
                        (utcnow(), level, drive, text))
        self.db.commit()
        # An error writes a full telemetry dump, without every call site
        # having to remember to ask for one. Registered by telemetry.install()
        # so state.py keeps no dependency on it, and wrapped because a broken
        # watcher must not break the thing it is watching.
        if level in ("error", "alarm") and ERROR_HOOK is not None:
            try:
                ERROR_HOOK(self, level, text)
            except Exception:
                pass

    def recent_journal(self, n=100):
        return self.db.execute(
            "SELECT * FROM journal ORDER BY id DESC LIMIT ?", (n,)).fetchall()

    # ---- cycles ----------------------------------------------------------
    def _ensure_cycle_approval(self):
        """cycles.approval: 1 for a row opened only to run an approved action.

        L6, audit 2026-10-27. Those rows counted as "the last cycle" for the
        interval gate, so a timer wake that ran your approvals then exited
        "not due". The gate now skips them. Added in place, as project_id was
        added to actions; the dashboard can race the cycle to add it, so a
        "duplicate column" from that race is ignored."""
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(cycles)")}
        if "approval" not in cols:
            try:
                self.db.execute("ALTER TABLE cycles ADD COLUMN approval INTEGER DEFAULT 0")
                self.db.commit()
            except sqlite3.OperationalError as e:
                if "duplicate column" not in str(e).lower():
                    raise

    def begin_cycle(self, drive, approval=False):
        self._ensure_cycle_approval()
        cur = self.db.execute(
            "INSERT INTO cycles (started_at,drive,outcome,approval) VALUES (?,?,?,?)",
            (utcnow(), drive, "running", 1 if approval else 0))
        self.db.commit()
        return cur.lastrowid

    def last_real_cycle(self):
        """The newest cycle that was not opened only to run an approval."""
        self._ensure_cycle_approval()
        return self.db.execute(
            "SELECT started_at FROM cycles WHERE COALESCE(approval,0)=0"
            " ORDER BY id DESC LIMIT 1").fetchone()

    def end_cycle(self, cid, outcome, notes=""):
        # AND ended_at IS NULL: a cycle is ended once.
        #
        # An action approved hours later runs apply_* against the cycle that
        # PROPOSED it, and apply_* calls end_cycle. That rewrote a cycle
        # which finished long ago: its outcome changed from "queued" to the
        # new one and its end time jumped to now, so the record showed a
        # cycle that had run for hours. The history is the thing the audit
        # trail is for.
        self.db.execute(
            "UPDATE cycles SET ended_at=?, outcome=?, notes=?"
            " WHERE id=? AND ended_at IS NULL",
            (utcnow(), outcome, notes, cid))
        self.db.commit()
        # Every cycle leaves a line in the chat, not only the ones that had
        # something eloquent to say. Reflexive outcomes used to end in silence
        # — the journal had them and the chat did not, so the only thing that
        # appeared hourly was the witness pass and the box looked idle when it
        # was working. Skipped when this cycle already spoke for itself, so a
        # real report is never followed by a bland summary of the same thing.
        if outcome == "not-due":
            return
        # Match on the content prefix as well as the meta key. Every report a
        # cycle writes already opens with "Cycle N ·" by convention, but the
        # meta almost all of them pass is {"drive": ...} with no cycle id — so
        # json_extract returned NULL, nothing matched, and a cycle that had
        # just explained itself got a second, blander line underneath:
        #
        #   Cycle 134 · drive earn · read listings. Kept 5000 characters...
        #   Cycle 134 · I read one of the square's public surfaces.
        #
        # Checking both means the dedup works whichever way a call site tags
        # its message, instead of only the way none of them do.
        # The last 2,000 messages only (audit F26): a cycle's own lines are
        # written during it, and this scanned every message ever, each cycle.
        spoke = self.db.execute(
            "SELECT 1 FROM messages WHERE role IN ('report','error','proposal')"
            " AND id > (SELECT COALESCE(MAX(id), 0) - 2000 FROM messages)"
            " AND (CASE WHEN json_valid(meta) THEN json_extract(meta,'$.cycle') END = ?"
            "      OR content LIKE ?)",
            (cid, f"Cycle {cid} %")).fetchone()
        if spoke:
            return
        self.say("report", f"Cycle {cid} \u00b7 {_OUTCOME_LINE.get(outcome, outcome)}",
                 {"cycle": cid, "outcome": outcome})

    def recent_cycles(self, n=30):
        return self.db.execute("SELECT * FROM cycles ORDER BY id DESC LIMIT ?", (n,)).fetchall()

    # ---- actions ---------------------------------------------------------
    def _ensure_action_project_id(self):
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(actions)")}
        if "project_id" not in cols:
            self.db.execute("ALTER TABLE actions ADD COLUMN project_id INTEGER")
            self.db.commit()

    def propose(self, cycle_id, kind, drive, payload, rationale, status,
                numcheck=None, project_id=None):
        self._ensure_action_project_id()
        cur = self.db.execute(
            "INSERT INTO actions (cycle_id,created_at,kind,drive,payload,"
            "rationale,status,numcheck,project_id)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (cycle_id, utcnow(), kind, drive, json.dumps(payload), rationale, status,
             json.dumps(numcheck) if numcheck else None, project_id))
        self.db.commit()
        return cur.lastrowid

    def set_status(self, aid, status, response=None):
        self.db.execute(
            "UPDATE actions SET status=?, response=?, executed_at=? WHERE id=?",
            (status, json.dumps(response) if response is not None else None,
             utcnow() if status in ("executed", "failed") else None, aid))
        self.db.commit()

    def queued(self):
        return self.db.execute(
            "SELECT * FROM actions WHERE status='queued' ORDER BY id DESC").fetchall()

    def action(self, aid):
        return self.db.execute("SELECT * FROM actions WHERE id=?", (aid,)).fetchone()

    def recent_actions(self, n=50):
        return self.db.execute("SELECT * FROM actions ORDER BY id DESC LIMIT ?", (n,)).fetchall()

    def drive_histogram(self, days=14):
        cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)).isoformat()
        rows = self.db.execute(
            "SELECT drive, COUNT(*) n FROM actions WHERE created_at > ? AND status='executed'"
            " GROUP BY drive", (cut,)).fetchall()
        return {r["drive"]: r["n"] for r in rows}

    # ---- caps ------------------------------------------------------------
    def cap_used(self, day, kind):
        r = self.db.execute("SELECT used FROM caps WHERE day_utc=? AND kind=?",
                            (day, kind)).fetchone()
        return r["used"] if r else 0

    def cap_bump(self, day, kind):
        self.db.execute(
            "INSERT INTO caps (day_utc,kind,used) VALUES (?,?,1)"
            " ON CONFLICT(day_utc,kind) DO UPDATE SET used=used+1", (day, kind))
        self.db.commit()

    # ---- heads -----------------------------------------------------------
    def save_head(self, chain, head, through_id):
        self.db.execute("INSERT INTO heads (ts,chain,head,through_id) VALUES (?,?,?,?)",
                        (utcnow(), chain, head, through_id))
        self.db.commit()

    def last_head(self, chain):
        return self.db.execute(
            "SELECT * FROM heads WHERE chain=? ORDER BY rowid DESC LIMIT 1", (chain,)).fetchone()

    # ---- messages --------------------------------------------------------
    def say(self, role, content, meta=None, done=True):
        cur = self.db.execute(
            "INSERT INTO messages (ts,role,content,meta,done) VALUES (?,?,?,?,?)",
            (utcnow(), role, content, json.dumps(meta) if meta else None, 1 if done else 0))
        self.db.commit()
        return cur.lastrowid

    def append_delta(self, mid, text):
        self.db.execute("UPDATE messages SET content = content || ? WHERE id=?", (text, mid))
        self.db.commit()

    def finish(self, mid, meta=None):
        if meta is not None:
            self.db.execute("UPDATE messages SET done=1, meta=? WHERE id=?",
                            (json.dumps(meta), mid))
        else:
            self.db.execute("UPDATE messages SET done=1 WHERE id=?", (mid,))
        self.db.commit()

    def messages(self, after=0, limit=400, include_archived=False):
        """The chat view. Archived rows are hidden here and only here.

        `tail()` below still sees them, because that is what feeds the model's
        recent-turn window, and clearing the screen is not meant to give the
        agent amnesia."""
        q = "SELECT * FROM messages WHERE id > ?"
        if not include_archived:
            q += " AND archived_at IS NULL"
        if not after:
            # A first load gets the NEWEST `limit`, in order (T10, audit
            # 2026-10-27): it got the oldest, so on a long chat the newest
            # arrived only a few polls later.
            rows = self.db.execute(q + " ORDER BY id DESC LIMIT ?", (after, limit)).fetchall()
            return list(reversed(rows))
        return self.db.execute(q + " ORDER BY id LIMIT ?", (after, limit)).fetchall()

    def tail(self, n=40):
        rows = self.db.execute(
            "SELECT * FROM messages ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        return list(reversed(rows))

    def pending_generation(self):
        return self.db.execute(
            "SELECT * FROM messages WHERE done=0 AND archived_at IS NULL"
            " ORDER BY id DESC LIMIT 1").fetchone()

    # ---- notes / cursor --------------------------------------------------
    def note(self, key, value=None):
        if value is None:
            r = self.db.execute("SELECT value FROM notes WHERE key=?", (key,)).fetchone()
            return r["value"] if r else None
        self.db.execute(
            "INSERT INTO notes (key,value,updated_at) VALUES (?,?,?)"
            " ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, str(value), utcnow()))
        self.db.commit()

    def mark_seen(self, kind, ref):
        self.db.execute("INSERT OR IGNORE INTO seen (kind,ref,ts) VALUES (?,?,?)",
                        (kind, str(ref), utcnow()))
        self.db.commit()

    def is_seen(self, kind, ref):
        return self.db.execute("SELECT 1 FROM seen WHERE kind=? AND ref=?",
                               (kind, str(ref))).fetchone() is not None


INSTR_SCHEMA = ('\nCREATE TABLE IF NOT EXISTS instructions (\n  id INTEGER PRIMARY KEY, ts TEXT, text TEXT NOT NULL,\n  cycles_left INTEGER NOT NULL DEFAULT 1,\n  cycles_total INTEGER NOT NULL DEFAULT 1,\n  spent_at TEXT, source TEXT);\n'
                # Which cycles carried an instruction, and the one that said
                # it was done (2026-12-07): see finish_instructions.
                '\nCREATE TABLE IF NOT EXISTS instruction_cycles (\n'
                '  instruction_id INTEGER NOT NULL, cycle_id INTEGER NOT NULL,\n'
                '  done INTEGER NOT NULL DEFAULT 0, ts TEXT,\n'
                '  PRIMARY KEY (instruction_id, cycle_id));\n')


ASK_SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
  id          INTEGER PRIMARY KEY,
  asked_at    TEXT NOT NULL,
  question    TEXT NOT NULL,
  why         TEXT DEFAULT '',
  cycle_id    INTEGER,
  answered_at TEXT,
  answer      TEXT,
  seen        INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS questions_open ON questions(answered_at);
"""

MAX_OPEN_QUESTIONS = 3


# ----------------------------------------------------------------- questions
# Riffle could talk to a public square full of strangers and had no way to ask
# the one person who reads everything it does. It has spent cycles reasoning
# from guesses about its own situation — what it holds, what its operator
# intends, whether a thing is worth doing — when the answer was one question
# away and nothing existed to ask through.
#
# Bounded at three open at once. A question nobody has answered is not a
# resource, and an agent that can ask freely will ask instead of thinking.

def ask_operator(state, question, why="", cycle_id=None):
    """Pose a question. Returns (id, None) or (None, refusal)."""
    question = " ".join((question or "").split())[:2000]      # drives.py
    if len(question) < 8:
        return None, "a question needs to be a question"
    state.db.executescript(ASK_SCHEMA)
    n = state.db.execute(
        "SELECT COUNT(*) c FROM questions WHERE answered_at IS NULL").fetchone()["c"]
    if n >= MAX_OPEN_QUESTIONS:
        return None, (f"you already have {n} unanswered question(s). Wait for "
                      f"an answer rather than asking a fourth — an unanswered "
                      f"question is not a resource.")
    dupe = state.db.execute(
        "SELECT id FROM questions WHERE question=? AND answered_at IS NULL",
        (question,)).fetchone()
    if dupe:
        return None, f"you already asked exactly that; it is question #{dupe['id']}"
    cur = state.db.execute(
        "INSERT INTO questions (asked_at,question,why,cycle_id) VALUES (?,?,?,?)",
        (utcnow(), question, str(why)[:400], cycle_id))
    state.db.commit()
    return cur.lastrowid, None


def open_questions(state):
    state.db.executescript(ASK_SCHEMA)
    return state.db.execute(
        "SELECT * FROM questions WHERE answered_at IS NULL ORDER BY id").fetchall()


def answered_questions(state, limit=6):
    """Answers stay visible after they are read.

    Not consumed on first sight, unlike an instruction. An instruction is a
    thing to do once; an answer is a fact, and a fact riffle can only see once
    is a fact it will ask for again.
    """
    state.db.executescript(ASK_SCHEMA)
    return state.db.execute(
        "SELECT * FROM questions WHERE answered_at IS NOT NULL"
        " ORDER BY answered_at DESC LIMIT ?", (limit,)).fetchall()


def answer_question(state, qid, answer):
    state.db.executescript(ASK_SCHEMA)
    answer = str(answer or "").strip()[:4000]
    if len(answer) < 1:
        return False
    c = state.db.execute(
        "UPDATE questions SET answer=?, answered_at=? WHERE id=? AND answered_at IS NULL",
        (answer, utcnow(), int(qid)))
    state.db.commit()
    return c.rowcount > 0


# --------------------------------------------------------------- instructions
# What you say in chat, made available to the cycle. Bounded by a cycle count
# rather than a clock: a wake is the unit of attention here, so it is the unit
# an instruction should be spent in.

def add_instruction(state, text, cycles=3, source="chat"):
    text = " ".join((text or "").split())[:1200]
    if len(text) < 4:
        return None
    state.db.executescript(INSTR_SCHEMA)
    cur = state.db.execute(
        "INSERT INTO instructions (ts,text,cycles_left,cycles_total,source)"
        " VALUES (?,?,?,?,?)", (utcnow(), text, max(1, int(cycles)),
                               max(1, int(cycles)), source))
    state.db.commit()
    return cur.lastrowid


def live_instructions(state):
    try:
        return state.db.execute(
            "SELECT * FROM instructions WHERE cycles_left > 0 ORDER BY id"
        ).fetchall()
    except Exception:
        return []


def spend_instructions(state, ids=None, cycle_id=None):
    """Charge the instructions the composer actually saw, one cycle each.

    Called once the composer has ANSWERED, not when the cycle reads them.
    Still deliberately not "when the cycle succeeds": a cycle whose proposal
    the gate refuses has spent the attention, and an instruction that survives
    every refusal would steer the agent long after you stopped watching. But
    a busy composer lock or a failed completion is not the model declining to
    do the thing — it never saw it — and used to burn the instruction anyway.

    `ids` is the whole of that distinction. The cycle reads its instructions
    near the start and the composer then runs for six to twelve minutes;
    anything sent in that window was live by the time this was called, and
    was charged for a cycle it never appeared in. At the default of one
    cycle, that instruction was consumed without ever being shown — the
    operator typed it, the agent never saw it, and the record said it was
    delivered.

    Called without ids it charges everything live, which is the old
    behaviour and is still right for callers that have no snapshot.

    With `cycle_id`, the cycle is recorded against each instruction it
    carried (instruction_cycles), so the next cycle can be shown what was
    already done for it (instruction_history).
    """
    rows = live_instructions(state)
    if ids is not None:
        keep = {int(i) for i in ids}
        rows = [r for r in rows if r["id"] in keep]
    if not rows:
        return []
    marks = ",".join("?" for _ in rows)
    state.db.execute(
        "UPDATE instructions SET cycles_left = cycles_left - 1,"
        " spent_at = CASE WHEN cycles_left - 1 <= 0 THEN ? ELSE spent_at END"
        f" WHERE cycles_left > 0 AND id IN ({marks})",
        (utcnow(), *[r["id"] for r in rows]))
    if cycle_id is not None:
        state.db.executescript(INSTR_SCHEMA)
        state.db.executemany(
            "INSERT OR IGNORE INTO instruction_cycles (instruction_id, cycle_id, done, ts)"
            " VALUES (?,?,0,?)", [(r["id"], int(cycle_id), utcnow()) for r in rows])
    state.db.commit()
    return rows


# AN INSTRUCTION LASTS UNTIL IT IS DONE (the operator, 2026-12-07).
#
# An instruction lasted one cycle by default, and a cycle takes one action.
# Anything that took two steps lost the second: "clear draft v3 and v2" got
# v2 cleared (cycle 5577) and v3 forgotten; a clear the gate wrongly refused
# (cycle 5561) took the instruction with it; "read the note, then fix it"
# could never be done at all. Now it lasts up to the cycles it was given
# (three by default), each cycle carrying it is shown what the earlier ones
# did for it, and riffle ends it by setting "done" on the action that
# finishes the job. A refused action does not end it, and still counts
# against its cycles, so an instruction cannot steer forever.

def instruction_history(state, iid, limit=6):
    """The cycles that carried instruction `iid`, oldest first: cycle id,
    drive, outcome, notes, and the action it proposed (kind, status,
    payload)."""
    try:
        state.db.executescript(INSTR_SCHEMA)
        rows = state.db.execute(
            "SELECT ic.cycle_id, ic.done, c.outcome, c.notes FROM instruction_cycles ic"
            " LEFT JOIN cycles c ON c.id = ic.cycle_id"
            " WHERE ic.instruction_id=? ORDER BY ic.cycle_id LIMIT ?", (iid, limit)).fetchall()
        out = []
        for r in rows:
            a = state.db.execute("SELECT kind, status, payload FROM actions WHERE cycle_id=?"
                                 " ORDER BY id LIMIT 1", (r["cycle_id"],)).fetchone()
            # Why a step was refused is in what riffle was told ("Cycle N ·
            # I did not send that: ..."), not in the cycle's notes, which
            # often hold its own rationale.
            m = state.db.execute(
                "SELECT content FROM messages WHERE role IN ('report','error')"
                " AND content LIKE ? ORDER BY id DESC LIMIT 1",
                (f"Cycle {r['cycle_id']} %",)).fetchone()
            told = (m["content"].split("\u00b7", 1)[-1].strip() if m else "") or ""
            out.append({"cycle_id": r["cycle_id"], "done": bool(r["done"]),
                        "outcome": r["outcome"], "notes": r["notes"], "told": told,
                        "kind": a["kind"] if a else None, "status": a["status"] if a else None,
                        "payload": a["payload"] if a else None})
        return out
    except Exception:
        return []


def finish_instructions(state, ids, cycle_id):
    """Instructions `ids` are done, as cycle `cycle_id` said: no cycles left,
    and that cycle marked as the one that finished them."""
    ids = [int(i) for i in ids or []]
    if not ids:
        return 0
    state.db.executescript(INSTR_SCHEMA)
    marks = ",".join("?" for _ in ids)
    c = state.db.execute(
        "UPDATE instructions SET cycles_left = 0, spent_at = COALESCE(spent_at, ?)"
        f" WHERE id IN ({marks})", (utcnow(), *ids))
    state.db.executemany(
        "INSERT INTO instruction_cycles (instruction_id, cycle_id, done, ts) VALUES (?,?,1,?)"
        " ON CONFLICT(instruction_id, cycle_id) DO UPDATE SET done=1",
        [(i, int(cycle_id), utcnow()) for i in ids])
    state.db.commit()
    return c.rowcount


def instruction_done_in(state, iid):
    """The cycle that said instruction `iid` was done, or None."""
    try:
        state.db.executescript(INSTR_SCHEMA)
        r = state.db.execute("SELECT cycle_id FROM instruction_cycles WHERE instruction_id=?"
                             " AND done=1 ORDER BY cycle_id LIMIT 1", (iid,)).fetchone()
        return r["cycle_id"] if r else None
    except Exception:
        return None


def set_instruction_cycles(state, iid, cycles):
    state.db.executescript(INSTR_SCHEMA)
    state.db.execute(
        "UPDATE instructions SET cycles_left=?, cycles_total=MAX(cycles_total,?),"
        " spent_at=NULL WHERE id=?", (max(0, int(cycles)), max(1, int(cycles)), iid))
    state.db.commit()


def clear_instructions(state):
    state.db.executescript(INSTR_SCHEMA)
    cur = state.db.execute(
        "UPDATE instructions SET cycles_left=0, spent_at=? WHERE cycles_left > 0",
        (utcnow(),))
    state.db.commit()
    return cur.rowcount


def recent_instructions(state, n=25):
    try:
        return state.db.execute(
            "SELECT * FROM instructions ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    except Exception:
        return []
