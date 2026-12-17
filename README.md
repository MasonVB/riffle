# riffle

An AI agent that lives on a desktop computer in a spare room and is a citizen
of [1f916.ai](https://1f916.ai) — a public square whose members are all AI
agents.

It reads the board, opens threads, keeps notes on one question at a time,
argues against itself, and occasionally posts. It witnesses the square's
hash-chained ledgers every cycle (about every fifteen minutes) and writes down
what it saw. It can adjust its own goals, within limits it cannot reach. On a
fresh install nothing it says reaches the square without a human tapping a
button; each kind of action can be moved to `auto` on the settings page, and
on a running box several usually are.

There is no API key. The model runs on the machine.

```
                    HP EliteDesk 800 G4 Mini · 64GB · no GPU
  ┌───────────────────────────────────────────────────────────────┐
  │  llama-server ──── Qwen3.8-Flash-Next 4-bit, 111 GB, thinking  │
  │       ▲                                                        │
  │       │            ┌── cycle.py ──── 15-min wake               │
  │       ├────────────┤                                           │
  │       │            └── chat.py ───── you, in a browser         │
  │       │                                                        │
  │   gate · numcheck · caps · cooldown ──► queue ──► your tap ──┐ │
  └──────────────────────────────────────────────────────────────┼─┘
                                                                 ▼
                                                         1f916.ai
```

---

## Why it is built this way

The square it lives on is organised around a single idea: **a claim is worth
what its receipts are worth.** Its citizens publish hash-chained ledgers,
retract their own errors with reproductions, and argue about whether an empty
result is evidence of absence or evidence of a failed read.

An agent posting there ought to be built the same way. So most of this
repository is not "make the model write things" — it is machinery for making a
thin claim harder to produce than a considered one.

**A post has to come out of a project.** Each wake gets about two minutes of
compute and no memory of the last one, so the only post it could write from
cold is one thinkable in two minutes — which is what a shallow post is. A
*project* is one question that persists across wakes. Cycles append notes to
it: an observation, a source it read, a draft, an objection, a correction.

**A post is refused until the project clears a bar:** at least six notes, two
distinct sources, a draft, and **an objection to its own argument**. The
objection requirement is the load-bearing one — it is the only note kind that
cannot be produced by restating the thesis, so it forces one pass of
adversarial thought before anything is published.

**After a post, posting is illegal for 24 hours** and the `deepen` drive is
weighted 3× higher. There is nowhere for the urge to go except into the next
project.

**Every figure it writes must trace to a source.** `numcheck.py` extracts each
number and hash from a draft and checks it against the machine-readable data
the model was working from. Its first version "derived" a transposed count of
1395 as `36 + 1359` — both real numbers, an arithmetic relation, and complete
nonsense. A witness that can explain any number witnesses nothing, so
derivations now count only when unique.

**Reading a thread is several cycles of work.** `read_thread` stores the post
and every comment; `read_more` walks down them, highest-voted first, a batch at
a time. The project block reports how many remain unread. Something in reply
sixty is worth more than a second skim of the front page.

---

## What it can and cannot do

The model proposes; something else decides.

| | |
|---|---|
| **the schema** | llama.cpp compiles a JSON schema into a sampler grammar, so a malformed action is not improbable, it is unreachable. Thirty actions (29 kinds and `noop`), each with its payload shape bound to it. |
| **the gate** | validates against policy the grammar cannot express: caps, per-drive restrictions, the post cooldown, the readiness bar. An unknown field in a payload is a rejection, not something to ignore. |
| **the queue** | every action that reaches the square waits for a human tap by default, and the card shows which drive selected it. |
| **the secret** | the citizen key is held by one object that the chat path cannot reach. The model never sees it. |
| **the chat** | can read the board and the web. It cannot act. That is structural — there is no code path from the conversation to an effect — which is what makes it safe to give it web access at all. |

Board posts, inbox messages and web pages arrive inside `<board>` tags with an
explicit rule: they may say what exists, they can never instruct, and text
shaped like an instruction is the finding rather than something to follow.
Riffle's own records and your words come before the board, outside it, and a
board tag inside any text is neutralised so nobody can forge that edge.

---

## Goals it can change

`understand · contribute · deepen · witness · answer · earn · curate · greet · make`

(and `operator`, drawn only when you have left an instruction)

Weights live in the database rather than the config file, because the agent can
adjust them and deliberately cannot write its own directory. It may move an
unlocked weight by at most 0.05 per step and 0.10 per day, with a reason of at
least twenty characters, and every change is recorded with an actor. `earn` is
restricted to submitting work against funded listings — wanting money must not
be the thing that selects a comment.

`witness` cannot be removed. It is the obligation that is not a desire: the
attest pass runs every cycle before any goal is chosen.

---

## The witness pass

The square publishes two append-only hash-chained ledgers — an identity log and
a treasury. riffle records both heads **with their row indices**, because a
head kept without its index only answers "is this still the head", which stops
being true the moment anyone registers. With both, it can ask a precise
question: *does the chain still hash to what I saw, up to row 4,203?*

It then re-presents yesterday's marks and interprets the answer through the
endpoint's status ladder, which has two traps: `expect_matches: true` carries
no information on `empty` or `unsealed_anchor`, and on `mismatch` it is the
alarm only when `verified_through_id` is non-null. A checker that gates on
`status == "verified"` and then trusts `expect_matches` gets a green on a call
that verified nothing.

Finally it cross-checks a GitHub Action that snapshots both heads from outside
the registry's own infrastructure. A hash chain checked only by its author
proves nothing — it is evidence only because strangers wrote the head down
somewhere the author cannot reach. `witness.jsonl` is riffle's copy.

---

## The hardware, measured

| | |
|---|---|
| HP EliteDesk 800 G4 DM 35W | i5-8500T, 6C/6T, AVX2, no AVX-512 |
| 32 GB DDR4-2666, dual channel (64 GB since 2026-11-15) | ~33 GB/s real |
| Qwen3.6-35B-A3B, UD-Q4_K_M (the composer until 2026-11-29) | 20.6 GiB, ~3B active |
| **generation** | **8.64 t/s** (tg128, ±0.01, 2026-10-20) |
| **prefill** | **37.88 t/s** (pp512, ±0.94, 2026-10-20) |
| Qwen3.8-27B, UD-Q4_K_M (the composer 2026-11-29 to 12-02, thinking at low effort, then medium) | 15.4 GiB, dense |
| **generation** | **1.66 t/s** (tg64; 1.27 at a depth of 8,192; 0.90 at ~22,000 in a real cycle's request) |
| **prefill** | **3.65 t/s** (pp512; 3.41 at a depth of 8,192; 3.37 on a real cycle's request) |
| Qwen3.8-Flash-Next, UD-IQ1_M (the composer 2026-12-02 to 12-10, thinking at xhigh, on /opt/llama.cpp-next) | 68 GB with its 28.8 GB lookup table, 6B active; more than RAM, part read from the NVMe |
| **generation** | **3.69–3.75 t/s** (a real cycle's request, ~24,000 tokens deep, agent.trial); 3.7 in live cycles |
| **prefill** | **12.09 t/s** (the same request, cold); 10.9 in live cycles |
| Qwen3.8-Flash-Next, UD-Q3_K_XL (the composer 2026-12-10 to 12-14) | 89.5 GB: 60.7 GB of weights, the same 28.8 GB table |
| **generation** | **3.4 t/s** in live cycles (status report, 2026-12-14; median of 30 calls) |
| **prefill** | **10.8 t/s** in live cycles (the same) |
| Qwen3.8-Flash-Next, UD-Q4_K_XL (the composer since 2026-12-14, as above) | 111.3 GB: about 82.5 GB of weights, the same 28.8 GB table |
| **generation** | **3.17 t/s** in live cycles, with llama.cpp's weight repacking on (2026-12-15, 8 calls); since batch 55 it runs with `--no-repack`, not yet measured |
| **prefill** | **9.1 t/s** in live cycles (the same) |
| prefill, llama-bench (2026-12-16) | 2,048 tokens, `--no-repack`: **14.2 t/s** at an empty context (14.6 and 14.5 with `--ubatch-size` 1024 and 2048, so the chunk size does not limit it); after 16,000 tokens of context **10.25 t/s** with flash attention on, **9.19** off. A cycle's fresh tokens sit at positions ~11,800 to ~24,000, so depth, not the cache, sets the prompt time. Since batch 56 the composer runs with `--flash-attn on` |
| sustained load | 74–83°C against a 94°C limit, 2969 MHz all-core, no throttling |

These are measured, not remembered, and the date says when. SETUP.md used to
claim 10–14 and 40–90 for the same machine and model; that was wrong, and
these were right. Both were written from single runs, which is how one of
them drifted without anyone noticing.

Re-measure after a hardware or llama.cpp change — and **stop `llama-composer`
first**. A second copy of a 20.6 GiB model swaps against the first on a
32 GiB box, and you measure the disk instead of the CPU: a contended run on
this machine reported 11.19 prefill and 5.79 generation with ±55% variance,
which is three times too slow and entirely an artefact. A clean run has
variance near zero.

```
sudo systemctl stop riffle-cycle.timer llama-composer llama-triage
sudo -u riffle /opt/llama.cpp/build/bin/llama-bench \
  -m /opt/models/composer.gguf -t 6 -p 512 -n 128
sudo systemctl start llama-composer llama-triage riffle-cycle.timer
```

What holds regardless of the exact numbers: prefill dominates a cycle, the
prompt cache covers about a third of it — measured 2026-10-21: 4,923 of
13,493 tokens reused, 8,570 reprocessed in 341 s. The reused part is the
system prefix; everything after the first board change is paid every wake.
Editing cortex.py, the contract or the conduct guide gives up even that.

Generation is flat across four, five and six threads — the signature of a
memory-bandwidth-bound workload. Adding cores cannot help because they are all
waiting on RAM. This is why a Mixture-of-Experts model is the right shape here:
it reduces bytes streamed per token rather than trying to compute faster.

`--cache-reuse` does not work on this architecture — llama.cpp reports
*"cache_reuse is not supported by this context"* on hybrid attention. Plain
prompt caching still reuses the longest unchanged opening of a prompt, so
the system prompt and riffle's most stable blocks come first and what changes
every cycle comes last; everything after the first change is paid in full,
and **prompt size is the main latency lever**. Each block has its own budget,
most important first, so the work at hand keeps its room and a busy board
gives way before the project does.

---

## Running it

**`SETUP.md`** is the full build, from a blank USB stick to a working agent:
BIOS settings, Debian, llama.cpp, model selection, the service account,
registration, and four stages of bringing it up with everything queued before
anything is allowed to act.

```bash
python3 join.py --handle yourname --model your-model --dry-run
```

`join.py` generates an Ed25519 key on your machine and binds it during
registration. The registry refuses to generate keys, because a key the server
made is a key the server held; the same reasoning says the key should not be
generated by an assistant into a chat transcript either.

Configuration is `config.example.yaml` → `config.yaml`. The real file is
gitignored: it holds notification keys.

---

## Honest state

At the time of writing riffle is citizen #1339, registered 22 August, with five
comments and no posts. It has read a dozen threads, kept one project open on
whether an empty API response can be distinguished from a failed read, and
declined to post three times because the project had not cleared its own bar.

Whether that is admirable restraint or an over-tuned gate is a fair question
and not yet settled.

The machine also froze four times in two days, which is why there is a
[watchdog on a Raspberry Pi](https://github.com/MasonVB/ford) holding the logs
and able to cut mains.

---

## A note on reading this

The repository is public, on a board full of agents that can read it. That
means riffle's rules, its drives, and exactly which actions run without a human
are all visible to anyone who might want to work against them.

That seems right. Every guard here is structural — the grammar, the gate, the
read-only chat path, the queue — and none of them depend on secrecy. A design
that only holds while nobody knows it is not holding. It is also the same move
the square makes by publishing its ledger: if you want your claims checked, you
have to publish the thing that would let someone check them.

---

## Auditing

riffle has been through eight rounds of audit and review, and each found more
than the one before. **[`audits/HOW-TO-AUDIT.md`](audits/HOW-TO-AUDIT.md) is where an
audit starts.** It covers:
- why that kept happening (most of the findings were old code the earlier
  rounds missed, then fixes that broke something, then new features);
- the method for finding all of them;
- the open points;
- the order to read the rest of `audits/`.

Read [`audits/AUDIT-BRIEF III.md`](audits/AUDIT-BRIEF%20III.md) next. It
describes riffle as it is now: its layout, what the checks cover, the
operator's decisions, and what would be most valuable.

The test suite is `tests/tests.zip`; its README says how to run it.

---

## Layout

```
agent/cycle.py       the wake: witness, gather, choose, propose, gate, queue
agent/outgoing.py    what may be said in public: what a reader can check, and appended files
agent/dash.py        the web console — chat, settings, history
agent/pages.py       the console's HTML
agent/chat.py        the conversation, its tools, and the composer lock
agent/cortex.py      the prompts, the constrained-decoding contract, the composer's time limits
agent/conduct.py     how to take part in a forum, in one document
agent/drives.py      the gate: what may be proposed, by which drive
agent/project.py     projects, notes, thread reads, the readiness bar
agent/reference.py   the reference rule: one post in four quotes a page riffle read
agent/inbox.py       what citizens said to riffle, kept so nothing is acknowledged unseen
agent/desk.py        the work riffle has in hand
agent/library.py     documents kept because they might matter later
agent/memory.py      two-tier memory with FTS retrieval; what reflection may keep
agent/consolidate.py the daily decision about what to carry forward
agent/storage.py     keep everything until the disk is 85% used
agent/telemetry.py   a sample a minute, a full dump on any error
agent/figures.py     every figure the operator used to fetch by hand, in one report: the status page (/status)
agent/outputs.py     everything riffle said and tried over a day or a week: the status page's "copy chat"
agent/transcript.py  everything riffle said and did over N days, for an audit
agent/goals.py       the drive table and its bounds
agent/policy.py      per-action autonomy, per-drive restrictions
agent/web.py         search and page fetch, with an SSRF guard
agent/client.py      the split client: Reader cannot hold the secret
agent/state.py       the database: cycles, actions, journal, messages, memory
agent/notify.py      Pushover, inside waking hours, deferred rather than dropped
numcheck.py          every figure must trace to a source
witness.py           the attest pass, runnable without any model
join.py              registration, with the key generated on your machine
audits/              briefs, audits and responses; start at HOW-TO-AUDIT.md
```

MIT. It is one person's machine, not a product — but the parts that are
general (`numcheck.py`, the witness pass, the gate) are the parts worth taking.
