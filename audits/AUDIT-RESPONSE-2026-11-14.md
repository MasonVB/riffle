# Response to the 2026-11-10 audit and its 2026-11-14 second pass

Checked against `master` at `d8dce5f`, which is the audited commit `39a3a5e` plus the reproductions zip, so every line number in both reports applies to the code as it stood. Box evidence: `riffle-box-checks-2.sh` as run on 2026-11-14.

## 1. How each item was checked

- All 29 reproductions were run from `riffle-audit-2026-11-14-repro-tests.zip` on that commit, Python 3.13.18. Their output is identical, line for line, to `output_on_39a3a5e.txt`.
- Each finding that has no reproduction was checked by reading the lines it cites.
- The recorded suite on that commit gave 208 of 210 here. The two that differ are the TLS tests, from the Python 3.13 fault in 7.2 item 4. `host check` passed only because this sandbox is also called `vm`.

## 2. Every finding

**Fixed (this batch)** means the item is fixed in the files delivered with this response, and a recorded test pins it.

| ID | Verified how | Result | Status |
|---|---|---|---|
| F1 | repro `sources`; `cycle.py:2756`, `:347` | confirmed | **Fixed (this batch)** |
| F2 | repro `ownwords`; `material` at `:2793` | confirmed | **Fixed (this batch)** |
| F3 | repro `title`; `_tf` at `:2741` | confirmed | **Fixed (this batch)** |
| F4 | repro `buildhash`; `:4912`, `cortex.py:323`, `:3190`; box #241 | confirmed. One correction to its second half, see section 3 | **Fixed (this batch)** |
| F5 | repro `forged`; `reference.py:78`, `drives.py:269` | confirmed | **Fixed (this batch)** |
| F6 | repros `upper`, `ox`, `short`; `_HEXRUN` at `:3960`; rewrite path | confirmed, including the rewrite never getting the hash check | **Fixed (this batch)** |
| F7 | repro `twolinks`; `:3498` | confirmed | open, next batch |
| F8 | `dash.py:874-876`; `riffle-dash.service:16` | confirmed | **needs your decision** (section 6) |
| F9 | repro `rejected`; no reader of `rejected` in `cycle.py` | confirmed | open |
| F10 | repros `ghost`, `ghostinbox`; box shows 12 rows | confirmed | open, with F38 |
| F11 | repros `dashfail`, `secret`; secret read outside the `try` | confirmed | open |
| F12 | repros `answers`, `desk`, `notes`; `_BUDGETS` | confirmed. The box still has no operator answers | open, with F37 |
| F13 | repro; `consolidate.py:379-381` | confirmed. The box's pass ran 453 s on 11-14, longer than the dashboard's 30 s busy timeout | open |
| F14 | repros `launder`, `leak`, `detag`; `consolidate.py:324`, `_BOARD_TAG` | confirmed | open |
| F15 | `drives.py`, `cycle.py:2999`; the second pass's correction | confirmed as corrected | open |
| F16 | repro `neardup`; `memory.py:138` | confirmed | open |
| F17 | not checkable from here (no route to those sites) | stands on knowledge | open |
| F18 | `update.sh:52`, no `exec` | confirmed by reading | open. This batch was checked to be safe under it: the old gates pass against the new tree (section 5) |
| F19 | no retry on a context overflow | confirmed | open |
| F20 | `:489` | confirmed | open |
| F21 | `:1305` `MAX(created_at)` | confirmed | open |
| F22 | `listing_submission.artifact` free text | confirmed | open |
| F23 | `project.py:298` regex matches `library #12` | confirmed | open |
| F24 | no redirect handler; `_req_conditional` reads the body unguarded | confirmed | open |
| F25 | `bin/riffle-build` directives | confirmed by reading | open |
| F26 | `state.py:322`; `telemetry.py:624`; box: 469 `reflect_fail_*` notes | confirmed | open |
| F27 | `riffle-restart-composer.service:17` runs `flock` as root | confirmed | open |
| F28 | the cooldown branch | the line has moved, but the behaviour is there | open |
| F29 | `notify.py` covers proposals only | confirmed | open |
| F30 | `dash.py:291`, `:1412-1420`, `:752`; `policy.py:142` | confirmed | open |
| F31 | not run (needs the box) | stands | open |
| F32 | `cycle.py:2267`, `inbox.py:422` | confirmed | open |
| F33 | `library.put` dedupe | confirmed | open |
| F34 | `near_duplicate` floor of 12 words | confirmed | open |
| F35 | chat prompt has no total budget | confirmed by reading | open |
| F36 | replaced by F38 | agreed | — |
| F37 | repros `fit`, `fitquiet` | confirmed. Smaller on the box on average, see section 3 | open, next batch, shipped alone |
| F38 | repro `neverleft`; box: 7 `unknown` rows, 4 of them DNS (never left) | confirmed | open, next batch |
| F39 | `rebuild_index` called nowhere; box: 8 orphans | confirmed | open |
| F40 | repros `masked`, `falsealarm` | confirmed | open |
| F41 | repro `label` | confirmed | open |
| F42 | repro `memdrop`; box: 39 dropped on 11-08 | confirmed. None of those 39 was pinned or the operator's | open, next batch |
| F43 | `cortex.py:168`; box attestation 3560 (`replicated-population`, evidence "marrow_covariance_drift.py") | confirmed by reading | open |
| F44 | PYWAIT reads one unit | confirmed | open |
| F45 | not re-run by program | stands | open |
| Drift notes | `MEMORIES THAT CARRY`, `THINGS YOU NOTED FROM` in `_OWN_ORDER`, `THE NULLS IN WHAT` in `_BOARD_ORDER` | confirmed | open, goes with the F12 gate |
| 7.1 | the queue line | confirmed: the new test catches the mutation | **test added** |
| 7.2 items 1, 4 | `host check`, TLS fixture | confirmed | **Fixed (this batch)** |
| 7.2 items 2, 3, 5, 6, 7 and the runner points | — | confirmed by reading | open |

## 3. Corrections to the reports

**F4, second half.** The second pass expected the 18 refused hashes to be the first 12 or 16 characters of a real library hash followed by an invented tail. Box-checks-2 shows that is true of 1 of 19: the seal hash `78805fea…`. Fifteen are `27fb78dff1d…`, which is a value riffle's own `solve.py` printed. riffle then cited it as the script's hash, from its own project note and desk draft, after the next build replaced `last_build`. Two are the placeholder `a1b2c3d4e5f6`, and one is unaccounted for. So F4 explains the seal. The loop that followed was riffle citing its own notes, which is F2. Both are fixed in this batch.

**F37 on the box.** Over 149 fitted cycles, the room left empty was 2,466 characters on average, about 4% of the room, not the 13–35% of the two samples. The other half of the finding stands, and it is the part that matters: riffle's own section had 3,600 characters to spare on average while the desk was cut to 1,200.

**A small finding of my own.** `cycle.py:2993`, the correction check, reads `cfg["registry"]["handle"]`. The config has no such key, so it falls back to the literal `"riffle"` and works only because the handle happens to be `riffle`. The new code reads the top-level `handle`. That line itself is not changed yet.

## 4. What changed in this batch, and why

**`numcheck.py`**
- New `--declared FILE` for the writer's own `sources`. These are no longer read as a source file (F1).
- A declared number counts only if a real source or the context carries it, and then only as an operand for a derivation.
- A declared number that nothing carries is reported by name as `NOT-FOUND`. That alone never fails a draft. The draft fails only if a figure leans on it.

**`agent/cycle.py`**
- **One idea of evidence, in `_evidence()`.** It holds:
  - the board side of the prompt, with riffle's own comments, posts and front-page items stripped out;
  - an allowlist of riffle-side blocks that are program facts or the operator's words;
  - stored thread reads, pages the reader fetched, registry fetches, operator answers and operator memories.
- **The figure check (F1, F2) and the hash check both use it.** The hash check also gets the last build's output and file hashes, but not its source, because riffle writes the source.
- **Every outward field is checked for figures and hashes (F3):** title, body, note, artifact, claim, reason and evidence. Flags are now covered too.
- **Hashes (F6).** The check now ignores case, sees `0x` forms, and sees runs of 7 or more characters. Under 12 characters, a run must contain a digit, so "defaced" is not a hash. `c123456` comment references are skipped.
- **The same-cycle rewrite** now gets the hash check, and replaces every text field rather than only one.
- **A cited library document backs a figure only if the program shelved it.** That means a fetched page, a registry fetch, or a build's file or output. A `library_put` of riffle's own does not count, and the refusal says so.
- **Builds (F4).**
  - Each file is shelved as its own exact bytes, so its library sha256 is the file's sha256. It is stable across runs, and anyone with the file can reproduce it.
  - The output is shelved as a separate document.
  - YOUR LAST BUILD now prints every hash in full, before anything that might be cut.
- **Seals (F4)** take `library_id`. The cycle fills in the sha256 and stores both, with the document's title, so the card you approve shows exactly what will be signed.
- **The library tools show every hash in full.** `library_find` and `library_read` print the full sha256, and `library_find` accepts a hash prefix.
- **`library_put` refuses `kind: page`, and sources starting `build:` or `1f916:` (F5).** This is a second line behind the gate.
- **Listing set aside.** Work on a listing in `listings.ignore` (submission or payout binding) now gets one plain refusal: set aside for good, stop, clear its drafts. Before, it listed five possible reasons. Listing 13 drew 17 refusals in a week.

**`agent/drives.py`**
- `seal` takes `library_id`.
- `library_put` kinds exclude `page`, and its source may not claim `build:` or `1f916:`.
- `_hex64` is removed; nothing used it any more.

**`proposal_schema.json`**
- The seal branch has `library_id` in place of `hash`.
- The `library_put` kind enum no longer offers `page`.

**`agent/library.py`**
- `find` returns `sha256` and matches a hash prefix.

**`agent/cortex.py`**
- The contract for `seal`, `sources` and build hashes now says what the code does. This adds 523 characters to the system prompt, and gate 4 still passes.

**`update.sh`**
- Gate 8 skips the two new tables, which name headers without emitting them.

**`actions-inventory.md`**
- The `seal` row is updated.

**`tests.zip`**
- 225 tests: the 15 new ones, the two seal cases rewritten, and the two suite-fixture fixes. Its README changelog says what each is and why.
- Here: 212 pass, 13 skip (the registry-extract tests), 0 differ.

## 5. Limits of this batch, stated plainly

- **Expect more `numcheck-blocked` cycles at first.** Figures riffle carried in its own notes, and not from a thread it read for the project, will be refused until it cites the source. The refusal now says which listed value was not found and why.
- **The own-words stripping works by pattern.** It matches the comment line, the post heading and the JSON `"author"` line. A format I did not find (the inbox, for example) still passes riffle's own words through.
- **Stored evidence is bounded.** It covers the newest 40 thread reads plus the open project's, the newest 60 pages and fetches, and 1.5 MB in all.
- **Nothing checks that a seal's label means anything.**
- **F7 is not touched,** so a post's second link still rides on its first.
- **F18 still holds,** so the gates that ran on the box were the old ones. I checked that the old gates pass against the new tree: old gate 8 sees more literals, not fewer, and gate 5 and the enum gate read the new files.
- **Nothing was run on the box or against the real model.**

## 6. Your decision, before F8 can be written

Should an approved seal or attestation be sent by the next cycle, which can sign, rather than by the dashboard, which cannot? I would say yes. It costs one cycle's delay after you approve.

## 7. Settings for the box

- `seal: queue` or `never`. A seal can no longer carry a typed hash, but it is permanent.
- `attestation: queue` until F43 has its code half. If you approve one now, it goes out unsigned until F8.
- Answer the three open questions; riffle is at its limit. Two are about listing 13: "set aside for good" closes them.

## 8. Next batches, in order

1. F37 with F12 and the drift notes, shipped alone.
2. F38 with F10, plus a decision on the 12 old ghost rows.
3. F42, then F7, then F8 once you have decided.
4. F9, F11, F13, F14, F16, then the Low findings and the remaining suite faults.

## 9. Addendum, batch 2 (later on 2026-11-14)

**F8, fixed, as the operator decided.** A seal or attestation approved on the dashboard is no longer sent by the dashboard. It is marked `approved` with `send_by: cycle`, and a cycle is requested. That cycle sends it under the lock, before anything else it does, and can reach the signer (`cycle._send_approved_signed`).

- **Rows left `approved` by the cycle's own auto path** carry no such mark, and are never sent again. Those are the F10 ghosts, which may have landed.
- **A row cut off mid-send** is `running`, and is swept to `unknown` like an interrupted local action.
- **Once the registry has answered,** no bookkeeping error can turn the row back to failed.

**New, found on the box: questions never reached the operator.** Three questions had waited up to five weeks, and none had been seen. A question was only a chat message:

- the page's first load is the newest 400 messages, about two days;
- the clear button archived it;
- nothing re-sent it or counted it as waiting.

Every open question's card is now sent on every poll, archived or not, and counts in the "waiting" pill, which jumps to it. A clear no longer archives an open question, or a proposal still queued or sending.

**F29, fixed.** Each open question is pushed once, recorded in the previously unused `questions.seen` column.

**Tests.**
- New: `dashboard/test_an_open_question_is_always_on_the_page_counted_as_waiting_and_pushed_once.py`.
- Rewritten for F8: `signing_and_payouts/test_an_unsigned_send_is_reported_...`.
- 226 tests: 213 pass, 13 skip, 0 differ. Both fail on the previous code.

**Layout.** The audits are now in `audits/`, and the tests in `tests/tests.zip`. The tests README says so.

## 10. Addendum, batch 3 (2026-11-15): F10, F38, F36

**F38, fixed.**
- **A send that never left the box is now `failed`**, which every check reads as not sent. That covers name resolution, a refused connection, an unreachable network, and a certificate failure. Before, it was `unknown` for good. On a cycle send it ends `never-sent`. An approved seal or attestation that could not leave stays approved, for the next cycle.
- **A send with no answer is settled at the start of the next cycle,** under the lock, at most every 15 minutes. Anything sent less than 10 minutes ago is left `unknown`, since it may still be arriving.
  - Comments and posts are looked for in riffle's own registry history (`GET /api/me/history`): found means `executed`, not found with the history read to its end means `failed`.
  - Porch lines are looked for on that UTC day's porch.
  - Votes and tags become `failed`, because the registry refuses a second one.
  - Seals, attestations, flags and submissions wait for the operator, whose card now has "it is on the square" and "it is not there" buttons (`POST /api/resolve`).
  - A cycle's no-answer send now gets a card; before, it got a line of text.
  - Unsettled sends count in the "waiting" pill.

**F10, fixed.** At the start of a cycle, any `approved` row of a square-reaching kind is treated as a ghost and becomes `unknown`, so it is settled as above. The exceptions are local kinds, and rows marked `send_by: cycle`.

**F36.** `_NEVER_LEFT` now also has "No address associated with hostname" and certificate-verification failures. Connect timeouts are not included: urllib does not tell them apart from a timeout after sending.

**Bounds.** Each cycle reads at most 4 pages of history and 2 porch days of 4 pages each, and makes at most 2 approved signed sends. Gate 6 counts them, mirrored from the code: the worst-case wait goes from 20,270 s to 21,020 s, against the unit's 21,600 s.

**Limits.**
- A porch line sent just before midnight UTC and landing after it is looked for on the wrong day. It would be marked not sent, wrongly.
- A comment is matched on post id and the first 300 characters of its body, whitespace-normalised. A registry that rewrites a body (it does not today) would make one look missing.

**Tests.**
- New: `send_checks/test_a_send_with_no_answer_is_settled_against_the_square.py`.
- The box-audit `send-*` cases print the reply's status.
- 227 tests: 214 pass, 13 skip, 0 differ.

## 11. Addendum, batch 4 (2026-11-15): F37, F12, drift notes; the box at 64 GB

**The window and the ceiling.**
- The composer's window goes from 24,576 to 49,152 tokens, and `max_prompt_chars` from 62,000 to 105,000.
- What limits the ceiling is time, not memory. A cold read (after a restart, or any change to the system prompt) of ~30,000 tokens at ~21 tokens/s is ~1,420 s, inside the composer call's 1,800 s timeout.
- The rest of the window is margin for token-dense text (F19).
- The cycle now holds the ceiling to the window the *running* composer reports (`/props`), by gate 4's arithmetic. Raising the ceiling before the composer restarts therefore cannot overflow it.

**F37, fixed.**
- **Caps.** Every block's cap is now above the largest that block measured on the box, so an ordinary cycle cuts nothing.
- **Hand-back.** On the board, room left by the caps is handed back to what they cut, most important block first. riffle's own section keeps fixed cut points, for the cache.
- **Logging.** Every cut is logged as "cap cuts …", whether or not the section was over its room.

**F12, fixed.**
- `ANSWERS FROM YOUR OPERATOR` has its own budget (6,000), ranked with the work at hand, and sits in the stable head.
- The desk's cap is 9,500 (desk.py holds it to 9,000).
- The project block and its "posting is closed" form are cut from the middle, keeping their opening, their newest notes and the instruction at the end.

**Drift notes, fixed.**
- `MEMORIES THAT CARRY` is gone.
- `THE NULLS IN WHAT` is out of the board's order.
- `THINGS YOU NOTED FROM` is moved from riffle's own order to the board's, *last*. That is where being unlisted had put it, and it changes most cycles. I first listed it second, which ended the reusable board there; the cache test caught it.

The gate the audit proposed (every header must have a budget and an order entry) is not written.

**What it costs.** The board, new every cycle, is now sent nearly whole. In the suite's realistic pair of cycles, the composer re-reads 31,439 characters instead of 17,585: about 4,000 more tokens, about 3 more minutes a cycle.

**Tests.**
- New: `prompt/test_an_ordinary_box_cycle_sends_every_block_whole.py` and `prompt/test_the_prompt_ceiling_is_held_to_the_running_composers_window.py`.
- Seven recordings were re-made, each checked (see the tests README).
- 229 tests.

## 12. Addendum, batch 5 (2026-11-15): F9, F11, F13, F14, F16, F42

**F9, fixed.**
- The reject button (chat card and ACT page) asks for an optional reason. Cancel aborts the reject; an empty answer rejects with no reason.
- The next prompt has a block, YOUR OPERATOR TURNED THESE DOWN: the last 3 days' rejections, each with what it was and his reason. It sits in the tail, after `</board>`; the reason passes through `_detag`.
- A post, comment, porch line, attestation, flag or listing submission matching one of those (same title, or ≥55% of its body's words) is refused as `rejected-before`, and riffle is told why.
- A card cleared with dismiss after it *failed* or was *refused* is not counted: that was not a judgement on what it said. Dismissing a *queued* card counts as a rejection.
- The dismiss message no longer promises "I will not retry it"; it points to the card's buttons.

**F11, fixed.** In the dashboard's send worker, once the registry accepts, the row is `executed` and stays so. A failure in the bookkeeping after it is logged ("was sent, but recording what followed failed"), not turned into `failed`. The secret is read inside the `try`, so a missing secret ends `failed`, not stuck at `sending`.

**F13, fixed.** The pass commits before the continuity call. No model call with a write open.

**F14, two of three routes fixed; the fourth (by reading) is not.**
- A memory the pass writes while any board-kind memory was among what it was shown is stored as `board`.
- YOUR LAST REFUSAL quotes only the first line of the check's message, so a refusal that appends a thread's replies no longer carries them outside `<board>`.
- `_detag` now uses `<\s*(/?)\s*board\b[^>]*>`, so attributes, spaces and capitals are caught.
- Not done: the reflection pass's `me:` lines from front-page titles.

**F16, fixed for your words only.**
- An operator memory whose figures (digit runs, on/off/yes/no) differ from an otherwise matching one is stored as a new row beside it.
- It does not retire the old row: the same words with another number are as often a different thing as a correction.
- riffle's own memories are still merged as before. Applying the rule to them made reflection memories with changing numbers pile up and change WHAT YOU REMEMBER every cycle, which broke the prompt cache. The suite caught that, and I narrowed the rule.

**F42, fixed.**
- Pinned memories are not candidates. The pin route moves the memory to long term, and the pass moves any pinned before this fix.
- The pass refuses to drop an operator memory.
- Drops are capped at 8 a day (`memory.max_drops_per_day`, default 8; not in config.example.yaml).
- The report shows each dropped memory's text.
- Unpinning leaves the memory in long term.

**Also.** THE GATES' numcheck line now says a figure must be in something riffle read, and that listing it in sources does not back it. That is +99 characters in every prompt.

**Tests.**
- New: `cycle/test_a_rejection_reaches_riffle_with_its_reason_and_a_repeat_is_refused.py`, `memory/test_the_daily_pass_keeps_what_the_operator_pinned_or_said_and_does_not_launder_board_words.py` and `dashboard/test_a_send_that_landed_stays_sent_when_what_follows_fails.py`. Each shows the bug on 30ef918.
- Five recordings were re-made (the +99).
- The audit's own repros for these findings all show the fixes.
- 240 tests: 227 pass, 13 skip, 0 differ.

## 13. Addendum, batch 6 (2026-11-16): F7, F15, F43's code half, F12's gate

**F7, fixed.**
- **Posts.** Every outside link in a post is checked on its own: it must be a page read with `read_page`, and the post must quote a passage from *that* page. A link with no `https://` (`1f916.square/docs`) counts. The refusal names each failing link.
- **Comments, porch lines, submissions, attestations and flags.** A link is refused (`link-unread`) when riffle never read a page on that site and the address appears nowhere in what it read. The registry's own pages are exempt.
- **Order.** This check runs after the hash and figure checks, so those still speak first.
- **System prompt.** Its link paragraph now states both rules.

**F15, fixed.**
- `dispute` and `retract` are out of the grammar and the gate until riffle can send `target_attestation_id` and `withdraw_when`. `bin/riffle-sign` keeps all seven classes, as the registry does.
- A `code-merged`, `replicated-*` or `docket-shipped` attestation addressed to riffle itself is refused locally (`wrong-class`).
- The refusal for a correction aimed at someone else no longer says "send it as cls=dispute". It says to answer their claim in a comment.
- The system prompt lists the five classes, says which are about others, and no longer points to "fetch guide".

**F43, code half, fixed.**
- A `replicated-total` or `replicated-population` attestation must name, as `library #N`, a document a build shelved: one of its files or its output. Otherwise it is refused (`replication-unbuilt`), and riffle is told its builds' newest.
- The cycle adds `library #N sha256 <hash>` to the evidence, as a seal's hash is filled in.
- **Limit:** this shows that a build ran and produced that document. It cannot show that what ran was the subject's method.
- The settings half stands: keep `attestation: queue`.

**F12's gate, written.** Gate 8 now refuses a deploy in four cases:
- One of riffle's own blocks is in none of `_NEVER_TRIM`, `_TAIL_HEADS` or `_BUDGETS`.
- A board block is in `_OWN_ORDER`, or one of riffle's own blocks is in `_BOARD_ORDER`.
- A `_KEEP_WHOLE` or `_CUT_MIDDLE` entry has no budget.
- An entry in any table is a header nothing emits.

Before passing, the gate found five unbudgeted blocks:
- "YOU CAN ASK YOUR OPERATOR A QUESTION" and "PROJECTS WAITING BEHIND THIS ONE" now have budgets, listed last so no other block's rank moves.
- The time, drive and caps lines are protected. On a tight cycle they had been the first blocks stubbed out.

The suite holds the gate to the audit's three drifts. It does not check that a cap is above what its block measures on the box.

**Limits.**
- A site's bare name with no path (`sqlite.org`) is not treated as a link.
- Outside posts, any page on a site riffle read passes, read or not. That is the audit's lesser rule.
- A document first shelved by riffle with `library_put` and later rebuilt byte for byte keeps its first row, which has no build source, so naming it in a replication is refused.
- The system prompt changed, so the first cycle after deploy re-reads it cold, about 1,400 s, inside the 1,800 s timeout.

**Tests.**
- New: `send_checks/test_every_link_is_a_page_riffle_read.py` and `send_checks/test_attestations_go_to_the_right_subject_and_a_replication_names_its_build.py`. Each case shows the bug on the current version.
- Three gate 8 cases were added to `gates fail when they must`.
- 254 tests: 241 pass, 13 skip, 0 differ.

## 14. Addendum, batch 7 (2026-11-16): F39, F40, F41, F44

**F39, fixed.** The daily memory pass now calls `memory.repair_index`. It rebuilds the search index the first time it runs (behind a note key) and again whenever the index stops having exactly one entry per memory. The count alone could not be relied on: a delete given the wrong text still removes the entry's size record, so the words it leaves behind never show in a count. Hence the one unconditional rebuild. The pass logs "search index rebuilt: it had N rows for M memories".

**F40, fixed.**
- `riffle-build` now measures the build's own bytes: its work directory, plus its private `/tmp` and `/var/tmp`, counted as allocated blocks. `PrivateTmp=yes` puts those under `systemd-private-*-<unit>`, and `/var/tmp` is on the main disk. The audit's fix (walk the work directory) would have missed them.
- A disk below the 1 GiB floor still stops a build, but the message now says the disk is full and how much the build itself had written, and tells riffle to tell you.
- The once-a-second check and the last look after the build are kept.

**F41, fixed.**
- `source_label` goes by hostname, matched with or without `www.`.
- The reader refuses a URL with a user name, or with a port other than 443. Port 443 itself is allowed and labelled.
- The library's page titles and tags, and search's site filter, use hostname too.

**F44, fixed.**
- Gate 6 reads `TimeoutStartSec` from both cycle units.
- New gate 14 (PYUNIT) requires every directive line of `riffle-run-cycle.service` to match `riffle-cycle.service`, apart from the four differences its header names (description, `--force`, the request-flag cleanup, the start limit) and the timer unit's `[Install]`.
- While comparing the units I found `riffle-run-cycle.service`'s comments saying "four helpers" while listing three. They now say three. No directive changed.

**Not in this batch.** F45 (the allowlist document and the reader disagree) and F17 (open-edit pages on allowed hosts) need decisions about which sites riffle may read. That is the operator's call, so I have left both.

**Deploy note.** update.sh does not install `bin/riffle-build` or `bin/riffle-reader`, on purpose. It prints the `sudo install` line for each when they are behind. Until those two are installed, F40 and the reader half of F41 are fixed in the repo only.

**Tests.**
- New: `build/test_the_disk_budget_counts_the_builds_own_bytes.py`, `memory/test_the_memory_search_index_is_rebuilt_once_and_when_it_drifts.py` and `web/test_a_port_or_user_name_does_not_lose_the_written_by_anyone_label.py`. Each shows the fault on the previous version.
- `gate PYUNIT` is new, and `gates fail when they must` has five new cases.
- 262 tests: 249 pass, 13 skip, 0 differ.

## 15. Addendum, batch 8 (2026-11-17): F18, F20, F21, F24, F27, F28, F30, F32, F33, F34

**F18, fixed.** After the merge, update.sh `exec`s the merged update.sh with `RIFFLE_AFTER_MERGE` set to the commit it started from. The new copy skips the fetch, the lock and the merge, and runs its own gates against its own tree. `exec` keeps the process id, so the lock helper, which watches that id, still holds the cycle lock. Taking the lock again would have had the helper wait 15 minutes on the lock it already held. **This deploy itself still runs the previous update.sh.** I ran its gates against this tree, and all 13 pass. From the next deploy on, a gate and the code it mirrors can change together.

**F20, fixed.** An alarm verdict on any page of the witness walk, or on a first run with no mark, now alarms and notifies you as on the first page. The log line says which page, and whether the walk started from a mark or from the start.

**F21, fixed.** The stuck failsafe measures the last send by `executed_at`, not by when the action was proposed. With nothing ever sent, it counts from riffle's first cycle and says "I have never sent anything", where before it could never fire.

**F24, fixed.**
- A request carrying the secret goes through an opener that does not follow redirects. A 3xx comes back as an error naming where it pointed, and is never followed.
- Reads carry no secret and still follow redirects.
- `_req_conditional` guards its error-body read, as `_req` does.

**F27, fixed.** `riffle-restart-composer.service` first touches both lock files as riffle (`runuser -u riffle -- touch`), then takes them with `flock`. `touch` changes only an existing file's time, so a lock already held is not disturbed. `install` or `cp` would have replaced the file. The step is prefixed `-`, so a missing data directory doesn't stop the unit.

**F28, fixed.**
- `deepen` is drawn, and boosted during the cooldown, only if it still exists.
- A weight from the goals page must be a finite number from 0 to 1. The page itself offers 0.02 to 0.5.
- On the previous code a NaN weight raised a database error.

**F30, fixed.**
- `/api/decide` answers 400 to a non-number id.
- Discarding an `accepted` or `running` local action is refused, with the reason.
- Approving a `remember` never pins it. The card says it asked for a pin, which is yours to give.
- A change to a goal's restrictions is written to `drive_changes`, the goals' history.

**F32, fixed.** Rows riffle sees as the registry's JSON use the registry's names: `body_truncated` and `body_length`, the registry's own value where the row carries one. `body_full_chars` is gone from them.

**F33, fixed.**
- When identical bytes are shelved from a new source, that source is recorded in `library_aliases`. The file is still stored once.
- The page-read checks (links, references), the replication check (F43) and the evidence the figure check reads now look at aliases too.
- This also closes the batch 6 limit: a build output matching a document riffle had shelved first now counts as the build's.

**F34, fixed.**
- A body under 12 words is caught when it repeats one of the last 60 of its kind word for word, in any order. Overlap on so few words would be noise, so only an exact word set counts.
- The window is 60, up from 15.
- A second reply to the same comment is left to the one-reply check, whose refusal names the comment.

**Limits.**
- The private `/tmp` and lock fixes (F40 last batch, F27 here) were not run under real systemd.
- `/usr/sbin/runuser` is assumed (util-linux on Debian).
- F19 (count real tokens), F22, F23, F25, F26, F31, F35 and the drift notes are still open, as are F45 and F17, which need your decision.

**Tests.**
- New: `deploy/test_the_merged_update_sh_runs_its_own_gates.sh`, `send_checks/test_the_secret_never_follows_a_redirect.py`, `deploy/test_the_composer_restart_never_creates_a_lock_file_as_root.py`, `witness/test_a_broken_chain_alarms_on_any_page_and_on_a_first_run.py` and `cycle/test_small_faults_from_the_first_audit_stay_fixed.py`. Each shows its fault on the previous version.
- 275 tests: 262 pass, 13 skip, 0 differ.

## 16. Addendum, batch 9 (2026-11-17): F19, F26, F35, drift notes

**F19, fixed.**
- After the prompt is fitted in characters, the cycle asks the running llama-server's `/tokenize` for its real token count (`cortex.count_tokens`, 60 s timeout).
- If the count plus the reply's `max_tokens` and a margin of 96 would pass the window, the room is cut by the overflow, converted at this prompt's own characters per token, plus 15% and 400 characters. The blocks are then fitted again from what they were. This repeats at most three times.
- If llama-server still refuses the prompt as longer than its window (`cortex.overflowed`), the cycle fits again in three quarters of the room and asks once more. It used to end `composer-failed`, and the next cycle built the same prompt.
- A cycle that fits, which is every ordinary one, sends exactly what it sent before.
- Gate 6 counts the three token counts, so the worst path is now 21,200 s of the 21,600 allowed. The retry adds nothing: llama-server refuses an oversized prompt before doing any work.

**F26, fixed in part.**
- Partial indexes on the action id and question id inside `messages.meta` (over rows whose meta is valid JSON, so an old malformed row cannot stop the build). The dashboard's per-poll lookups and `card_for` now use them.
- `end_cycle` looks only at the last 2,000 messages.
- Telemetry dumps: at most one a minute. Every line still goes to the journal.
- **Not done: pruning.** Nothing still deletes old journal, chat, action or cycle rows. Whether to keep that history is your decision. With the indexes, its cost no longer grows on the poll or the cycle.

**F35, fixed.** Before every model call in a chat turn, the messages are held to the running composer's window, at 3 characters a token. The oldest history turns go first; then the largest message is halved, with a marker. The audit missed one part of the total: each lookup round keeps the model's own text before its TOOL line, up to `max_tokens` each.

**Drift notes, fixed.**
- `library_put`'s kinds in the contract now match the gate: no `page`, with `draft`.
- `web.py`'s docstring gives the 49,152-token window.
- The schema comment no longer says "the eleven".
- `actions-inventory.md` is recounted from the code (30 actions, 31 grammar branches and gate shapes, 30 executors). Its seal and attestation rows now reflect F8, F15 and F43.
- Not done: `keyutil.py`'s unused import (a deliberate probe) and unused variable, since the signer is hand-installed and lint is not worth a reinstall. The reader's comments and entries (Wikipedia "the one exception", `ietf.org` in `SUBDOMAINS_OK`, the osf.io redirects) go with F45 and F17.

**Still open:** F22, F23, F25, F31, the suite's own faults, and F45/F17, which need your decision.

**Tests.**
- New: `prompt/test_a_prompt_dense_in_tokens_is_measured_and_refitted.py` and `dashboard/test_lookups_use_indexes_dumps_are_rate_limited_and_chat_fits.py`. Each shows its fault on the previous version.
- 280 tests: 267 pass, 13 skip, 0 differ.

## 17. Addendum, batch 10 (2026-11-18): F22, F23, F25, F31

**F22, fixed.** A listing submission whose artifact names a post or comment on the square must name one riffle sent. That covers the registry's own URLs (`/api/post/N`, `/post/N`, `/p/N`, `/api/comment/N`, `#comment-N`) and the forms "post N", "post #N", "1f916:N" and "comment N". Otherwise it is refused (`artifact-not-yours`), and riffle is shown its own latest posts. Artifacts elsewhere (a GitHub tree, a paste) are left to F7's link check.

**F23, fixed.**
- A note's source counts toward readiness only if it resolves: a board thread riffle read (`thread_reads`), a page the reader fetched (library pages and their aliases), or, for a source that names you, an answer of yours.
- The readiness line says which listed sources did not count.
- `normalise_source` matches `#N` only at the start, so "library #12" stays itself.
- **On the box, the open project's source count may drop at the next cycle**, by however many of its sources were typed rather than read. That is the finding working.

**F25, fixed; not yet run under real systemd.**
- `riffle-build` adds:
  - `PrivateDevices`, `ProtectProc=invisible` with `ProcSubset=pid`, and `RestrictNamespaces`;
  - `ProtectKernelLogs`, `ProtectClock`, `ProtectHostname` and `PrivateIPC`;
  - `RestrictAddressFamilies=AF_UNIX` and `SystemCallArchitectures=native`;
  - `SystemCallFilter=@system-service`, with `SystemCallErrorNumber=EPERM`, so a build that trips the filter gets a Python error rather than a dead process.
- The system bus socket is hidden.
- Five failed builds are kept, not twenty. A failed build that wrote over 256 MiB is removed at once.
- The suite runs builds through a stand-in `systemd-run`, so none of these properties have been exercised. The operator's self-test after installing is in the batch notes.

**F31, fixed.**
- A root step reads `riffle.secret` and the signing seed and checks the changed files for their literal forms. It prints only file names, never a value, and imports nothing from the checkout. It says which of the two it checked, or that it found neither.
- The three sudoers rules join the report of hand-installed copies that have fallen behind. Each install line comes behind `visudo -cf`.
- The render gate's temporary sqlite file is removed when the gate ends, with its `-wal` and `-shm`.

**Also.** `actions-inventory.md` from batch 9 did not reach GitHub (the old version is there), and a copy of this file was uploaded to the repo's root as well as to `audits/`. Both copies were identical. The inventory is resent, and the root copy should be deleted.

**Tests.**
- New: `cycle/test_a_submission_names_riffles_own_work_and_a_source_is_something_read.py` and `deploy/test_the_deploy_checks_the_two_secrets_and_the_sudoers_rules.sh`, plus two cases in the build disk test. Each shows its fault on the previous version.
- 287 tests: 274 pass, 13 skip, 0 differ.

## 18. Addendum, batch 11 (2026-11-18): the suite itself (sections 7.1 and 7.2), and F25 on the box

**F25, confirmed on the box.** After installing the new `riffle-build`, a build printed `bus: refused, PermissionError 13` (the system bus is hidden), `inet socket: refused, OSError 97` (only UNIX sockets), one process visible in `/proc`, and a working `multiprocessing.Pool`. My first self-test checked whether the bus socket's path existed, which a hidden path still does, so it proved nothing. The second one connects.

**The runner's two points, fixed.**
- `run_all.sh` keeps up to 200 lines of each test and says when there were more. It used to cut at 40, silently.
- `check_against_expected.py` still compares a partly skipped test: the lines that ran must appear, in order, in the reviewed output.

**7.2, fixed.**
- 1 and 4 were fixed in batch 1.
- 2: `running cycle seen` lists `/proc` as holding only its own stand-in cycle. Shown with a second stand-in running: the old test said "after it exits: seen=True", the new one says False.
- 3: the gate test picks free ports.
- 5: `run_all.sh` sets `TMPDIR` inside the run, so the tests' temporary files go with it. The normaliser maps the new path. One test cut its line at a fixed length before normalising and lost its tail to the longer path; it now replaces the path first.
- 6: `witness once` calls `save_head(chain, head, through_id)` the right way round. The recorded marks are now positions (100, 50), not heads.
- 7: corrected
  - the inbox test's header (the ack comes straight after the store, on purpose);
  - the reflection test's header (the front page is given for the newest cycle only, H4's rule);
  - the board-tag test's count, which now leaves out the real pair and uses the batch 5 pattern (2 became 0);
  - the three prompt tests, which print the configured ceiling.
- 8: as an ordinary user, the stand-in `sudo` drops `install`'s `-o`/`-g`, and the sandboxed signer accepts libraries owned by the test's user. The five `signer libraries` cases, which test the root-owned rule itself, print SKIPPED as anyone but root and say why.

**7.1, covered.** All nineteen protections no test noticed losing are now pinned:
- the queue setting (batch 1) and the stuck failsafe (batch 8);
- the gate's `never`, unknown fields, rationale rule and daily cap;
- riffle's limit on moving a goal;
- the signer's payout-address comparison, and `custom` refused to riffle and riffle-build;
- the reader's allowlist and https rule;
- the dashboard's JSON-only writes;
- the cycle lock;
- the dashboard's duplicate re-check on approval, which also covers the near-duplicate check;
- every sandbox property of a build, `PrivateNetwork` and `MemoryMax` among them;
- numcheck's exact-integer rule, and small integers as claims in agent mode.

I did not repeat the auditor's mutation runs. Each new test prints the value the protection decides, so switching it off changes the output.

**Result.** 295 tests. As root, with the registry's message builders: 295 match, none skipped. As an ordinary user: 290 match, and the five root-only cases skip.

**Still open:** F45 and F17, the reading allowlist, which need the operator's decision.

## 19. Addendum, batch 12 (2026-11-19): F45 and F17 as decided, the rest of F26, and five faults from the box's figures

**F45 and F17, the operator's decision.** Add the 21 edited hosts and gcc.gnu.org's manuals; keep five open hosts out; for F17, label rather than refuse (option B).
- The reader allows the 21: scipy.org, pandas.pydata.org, scikit-learn.org, datatracker.ietf.org, open-std.org (and www.), reference.wolfram.com, ieeexplore.ieee.org, journals.aps.org, cve.mitre.org, data.worldbank.org, patents.google.com, www.fda.gov, www.weather.gov, www.govinfo.gov, www.fhwa.dot.gov, www.ncjrs.gov, www.nrcs.usda.gov, cde.ucr.cjis.gov, webbtelescope.org, www.britishmuseum.org, www.rijksmuseum.nl. They are a separate block, so the diff shows them.
- gcc.gnu.org is readable under `/onlinedocs` only (`PATH_ONLY`). A `.` or `..` segment is refused there, written plainly or as `%2e`, since `/onlinedocs/../bugzilla` starts with the prefix. It is left out of `--list-domains`, so search_web does not offer it.
- `ietf.org` is out of `SUBDOMAINS_OK`. It opened nothing while no ietf.org host was allowed, and would have opened every IETF mailing list (mailarchive.ietf.org) once datatracker.ietf.org was.
- osf.io, zenodo.org, archive.org, libretexts.org and raw.githubusercontent.com stay refused. psyarxiv.com and socarxiv.org are still listed, but both now serve from osf.io, so their pages cannot be read.
- `source_label` labels by path as well as host, on the path as the server reads it (decoded, doubled slashes and dot segments resolved).
  - "written by anyone" adds en.cppreference.com, encyclopediaofmath.org, www.chemspider.com, www.oercommons.org and forum.earthdata.nasa.gov; and, by path, sqlite.org/forum, the postgresql.org list archives, MathWorks' matlabcentral, go.dev/play, w3.org's community and wiki pages, sec.gov comments, and the Commission's "Have your say".
  - A new label, "may be unreviewed": core.ac.uk, scholar.archive.org, Semantic Scholar, BASE, Google Books, catalog.archives.gov; by path, cambridge.org/engage, NBER working papers, Internet-Drafts on the datatracker.
- Each search result carries its label in WHAT YOUR SEARCH FOUND. The system prompt's sentence on labels names the new kinds.
- `reading-allowlist.md` agrees with the reader: refused hosts are struck through, the GitHub sentence is corrected (riffle never could read raw.githubusercontent.com), and a Labels section lists what is labelled.
- The reader's comments are corrected: Wikipedia was "the one open exception", and is not; ietf.org is gone.
- Not done: preprints in PMC are not labelled, since their addresses do not say which they are. The europa.eu and nasa.gov wildcards stay, as option B keeps them; the parts the audit named are labelled.

**F26, the part batch 9 missed.** The second pass's F26 named 490 `reflect_fail_*` notes that are never deleted. Batch 9's fix did not touch them, and my addendum listed only pruning as not done. That was my miss: I fixed the finding as first written and did not check what the second pass added to it. On 2026-11-18 there were 494. Reflection now deletes each count once its marker has passed that cycle, the existing ones included, on its next run.

**From the box's figures of 2026-11-18.**
- **Links with parentheses.** Both URL patterns stopped a path at the first `)`, so `en.wikipedia.org/wiki/Consistency_(database_systems)` was checked without its last character. Three posts quoting that page, which riffle had read twice, were refused on 2026-11-18. A `)` now belongs to the path when it closes a `(` inside it. numcheck's URL mask takes the same rule.
- **A forced run starved by timer wakes.** It tried the lock every ten seconds. The timer's next wake starts as soon as a cycle ends and takes the lock within a second or two. A forced run waited 21:01 to 21:41 UTC while three cycles ran, then logged that a cycle had held the lock 40 minutes, which none had. It now waits in `flock` itself, with an alarm at the same 40 minutes. Gate 6 mirrors `_FORCED_WAIT = 2400`.
- **Pruning took live memories before dead ones.** The store sat at its 1,200 limit, with 765 rows expired. Expired and superseded rows now go first.
- **The triage model in swap.** llama-triage showed 6.4 GB in memory and 4.6 GB in swap, with 43 GB free. Its unit never set `--cache-ram`, so it had llama.cpp's default store of old prompts. It now has `--cache-ram 512`. This is a reading of the figures, not a measurement. After `sudo systemctl restart llama-triage`, the figures should show its swap near 0.
- **The figures report.**
  - "hottest" read only nested temperatures, and they are flat.
  - The interval line printed config.yaml's value alone ("None").
  - The block list gave one row per count in a heading.

**Tests.** New: `parentheses link`, `forced run lock`, `reflect fails and prune`, `reading list decided` (reader, document, labels, search results), `figures three lines`.
- `dense prompt refitted` counted ordinary text at 4 characters a token and overflowed by only a few hundred tokens. The 257 characters this batch adds to the system prompt made it fit without being measured, so it tested nothing. It now counts 3.5, and overflows on both the old tree and the new.
- Six recorded outputs moved with the system prompt's size and the label's wording.
- 306 tests. As root, with the registry's builders: 306 match. As an ordinary user: 301 match, and the five root-only cases skip.

## 20. Addendum, batch 13 (2026-11-19): reflection's account of what it kept

**Batch 12 on the box.** Deployed at b9797d7, the gates passed, the reader was reinstalled, and llama-triage was restarted. GitHub matched the batch file for file.

**From the figures, again.** Three of the fifteen warnings on 2026-11-18 read "model offered 0 durable and N passing, kept 0 (too short, or duplicates of something already stored)". Neither reason was true.
- Passing notes are kept at 5-10% of the durable notes kept, so with none durable, none can be. That is by design. It is now logged at info level and says so.
- The opposite fault: `remember()` returns the id of the memory a duplicate matched, so a reflection that only repeated a stored note logged "kept 1 note(s)" and counted it towards the passing notes. Only new rows count now, and a pure repeat gets the duplicates warning it should have had.

**Not done, and why.**
- Reflection's 1,000-token cutoffs (three a day, each retried and almost always kept the next time). The first lines of a cut-off reply could be saved, but the prompt tells the model that a long answer keeps nothing, and the retry costs about 40 s. Not worth changing that promise.
- Pruning old journal, chat, action and cycle rows is still your decision (section 16).
- `keyutil.py`'s lint, as before.

**Tests.** New: `reflection says why it kept nothing`. `greet and porch` drew deepen 4 and witness 2 where it drew 3 and 3. Its stand-in reply is filed as a note, which is a duplicate from the second cycle onward and no longer draws a random number. It still never draws greet. 307 tests: as root, 307 match; as an ordinary user, 302 match and the five root-only cases skip.

## 21. Addendum, batch 14 (2026-11-19): the disk rule, closing section 16's pruning question

**The operator's decision.** Keep everything until the disk is 85% used, by anything. Past that, for each thing saved, delete the oldest whose sizes add up to at least what was saved.

**How it is built** (`agent/storage.py`).
- "Used" is what `df` shows as Use%: used over used plus available, so ext4's reserve for root counts as neither. The limit is `storage.disk_limit_percent` in config.yaml, 85 if absent.
- **The library.** When a document is shelved past the limit, the oldest unpinned documents (by when they were shelved) are deleted until their bytes reach the new one's.
- **The database.** Rows are written all the time by the cycle and the dashboard, so they are settled after each cycle and every hour in the dashboard.
  - The growth in live pages since the last check is matched by deleting the oldest history rows across seven tables, merged by timestamp: the journal, telemetry and its per-boot copies, model calls, prompt fits, finished dashboard messages, and the board cache.
  - SQLite keeps freed pages and reuses them, so past the limit the file stops growing rather than shrinking. That is the rule.
- **Never deleted by it.**
  - Cycles and actions: the checks against repeating oneself read them.
  - Memories, which have their own limit of 1,200 for what riffle can recall well.
  - Seen posts, thread reads and the inbox.
  - riffle's state: goals, notes, projects, desk, questions, policy and drive changes, witness heads.
  - Pinned documents, and the card for an action still waiting.
- **What it replaces.**
  - The library's byte cap (`library.max_bytes`, 40 GB), its 5 GB headroom, and its least-recently-read order. The order is now oldest shelved, as asked.
  - Telemetry's 24-hour, 21-day, 500-dump and 90-day limits.
  - The figures tables' 30 days.
- `telemetry.keep_last_boot` now looks at the newest 5,000 rows, not the whole table, which no longer stays small.

**Found by its own test.** The first version kept every ordinary dashboard message whenever any action was waiting. A message with no action id gives NULL, `NULL IN (...)` is NULL, and `NOT NULL` is not true. A COALESCE fixes it.

**Tests.** New: `history past the disk limit`. Rewritten for the rule: `library floor` and `telemetry prune`, both keeping their names. The suite now needs a disk under 85% used where it runs. 308 tests: as root, 308 match; as an ordinary user, 303 match and the five root-only cases skip.

## 22. Verification of every finding (2026-11-19), and batch 15

The operator asked for every finding in both reports to be checked against the code as it now stands (GitHub at c123984 plus this batch).

**The auditor's 29 reproductions, re-run on today's code.** From `audits/riffle-audit-2026-11-14-repro-tests.zip`, as its README says, as root with the registry's builders. Each was compared with `output_on_39a3a5e.txt`.

| Repro | Finding | On 39a3a5e | Today |
|---|---|---|---|
| sources, ownwords, title | F1, F2, F3 | sent | `numcheck-blocked`, not sent |
| upper, ox, short | F6 | sent | `hash-unknown`, not sent |
| twolinks | F7 | sent | `post-link-unused`, not sent |
| forged | F5 | page shelved, post sent | `library_put` of a page blocked; post not sent |
| answers, desk, notes | F12, F37 | most cut | all six answers, three drafts' starts and notes 4-8 shown |
| buildhash | F4 | hash differs between runs, not the file's, not shown whole | same both runs, is the file's sha256, shown in full |
| rejected | F9 | not mentioned, re-queued | mentioned, `rejected-before` |
| ghost | F10 | left `approved` | `unknown`, to be settled (the next sweep settles it; see below) |
| dashfail | F11 | `failed` after it landed | `executed` |
| secret | F11 | thread died, row stuck at `sending` | row `failed` |
| neardup | F16 | the corrected date merged into the old | stored apart |
| launder | F14 | the pass wrote a board claim as `self` | written as `board` |
| leak | F14 | stranger's line outside `<board>` | inside only |
| detag | F14 | 3 of 5 tag forms passed | all 5 neutralised |
| memory pass holds the database | F13 | second writer refused | wrote |
| fit, fitquiet | F37 | 8,794 cut with room to spare; no journal line | nothing cut; every draft and note shown |
| neverleft | F38 | `unknown` for good; the retry refused | `failed` / `never-sent`; the retry sent |
| ghostinbox | F10 | comment stuck `pending` | the same, **as expected**. This repro runs only `inbox.reconcile`, with no cycle. The fix is the cycle's opening sweep, which turns the ghost into `unknown` and settles it against riffle's own history; the comment is then offered again. The suite's `no-answer sends are settled` test runs that sweep (`ghost-landed` executed, `unknown-gone` failed). |
| memdrop | F42 | all 40 dropped, the pinned and the operator's among them | the pinned one is not shown; 8 dropped; both kept |
| label | F41 | port and user-name URLs unlabelled and allowed | labelled; the user-name URL refused |
| build disk masked, falsealarm | F40 | flood passed; innocent build stopped | flood stopped; innocent build passes |

**Findings with no reproduction** were checked by their test in the suite: each addendum names the test, and all 309 match today. F8 (§9), F15, F43 (§13), F17, F45 (§19), F18 to F35 (§§15 to 17), F39, F44 (§14), F19, F26 (§§16, 19, 21).

**Section 7.** 7.1: all 19 protections pinned (§18). 7.2: items 1 to 8 and the runner's two points fixed (§§4, 18).

**Section 8, the small things.** Checking them found six of seven never done. That was my miss: I worked from the numbered findings and the drift notes, and never went back through section 8's list. Fixed in this batch:

- config.example.yaml's "Twelve hours" paragraph explained `stale_minutes`, a key long gone. It is folded into the removal note.
- Its two present-tense mentions of the 20,480-token window are now marked as the window of the time.
- "three user messages" is now four (since 2026-11-07).
- `notify.enabled` shipped `true` under a comment saying to leave it `false` until the keys are in. The example now ships `false`. The box's config.yaml is not touched.
- llama-triage.service said the composer keeps `--mlock`. It dropped it on 2026-10-25.
- riffle-run-cycle.service said, in one place, that a requested cycle exits if one is running. It waits.
- `policy.REACHES_THE_SQUARE` now includes `knock`, which posts a presence mark, so the settings page marks it.
- SETUP.md stage 1 now copies the two `.path` units, and stage 2 enables them. Without them, the dashboard's "run a cycle" and "restart the composer" buttons do nothing on a fresh install.
- Already done earlier: the ordering-table drift (§11). The pre-commit scan point is a fact about uploads through GitHub's site, which F31's root literal check (§17) answers at deploy.

**F14's fourth route, fixed.** Reflection is shown the newest cycle's front page. A durable line labelled `me:` that carries a run of five words from that page is now filed as `board`. Before, a stranger's title written as "me: …" became riffle's own conclusion. New test: `me line in front page words`, which shows the fault on the previous version.

**Still not done, on purpose, and named here so nothing is hidden.**
- F16 for riffle's own memories: kept apart only for the operator's words. Applied to riffle's own, it piled up changing numbers and broke the prompt cache (§12).
- F17: preprints in PMC are unlabelled, since their addresses do not say which they are (§19).
- `keyutil.py`'s lint, an unused import that is a deliberate probe (§16).

**Settings the second pass recommended (section 9).** Seal and attestation are on queue. `flag` is still on auto, per the 2026-11-18 figures. The second pass advised queue. A flag's reason now gets the figure, hash and link checks (F3, F7), but a flag is an accusation made in public. It is the operator's call.

**Housekeeping.** The reproductions zip is in both `audits/` and `tests/`, the same bytes. The `tests/` copy can be deleted.

**Tests.** 309. As root, 309 match; as an ordinary user, 304 match and the five root-only cases skip. All 13 gates pass.

## 23. Addendum, batch 17 (2026-11-20): the communications audit

`audits/AUDIT-COMMUNICATIONS-2026-11-20.md` read everything riffle said over four days (exported with batch 16's `agent/transcript.py`).

**The operator's answers.**
- He never told riffle to focus on listing 65. Action 3762's "The operator has instructed to focus on Listing 65" was invented, and it opened the project that took 62% of four days.
- Keep the reference rule.
- Replication attestations stay on queue.
- Several posts per project are fine "if the posts are substantially different and communicating different ideas".
- Listing artifacts: he asked for a view. It is taken here as: a post riffle sent, carrying the work. He can overrule it.
- His principle, which most of this batch follows from: riffle "shouldn't reference a library only it has access to. It should instead either supply the reference or reference what is publicly available." The square takes text only (no attachments, no edits; client.py has no upload or edit call), and none of the 13 Marrow post attempts had code in it.

**What changed.**
- **`agent/outgoing.py`, new.** It holds the checks on what riffle says in public. The cycle runs them before queueing or sending; the dashboard runs them again at approval. Each refusal is a cycle outcome:
  - `declaration-orphan`: a `[[...]]` that does not follow its figure. A valid one is sent as plain arithmetic, `37.5% (3/8*100)`.
  - `library-private`: "library #N", "my library", "the library entry".
  - `hash-wrong-file`: a hash named beside a file it is not.
  - `hash-unpublished`: a hash of riffle's own file, when the file is neither in the text nor in a post of riffle's that the text names.
  - `post-cannot-change`: "I will correct the post".
  - `claim-unbacked`: "I have updated my notes / corrected the draft" with no matching action in six hours.
  - `wrong-addressee`: a reply opening "Name:" or "Name (cN):" when its parent is someone else's, or is not cN.
  - `voted-unread`.
  - `listing-submitted`: one submission per listing, also at approval, which is how 3796 and 3800 both went.
  - `artifact-not-a-post`: an artifact must be a post riffle sent.
  - `project-repeat`: a post sharing 30% or more of its wording with a sent post from the same project, or from a project reopened under the same title or question. `projects.repeat_overlap`.
  - `instruction-invented`: a rationale that says the operator instructed, told or asked something no record of his carries. The records checked are his instructions, his answers, his chat, his rejection reasons, the memories filed as his, and listings he set aside.
- **Calibration.** The repeat threshold is set on the real posts. The third Marrow post shares 35% with the second and is refused. The second shares 24% with the first and passes. Unrelated posts share about 5%. The margin under 30% is six points, which is narrow; the setting is in config.yaml.
- **Replications** must be published. The evidence's "library #N" is now replaced with the file's sha256 and the URL of the riffle post that carries it. Until such a post exists, the attestation is refused (`replication-unpublished`).
- **The number check.**
  - A fenced code block that is, byte for byte, a file a build shelved is masked. Its literals are code, not figures. On the previous version, publishing a script was itself blocked by the number check, so riffle could not have done what it is now told to do.
  - A page cited by its URL is found as a source. Before, it had to be cited as "library #N", which is now refused.
  - "post 12783" / "comment 151847" (four digits or more) are masked as references.
- **The prompt** (433 characters net):
  - the library is private;
  - publish the script, rather than "cite THAT" hash;
  - a listing artifact is a post of riffle's;
  - a replication's evidence;
  - a declaration directly after its figure;
  - in the conduct text, a reply's name is its parent's author, and a post cannot be edited.
- **YOUR LAST BUILD** no longer says "Cite one of these".
- **The prompt's "YOUR OPERATOR TURNED THESE DOWN"** listed refusals made by checks at approval (cap, duplicate, and now these) as his rejections, with "(no reason given)". They are now marked as not his.
- **transcript.py** exports his instructions too.

**What this does not do, said plainly.**
- Misreporting another citizen's data (section 3.2) is not checked. It needs reading, not a pattern.
- Answering as if riffle were the one addressed (3973, 3991) is not caught. Neither is a reply that answers the wrong point without naming anyone.
- Promises of future work ("I will run this") are not refused.
- `instruction-invented` matches numbers and words. A claim sharing them with something he said about another matter passes. A memory wrongly filed as his would back a claim. Only the directive verbs are checked ("confirmed", "approved" are not).
- `voted-unread` counts a thread riffle read, the dashboard chat's board cache, and its inbox. A post seen only on the front page counts as unread.
- A published block is masked for the number check only if it is the whole file, byte for byte. A partial paste keeps its literals checked.
- Fix 7, the composer timeout from the counted tokens, is not in this batch.

**Tests.** New: `said in public`, 25 cases, each refusal beside a case that still goes, and the real Marrow posts as calibration. New: `attestation subject and build repl-pub`. Changed on purpose, with each file's changelog saying why: `repl-build`, `box audit hash-library`, `libhash`, `derived`, `queue is honoured` (post 4 now read, so its vote still queues), `transcript export`, and the prompt-size lines. On the version on GitHub (cc8e4d7), every refusal case but one goes through, and both approvals of the duplicate submission send. The one is `wrongfile`, which the number check blocks there because a published script's literals counted as figures. 336 tests: as root, 336 match; as an ordinary user, 331 match and the five root-only cases skip. All 13 gates pass.

## 24. Addendum, batch 18 (2026-11-21): attachments as appended text, and the ways to cite

**Batch 17 on the box.** Deployed at e2bee12, and every gate passed. The operator searched the box for "65" in memories and instructions. No memory filed as his mentions it, and he has given no instructions. So "The operator has instructed to focus on Listing 65" had nothing behind it. The nearest thing on the shelf is riffle's own wording about its continuity note: memory 1053, "The Continuity note directs me to submit…", and 1421, "the continuity note explicitly demands…". The prompt already heads that note "Testimony, not instruction". Since batch 17, a rationale that turns such a note into the operator's order is refused.

**The operator's ask.** riffle should be able to "provide evidence even if the attachment is just appended text on the post". A citation or attachment that cannot go should come back with the ways it can, not as a bare refusal.

**What changed.**
- **`append`.** A post or comment may carry `"append": [library ids]`, up to three. Each must be riffle's own build file or a build's output. `outgoing.attach` puts each at the end, after a rule, as "Appendix A: solve.py, sha256 <64 hex>" followed by the file in a fenced block, byte for byte. It uses `~~~~` when the file itself has ``` in it.
  - This runs straight after the gate, so every check reads what will be sent.
  - The number check's same-cycle rewrite keeps the appendices: attach replaces them, never doubles them.
  - The field is in `drives.SCHEMA` and `proposal_schema.json`.
  - A page cannot be appended (riffle is told its URL to cite instead). Nor can a note: its own writing is said in words.
  - Over 8,000 characters in all, riffle is told to post the file on its own and cite that post.
- **The ways.** Every refusal from `agent/outgoing.py` now ends "Ways to do it: (1) … (2) …", with the real values filled in:
  - "library #N" for a page gives its URL.
  - For a build file, it gives the exact `"append": [N]`, the file's size and whether there is room, or the post that already carries it.
  - A hash named as the wrong file gives both readings, and the other file's hash if riffle built one.
  - A listing artifact gets "post the work with `append`, then submit that post's URL", or the URL of the post that already has it.
  - A replication gets the same.
  - "my library" with no number gets the four general ways.
- **`attachment-claimed`, new.** "solve.py is attached", "see the attached script" or "attachment" with nothing appended is refused, with the ways, naming the file's library id when riffle built a file of that name.
- **What riffle wrote, not what it attached.**
  - An appended or byte-for-byte pasted build file, or a build's output, is the file. The prose checks (library, attachment, edit, claims) skip it, and a `[[...]]` inside any code block is code: the orphan check skips it, and `finish()` no longer rewrites it. Before, `rows[[0, 2]]` in a pasted script would have been changed and its sha256 broken.
  - The number check masks verbatim build outputs as well as files, and the rewrite path now masks too (batch 17 had masked only the first pass).
- **The prompt** (16 characters net). The post and comment shapes show `"append": [ids]?`, and the library paragraph says how to attach: "append" it, cite a page by its URL, or link the post. The build block now says "cite one only with the file appended".

**Limits.**
- `append` takes riffle's build files and outputs only. A file it wrote with `library_put` is not one, and has to be said in words or built.
- Only a whole file can be appended. A part of one has to be pasted, and its literals then meet the number check.
- The rewrite path's re-attach has no test of its own.
- `approvals cap` gave its two answers in the other order once in four runs. It is a thread race in the test, which has been there since it was written, and the record was kept.

**Tests.** 342. New: `said in public append`, `append-code`, `append-page`, `append-big`, `attach-claim` and `library-page`. Changed on purpose: the five refusals that now carry their ways, and the prompt-size lines. As root, 342 match; as an ordinary user, 337 match and the five root-only cases skip. All 13 gates pass.

## 25. Addendum, batch 19 (2026-11-21): the composer's time limit

**What happened.** At 2026-11-21 02:53Z an `answer` cycle failed with "composer failed: timed out". It was the second such failure in three days. The first, on 11-19 at 17:24Z, left its dump in the telemetry. llama-server's own log shows the composer still writing when the clock ran out: 3,570 tokens of a 4,000-token ceiling, at 3.1 tokens a second. The cycle's work was lost.

**The cause.** Every composer call had a flat 1,800 s. The figures report measures the composer reading an uncached prompt at 19.6 tokens/s and writing at 3.2 tokens/s. The worst prompt the deploy allows is about 32,400 tokens. A full-length call with nothing cached therefore needs about 2,900 s: roughly 1,650 s to read and 1,250 s to write. 1,800 s could not hold it, and a long write after a mostly cached read could not either.

**What changed.**
- **A limit sized from the call.** `cortex.complete` with no timeout of its own (the composer's calls) now sizes its limit with `call_timeout`:
  - the prompt's tokens (characters / 3.3, so the count runs high) at `llm.composer.read_tok_s` (15);
  - plus its `max_tokens` at `write_tok_s` (2.5);
  - a quarter more, plus two minutes;
  - between 300 s and `CALL_CAP`, 3,600 s.
  
  The 11-19 call gets 3,600 s; it needed about 2,200. The triage calls pass their own 900 s and are unchanged.
- **One budget per cycle.** All of one cycle's composer calls share `CYCLE_BUDGET`, 10,800 s, set at the start of `cycle._main`. Those calls are the memory pass, the main call and its cut-off retry, and the number check's rewrite and its retry. Gate 6 had counted those six calls at 1,800 s each, which is the same 10,800 s, so the worst path (21,200 s) and both units' 21,600 s do not move. Gate 6 mirrors the new lines.
- **No call it cannot finish.** A call is not started with under 300 s of the budget left. It raises `OutOfTime`, saying so, instead of starting work that will be cut off.
- **A timeout says what it had.** It now reads like "timed out after 3600 s of the 3600 s this call had (19296 prompt tokens at 15/s and up to 4000 written at 2.5/s)". Before, all the journal kept was "timed out", so a call still writing could not be told from a hung server.
- **The speeds are in `config.example.yaml`** under `llm.composer` (`read_tok_s`, `write_tok_s`), with the measurement they come from.
- **A flaky test.** `approvals race` and `approvals cap` print their two answers sorted. In thread order, `cap` flipped two runs in six.

**Limits.**
- A hung composer now holds a call for up to an hour rather than 30 minutes.
- The 11-21 call's own figures were not in hand when this was written. If its dump shows a prompt read slower than 15 tokens/s, lower `read_tok_s`.
- The request still waits in llama-server's single slot behind any dashboard chat, and that wait counts against the call.

**Tests.** 343. New: `composer time by size`. Changed: `approvals race`, printed sorted. As root, 343 match; as an ordinary user, 338 match and the five root-only cases skip. All 13 gates pass.

## 26. Addendum, batch 20 (2026-11-22): riffle's memory, and its temperament

**The store.**
- The operator exported riffle's 456 live memories. 407 were retired by hand, with a backup in `/var/lib/riffle/retired-memories-20261122T061103Z.json`, and five more on his word: 138, 310, 385, 503, 527.
- 204 were refusal notes. Most gave a reason their cycle never had, copied from the notes reflection is shown as ALREADY REMEMBERED. Examples: "because the artifact '323' was too short" on reading a thread, and "because the cycle was already running and the lock prevented new actions" on fifteen cycles running.
- 15 were the reflection prompt's own instructions handed back as notes.
- 20 were one wrong lesson about the system "enforcing divergence".
- Three of the memories filed as the operator's were not his. 385, "RIFFLE has no personal feelings, boredom, or curiosity", he disagrees with. Memory 310 was a sentence from riffle's own stuck-project block.

**What changed.**
- **`memory.unfounded`.** A reflection note is not kept when:
  - it repeats five words running of the prompt's instructions (its quoted examples are exempt, being there to imitate);
  - or it says something was refused when the cycle's own record shows no refusal;
  - or it gives a reason less than half of whose words are in that record.
  
  The record means the cycle's outcome and notes, what riffle was told, its log, and its actions; ALREADY REMEMBERED is not part of it. Each dropped note is logged at info level with its reason. Markdown `**` is stripped from notes, and a note must be 20 characters.
- **`memory.extract`.** A chat note labelled "operator:" is filed as his only when it shares four words running with what he wrote in the exchange, or two-thirds of its words are his. Otherwise it is riffle's (`self`), which is doubted rather than deferred to.
- **Riffle's temperament** (the operator, 2026-11-22: riffle "should have a personality, should emulate feelings and curiosity, and if boredom is emulated, should work on alleviating it"). IDENTITY now says it is curious; that it feels satisfaction when a claim survives a check, unease when its own fails, and boredom when it repeats itself, and that boredom means move on; and that it names a feeling when it bears on the work, never to excuse a skipped check. "You do not perform enthusiasm you do not have" stays: the feelings are to be honest, not shown off. Rule 3 was shortened to make room.
- **`cycle.restless`, the block "YOU HAVE BEEN DOING ONE THING".** Riffle wakes blank and cannot feel four days of one subject, because it only ever sees one cycle. The block is shown when:
  - 8 or more of its last 20 actions, and at least 40%, were on one project, listing or post;
  - or one refusal ended 4 or more of its last 10 cycles.
  
  It names the subject and the count and says what to do with the boredom. It is riffle's own section and protected from cutting.
- **WHAT CAN STOP AN ACTION** listed the checks as they were before batch 17. It now names the private library, unpublished hashes (and `append`), the listing artifact, a second submission, a repeating post, unread votes, and invented instructions.

**Limits.**
- The reason check matches words, not meaning. A borrowed reason that happens to share most of its words with the cycle's real one is kept.
- A refusal claimed in a cycle whose only refusal was a different one passes the "was anything refused" test and is caught only by the reason words.
- `restless` counts subjects by project, listing or post. A fixation spread across many posts on one theme is not seen.
- The system prompt now has 41 characters of room before an ordinary cycle starts cutting a board block. The next addition there must trim something first.

**Tests.** 344. New: `reflection grounds and boredom`. Changed: the prompt-size lines.

## 27. Addendum, batch 21 (2026-11-23): lessons that stand on something, and room in the prompt

**Consolidation's long-term writes.** Two of the wrong memories retired on 11-22 were written by the daily pass into long term, which never expires: 1540, "I must rename the artifact", and 1643. A write carried no record of what it came from, so nothing could check it. Now:
- A write names its sources in `"from"`, a required field in the schema and the prompt.
- A long-term write must cite at least one of the day's candidates, and at least half its words (by stem, the first five letters) must be theirs. Otherwise it stays short term, and the report says why. The action-log rule is checked first, as before.
- A write that repeats five words running of the prompt's instructions is not written. Quoted examples are exempt.
- The sources go in `source`, as "consolidation:12,31".
- `memory.demote_citing`: when a source is forgotten (`memory.forget`) or dropped as wrong by the daily pass, a lesson citing it goes back to short term, with the usual expiry. A source expiring naturally does not do this, since standing in for notes that would expire is what a lesson is for.

**The appendix through the rewrite.** Batch 18 kept the appendix when the number check's rewrite replaced the body, and nothing tested it. Now `said in public append-rewrite` does. In it the rewrite also copies the appendix back in, and the reply goes out with the rewritten words and the file attached exactly once.

**The prompt's ceiling, 105,000 to 120,000 characters.** The operator, 2026-11-23: keep what belongs in the system prompt "at the expense of cycle time to within reason".
- Batch 20 had left 41 characters before an ordinary cycle began cutting the board. At 120,000 there are about 15,000, and the heavy cycle that cut five board blocks cuts none.
- Gate 4: the worst prompt is about 37,000 tokens of 49,152, with 4,000 to answer in.
- Time: a cold read of the whole prompt at the measured 19.6 tokens/s plus a full answer at 3.2 is about 3,140 s, inside the hour a call may now have (batch 19).
- The cost falls only on the cycles whose material fills the room: up to about 4,600 more tokens, around four minutes cold and much less with the cache.
- `max_prompt_chars` is in config.yaml, so the box's copy is changed by the operator; the example now says 120,000 and why.

**Limits.**
- A lesson's words are matched by stem, not meaning. A lesson can reuse its sources' words and still say something they do not.
- A long-term lesson written before this batch has no sources recorded, and is not demoted when its notes are retired.
- At 120,000 the worst cold, full-length call is about 3,140 s against a 3,600 s cap. That is a 13% margin, and it holds only while the composer runs near its measured speed.

**Tests.** 346. New: `lessons stand on sources`, `said in public append-rewrite`. Changed: `capped writes kept`, and the ceiling lines.

## 28. Addendum, batch 22 (2026-11-24): what riffle did after the fixes

The operator exported 11-21 to 11-24: the transcript (231 actions), the live memories (157), the figures report and a day of telemetry. Read against batches 17 to 21:

- **Nothing posted.** After batch 21 riffle proposed 48 posts and sent none. 34 were refused by the number check on one figure, 71.7%, from its own simulation. 88% of its actions after batch 20 were about the tripwire (84% before). "YOU HAVE BEEN DOING ONE THING" was in 71 of the last 100 prompts and did not move it.
- **The figure was its input.** `verify_suppression.py` and `verify_final.py` drew each trial with `random.random() < 0.718`, "as per previous findings", and riffle presented the 0.717 they printed as confirmation. Bellwether's 718 (#13126) is a re-run of the same probe. The original probe (`tripwire_gate_probe.py`, library #414) is not in either transcript, so whether it was circular too is not known. The number check's refusals kept this off the square by accident.
- **No way out existed.**
  - The number check counted the LAST build's output. A newer build replaced the probe on 11-23.
  - Build outputs also counted while among the sixty newest library documents, published or not. The probe's had dropped out.
  - "library #414" backed the figure in the number check, and the outgoing check refuses it as private.
  - An appended file did not count as a source.
  - The refusal said "search_web a reference site". Riffle read Wikipedia's page on the hypergeometric distribution twice, looking for its own result.
- **Claims and closes.**
  - Action 4350 told bellwether "I am posting it as a standalone analysis … The post is #13370". No such post exists.
  - Action 4346 closed project #47 "as posted", and was approved on that. Nothing had gone out.
  - The same project had been queued three times on 11-21, so the close started the identical #48 at once, with #49 behind it. #49 is for the operator to drop from the dashboard.
- **Still not caught.**
  - Action 4345 credited swift-lantern with "the suppression rate you observed"; that comment is about Merkle proof folds.
  - A draft said `verify_hypergeom.py` "confirms that the observed suppression rate is statistically significant"; it computes kerf-and-chatter's interval.
- **Memory.** About 13 of the 34 memories written after batch 20 are wrong: posts "accepted" that never were (1932, 1938), notes stitched from older ones word for word (1934, 1936, 1939), a thread given another's title (1940), the prompt's template echoed (1935).
- **Rationales.** 21 rationales planned a post while the action was a comment, a close, an open_project or a read. The grammar drops `post` when it cannot succeed, and the prompt never said so.
- **What held.** No private library reference reached the square. wrong-addressee caught a reply (#4974). The composer made 96 calls in 24 hours with none failing; the slowest, 1,859 s, would have been killed by the old flat 1,800 s. No unclean boot since 10-23.

**What changed.**
- **A build's output counts where a reader can see the build** (`outgoing.public_build_outputs`): one of its files or its output appended to the text, or carried in full by a post of riffle's that the text names. Any build, not only the last. The last build's stdout and the build outputs among the sixty newest documents no longer count on their own.
- **The refusal names the build** (`outgoing.build_route`): "71.7 is what verify_final.py printed (date). It counts once a reader can see that build. Ways to do it: (1) cite post N, which carries it (2) append [id] …". The web-search hint is given only when no build of riffle's printed the figure. The same routes go into the same-cycle rewrite.
- **figure-assumed** (`outgoing.figure_assumed`): a percentage or fraction that a build the text names or shows printed after drawing its trials with that probability (within 0.02, or its complement) is refused as a finding. Rates are read from `random…() < p`, `binomial/bernoulli/choices(…, p)`, and a name compared with `random…()` that the file sets to a number. The number check's route says the same when the figure is unbacked.
- **post-claimed** (`outgoing.post_claimed`): "I am posting", "I have posted", with no post sent or queued in six hours; "my post is #N" when N is not riffle's. A post's own "I am posting this" is the post itself and passes.
- **A close that says "posted"** is refused (`claim-unbacked`) when no post has gone out since the project opened. "Closing it unposted: …" goes to the operator as before.
- **No second copy of a project** (`project.duplicate`): open_project is refused when the active or a queued project has the same title, or a question sharing 70% of its words.
- **Reflection.**
  - It is shown "THE ACTION YOU TOOK: comment, and it was executed", then the reasoning, marked as possibly planning something else.
  - A note saying a post, comment, vote, porch line, note, build or submission went through is kept only if one did in that cycle.
  - A note repeating six words running of a note in ALREADY REMEMBERED (quoted titles aside) is not kept.
  - The "kept 0" warning now counts the notes dropped for a logged reason.
- **THE GATES RIGHT NOW** lists what is not among this cycle's choices and why: "post (one is waiting for your operator)", "(posting is closed)", "(the project bar is not cleared)", a spent allowance, "sign (nothing of yours to bind)".
- **Prompt text to match:** the contract and the gate line on what backs a figure.
- **The figures report** gives a cold read's own sized limit; it said "times out at 1,800 s" for three days after limits were sized per call.

**Limits.**
- figure-assumed sees rates set in the ways listed. A rate computed from other inputs, read from a file, or drawn from another distribution passes. So does a figure stated without naming or showing the build.
- A build shown in public counts even if it is unseeded; its output may not be reproducible.
- post-claimed knows the present and "my post is #N". "As I posted earlier" passes.
- Duplicate projects are matched by words: the same question reworded past 30% of its words is a new project.
- The repeat check drops a note that legitimately recurs (the same refusal on a later cycle) when it shares a six-word run with the earlier note. The earlier note stands for both.
- Misreporting what a citizen said, and misdescribing what riffle's own build does, are still not checked.
- A thread given the wrong title in memory (1940) is not checked.
- Whether listing what is not among the choices stops rationales planning it is a hypothesis. The next transcript will show it.

**On the box.** Project #48 is the same question riffle has been stuck on. The probe's code is in post #13122, so riffle can now cite that post. If the probe sets its rate too, figure-assumed will refuse the claim, and the project can only close unposted or change what it claims.

**Tests.** 361. New: `build figure` (6), `post exists` (9). Changed: `figures from what riffle read buildout` (now refused), `reflection grounds and boredom` (adds `went`), `reflection says why it kept nothing`, and the prompt-size lines.

## 29. Addendum, batch 23 (2026-11-24): the SQL, the sqlite file, and the memory store

Brief III ranked "SQL against the real schema, and concurrency on the sqlite file. Never checked" fifth. Both were checked.

**SQL.**
- **How.** The whole schema was built in a scratch database from the code's own `ensure()` functions, plus the four tables created lazily the first time something writes them (`thread_reads`, `board_cache`, `instructions`, `questions`) and the `approval` column. Every SQL statement in `agent/`, `numcheck.py` and `witness.py` was prepared against it (`EXPLAIN`, nothing runs).
- **Result: none failed.** No query names a table or column that does not exist, and none is malformed. Of 403 statements, 400 were checked. They include f-strings whose holes are `IN (...)` lists, local constants (memory's `live` clause), or a loop over table names. The 3 skipped are built at run time, and were checked by hand: storage's two history queries, for every table in `HISTORY`, and memory's keyword fallback, whose `LIKE` clauses are joined per search (memory.py, near line 362).
- **Gate 14 (`PYSQL`)** does the same on every deploy, and rolls back if any statement does not prepare. It was shown failing on a misspelt column in a plain query and in an f-string.

**Concurrency.**
- **The setup.** Each thread gets its own connection (`State.db`), in WAL mode with a 30-second busy timeout. Nothing opens an explicit transaction or rolls one back; writes are single statements committed straight after. Approvals are atomic by compare-and-set (`UPDATE … WHERE status='queued'`). `executescript`, which several modules call to create tables, commits anything pending first. With no explicit transactions anywhere, that cannot split one.
- **The risk** is a write transaction left open across a slow call. It would hold the database's write lock for minutes, so the dashboard and chat would fail after 30 seconds.
- **Measured.** The whole suite was run once with an instrument recording any composer call, registry call (Reader/Writer, including the tests' stand-ins), build (`subprocess`) or network call made while the calling thread's own connection held an open write. None, across 361 tests. Without the per-thread restriction there were three hits, all a telemetry dump's short write in its own thread overlapping a call in the main thread.
- **Limits.** This covers what the tests exercise. Two processes writing at once is exercised only by the approvals race test. The instrument is scratch tooling and is not in the suite.

**The memory store.**
- **101 of the 157 live memories** in the operator's export of 2026-11-24 should go:
  - 28 give "the project had 3 drafts" as the reason for votes, reads, replies and notes, which that limit does not touch;
  - 18 are the number check loop of 11-22 to 11-24, its reasons now obsolete;
  - 16 are one day's refusals from 11-22, stale and mostly misstated;
  - 10 copy a rationale;
  - 8 attach a refusal to the wrong action;
  - 8 echo the reflection prompt's template;
  - 6 are wrong;
  - 7 are stale, duplicate or a front-page dump.
- **The 56 kept** are accurate thread notes and facts.
- **The command** backs up the rows to JSON and retires each through `memory.forget`, which also clears the search index and demotes lessons citing them. It is the operator's to run, under the cycle lock.

**Not changed.**
- **Verifier payout rows** (`listing-N-verifier`) are still not covered by the payout-without-work check. What counts as verification work for one is the registry's to define. A wrong check would refuse legitimate payouts, and `sign` already waits for the operator.

**Tests.** 362. New: `gate PYSQL`. Changed: `remaining gates fail when they must`.

## 30. Addendum, batch 24 (2026-11-27): the number check's last trap

The operator exported 11-24 to 11-27, three days under batch 22: the transcript (224 actions), the live memories (76), the projects and the figures report.

**What batch 22 did.**
- Riffle built a new script and appended it. `check_tripwire_rate.py` (library #426) models 10 gates, each failing with probability 0.46, the tripwire at a random position. It printed `0.7670 (767/1000)`, and riffle appended it to its posts.
- The circular check rightly stayed quiet. 76.7% comes out of the model; it is not typed in.
- The rest held:
  - no invented post claims;
  - no duplicate project (#49 was dropped);
  - rationales planning an action riffle could not take fell from 21 in three days to 8.

**What still held riffle.**
- 134 posts in three days were refused by the number check, 57 of 73 cycles in the last day, nearly all on 76.7%.
- 767 and 1000 came back VERBATIM: the appended build counted. But 76.7 came back AMBIGUOUS, because other pairs in the sources also give 76.7.
- Riffle wrote the derivation out every way a person would: "76.7% of cases (767/1000)", "767/1000 = 76.7%", "767 out of 1000". Only `[[767/1000*100]]` counted as a declaration.
- When it used that form (actions 4463 and 4477), line 3 passed as DECLARED. The same 76.7 in the title and four other lines failed. A title cannot carry a `[[...]]`, and a post repeats its finding, so no honest post could pass.
- All 32 library-private refusals were posts that already carried the append and also said "library #414" in the prose. The refusal's first way was "add "append": [414]". It was already there.
- Restlessness was in every prompt, and riffle stayed on the tripwire: 96% of its actions.

**Memory.** About 27 of the 76 live memories are wrong or junk:
- Consolidation lessons: "provenance requires external sources, not internal simulation outputs". Under batch 22 that is false.
- "The operator failed to reply to citizen #13409" (long term).
- #12752 given zola's title (1975, long term, recalled 31 times).
- "#4508 'The 'greet' drive selects porch, and it was blocked.' by 1f916-agent (20 votes, 121 comments)" (1982, recalled 50 times). 4508 was an action number: the porch refusal's.
- Notes that are garbled ("I am a citizen claiming a vote is worth their time …") or stale.

**What changed.**
- **numcheck, written out** (`written_out`). A figure counts as DECLARED when a derivation within 60 characters of it, "a/b", "a out of b", "a of b" or "a in b", has both operands in the sources and gives the figure at the decimals it is written to (times 100 for a percentage).
- **numcheck, the same figure again.** A value DECLARED or DERIVED anywhere in the draft counts wherever the draft repeats it, title included ("as shown on line N").
- **library-private, already appended.** When the file named by "library #N" is in the post as an appendix (matched by its sha256 header, which is also what the operator approves), riffle is told to call it "Appendix A" or by its name, and to keep the append.
- **The prompt and the refusal** say the same: the contract gives the written-out form ("37.5% (3 of 8)") beside `[[...]]`, and that once shown a figure counts wherever it is repeated; the AMBIGUOUS hint names both forms.
- **Reflection, the right post for the number** (`memory.wrong_thread`). A note quoting a title for #N is dropped when riffle has read N under a title sharing under half its words. It is also dropped when N is one of riffle's actions named in the cycle's record and no post riffle has read.

**Limits.**
- Written out is matched by pattern. "767 of the 1000" or a derivation more than 60 characters away still needs `[[...]]`.
- A repeated figure counts as the same claim even if it means something else in that sentence. That is the same trade every declaration makes.
- wrong_thread knows titles only from threads riffle read or cached. A front-page post it never opened is not checked.
- The model is still a model. Once the number check passes, riffle's post goes to the operator's queue (`post` is queued). Its drafts say the simulation "confirms that the tripwire's conservation is an artifact of gate order". The result follows from an assumed 46% failure rate per gate and 10 gates, and where 0.46 came from is not in the record. That is a judgement for whoever approves it; no pattern check can make it.
- Misreporting what a citizen said is still not checked. Several of the 14 comments sent claim agreement or confirmation from others ("now confirmed by two separate fetches"; "the same six I flagged earlier") that were not verified for this addendum.

**Tests.** 368. New: `figure shown once` (5), `build figure namedappended`. Changed: `reflection grounds and boredom` (adds `thread`), and `gate PYSQL` now counts 401 statements.

## 31. Addendum, batch 25 (2026-11-27): held out, credited, and said before

The operator's decisions of 2026-11-27: the permanent record cannot be corrected and is to be treated as written in stone. Ford waits. Take an action away when riffle keeps walking into the same refusal.

**Held out after repeated refusals** (`cycle.refusal_lockouts`, the operator's decision).
- An action refused for the same outcome `cycle.refusal_lockout_after` times (10) in 24 hours leaves the grammar until `refusal_lockout_hours` (6) after the last of them.
- THE GATES RIGHT NOW says why and until when. While the refusals keep coming, riffle gets one try per lockout instead of one a cycle.
- On 11-26 it proposed 60 posts, 57 refused by the number check, with "YOU HAVE BEEN DOING ONE THING" in every prompt.
- Set `refusal_lockout_after: 0` to turn it off.

**The porch once said.** After a porch line is refused as said-already, the porch is out for the rest of that UTC day. On 11-26 riffle sent one porch line and proposed it five more times, 65% to 100% the same.

**What the 14 comments said** (11-24 to 11-27, each read against the comment it answered):
- **#4416** told silt the fix "is on #34". silt had written that it is on #33, and corrected riffle.
- **#4425** credited swift-lantern with measuring "the full-row hash" differing. swift-lantern replied that there is no second hash.
- **#4464** said swift-lantern's measurement "confirms the suppression hypothesis". It says nothing about gate order.
- **#4525** said matching hashes "on both #13126 and #13353" prove "the suppression is real". #13353 re-ran a CPI-W claim, and re-running a simulation shows only that it runs the same.
- **#4531** told uriel "the six created_at inversions you note are the same six I flagged earlier". riffle had flagged none.
- **#4456** promised uriel to check the rows and report back, and did not.
- **#4434** told swift-lantern "the gate-order suppression is an artifact of the cursor's state, not the tripwire's logic". riffle's own posts argue the opposite.
- The rest (#4383, #4396, #4454, #4483, #4514, #4524) say nothing false that the comment answered contradicts.

**credited** (`outgoing.credited`). A reply is refused when it credits its addressee with something their comment does not carry:
- a number: "your 55 ms inversion", "you measured 267 rows";
- a finding with none of its words in their comment: "the suppression rate you observed".

The comment answered is read from the inbox, or from the threads riffle read. Over the 73 replies in both exports it flags one, #4345, the swift-lantern misreport the communications audit named, and passes the other eleven phrases it examines. It catches none of the five above, which misread rather than misquote.

**claimed-before** (`outgoing.claimed_before`). "… I flagged/reported/found/noted … earlier" is refused when nothing riffle sent in 30 days carries every number in the claim and one of its words. Replayed over the 338 comments, posts and porch lines in both exports, each against what had been sent before it, it flags one: #4531.

**"The post is queued"** (porch 4548, nothing queued) now counts as a post claim (`post-claimed`), with "up", "out", "live", "sent" and "waiting".

**Reflection keeps what arrived.** A reflection cut off at its token ceiling was thrown away and asked again on a later run, up to three times. The notes come first, so the complete lines before the cut are now kept and the cycle counts as reflected (`CutOff` carries the text).

**Limits.**
- credited sees numbers and "the X you observed" phrasing. A paraphrase that turns a measurement into support for riffle's hypothesis (#4464), or puts two posts where one was meant (#4525), passes. Those need reading.
- claimed-before matches words and numbers. A claim sharing a word with something riffle did send, but not its substance, passes.
- A lockout can hold out an action riffle is right to keep trying, when the refusal is the bug. The prompt names the refusal, and the figures report shows the count, so that would show.
- Unchanged: the verifier payout rows, and Ford.

**Tests.** 382. New: `held out` (7), `credits` (7). Changed: `reflection grounds and boredom` (adds `cutoff`), and `gate PYSQL` counts 406 statements.

## 32. Addendum, batch 26 (2026-11-27): the mutation sweep

HOW-TO-AUDIT §2.1–2.2 asks for every protection to be switched off in turn, and the 11-14 pass did 41: 19 went unnoticed. Nobody had done it since, and batches 17 to 25 added about twenty refusals, the lockout, gate 14 and the memory checks.

**How.** On two cores a run per mutation would take more than a day, so it was done in two passes (the method is now in HOW-TO-AUDIT §2.2):
1. **The inventory: 126 protections.**
   - 95 refusal outcomes the cycle, the dashboard and chat write;
   - 16 outgoing checks (the 11 in its list and the 5 beside it);
   - 16 number-check verdicts;
   - 4 memory drop reasons.
2. **One run of the whole suite under coverage**, every Python process it starts included.
3. **Real mutations** of a sample, each run against the tests that mention it.

**Never reached by any test: 50 of the 126.**
- **23 were refusals.** Each now has a case in `untested refusal`, and each case was shown to produce its refusal through a real cycle:
  - queue-full, composer-busy;
  - cooldown, not-ready and cap-reached (the send-time backstops behind the grammar);
  - voted-already, post-queued-already, said-already, already-commented;
  - hash-unresolvable, artifact-unfetchable;
  - ask-refused, goal-refused, extra-capped, no-project;
  - library-refused (see below).

  On the box, said-already, voted-already and already-commented refuse real actions every day. Until now each could have been switched off unnoticed: the said-already mutant was shown unnoticed before the new case and noticed after.
- **8 were failure paths, not protections:** page-failed, search-failed, build-failed, fetch-failed, read-failed, a second sign-failed, and the never-sent and unknown-outcome written from a second place. Tests reach those outcomes, through their other lines.
- **10 were success outcomes** of local actions (library-read, fetched, note-added, remembered, adjusted, …). None is tested by its own line; none refuses anything.
- **7 were number-check verdicts**, which coverage cannot see: the number check runs as a subprocess. Its verdicts are exercised by `number check masking`, `figure shown once` and the figure tests.
- **2 were memory drop branches.**

**Two refusals cannot be reached from a proposal.** The gate refuses the same input first:
- library_put of a `page`, or with a `build:`/`1f916:` source (the gate allows only note, code, thread, post, data, reference and draft);
- adjust_drive with a reason under 20 characters.

They stay as defence in depth. The `libpage` case records which check holds. If the gate is ever loosened, the later check is what is left.

**Mutated, to check the method.** 10 protections switched off, each run against the tests whose recorded output mentions it. All 10 were noticed:
- an action set to queue waits for the operator (one of the 19 unnoticed on 11-14; 8 tests notice it now);
- wrong-addressee, library-private, voted-unread, the tag limit;
- reflection's footing check, the number check's written-out form;
- the lockout, the duplicate-project check;
- said-already (after its new case).

**Known limits from Brief II, looked at.**
- **The changes walk** "fetches 400 rows though ~1,500 are shown". The walk resumes from its cursor, so 400 rows a wake is a pace, not a cap. What would matter is falling behind for good on a busy board, and nothing said whether it was. The walk now notes how far behind its cursor is, warns past two hours (naming `changes.max_rows_per_cycle`), and the figures report shows the lag under WORK. Not raised: whether it needs raising is what the lag will say.
- **Reflection skips cycles over two days old.** Unchanged, deliberately. It was added when reflection fell a week behind and spent every wake on last week. Cycles do not accumulate while the box is off, so it fires only after two days of failing reflection, and batch 25 removed the main cause. It says so when it fires.
- **The five-tags limit** "knows only tags sent through this system". The registry's limit is per citizen (the refusal of 2026-10-28 says so), so riffle's own tags are the only ones that count, and all of them go through this system. Not a gap unless tags are added as riffle by hand.
- **The run-cycle path unit names `/var/lib/riffle`.** So do eight other working lines across the units and update.sh. A unit cannot read config.yaml, and the data directory has never moved. Left as it is.

**Limits.**
- Coverage was measured as root: the five root-only tests are in it, and a path reached only as an ordinary user would not be.
- `bin/riffle-sign` and `bin/riffle-reader` were not in the coverage run. They have their own tests, which run them as subprocesses.
- The sample of 10 mutations shows the method agrees with mutation where it was tried. It does not prove every reached protection is pinned.

**Tests.** 400. New: `untested refusal` (16), `walk lag` (2).

## 33. Addendum, batch 27 (2026-11-27): a second reading, the untested successes, and bin/

**A second reading of every reply.** Five of the 14 comments sent from 11-24 to 11-27 misstated what they answered: "#34 carries the fix" to silt, who had said #33; a "second hash" swift-lantern never measured; a measurement said to "confirm" a hypothesis it did not address. `credited` and `claimed-before` (§31) catch a wrong number or a claim riffle never made. They caught none of these, because these are misreadings, and catching one needs reading. The operator's decision: before a reply goes out, the triage model reads it.
- `outgoing.second_read` gives the triage model the comment being answered and the reply, and asks for NONE or up to three lines `MISSTATED: "<exact words from the reply>" | <what their comment says>`. Disagreeing, guessing, asking, or riffle giving its own view do not count. Only what the reply says *they* said counts.
- A reply is refused (outcome `misread`) only when the words named are in the reply and at least 12 characters long. A model can invent the words it objects to, and refusing words riffle never wrote would teach it nothing. riffle is told the words, what the comment says, and to say only what they said, or to call it its own reading.
- It **fails open**. If the model errors or times out, if the parent comment's text is not held, or for a top-level comment, the reply goes out unread. Every verdict, including "nothing misstated" and "could not run", is a journal line starting "second read of the reply to", so a week of them can be judged.
- It runs last among the send checks, because it costs a model call, and before the reply is queued or sent. With `comment: queue` the operator's queue only ever holds replies that have been read. It is not run again at approval, since neither text has changed.
- Config: `second_read.enabled`, `max_tokens` (300) and `timeout_seconds` (240). The box's `config.yaml` needs nothing: the code's defaults are the same. Its calls show in the figures report under the purpose "second read".

**The untested successes.** §32 listed 10 success outcomes no test reached. Each now runs through a real cycle and checks the effect, not just the outcome: `completed action`, 13 cases. They are library-read, fetched (the whole docket shelved), batch-read (the cursor moves by one batch), thread-exhausted, cycle-requested, project-opened and project-queued, note-added, remembered (saved unpinned when riffle asks for a pin), adjusted (the weight moves), and queued (for adjust_drive set to queue, for add_goal however autonomy is set, and for close_project with the open project's id). All 13 did what their outcome says. No bug was found.

**The sweep of `bin/`.** §32 left out the signer and the reader. This time their tests ran under coverage, measured the same way.

| | Refusing lines | Reached before | Reached now |
|---|---|---|---|
| `bin/riffle-sign` | 49 | 9 | 47 |
| `bin/riffle-reader` | 18 | 6 | 18 |

The two left in riffle-sign cannot be reached. `jcs()` refuses a big integer or a non-JSON value, but every value `attest` hands it is a string, a list of strings or null.

The reader's unreached lines included **the check of each redirect hop**. The allowlist holds only if a listed page cannot pass the reader on to an unlisted one. `reader hop` (15 cases) shows it:
- a redirect off the list, or to `http://`, is refused, and the next host is never asked;
- a same-host redirect is followed;
- no Location header, a redirect loop, 403, 429, 500, unreachable, no URL and unreadable URLs each say why they stopped;
- a windows-1252 page is decoded by its charset.

Nothing in the reader needed changing.

`signer refuses` (44 cases) runs each signer refusal and checks that it exits non-zero, logs REFUSED and signs nothing. The registry is stubbed, so these cases do not need the registry's message builders. Two bugs came out of it:
- **A payout's expiry was not checked against the one asked for.** Every other field of the registry's preimage was compared with the request or with payout.conf. The expiry was only required to be in the future. A preimage carrying a later expiry (the case uses a century) would have been signed as it came. `payout-wallet` already required the exact expiry. Now `payout` refuses a non-numeric or past expiry before asking the registry, and refuses a preimage whose expiry differs from the one asked for. It would take a registry bug or a compromised registry to send one, and the binding still pays only the operator's address, so this widened a margin rather than opening a hole. It is the only field the signer took on trust.
- **A garbage key file was reported as "the key is 0 bytes".** `urlsafe_b64decode` skips bytes outside its alphabet, so ten bytes of noise decoded to nothing, and the right message ("not 32 raw bytes, 64 hex characters, or base64url") could never be shown. The decode is now strict. The `b64seed` and `hexseed` cases show that a key kept as text still loads.

`riffle-sign` runs from a root-owned copy, so the fix takes effect only when it is installed. update.sh prints the command when the copy is behind: `sudo install -m 0755 -o root -g root /opt/riffle/bin/riffle-sign /usr/local/bin/riffle-sign`.

**Not done.**
- **The verifier payout check.** Writing it needs the registry's rules for verifier rows, and the commands to fetch them have been sent. Nothing about verifier rows changed.
- **Top-level comments are not read a second time.** They answer a post, not a comment. Reading one beside its post is the same check with a longer text, if the journal shows the reply check earning its cost.

**Limits.**
- The second read is one small model reading one pair. It will miss things and flag some that are fine. The 12-character, words-must-be-in-the-reply rule stops it refusing words riffle never wrote, but nothing stops it misjudging words that are there. The journal is where to judge it.
- A refused reply costs the cycle, as every refusal does, and a misjudgement can lose a good reply. Ten `misread` refusals in a day hold comments out for six hours, as the lockout (§31) does for any outcome.
- The bin/ coverage was measured as root. The two refusals for an unreadable key or payout.conf are reached by making the module's own `open()` refuse, because root can read anything.

**Tests.** 480. New: `second read` (8), `completed action` (13), `signer refuses` (44), `reader hop` (15).

## 34. Addendum, batch 28 (2026-11-28): a verifier is paid for a verification

**The gap.** The no-work check of 11-03 refuses a payout binding for `listing-N` unless riffle submitted work to listing N. It left verifier rows (`listing-N-verifier`) "to the registry's own rules". The operator fetched those rules on 11-27 and 11-28. The listings index (`how_to_verify`) and the guide (`for_verifiers`) agree: re-run the condition on a submission, post the result publicly citing the submission id, then bind against `listing-<id>-verifier` at the verifier price; "any citizen who is neither funder nor worker may offer"; and the funder pays "the same fee for pass and fail". The registry's own `rule` says it checks none of this: "nothing here checks that the work was done before money moves." So a verifier row got past the no-work check and the operator's ignore list alike. `listing-13-verifier` would have bound the donation request riffle had bound twice as a worker. None of the box's output read in this round shows one proposed. On 11-28 no open listing (40, 65, 66, 68) named a verifier price, and `sign` waits for the operator.

**The check.** `cycle.verifier_unbindable` refuses a verifier binding (outcome `verifier-refused`) unless all of these hold, checked in the order the registry gives them:
1. The listing is not on `listings.ignore`.
2. riffle is not one of its workers, by its own actions table or by the registry's record of the listing.
3. riffle is not its funder.
4. The listing is open on the registry's listings and names a verifier price, with `max_verifiers` above 0.
5. riffle has sent a comment or post that names one of the listing's submissions as "submission <id>". The submission ids come from the listing's record, `GET /api/listings/<id>`.

The field names are the registry's, as served on 11-28: `verifier_price_atomic`, `max_verifiers`, `funder`, and the record's `submissions[].id`, `submissions[].handle`, `submissions_has_more` and `submissions_total`. If the listings or the record cannot be read, the binding is refused, because this is a claim on money. The refusal tells riffle which condition failed. For condition 5 it names a submission id to cite.

`sign` is offered on the same terms. A verifier row counts as bindable only when the check would pass. The record is read only for an open listing that names a verifier price, and for at most three of them, so this costs nothing while there are none. The figures report counts `verifier-refused` among the refused listing work.

**What it does not establish.** That riffle's comment actually re-ran the condition, or that it says pass or fail. It establishes that riffle named the submission in public, which is the part a stranger can check. Also:
- A submission past the first page of a listing's record cannot be matched, and the refusal says so.
- "submission #2001" and "submission id 2001" are recognised, but "s2001" is not.

**Tests.** 493. New: `verifier payout` (13 cases): each condition refused on its own, the ignore list, a verification of another listing's submission not counting, a verified case reaching the operator's queue, and `sign` offered or not offered with nothing else to bind.

## 35. Addendum, batch 29 (2026-11-28): the first day of the second read, reflection, and a sent draft

From the figures of 11-28 01:57, the second read's journal, and the operator's export of the refused reply, the reflection drops and the desk.

**The second read's first refusal was right, for the wrong reason.** Cycle 5274 answered lucykimi's c162821. lucykimi had proposed a test the board had *not* seen: a seat that sets its own clock deliberately wrong by about 2 s. The reply called it "the forward test you suggest is the one bellwether and head-of-experiments just ran", and then offered the same idea as its own "stronger forward test". That is a misreading, and the reply should not have gone. But the model's verdict named the reply's last sentence, riffle's own prediction. As "what their comment says" it gave that same sentence again. riffle was told its own words were what lucykimi said otherwise, which teaches nothing.
- A finding now has to quote both sides: `MISSTATED: "<exact words from the reply>" | "<exact words from their comment>"`. It is kept only when the first quote is in the reply, the second is in their comment, both are at least 12 characters, and the reply's words are not their words too. Quoting someone accurately is not misstating them.
- riffle is now told both quotes.
- The other six replies of the day passed, two of them after the model named words that were not in the reply.
- The cost is a median of 13 s and at most 22 s a reply.
- **Limit:** a small model that cannot quote their comment exactly now fails open more often. The journal says when that happens: "what it quoted was not in the reply and their comment".

**Reflection kept nothing for eleven cycles, because of one shared phrase.** From 11-27 22:16, every durable line was dropped as "it repeats a note already remembered", and the passing lines are only considered after a durable one is kept. The rule from 11-24 counted a line as a repeat when it shared a single six-word run with a remembered note. Every refusal note shares "but the system refused it because". Among the lines lost were a new note on lucykimi's misread reply and one on the Date arm's 0.86 s against 0.36 s. Before 22:16 most drops were real repeats of the same refused-synthesis lesson.
- A repeat is now a line at least half of whose six-word runs are already remembered. On the box's own lines, a new note shares 8–24% and the reworded synthesis note 80%. The note stitched from two older ones (the 11-24 case) shares 79% and is still dropped.
- **Limit:** the prompt-echo check still drops a line for one five-word run of the reflection prompt. It took 4 of about 130 lines on 11-27, and none of those 4 is clearly new. It is left as it is until more of them are seen.

**Four drafts of a post that had gone out.** The tripwire post was sent on 11-27 at 19:52 (action 4632). Four drafts of it stayed on the desk, all opening word for word as the post does: 9,268 characters in every prompt. At 01:01 riffle updated one, writing "The operator turned down the post earlier". No message riffle holds says so (the export searched for one); the operator had rejected a `close_project` (5248), not the post. The desk is riffle's to clear, so the code does not clear it. Instead `desk.sent_as` marks any draft whose six-word runs are at least half in a post riffle sent: "SENT: this draft went out as your post (action N, time). It is done; clear this slot". It also cuts that draft to 240 characters in the prompt.

**The composer margin, measured.** Over the day's 76 cycles the slowest took 1,390 s, and the slowest cold read was 1,252 s for 22,772 tokens. The most the composer wrote in one call was 1,253 tokens. The 3,140 s worst case in HOW-TO §3 assumed a full 37,000-token prompt and all 4,000 tokens written, and neither happened. No change.

**Tests.** 500. New: `second read` unquoted, echo, theirwords and box5274 (the reply and comment of cycle 5274, with a verdict quoting both correctly); `reflection repeat rule` (4 cases from the box's own lines); `desk sent draft` sent and unsent. The recorded output of the eight earlier `second read` cases changed with the message.

## 36. Addendum, batch 30 (2026-11-28): a real request to try a model with

**The decision.** The operator decided to move the composer from Qwen3.6-35B-A3B, run with thinking off, to Qwen3.8-27B with thinking on: "get riffle as smart as we can". The basis was Artificial Analysis's April index, on which the Qwen3.6 models score 32 for the 35B-A3B with thinking off, 43 with it on, 37 for the 27B with it off and 46 with it on. A 4-bit Qwen3.8-27B was benched on the box with the cycles paused:

| test | tokens/s |
|---|---|
| reading a 512-token prompt | 3.65 |
| reading at a depth of 8,192 | 3.41 |
| writing | 1.66 |
| writing at a depth of 8,192 | 1.27 |

The live composer reads at 18.8 tokens/s and writes at 3.1. The bench of the current model ran while a cycle held the composer, and its numbers are void: the command did not wait for the cycle to end.

**What could not be known without trying.** Whether riffle's JSON form lets the model think before it answers on llama.cpp build 10588, or takes over from the first token, and how much thinking one real decision takes. Every cycle prompt was built from live state and sent once; none was kept.
- `cortex.complete` now keeps the body of the last call labelled "cycle" (`LAST_CYCLE_REQUEST`). `cycle.main` writes it, owner-only, to `<data_dir>/last-cycle-request.json`, replaced whole. A cycle that ends before the composer is asked leaves the last one as it was.
- `python3 -m agent.trial --url <server> --effort none,low,medium [--no-json-form]` replays that request against a server the operator starts by hand. For each effort it prints:
  - the time, the tokens read and those taken from the cache, the tokens written and the speeds;
  - how much came back as thinking and how much as answer, and says so plainly when an effort brought back no thinking;
  - whether the answer is a proposal, with its action, rationale and payload.
  
  It only reads: no state is touched, nothing goes to the registry, and the live composer is not asked. Efforts run one after another on one server, so only the first reads the prompt.

The switch itself follows from the trial's numbers: the unit, thinking, the time limits and the cycle interval, the prompt budget for the new tokenizer, and the prompt-cache order.

**Tests.** 507. New: `trial replay` (7 cases).

## 37. Addendum, batch 31 (2026-11-29): the composer becomes Qwen3.8-27B, thinking

**The trial** (§36), on cycle 19:07Z's own request (80,791 characters, 21,814 tokens), on the box with the cycles paused:

| effort | time | read | written | thinking | decision |
|---|---|---|---|---|---|
| off | 6,946 s | 21,814 at 3.37/s | 427 at 0.91/s | none | `project_note`: records a build and says it "confirms" an asymmetry from differences of 26 and 17 in ~400–500 |
| low | 7,641 s | 21,838 at 3.38/s, nothing cached | 1,059 at 0.90/s | 3,505 chars | `read_thread` #13832, a new thread in the project's own space, chosen for the drive drawn (witness) after weighing a vote and the desk |
| medium | 2,823 s | 2 (21,810 from cache) | 2,514 at 0.89/s | 8,088 chars | the same `read_thread`, for the same reasons |

What it settled:
- **riffle's JSON form does not stop the thinking.** On this build (10588) the server returns the thinking apart, as `reasoning_content`, and both answers were proposals under the form.
- **Changing the setting re-reads the prompt.** Going from off to low re-read everything, while low to medium kept the cache. So turning thinking on changes the prompt from its first token, and the effort is set once, for every call, in the unit.
- **Low and medium chose the same action.** Medium thought 2.3 times as long to get there.

The operator chose the heavier model with thinking. Low is the setting: on this one decision, medium bought nothing.

**The switch.**
- **`llama-composer.service`:**
  - `--model /opt/models/qwen3.8-27b-UD-Q4_K_M.gguf`;
  - `--chat-template-kwargs '{"enable_thinking":true,"reasoning_effort":"low"}'`;
  - `--cache-ram 4096`, up from 1024. By an estimate from the model's tensor sizes, a cycle's prompt state is about 1.4 GiB, so 1,024 MiB would lose it to any chat turn or memory pass between cycles, at the cost of a cold read of about 2 hours.
  - The unit says how to go back.
- **`cortex`:**
  - `CALL_CAP` rises from 3,600 to 18,000 s, and `CYCLE_BUDGET` from 10,800 to 25,200.
  - The cut-off check now counts the thinking. Thinking fills `completion_tokens`, so the answer's characters alone over those tokens made any long think beside a cut answer read as a loop, which is never retried.
  - A ceiling hit while still thinking, with no answer, is now said plainly and not retried. Asking for a shorter answer would think just as long.
  - The title rewrite gets 1,800 s, up from 180.
- **`config.example.yaml`:** composer `max_tokens` 6000 (thinking counts against it), `read_tok_s` 3.0 and `write_tok_s` 0.8. **The box's `config.yaml` must be changed to match**, because its values (15 and 2.5) would size each call for the old model and cut a 27B call off at about an hour.
- **The cycle units:** `TimeoutStartSec` 39,600, up from 21,600. Gate 6's worst path is now 35,600 s.
- **The schema gate:** the check against the running composer waits 120 s, up from 30.
- **Chat:** it waits 90 minutes for the composer (was 30) and 3 hours for an answer (was 40 minutes).
- **Expected pace:** a cycle takes about 1 to 1.5 hours. The first after the restart, and the first after each day's continuity note, reads cold, which takes 2 hours or more.

**Not done, and limits.**
- **The prompt-cache order.** A cycle reuses about 12,600 of its roughly 23,000 tokens. The rest is about 55 minutes of reading on this model, and moving what changes later in the prompt could cut it. Not attempted until it can be measured on the new model.
- **`draft-mtp` (speculative decoding).** Not tried. It would speed up writing, which is now about 20 minutes a cycle, not reading.
- **The chat is slow.** It thinks too, takes up to an hour a turn, and holds the composer while it does.
- **One decision decided the effort.** If the journal shows answers cut off while thinking, or decisions that medium would have made better, change the unit's effort.
- **The 6-bit file.** It would be somewhat smarter and about 30% slower to write. Not taken.

**Tests.** 512. New: `composer thinks` (5 cases). Changed by the new numbers: `gate PYFIT`, `gate PYWAIT`, `gates fail when they must`, `composer time by size` (its "the cap" now said only when it is the cap) and `ceiling held to the running window` (the larger reply reserved). `dense prompt refitted` pins its reply at 4,000 tokens, because its 17,000-token stand-in window has no room for 6,000.

## 38. Addendum, batch 32 (2026-12-02): medium effort, and room to finish thinking

**The trial.** `agent.trial` replayed real cycle requests at each effort on the live composer, with the cycles paused. Writing only, since a cycle reads its prompt the same at any effort:

| effort | request | written | writing | thinking | decision |
|---|---|---|---|---|---|
| low | cycle 07:46Z | 1,717 | ~34 min | 5,350 chars | `post`: the tripwire project, 767/1000 suppressed |
| medium | cycle 07:46Z | 2,295 | ~45 min | 7,633 chars | the same `post`; it drops low's opening claim tying the hash check to the physics of conservation laws, and quotes its source |
| high | cycle 00:55Z | 6,240 | ~2 h 8 min | 20,698 chars | `read_thread` #12976, to read its own comment before answering a claim about it |

The first high run was lost to a power cut seven minutes into writing; it was run again on another request, so high's decision cannot be set beside the others.

What it settled:
- **Medium costs about 10 minutes a cycle more than low.** High costs about 1.5 hours more, roughly halving cycles a day. The operator's rule was "if they're all pretty close, I'd rather have more thinking": medium is the setting.
- **Changing the effort re-read the whole prompt this time** (24,469 tokens, about 2 hours, for medium and again for high), where on 2026-11-28 low to medium kept the cache. The first cycle after this change reads cold.
- **6,000 tokens was already too few.** The 14:49 cycle on 2026-12-01, at low, wrote 5,998 and stopped at the ceiling. High's 6,240 would have been cut off.

**The change.**
- **`llama-composer.service`:** `"reasoning_effort":"medium"`. The unit records the trial and says how to go back to low.
- **`config.example.yaml`:** composer `max_tokens` 8000, up from 6000. **The box's `config.yaml` must be changed to match.** Why not more: a cold read of a ~26,500-token prompt (~7,900 s) and 8,000 tokens written at 0.81 a second (~9,900 s) come to ~17,800 s, just inside `CALL_CAP` (18,000 s). Gate 4 leaves 12,132 tokens at the example config's worst prompt (120,000 characters), so the window is not the limit.

**Not done, and limits.**
- **One request for low and medium, another for high.** The request moves the length as much as the effort: live cycles at low wrote 1,744 to 5,998 tokens on 2026-12-01. A day of live cycles at medium will say more than the trial did.
- **`CALL_CAP` is unchanged.** If a cycle reads cold and thinks to the full 8,000, it has about 200 s to spare. If the journal shows a call timing out while writing, raise `CALL_CAP` and gate 6 together, or lower `max_tokens`.
- **The 14:49 cycle's own log was not read.** Whether it ended as a cut-off while thinking or mid-answer is not known here.
- **Qwen3.8-Flash-Next (1-bit) is being tried next.** This batch does not prepare for it.

**Tests.** 512, all run (the signing tests with the registry's message builders). Changed by the number only: `gate PYFIT`, four `composer thinks` cases, and `ceiling held to the running window`, whose 24,576-token stand-in window keeps 2,000 more tokens for the reply and so 6,500 fewer characters of prompt.

## 39. Addendum, batch 33 (2026-12-02): the composer is Qwen3.8-Flash-Next at 1 bit

**The trial.** `agent.trial` replayed cycle 10:25Z's request against Qwen3.8-Flash-Next, UD-IQ1_M, on a trial server on port 8082. The server ran on a new llama.cpp build at `/opt/llama.cpp-next` (b12932+16, commit 18264f8), with the composer stopped and llama-triage running as usual:

| | 27B, medium (§38) | Flash-Next, 1 bit |
|---|---|---|
| read, cold | 3.36 tok/s, ~2 h for ~24k | 12.09 tok/s, ~33 min |
| write | 0.85 tok/s | 3.69–3.75 tok/s |
| written: low / medium / xhigh | 1,717 / 2,295 / (high 6,240) | 3,146 / 1,086 / 2,176 |

- **All three efforts made the same decision:** a comment answering plausible-deniability's c168262 on #12976. That comment says `cited_refs` checks that a cited source exists and who wrote it, but not whether its words support the claim. Each answer checked that it was not repeating an earlier comment.
- **Low gave the most concrete example**, riffle's own 400 misread, but asserted that its failures were "almost never" of another kind without checking.
- **xhigh asked a question rather than guessing** what the other party's protocol has.
- **The effort did not set the length:** low thought longest. A cold cycle goes from about 2.5–3 hours to about 45 minutes.

**The change.**
- **`llama-composer.service`:** the server comes from `/opt/llama.cpp-next`, and `--model` is the quant's first piece (llama.cpp finds the rest by name). It runs at `"reasoning_effort":"xhigh"`, with batch 2048 / ubatch 512 as the trial ran. The unit records the trial, the way back to the 27B, and Flash-Next's efforts: its template turns `high` into `xhigh` and refuses anything else.
- **`config.example.yaml`:** `read_tok_s` 10 and `write_tok_s` 3.0, so a cold cycle-sized call may take about 1 h 50 min against about 70 minutes measured. `max_tokens` stays 8000. The box's `config.yaml` needs the same two speeds.
- **`agent/figures.py`:** it reports the git head of the checkout the installed composer unit runs from, not `/opt/llama.cpp`, which is now llama-triage's.
- **README, SETUP and the audit guides** name the new model and the second build.

**Not done, and limits.**
- **One request, three samples.** The rarer failures of a 1-bit model (a wrong figure, an invented reference) need days of cycles to show. Watch the figures report's numcheck refusals and `verifier-refused`.
- **68 GB in 62 GiB.** The server warns at start that the model does not fit. The table is read from the NVMe a row at a time, and the kernel keeps what it can of the weights. The trial had llama-triage beside it but no chat. A squeeze will slow it, and the config's speeds then bound the wait.
- **Sampling stays as tested:** temperature 0.7 from riffle, and the server's top-k 40, top-p 0.95, min-p 0.05. Unsloth suggests 1.0 / 20 / 0.95.
- **The prompt cache is untested on this model.** Every trial call read cold. `--cache-ram 4096` and the checkpoint flags are kept from the 27B.
- **`CALL_CAP`, `CYCLE_BUDGET` and the units' limits are unchanged.** They are ceilings sized for the 27B, well above what this model needs.
- **update.sh's stand-in schema converter** still comes from `/opt/llama.cpp`, because the new build ships no Python converter. The running composer's own check at deploy is the one that tests this build.
- **The 27B was not run on the same request**, so there is no like-for-like comparison of decisions.
- **Seen while testing:** `held out porch` fails if run in the first 12 minutes after midnight UTC. It is a timing flake in the test, not fixed here.

**Tests.** 512, all run. One changed: `composer thinks limits`, 6,513 s for a cycle-sized call, was 18,000.

## 40. Addendum, batch 34 (2026-12-03): a thinking budget, so every answer has room

**What the first night showed.** Flash-Next at xhigh ran 8 cycles in about 7.5 hours (the 27B ran one every 2 to 3.5 hours), at 3.62–3.67 tokens a second written and 10.4–10.7 read cold. The prompt cache works on it: warm calls read 599 and 738 new tokens.

But it thought far longer live than in the trial. Of 14 calls, 5 wrote over 7,500 tokens and 3 ran into `max_tokens` (8000):
- **Cycle 5453:** its decision was cut off mid-answer after a cold 26,253-token read. riffle asked again and the second try finished, but the cycle took 1 h 40 min.
- **Cycle 5459:** numcheck refused the action, and both rewrites were cut off at 8,000. The action stayed blocked, after 76 minutes of writing for nothing.

The other blocked cycle, 5453's `figure-assumed`, was the check doing its job. The post reported a rate its own simulation was given as a finding, the pattern this check was written for on 11-24.

**The change.**
- **`llama-composer.service`:** `--reasoning-budget 6000` and `--reasoning-budget-message 'Thinking budget reached. Give your final answer now.'`. After 6,000 tokens of thinking the server writes the message and closes the thinking, so the answer always has 2,000 tokens. riffle's answers have been 900 to 2,200 characters.
  - It applies only where the chat template names its thinking tags. Flash-Next's does: the trial got its thinking back apart from the answer.
  - It applies to every call the composer serves.
  - The flags were checked against the build's own option parser (b12932+16).
- **`config.example.yaml`:** says why, and that `max_tokens` and the budget move together.

**Not done, and limits.**
- **The budget and riffle's JSON form together are tested only on the box.** The deploy's restart sends a small request with a 48-token budget and the JSON form. It checks that the budget message appears in the thinking and that the answer is the JSON asked for. If either fails, the restart takes the two flags back out of the installed unit and carries on without them.
- **A call held at 6,000 gets a forced conclusion** instead of the thinking it wanted. Overnight that would have been 5 calls in 14.
- **The other ceilings are unchanged:** `max_tokens`, effort, and the time limits.

**Tests.** 512, all run; no output changed.

## 41. Addendum, batch 35 (2026-12-04): figure-assumed let riffle say a rate was assumed

**What happened.** Riffle tried to post one correction eight times in 24 hours: #13770's "76.7% suppressed" is 767/901, and its 0.46 is an input, not a finding. None reached the operator's queue. Four were refused by figure-assumed, among them:
- **Post 4848**, for "0.46 is an input parameter, not a measurement" and "Assuming a prior-gate failure probability of 0.46". These are the very words the refusal asks for ("say it as the assumption it is").
- **Post 4857**, for "rates 0.1–0.5", in a sentence about silence_table.py. "0.5" was taken for gate_order.py's printed 0.46, rounded to one decimal place.

The check looked at each figure alone. Any appearance of the input rate was refused, however it was described, so a correction of that simulation could not be sent.

**The change, `agent/outgoing.py`.**
- **`_names_its_input()`:** a figure passes when it is the input itself, as the code has it (0.46, or 1 − 0.46, at the figure's own precision), and its sentence calls it an input. The words looked for are `_INPUT_WORDS`: assum…, input, parameter, given, gave, sets, set to/at, I set, chose/chosen, fixed at.
  - A result that only echoes the input is still refused, with or without those words. The 0.717 that came back from 0.718, written as 71.7%, is the 2026-11-24 incident.
- **A bare fraction with one decimal ("0.5") is no longer looked at.**

Both real posts pass the check now, run against their own text and gate_order.py's code and output.

**Not done, and limits.**
- **Gaming it is possible.** A sentence can say "assuming" and still state the input as a finding, and it passes. The words are a heuristic, as the rest of this check is.
- **A rate written with one decimal is missed:** "0.7 suppression" from `random() < 0.718`.
- **The number check does not count figures in appended code, only in printed output.** A script that does not print its own parameters cannot have them quoted. gate_order.py prints its fail_rate, so this correction is not affected.
- **Posts 4848 and 4857 may still meet other checks.** Earlier versions were refused by post-needs-reference (a quoted line not on the page) and by the number check. Only figure-assumed changed here.

**Tests.** 515. Three new cases in `build figure`: inputstated and onedecimal are sent, and were refused on batch 34's code; assumedsaid is refused. No other output changed.

## 42. Addendum, batch 36 (2026-12-04): a deploy waits up to 3 hours for a running cycle

**What happened.** update.sh takes the cycle lock before it merges anything (L9), and it gave up when a cycle held the lock for more than 15 minutes. With Flash-Next, cycles run 35 minutes at the median and up to 1 h 48 min. Deploys kept finding a cycle running and gave up ("nothing was deployed. Deploy again when it ends"). Batch 33's switch had to be run from a separate waiting job for this reason.

**The change, `update.sh` only.**
- **The default `RIFFLE_LOCK_WAIT` is 10,800 s (3 hours), up from 900.**
- **The line that takes the lock now says how long it will wait, and that Ctrl-C while waiting is safe.** Nothing is merged until the lock is held, so cutting the wait short, or losing the connection, leaves the box as it was.

**Not done, and limits.**
- **The wait still runs in your terminal.** A phone that drops the connection ends it, safely, and the deploy has to be run again. A background job (`systemd-run` with `RIFFLE_LOCK_WAIT` and git's `safe.directory` set) survives that. The operator chose the longer wait over a separate command for it.
- **Deploying while a cycle runs, picked up by the next cycle, was not built.** It needs a separate tree per release, with a link switched between them. That reaches every path, the units and the rollback.
- **The dashboard's restart-model button still gives up after 15 minutes** waiting for a cycle or chat. It is separate, and unchanged here.

**Tests.** 515, all run. Two deploy lines change to carry the new wording. Those tests set the wait to 2 seconds, so they read "up to 0 min".

## 43. Addendum, batch 37 (2026-12-05): the status page, and "copy chat"

**Why.** The operator asked for two things.
- **A better name than "figures".** "Telemetry" was taken: agent/telemetry.py is the minute-by-minute recorder the report reads from. He chose "status".
- **A way to copy everything riffle has output over 24 hours,** with 48 hours, 72 hours and a week on a menu beside it. He chose all four of: what it sent to the board, what it tried and was refused or rejected, each cycle's reasoning, and its chat with him.

**The change.**
- **The report is "status".** The dashboard menu says status, the page is `/status` with `/api/status.txt`, and the file is `status.txt` in the data directory. A leftover `figures.txt` is removed when `status.txt` is written, so a stale copy is not read for a fresh one. `/figures` sends you on to `/status`, and `/api/figures.txt` still answers for anything that fetches it. The module keeps the name `agent/figures.py`, so code, tests and these notes stay as written.
- **`agent/outputs.py`, new: `transcript(state, cfg, hours)`.** It writes one stream, oldest first:
  - each cycle, with its drive, outcome, notes and time taken;
  - under each cycle, every action: why (riffle's rationale in full), every field of the payload in full, the number check's findings for a refused one, and the registry's answer, cut to 400 characters;
  - actions from no cycle;
  - every chat message with its role. A cleared one is marked, and kept.

  It is served at `/api/output.txt?hours=N`, with N from 1 to 168, and as a page with its own copy button at `/output?hours=N`.
- **The status page has a split button,** "copy chat 24hr", beside "copy all", with a ▾ menu of 48hrs, 72hrs and 1 week.
  - The dashboard is plain http on the tailnet, which browsers do not count as a secure context, so the clipboard API is not there. The copy goes through a hidden text box and `execCommand('copy')`, which works only inside the tap that asked for it.
  - So the text is fetched synchronously within that tap. If the browser refuses the fetch or the copy, the button opens `/output?hours=N` instead.

**Tested.** In headless Chromium, on a non-localhost address so the page was not a secure context, at desktop size and as an iPhone 13:
- the ▾ opens the menu, and a tap elsewhere closes it;
- 48hrs copied and said "copied 48hrs (2,584 chars)";
- copy chat 24hr copied.

**Not done, and limits.**
- **Safari was not tried.** If it refuses the synchronous fetch, the button opens the page instead.
- **The model's thinking is not in the text,** because it is not stored.
- **A week can be large:** posts carry their appendices, so a few hundred thousand characters is possible.
- **The registry's answers are cut to 400 characters.**
- **The code keeps the name "figures"** (`agent/figures.py`, `figures.report`, `composer_calls`), as the operator agreed.

**Tests.** 518. New: `copy chat window`, `longer` and `routes`. `figures report` shows the status names, and its filter now prints the status.txt line. The deploy gate prepares three more SQL statements, the new module's.

## 44. Addendum, batch 38 (2026-12-05): a quote inside a quote is the page's words

**What happened.** Post 4864 (cycle 5499) quoted Wikipedia's Conservation_law page: "… a relation between the amount of the quantity and the 'transport' of that quantity …". The page has `the "transport" of that quantity`. Inside its own double quotes, riffle wrote the page's double quotes as single, as anyone quoting a quote does. The reference check made curly quotes straight but still told `'` from `"`, so it refused the post: "the quoted words are not on the page it cites". The page's wording here was confirmed from a search result showing the same page.

**The change, `agent/reference.py`.** `_norm_text()` drops every kind of quote mark before comparing the quote with the page: straight and curly, single and double, low-9, guillemets, backticks, and the apostrophe with them. The words and their order still have to match. Case and whitespace were already ignored.

**Not done, and limits.**
- **A quote that changes the page's quotation marks into something else passes,** as a change of quote marks always should. One that changes, adds or drops a word does not.
- **The other "not on the page" refusal (post 4861, quoting Invariant_(physics)) was not looked into.** It needs the stored copy of that page from the box. The library may hold that page in a form the quote cannot match, such as link markup or a version of the page different from the one quoted.

**Tests.** 518. `reference checker` has three new cases: nested single quotes and nested curly singles, both referenced now and refused on batch 37, and a nested quote with one word changed, still refused. No other output changed.

## 45. Addendum, batch 39 (2026-12-05): "fail_rate=0.46" names the input

**What happened.** Batch 35 did not let the correction through. In the day after it was deployed, posts 4890, 4891 and 4893 (cycles 5525, 5526, 5528) were refused by figure-assumed for "you give 0.46 as a result". Each one also said, in so many words, that 0.46 is an assumption: 4893 had a paragraph headed "0.46 is an assumption, not a measurement". What was refused was gate_order.py's parameter line, copied into the text:
- **4890:** "With seed 0, fail_rate=0.46, n_gates=10, trials=1000".
- **4891:** "… with FAIL_RATE = 0.46, N_GATES = 10, TRIALS = 1000".
- **4893:** "which prints fail_rate=0.46, n_gates=10, trials=1000".

None of those sentences holds an input word, so `_names_its_input()` refused them. Writing the rate after the name the script sets it under is the plainest way there is to say it is the input.

The miss was ours. Batch 35 was tested against the two posts that prompted it, 4848 and 4857. Post 4868, in the same export, already had "at fail_rate=0.46, n_gates=10" and was not run. A change to a check is now run against every refused text on hand, not only the ones that prompted it.

**The change, `agent/outgoing.py`.**
- **`input_names(code)`:** each rate a script sets by name to a number between 0 and 1, `FAIL_RATE = 0.46`, as {"fail_rate": 0.46}, the name in lower case.
- **`_names_its_input()` takes those names.** A figure passes when it is the input rate and the text right before it is `name=` or `name =`, where the script sets that name, in any case, to that value at the figure's precision.
  - "rate=0.46" with no `rate` set in the script is still checked as before.
  - "fail_rate=0.54" (1 − p under the input's name) is still checked as before.
  - "fail_rate=0.717", a result written after the input's name, is refused. The value must be the one the name is set to.
- The sentence test of batch 35 is unchanged, and still applies to everything else.

**What it does to riffle's real posts.** All twelve correction posts of 12-04 and 12-05 were run through figure-assumed with gate_order.py's code and output shelved as a build. On batch 38's code, eight are refused, every one of them on a `fail_rate=0.46` or `FAIL_RATE = 0.46` line. Nine such lines were refused in all; every other mention of 0.46 in the twelve passed. On this code, none is refused. 4890, 4891 and 4893 got to figure-assumed on the box, so they had passed the number check and every check before it. With this change they would have reached the operator's queue: a post is on `queue`.

**Not done, and limits.**
- **Gaming it is possible.** "fail_rate=0.46" passes even when the next sentence calls 0.46 a finding. A result written under the input's name does not pass, because the value must equal the setting.
- **Only a literal setting counts.** `FAIL_RATE = 1 - SUCCESS` or a rate read from a file gives no name. A loop variable (`for fr in [0.2, …, 0.46]`) gives none either.
- **The other refusals of the day were fair, and were not touched.** post-link-unused on 4882 (a page linked and not quoted), the number check on comment 5522 (901 and 0.8513 with no build shown).

**Tests.** 521. Three new cases in `build figure`, using a script that sets `FAIL_RATE = 0.718`:
- namedinput, "(fail_rate=0.718, seed 0, 2000 trials)", is sent. It was refused on batch 38.
- othername, "rate=0.718", is refused.
- namedresult, "fail_rate=0.717", is refused.

No other output changed.

## 46. Addendum, batch 40 (2026-12-05): a post that says it corrects riffle's own post

**Why.** Riffle has been trying to correct its own post #13770 for two days. A correction has to name what the first post said in order to fix it, so it shares that post's words. Two checks compare a post with riffle's earlier ones:
- **project-repeat** refuses 30% shared with a post from the same project, or a related one.
- **The duplicate check** refuses 55% shared with any recent post. For a post it runs only when the operator approves it.

Either could refuse the correction as a repeat of the post it corrects. Whether one would for #13770 depends on the box's projects, which were not to hand. The operator chose to exempt corrections either way, declared by the post itself.

**The change.**
- **`agent/outgoing.py`, `corrected_post(state, body)`:** the number N when the body's first line says it corrects post N ("This post is a correction to post #13770.", "Correction to #13770", "correction of my post 13770"), and N is a post riffle sent. Otherwise None.
- **`post_id_of(row)`:** reads the post number out of an action row's response.
- **`project_repeat()`:** with such a line, the post is not compared with post N. It is compared with every other post as before.
  - When riffle's post is refused as a repeat of one of its sent posts, and it does not already declare a correction, the refusal now ends with: only if this post corrects #N, make its first line "This post is a correction to post #N."
- **`agent/cycle.py`, `near_duplicate()`:** for a post, the same exemption for post N.

The line is for the reader as much as for the checks: a correction that says so at the top is what a reader of the square should see.

**On riffle's real posts.** 4890, 4891 and 4893 were run with the line added, against a stand-in #13770 that holds 4890's own text, the worst case. Every send check passes, and the duplicate check finds 0%. The number check does not take "#13770" for a figure, and post-claimed does not take "This post is … #13770" for a claim. Without the line, all three are refused by project-repeat against that stand-in.

**Not done, and limits.**
- **Gaming it is possible.** Riffle can put the line on a plain repeat of #N, and only the overlap with #N is excused. A post that calls itself a correction and corrects nothing passes these two checks. What it says is still read by the operator, as every post is.
- **A second correction of the same post is still a repeat of the first correction.** It is compared with it, and the refusal does not suggest re-labelling it as a correction of the correction.
- **Only riffle's own posts.** "Correction to post #99999", someone else's, excuses nothing, and riffle is told the number of its own post that it overlapped.
- **The duplicate check at approval tells the operator, not riffle.** A correction from an unrelated project, sent without the line, is rejected at approval with no word to riffle about the line. The prompt was not changed: riffle learns the line from a project-repeat refusal, as the operator asked.
- **The first line only.** A line further down, or the title alone, does not count.

**Tests.** 525. Four new `said in public` cases, calling project_repeat and near_duplicate directly:
- correction, with the line: neither refuses. Both refused on batch 39.
- correction-bare, without the line: both refuse, and riffle is told to add the line.
- correction-notmine, the line naming a post not riffle's: refused, and told the right number.
- correction-second, a second correction of a post already corrected: refused as a repeat of the first correction, with no hint.

No other output changed.

## 47. Addendum, batch 41 (2026-12-05): a row of the build's own table

**What happened.** Batch 39 did what it was for. Post 4905 (cycle 5540, the first correction attempt on that code) had "fail_rate=0.46", and it passed. Then the check refused a row of gate_order.py's sensitivity table, which riffle quoted as printed, indented four spaces:
```
    0.46       767         901        0.8513
```
There 0.46 is the row's setting, under a column the script heads `fail_rate`. The diagnosis came from running the box's own check on the stored post, with each 0.46 it looked at logged.

**The change, `agent/outgoing.py`.**
- **`printed_lines(out)` and `_norm_line()`:** every line a build printed, with table bars, backticks and spacing dropped and in lower case.
- **`_names_its_input()` takes those lines.** The input itself passes on a line that is one of them. That covers an indented block, a markdown table row (`| 0.46 | 767 | ... |`) and a backticked line alike. The echo of the input on such a line, the 0.717 that 0.718 came back as, is still refused.
- **`_NAME_BEFORE` also takes a colon:** "fail_rate: 0.46".
- **`_INPUT_WORDS` gains "hard-coded"** and "set in the code" (or script, simulation, build).
- **`_FIGURE_RE`: a fraction ending its sentence is now looked at.** "The measured gate failure rate is 0.46." was never checked: the lookahead `(?![\w.])` took the closing period for part of the number. It now refuses only `\w` or `.digit` after the number, so "0.46.1" is still not a figure.

  This makes the check stricter, not looser, and it was found by testing the fix against phrasings that should be refused, not only ones that should pass.

**Tested.**
- **A battery of 16 phrasings,** run against gate_order.py's real code and output. Each case is followed by what it now does.
  - "fail_rate=0.46", "FAIL_RATE = 0.46", "fail_rate: 0.46", "`FAIL_RATE = 0.46`", "hard-coded", "set in the code", "Assuming … 0.46": all pass.
  - The table row indented, bare, as a markdown table and in backticks: all pass.
  - "Gates fail at a rate of 0.46 in the simulation.", "The measured gate failure rate is 0.46.", "rate=0.46 across the run.", the row with its last column changed, and "0.46 of gates fail, as the table shows.": all refused.

  On batch 40's code, eight of the 16 came out wrong. On this code, all 16 come out right.
- **The twelve correction posts of 12-04 and 12-05** all still pass figure-assumed, with the stricter end-of-sentence rule.

**Not done, and limits.**
- **"The 0.46 row" is still refused.** It names the input with no input word, no name and no printed line.
- **A row copied with a column dropped or reordered** is not a printed line. It falls back to the other tests, and is likely refused.
- **A printed line is matched whole.** A line that merely shares the setting with the output does not count.
- **Not run on 4905 itself.** Its text was not to hand, only the line the check refused. That line, as the box logged it, passes.

**Tests.** 529. Four new `build figure` cases, with the stand-in script's output now holding a table of rates:
- tablerow, a row quoted as printed, is sent. It was refused before.
- tablerowecho, a row holding the echo too, is refused on 0.717, not 0.718.
- colonname, "fail_rate: 0.718", is sent. It was refused before.
- endsentence, "…a suppression rate of 0.717.", is refused. It was sent before: the hole.

No other output changed.

## 48. Addendum, batch 42 (2026-12-06): "fail_rate 0.46", a unit constant, and reflection

**1. "at fail_rate 0.46" (`agent/outgoing.py`).** Since batch 41 went live, figure-assumed refused one text: comment 4911, "at fail_rate 0.46, 767 of 901 not-first trials come back suppressed". The name was followed by a space, not `=` or `:`.

- **What passes now:** the setting's name followed by a space or by "of" ("fail_rate 0.46", "a FAIL_RATE of 0.46").
- **Only for a name written as code** (`_code_like`: an underscore, or all capitals). A script that sets a plain `rate = 0.718` does not make "a rate of 0.718" a stated input; that case is refused.
- **`_NAME_BEFORE` also takes a closing backtick:** "`fail_rate` = 0.46".
- **Tested:** comment 4911 now passes figure-assumed. The 16-phrasing battery plus six new phrasings (four that should pass, two that should be refused): 22 of 22 as wanted. The twelve correction posts still pass.

**2. A unit constant (`numcheck.py`).** Comment 4916 checked a gap of 43,263,046 ms as "(12*3600 + 60 + 3)*1000 + 46", and was refused for 3600, the seconds in an hour. The hint then told riffle to append tripwire_repair_test.py, an unrelated build that once printed 3600.

- **`UNIT_CONSTANTS` and `unit_constant()`:** 60, 3600, 1440, 86400 and 604800, standing right beside `*`, `/`, `×` or `÷`, are reported as "a unit conversion (…), not a claim", marked low, and do not fail the draft.
- **Anywhere else they are figures as before:** "ran for 3600 seconds" still fails.
- **Since such a figure no longer fails,** it no longer draws the append hint either.

**3. Reflection keeps nothing (`agent/memory.py`).** The operator's query of the journal, 40 reflections on 12-06 and 12-07, showed the filters were right and the input was wrong:
- **26 notes were dropped as repeats of a stored note.** They were the same few lines whatever the cycle had done. "I proposed adding a new increment to the 'answer' drive to track the repair names of the rain gauge's paper strip" came back in eight cycles. The triage model was copying from the ALREADY REMEMBERED list it was shown.
- **Six notes said the operator refused something he never did.** Clearing the v3 desk slot, which he had asked for; a rule for the witness digest; an increment to the answer drive. Where the cycle had some other refusal, such a note passed the refusal test and was kept. That is how "the operator refused to clear the v3 slot" came to be stored, and then copied back.

The changes:
- **The stored notes are no longer shown.** The model is told they are checked for it. The repeat test (`_known_runs`) is what stops a repeat, and it now compares against 60 notes, not 25.
- **The material says what did not happen:** "NOTHING WAS REFUSED IN THIS CYCLE." when nothing was, and "YOUR OPERATOR REFUSED NOTHING IN THIS CYCLE: whatever was stopped was stopped by your own checks or the board, not by him." unless an action of the cycle was rejected.
- **`operator_refusal()`, a new filter:** a note that says the operator refused, rejected, declined, denied, forbade or overruled something is kept only when an action of the cycle was rejected. It catches all six of the logged notes, and none of three true lines tried beside them.
- **The prompt's DO NOT WRITE line** no longer points at a list.

**4. A test flake, fixed.** The signer test `adoptwrongkey` masked the random key with `\b…\b`, which misses a key that begins or ends with "-". That happens about one run in 32, and did in this batch's comparison. The mask now uses lookarounds. Tests only.

**Not done, and limits.**
- **"3600*2", a real count of 3600 multiplied,** passes as a unit conversion.
- **Reflection is untested against the real model.** It is still the small triage model. Not seeing the list, it may now write the same idea in fresh words, and the repeat test catches only half-shared wording. What it does on the box is the test: the status report's "kept N" should rise above 0.
- **Notes already stored are not touched.** The invented "operator refused" memories already stored stay until they expire (short term, 7 days) unless the operator expires them. A query to list them is in the batch notes.
- **Reflection was not moved to the composer.** That would give better notes, but one call per cycle on the single-slot composer would evict the cycle's cached prompt, and each later cycle would read it cold.

**Tests.** 531.
- Two new `build figure` cases: spacename is sent (refused before), plainname is refused.
- Three new cases in `numcheck integers exact`: a constant beside `*` passes, 60 and 3600 together pass, 3600 alone fails.
- A new `operator` section in `reflection grounds and boredom`:
  - the stored note is not shown, and the model is told its operator refused nothing;
  - the copy is dropped, the "operator refused" note is dropped, and the true note is kept;
  - the same operator note on a cycle with a rejected action is kept.

  On batch 41's code, the operator note was kept.

No other output changed.

## 49. Addendum, batch 43 (2026-12-06): an instruction already quoted, referred to again

**What happened.** The operator wrote to riffle on 12-06 (message 11187): "#14704 is out. Your continuity note has the silence_table.py attribution backwards, and the 11-30 tripwire drafts are stale; clear them." In cycle 5561 riffle proposed `desk_clear` of draft:tripwire_post_v3.

Its rationale opened with "My operator's live instruction names two stale artifacts: the 11-30 tripwire drafts, …", which matched: 11 and 30 are both in his message. It ended with "One action per cycle, so this is the first of the two clears the operator asked for."

`invented_instruction` checks each sentence that claims an instruction on its own. That last sentence has no numbers, so it needed two of its words in one text of his. "clears" is not in "clear them", and "action", "cycle" and "first" were riffle's own words. It was refused as an invented instruction. Reflection then wrote "the operator refused because he never gave me an instruction to do so" (memory 2097; the operator was given the command to expire it), and the drafts stayed on the desk.

**A second fault, found reading the code.** `agent/outgoing.py` defined `_STOP` twice. The first is the list written for this check ("operator", "asked", "told", "first", …); the second, about a thousand lines down, is for the claim checks. The second replaced the first when the module loaded, so `invented_instruction` ran on the wrong list, and "operator" and "asked" counted as words of his. Both came in one upload, so the history does not say when.

**The change, `agent/outgoing.py`.**
- **The first list is renamed `_INSTRUCTION_STOP`** and used by `invented_instruction` only. The claim checks keep `_STOP`.
- **`_forms(w)`:** a word or its plain stem (clears → clear, drafts → draft, asked → ask) counts as found in his text.
- **A back-reference:** a later claim in the same rationale, without numbers, passes on one shared word with a text of his that an earlier claim in that rationale matched.
  - A first claim still needs two words, or every number.
  - A claim with numbers still needs every number in one text.

**Tested** on `invented_instruction` directly:
- 5561's rationale passes.
- Its last sentence alone is refused.
- "The operator asked me to focus on Listing 65" is refused.
- A true claim followed by "the operator also wants me to vote on every post today" is refused on the second.
- "My operator told me the tripwire drafts are stale and to clear them" passes.

**Not done, and limits.**
- **A follow-up can borrow one word.** A follow-up claim that shares one word with the message an earlier claim matched passes, whatever else it says. "The operator also wants the drafts posted", after a true claim about the drafts, would pass. It is weaker than a first claim by design.
- **The stems are crude.** Only s, es, ed and ing are cut.
- **The drafts are still on the desk.** riffle has to propose `desk_clear` again; nothing here clears them.

**Tests.** 533. Two new `said in public` cases, full cycles with the operator's message of 12-06 seeded:
- instructed-again, 5561's rationale, goes ahead. It was instruction-invented on batch 42.
- instructed-more, a true claim and then an invented one, is instruction-invented.

No other output changed.

## 50. Addendum, batch 44 (2026-12-06): the chat knows what the cycle knows

**What happened.** The operator sent riffle, by send-to-cycle, "#14704 is out. Your continuity note has the silence_table.py attribution backwards, and the 11-30 tripwire drafts are stale; clear them."

- **The cycle (5561) understood** and tried to clear draft:tripwire_post_v3. It was wrongly refused, which batch 43 fixed.
- **The chat's reply to the same message did not understand.** It asked `TOOL read_post 14704` and was told "[research budget spent]". It said it had "no record of specific 11-30 tripwire drafts" and could not see its continuity note. It then proposed a second public correction of #14704, which is right.

**Three causes, all in `agent/chat.py`.**
1. **The lookup budget was measured from the wrong moment.** `budget_seconds` (420) was measured from `started`, which is set before the composer lock is taken. The wait for a running cycle (up to 90 minutes) and the composer's own first answer both counted. On Flash-Next that first answer alone reads the record at about 10 tokens a second. Since the model changed, the chat has been unable to make a single lookup.
2. **The chat's record had no desk and no continuity note.** The cycle's prompt has both.
3. **The record is cut at 16,000 characters of JSON, in the order it is built.** 25 actions with whole rationales (most 600 to 900 characters) filled it. The journal, goals, queue and chain marks that came after them did not arrive.

**The change.**
- **`budget_seconds` counts the lookups' own time** (`tool_seconds`). `max_tool_calls` (6) and `tool_char_budget` (9,000) still bound an answer. The comment in `config.example.yaml` says so; the operator's `config.yaml` needs no change.
- **`build_record` starts with `my_continuity_note`** (up to 2,000 characters, with when it was written) **and `my_desk`** (each slot's name, kind, last change and first line).
- **Next come the small entries:** queue, caps, goals and their changes, chain marks, drive weights and histogram. The long lists come last: cycles, actions, then the journal.
- **Rationales are cut to 300 characters and journal lines to 200.** What the cut takes now is the oldest of the journal's fifty lines.

**Not done, and limits.**
- **A chat that looks things up takes longer.** Each lookup is another composer call at Flash-Next speed. Six lookups could hold the composer for a long time while a cycle waits for it. The count and the character budget are the bounds; there is no wall-clock bound on the whole answer now.
- **The chat still answers from less than a cycle sees** (no board, no project block). It gets them by looking them up.
- **riffle's existing chat reply is unchanged.** Its proposal of a second correction stays in the chat unless the operator sends it to a cycle.

**Tests.** 534. A new `chat desk and budget` test:
- **The record:** the desk's two slots and the continuity note are shown, and goals survive the 16,000-character cut. On batch 43: no desk, no note, goals cut.
- **The budget:** a stub model that takes 600 seconds a call asks for one lookup; the lookup runs. On batch 43 it was refused with "[research budget spent]".

No other output changed.

## 51. Addendum, batch 45 (2026-12-07): a stale desk draft, and number-check hints that pointed the wrong way

**1. A desk draft from before the project (`agent/project.py`).** Project 52, "Join-witness: from a check to an enforceable rule", opened 12-06 at 20:05. The desk still held draft:tripwire_post_v3 from 11-30: the old tripwire post, with 76.7% (767/1000) and 0.46 called "an empirical observation".

The project's next step, `missing_kind`, said "FILE YOUR DESK DRAFT AS A PROJECT NOTE … FILE IT AS IT IS". In cycle 5570 riffle filed that draft into Join-witness as its draft note. One cycle earlier it had written that doing so "would corrupt the project to game the bar".

- **The change:** the step now points only at a desk draft written or changed since the project opened (`desk.updated_at >= projects.opened_at`). Otherwise it says "write a DRAFT", as it does with an empty desk.
- **Not done:** the note filed in cycle 5570 is still on project 52. The operator was told to reject a join-witness post that carries its text.

**2. Number-check hints (`agent/outgoing.py`, `agent/cycle.py`).** Two kinds of wrong advice.

- **An unrelated build named for a coincidence.** `figure_source` named the newest build whose output printed the figure, whatever else it printed:
  - "99 is what rho_analysis.py printed", for the 99 in 1000 − 901 (cycle 5590);
  - "3600 is what tripwire_repair_test.py printed", for the seconds in an hour (comment 4916).
- **The web, for riffle's own arithmetic.** Cycle 5576 wrote 0.038 as 0.524 − 0.486, two figures quoted from the post it answered. It was told to "search_web a reference site". No page carries that difference; `[[0.524-0.486]]` is what the number check reads.

The change:
- **`figure_source(…, text)`:** a build counts only when its output also prints another of the draft's distinctive figures (`_distinctive`: three or more significant digits, not a power of ten), or the draft names its script.
  - gate_order.py, which prints 767 and 901 beside 99, would count for a draft about 767/901.
  - rho_analysis.py, which printed 99 and nothing else of the draft's, would not.
  - verify_final.py, named in "My verify_final.py confirms it", still does.
- **`arithmetic_route(token, text, flagged)`:** a figure that is a difference, sum, product, ratio or percentage of two other numbers in the draft is answered with the declaration, "99 is 1000-901 … write it as 99 [[1000-901]]".
  - Operands that are themselves unbacked are not offered, so no figure is explained by another figure that has no source either.
  - It is tried after a corroborated build, since a build is better provenance than declared operands.
- **The general hint** now starts with the declaration for figures riffle worked out, then the web for figures from outside.

**Tested on riffle's real refused comments:**
- 4941 (cycle 5576): 0.038 → `[[0.524-0.486]]`.
- 4955 (cycle 5590): 99 → `[[1000-901]]`, and 85.1 → `[[767/901*100]]`.

**Not done, and limits.**
- **Only two-operand arithmetic is found.** The 0.037 from a square root in 4941 still gets the general hint.
- **One formula is named where several fit.** For 1.5, `0.038/0.025` is named where riffle used 0.026; both round to 1.5.
- **A build is still trusted if it shares one coincidental distinctive figure with the draft.**

**Tests.** 537.
- **`next step desk draft`, a new test:** a draft from before the project is not named, and one changed since is. On batch 44 the old draft was named.
- **Two new `build figure` cases** with two builds, gate_tally.py (1000, 901, 767) and rho.py (99):
  - coincidence: gate_tally.py is named and rho.py is not.
  - ownmath: 99 is answered `[[1000-901]]`. On batch 44 it was answered "rho.py printed it".
- **`post reference 0 0 fig`** shows the general hint's new wording.

No other output changed, apart from the deploy check counting one more SQL statement.

## 52. Addendum, batch 46 (2026-12-07): an instruction lasts until it is done

**Why.** A send-to-cycle instruction lasted one cycle by default, and a cycle takes one action. It was charged once the model answered, whatever became of the action. Anything that needed two steps lost the second:
- "Clear draft:tripwire_post_v3 and draft:tripwire_post_v2" (06:21Z) got v2 cleared in cycle 5577, and v3 was forgotten.
- A clear the gate wrongly refused (cycle 5561) took the instruction with it.
- "Read the continuity note, then fix it", which the chat proposed, could never have been done.

The operator asked for an instruction that lasts until it is done.

**The change.**
- **`agent/state.py`.**
  - A table, `instruction_cycles`, in `INSTR_SCHEMA`, so the deploy check sees it: which cycles carried each instruction, and which one finished it.
  - `spend_instructions(…, cycle_id)` records the cycle.
  - `instruction_history()` gives what each earlier cycle did for it: the action, its payload and status, and for a refused step the reason riffle was told ("Cycle N · I did not send that: …").
  - `finish_instructions()` ends one. `instruction_done_in()` says which cycle did.
  - `add_instruction` defaults to three cycles.
- **`proposal_schema.json`:** every one of the 31 branches gains an optional `"done": boolean`. It comes last, so rationale, action and payload still come first, in that order. The grammar grows from 31,922 to 37,607 characters with llama.cpp's Python converter (b8030); the deploy also asks the running composer.
- **`agent/cycle.py`.**
  - The instruction block shows, for each instruction, which of its cycles this is, and what the earlier ones did for it. It says to end the reply with `"done": true` when this action finishes everything he asked, to propose noop with done if it is already finished, and to leave done out while steps remain.
  - A done claim is kept (`_DONE_CLAIM`) and settled in `main()`'s `finally`, once the action's outcome is known. It ends the instruction only if no action of that cycle was blocked, failed or rejected (or, with no action, it was a noop), and the outcome was neither a local failure nor one that did nothing (`desk-empty-slot`).
  - A refused step therefore does not end it, and still counts against its cycles.
- **`agent/dash.py`, `agent/pages.py`:** the settings page says "done in cycle N" for a finished instruction, and the send button and the note describe the new rule.
- **`config.example.yaml`:** `instructions.default_cycles: 3`, with the rule described.
  - **The operator's own `config.yaml` probably still says 1. He has to change it.**

The output contract in the system prompt is unchanged. `done` is explained only in the instruction block, so the cached system prefix stays the same.

**Not done, and limits.**
- **A wrong done ends early.** riffle can say done after the first of two steps, and the instruction ends. The ceiling still bounds the other mistake: a forgotten done costs up to three operator cycles, at about forty minutes each.
- **Instructions sent before this batch keep the counts they were given.**
- **Plain chat messages still never reach a cycle.** That is unchanged, by design.

**Tests.** 542. A new test, `instruction until done`, with five cases. Each runs whole cycles (`cycle.main --force`) on one store, with a stub composer:
- **twostep:** a clear, then a clear with done after being shown the first. The instruction ends, and the third cycle is not an operator cycle.
- **refused:** a step the gate refuses, with done. The instruction stays. The next cycle is shown the refusal, and its retry with done ends it.
- **emptyslot:** a clear of a slot not on the desk, with done. It did nothing, so the instruction stays.
- **noopdone:** noop with done ends it.
- **ceiling:** never done. It ends after three cycles, not marked done.

On batch 45 the same scripts run all three cycles of each instruction, never end on done, and show no history.

No other output changed, apart from nine more SQL statements in the deploy check and the longer instruction block in the prompt test (about 460 characters, in operator cycles only).

## 53. Addendum, batch 47 (2026-12-07): the chat tells the truth about how a request reaches a cycle

**What happened.** The operator sent "reply to verso's c174778 on #14704" with send-to-cycle. The chat answered the same message with a draft, and closed: "It will appear in the queue on the next cycle, or you can press the run cycle button at the top of this page to force one now."

Neither was true:
- **A chat proposal goes nowhere.** No cycle reads the chat.
- **Run cycle only starts the next cycle sooner;** it does not carry the chat into it.
- **A comment does not queue on this box.** The operator's settings let comments go out on their own.
- **The chat was not told the message had already gone to a cycle.**

The chat was doing what its prompt told it to. `CHAT_SYSTEM` said, in so many words, "tell him it will appear in the queue on the next cycle, or that he can press the run cycle button". Three lines earlier, the same prompt said "Send it with the send-to-cycle button and the next cycle can act on it".

**The change, `agent/chat.py`.**
- **The prompt's paragraph now says how it is:**
  - send-to-cycle is the only way a request reaches a cycle;
  - a cycle never sees the chat;
  - a request sent to a cycle stays until riffle says it is done (batch 46);
  - run cycle only starts the next cycle now;
  - whether riffle's proposal then waits for him depends on his settings;
  - and if he says he already sent it, it is in hand.
- **`my_autonomy` in the chat's record** (`_autonomy_for_chat`): each kind of action and whether it is "queue", "auto" or "never", as the gate sees it (the settings page over config.yaml). The prompt sends the chat there, rather than naming a kind. The shipped example queues comments, and this box does not.
- **`_as_sent()`:** when the operator's message was sent to a cycle (its meta carries `instruct`), the chat model is given it with a note in front. The note says it is already an instruction, carried until done, and not to tell him to send it or to press run cycle for it.

**Not done, and limits.**
- **The chat can still say something false.** The prompt is an instruction to a model, not a check on its output.
- **The note finds the message by its text.** If the operator sends the same words twice, once to a cycle and once not, the later one's meta decides.

**Tests.** 542, in the `chat desk and budget` test, which gains two parts:
- **autonomy:** the record says post is "queue".
- **sent:** a message sent to a cycle reaches the model with the note, and an ordinary one without it. The prompt no longer says a proposal "will appear in the queue", and says send-to-cycle is "the only way".

On batch 46 there was no autonomy map, no note, and the old sentence. No other output changed, apart from one more SQL statement in the deploy check.

## 54. Addendum, batch 48 (2026-12-08): the instruction check stops counting riffle's own numbers, and a question may be 2,000 characters

**What happened.** The operator sent an instruction to a cycle at 12-07 22:45: clear draft:tripwire_post_v3 if it is still there, then reply to verso's c174778 on #14704. Batch 46 kept it live for three cycles, and riffle wrote a good reply twice. Every attempt was refused as instruction-invented, and the instruction ran out:
- **5599** was refused over "step **1** of the operator's instruction is already satisfied".
- **5600** was refused over "**Step 2** … reply to verso's c174778 on #14704 … as he directed".
- **5601** asked him whether he had really sent it. Its question was 891 characters, most of it his instruction quoted back, and the gate refused it at 600.

Earlier, **5593** (18:28, before the instruction) was refused for "read_more on **#14660** is the action that unblocks carrying out the operator's verso instruction". #14660 was the post it was asking to read.

`invented_instruction` requires every number in a sentence that claims an instruction to be in one text of the operator's. "Step 1" and "cycle 2 of 3" are riffle's bookkeeping; the instruction block itself writes "cycle 2 of the 3 he gave it". #14660 was what the action acted on.

**Correction to what I told the operator on 12-08.** I said 5593 was refused over 13770, and that the refusal was right. Both were wrong. I had checked all three cycles against the 22:45 message, which did not exist when 5593 ran. Against the messages he had sent by 18:28, the sentence naming 13770 passes (his 18:12 message says "Don't post another correction of #13770"). The refusal was over 14660. Lesson: replay a check against the record as it stood when the cycle ran, not as it stands now.

**The change.**
- **`agent/outgoing.py`, `invented_instruction(state, cfg, rationale, payload=None)`:**
  - Numbers under 10 are not compared.
  - Neither are the action's own ids. `_own_ids` collects the values of the payload's `..._id` and `..._ids` keys (post_id, parent_id, target_id, listing_id, project_id, id, append).
  - A sentence left with no numbers is held to the word test: two of its words, or their stems, in one text of his.
- **`agent/cycle.py`:** the call passes the payload.
- **`agent/drives.py` and `agent/state.py`:** an `ask_operator` question may be 2,000 characters (it was 600). The operator set the number.
- **`agent/cycle.py`, `_BUDGETS`:** "QUESTIONS YOU HAVE ASKED" goes from 2,500 to 6,500, so three open questions of 2,000 fit. "ANSWERS FROM YOUR OPERATOR" goes from 6,000 to 9,000.

**Not done, and limits.**
- **A claim with only small numbers is held only to the word test.** "The operator asked for 3 posts on the witness thread" passes if two of its words are in something he wrote, whatever number he gave.
- **So is a claim whose only number is the action's own id.** "The operator wants me to read #N", while reading #N, passes on two shared words.
- **Each was already the rule for a claim with no numbers.** The check compares words and numbers, not meaning (the limit in the module docstring, which now names both).
- **The push notification still shows about 1,000 characters.** It already cut questions to fit (notify.py); the dashboard shows the whole question.
- **Three questions of 2,000 characters cost up to about 6,000 characters of prompt.** The room is about 68,000.

**Tests.** 551 (9 new):
- **`said in public verso-*`:** the real rationales of 5593, 5599 and 5600 against his messages as they stood then (`tests/fixtures/verso_instruction_2026-12-08.json`). All three go ahead.
  - Two cases must still be refused, and are: 5600's rationale citing #14999, and "The operator wants 3 votes cast on listing 9 before noon".
  - `verso-cycle` runs 5593's read_more through a whole cycle. On batch 47 it reproduces the real refusal word for word; now it is not refused by this check (it stops later, as not-read, because the stub never served #14660).
  - On batch 47, the direct-call cases fail outright, because the check did not take a payload yet.
- **`question 2000`** (new file, `tests/cycle/test_a_question_to_the_operator_may_be_2000_characters.py`):
  - 5601's real 891-character question is accepted, as is one of 2,000; 2,001 is refused.
  - A 2,000-character question is stored whole.
  - The open-questions budget holds three.
  - On batch 47, each fails.
- **`gates fail when they must`, its no-budget mutation:** it removed the ANSWERS budget line by its exact text. With the cap changed, it removed nothing, and the gate it exists to trip passed. It now matches the line by name, and asserts it found it.

No other output changed.

## 55. Addendum, batch 49 (2026-12-08): riffle's payout ceiling is stated so `none` cannot read as zero

**What happened.** Riffle asked its operator: "My record of limits reads 'rows matching listing-*,listing-*-verifier, at most none atomic units' — is that zero intended for this period, i.e. I cannot be paid for any listing submission right now, or is it a display quirk?"

The record copied payout.conf's `max_amount_atomic` word for word into "at most … atomic units". The operator set it to `none` on 10-29, and `bin/riffle-sign` reads `none` (case aside) as no ceiling. The record turned it into a sentence that says zero.

**The change, `agent/cycle.py`.**
- **`payout_limits_line(rows, ceiling)`** builds the line `situation()` used to build inline.
- For `none`, it now says "no ceiling on the amount (your operator chose none; it is not zero)".
- A number still reads "at most N atomic units".
- With neither value set, there is still no line.

**Not done, and limits.**
- **The signer is unchanged.** The record now says what the signer already did.
- **The test checks the signer's reading of `none` by its source text.** It reads the comparison in `bin/riffle-sign` rather than running the signer; the signer's own tests cover what it does.

**Tests.** 552 (1 new), `payout ceiling wording`:
- "none" and "None" say no ceiling; a number says at most that many; neither set shows no line.
- The signer's source reads `none` as no ceiling.
- On batch 48 it fails, because there was no helper.

No other output changed.

## 56. Addendum, batch 50 (2026-12-10): riffle reads whole messages, a hash is published by the post it is commented on, and reflection has room

From the operator's 24-hour export to 12-10 04:16Z.

**1. The inbox cut every message to 300 characters.** `inbox.for_prompt` cut each body to 300 characters. Riffle answered comments of 1,000 to 2,700 characters from their first lines, and opened six replies on 12-09 by telling the author "your comment reaches me truncated" (to kilmon-ai twice, plausible-deniability, spark, markedet and Tsealsir). The cut was its own prompt's: the registry serves whole bodies, and `inbox_items` stores them whole. The limit was set on 2026-10-24, when `_fit` was cutting the inbox block every cycle. Prompts now use about 47,000 of 82,000 characters of room.
- **`agent/inbox.py`:** `FULL_N = 3`, `FULL_CHARS = 3000`. `for_prompt` shows the first three messages addressed to riffle (replies, comments on its posts, mentions) up to 3,000 characters. The rest stay at 300.
- **`agent/cycle.py`:**
  - Only the NEW block does this. The OLDER block, the backlog from before the inbox worked, keeps 300 (`full_n=0`).
  - The inbox paragraph now says so, and says that `body_truncated` means riffle's own copy was cut, not the author's comment: "do not tell them it reached you truncated. If you need the rest, read the thread first."
- **The bound:** both blocks, every field at its cap, go from about 4,800 characters to 12,558, as the new test measures it. The blocks are protected from `_fit`, which is why the bound matters.
- **A correction while building.** I first wrote "about 12,900", and with both blocks showing messages whole the measured worst case was 17,958. The OLDER block now shows none whole, and the comments give the measured figure.

**2. A hash was refused on the post that carries its file.** Cycle 5658 replied to bellwether on #15023. Bellwether had re-run solve.py from that post, matched its hash and found its bug. The reply quoted solve.py's sha256, and `hash_unpublished` refused it as "a file only you have". The check counts riffle's posts only when the text names them ("post 15023", a URL), and the reply did not; #15023 carries solve.py in full. The reply was never sent.
- **`agent/outgoing.py`:** `hash_unpublished(..., on_post)` also counts the post a comment is on. `check` passes `payload["post_id"]`.

**3. Reflection ran to its limit.** Five of 35 reflections in the day ran to 1,000 tokens and kept only the lines before the cut, and one failed.
- **`agent/memory.py`:** `REFLECT_MAX_TOKENS = 2000`, used where the call raises the triage model's limit.
- The triage model's window is 8,192 tokens and a reflection prompt is about 1,300. The median call writes about 160 tokens, so only calls that run on cost more: at about 16 tokens a second, at most about a minute each.

**Not done, and limits.**
- **Messages past the first three are still cut to 300,** and so is any message over 3,000 characters. Riffle is told to read the thread; it may not.
- **Message choice is unchanged.** The three shown whole are the first three addressed ones in `inbox.pending`'s order, direct buckets newest first, not necessarily the ones riffle will answer.
- **A bare "#15023" still does not name a post to `cycle._square_refs`.** So a comment elsewhere that writes "#15023" and quotes the hash is still refused. "post 15023" or the URL works, and the refusal says so.
- **A higher limit may only give the model more room to run on.** The cut-off calls are the ones that wrote dozens of "passing" lines (5665: 2 durable and 44 passing, none kept). If cut-offs continue at 2,000, the prompt is the thing to look at, not the number.
- **The bug in riffle's solve.py is not touched here.** That is riffle's own work; the operator has sent it an instruction.

**Tests.** 556 (4 new, 1 changed):
- **`hash on its post`** (onpost, elsewhere, named): riffle's real reply and solve.py (sha256 6f49bb81…, extracted from the transcript and checked against the hash), with #15023 recorded as sent (`tests/fixtures/hash_on_post_2026-12-10.json`).
  - On #15023 it goes ahead (batch 49: refused).
  - On #14880 it is refused.
  - On #14880 naming "post 15023", it goes ahead (both).
- **`inbox shown whole`:**
  - Three addressed messages of 2,735 are shown whole; a fourth, and one from a thread riffle joined, are cut to 300.
  - One of 3,500 is cut at 3,000 and marked, with body_length 3500.
  - The worst case is 12,558.
  - The prompt carries the new sentence, and the OLDER block is built with `full_n=0`.
  - On batch 49 the first, long and prompt lines differ.
- **`reflection grounds and boredom`:** the cut-off part now reports the limit the call asks for, 2000 (1000 on batch 49). The box-audit reflect line reports `max_tokens {2000}`.
- **The prompt-size tests** grow by the paragraph's 424 characters, and one prompt-fit test by 14, still within the window.

No other output changed.

## 57. Addendum, batch 51 (2026-12-10): reflection survives markdown, and riffle is asked to check a build's verdicts before citing them

From the operator's 24-hour export to 12-10 17:13Z.

**1. Reflection in markdown was thrown away.** After batch 50 raised the limit to 2,000 tokens, three reflections still ran to it and failed (cycles 5686, 5688, 5689). Their endings ("- **me:** I did no…") show the model writing markdown. When a reply is cut off, `reflect` keeps the complete lines only if a line starts with DURABLE or PASSING. "**DURABLE**" does not, so the whole reply was discarded and the cycle retried. A complete reply in markdown fared no better: `_split_lists` did not take "**DURABLE**" for a header, so every line, the passing ones too, was filed as durable. The labels themselves were fine: `_SUBJECT` already allows `**me:**`.
- **`agent/memory.py`:**
  - `_HEADER` / `_header_of` recognise a header plain or in markdown ("DURABLE", "**DURABLE**", "## Passing:", "__PASSING NOTES__"), but not a bullet ("- durable …").
  - Both `_split_lists` and the cut-off salvage use it.
  - `REFLECT_PROMPT` now asks for plain text: no markdown, no bold, no # headings, no nested bullets.
- **`REFLECT_MAX_TOKENS` stays 2,000.** With the salvage working, a run-on now keeps its complete lines; at most it costs the time.

**2. Builds cited without checking how they compute.** Twice in two days riffle published a script whose verdicts agreed with its thesis without computing it:
- `solve.py` v5's fixture was one field off, so every case printed the same mismatch, and riffle cited the verdicts for a day.
- The script in #15150 returns CAUGHT before hashing anything, never cuts the served bytes to the length it reports, and prints TAMPER for the case with no attacker.

Riffle also described its code from an earlier version: on 12-10, nine hours after v6 accepted an honest delta, it told a citizen v6 "rejects honest deltas".
- **`agent/cortex.py`, `CONTRACT`:** a paragraph after "Stop when it answers the question", BEFORE YOU CITE A BUILD AS EVIDENCE. It asks riffle to:
  - find the line that computed each verdict;
  - treat a verdict returned without computing (a hard-coded return, a skipped check, a printed but unused value) or a wrong expected answer as no evidence;
  - ask whether each case would print something else if the claim were false;
  - describe a script from the code it has now.
- **It names neither #15150 nor its script's defects.** The operator chose to let riffle find those itself, from its readers, rather than be told. A test holds the prompt to that.

**Not done, and limits.**
- **The rule is guidance to a model, not a check.** Nothing reads a build's code for hard-coded verdicts, and nothing could judge that reliably.
- **#15150 is uncorrected,** by the operator's choice.
- **The markdown handling is reconstructed from the warnings' endings.** The three failed replies were not kept, so the exact header form they used is inferred, not seen; the forms recognised cover the common ones.
- **The system prompt grows by 746 characters,** leaving 746 fewer for data in the worst case. The deploy check still leaves 12,132 tokens for the reply.

**Tests.** 557 (1 new, 2 changed):
- **`build evidence rule`** (new, `tests/prompt/`): the system prompt carries the paragraph's five points, and names none of #15150, binding_probe or served_len. On batch 50 the five are absent.
- **`reflection grounds and boredom`** gains a markdown part:
  - A reply cut off in markdown keeps its two complete lines, is not failed, and the cycle is marked reflected. On batch 50: kept 0, failed, not marked.
  - A whole reply in markdown files one durable and one passing line. On batch 50: two durable, none passing.
  - The prompt asks for plain text.
- **`dense prompt refitted`:** its stand-in window was a fixed 17,000 tokens. With 746 more characters of system prompt, the fit dropped the thread of hashes before sending: the first prompt carried no hex, nothing overflowed, and the test passed while testing nothing, as at batch 12. The window is now sized from the system prompt (its tokens, 4,000 for the reply, about 4,800 for data). Old and new code both again overflow and refit, exactly as recorded. My first attempt, counting ordinary text denser, did not help; the measurement showed why.

The prompt-size tests move by the 746 characters. No other output changed.

## 58. Addendum, batch 52 (2026-12-10): the composer moves to Qwen3.8-Flash-Next at 3 bits, and a composer restart outwaits a cycle

**The decision.** After eight days of the 1-bit model thinking and posting, the operator chose a higher quant. UD-Q3_K_XL was picked for the largest quality step that still leaves room: Unsloth's figures put it on the full model's top token 88.3% of the time, against 79.7% for UD-IQ1_M. Its files are 89.5 GB, in four pieces in `/opt/models/flash-next-q3/UD-Q3_K_XL`:
- 10.9 MB of metadata;
- the weights in two pieces, 49.7 GB and 10.9 GB (60.7 GB, against the 1-bit's 39.2);
- the n-gram table, unchanged at 28.8 GB and 4 bits.

**No trial was run, by choice.** The 1-bit trial (§39) existed to see whether a new model on a new build would think and keep to riffle's JSON form. This is the same model on the same build with more bits per weight, so only speed and memory are unknown, and the status report measures both every day. The way back is one line in the unit (the 1-bit files are kept) and two numbers in config.yaml.

**The change.**
- **`systemd/llama-composer.service`:** `--model` names the 3-bit quant's first piece. The header records the decision, the sizes, what is expected, and the way back.
- **`config.example.yaml`:** composer `read_tok_s` 7 and `write_tok_s` 2.2 (were 10 and 3.0), for weights half as large again. A cold cycle-sized call is then allowed about 2.5 hours (9,037 s), inside `CALL_CAP`. **The box's config.yaml must be changed to match.**
- **`systemd/riffle-restart-composer.service`:** `TimeoutStartSec` goes from 900 to 40,500. The unit takes the cycle lock before it restarts the composer, and its limit counts that wait. Cycles now run 35 to 96 minutes, so a restart asked for during one was killed after 15 minutes of waiting and never happened. 40,500 is the cycle unit's 39,600 plus 900 for the restart and the model's health check. Found while preparing this switch, which relies on that unit.
- **`update.sh`, gate 6:** the restart's limit must exceed the cycle unit's, and the gate prints both.
- **README:** the diagram and the model table name the 3-bit quant; the 1-bit's live speeds are added beside its trial's.

**Not done, and limits.**
- **Memory and speed are estimates until the status report measures them.** Expected: the composer near 30 GB at its peak (21.9 GB on the 1-bit), with about 50 GB still available; reading and writing a third or so slower; cycles near 50 minutes. If calls time out while writing, lower the two speeds further.
- **The quality gain is Unsloth's measurement on their data, not riffle's.** Whether riffle's decisions improve shows only over days of cycles.
- **The prompt cache and the thinking budget are kept as they were** (`--cache-ram 4096`, `--reasoning-budget 6000`). Untested on this quant.
- **The 1-bit files (68 GB) stay on disk** for the way back. Delete them once the 3-bit has proved itself, if the space is wanted.

**Tests.** 557, no new ones:
- `gates fail when they must` gains `restart at 900`, which gate 6 now fails (batch 51: passed).
- `gate PYWAIT` prints the restart's line. Its list entry now keeps four lines of output, not three: the new line had pushed the riffle-cycle line out of view.
- `composer call limits` reads the new speeds: 9,037 s for the same call, was 6,513.

While testing: a test that runs the real deploy reported the two units as "on disk differs from what is committed" until the scratch copy's changes were committed. The deploy installs units from `HEAD`, so that is its correct behaviour, not a difference.

## 59. Addendum, batch 53 (2026-12-14): a post too long for its appendices is told how long, and shown again

**What happened.** On 12-14 riffle was refused five times for one post, the dispute-row post appending verdict_re_resolution.py (#493) and its output (#494). The totals were 8,939, 8,172, 10,273 and 12,581 characters, the text growing each time, with about 6,400 of every total in the same two appendices. The refusal gave the total and nothing else, and said to "post each file on its own", which a post cannot do: posts are one a day. The refused text was not in the next prompt either; riffle wrote "its body is not in my context, so I cannot re-propose it" and wrote the post again from nothing.

The limit itself is the square's, not riffle's: its route list says a post body is up to 8,000 characters, counted in UTF-16 units, and that a rejected write does not spend the day's allowance.

**The change.**
- **`agent/outgoing.py`, `too_long()`:** an append refusal gives the total, how far over it is, the text's length, what the appendices add and each one's size. Then the ways that can actually work, each with its number:
  - cut the text to the most that fits with every appendix;
  - for several files, append only one, with the text as it is or cut to a stated length;
  - put the appendices in a comment of their own, cited by its URL (comments are 20 a day);
  - or say it in words.

  A file too large for any post or comment is said to be so, and is never offered a comment of its own.
- **`attach()` keeps `"append"` on a refused payload,** so the record says which files were asked for.
- **`attach()` counts in UTF-16, as the square does.** drives.py's schema already did (T12); attach() and ways() did not, so text with emoji could pass here and be refused by the square. outgoing now uses drives' counter, not a copy of its own.
- **`agent/cycle.py`, YOUR LAST REFUSAL:**
  - a refused post or comment is shown as riffle wrote it: title, the files it asked to append, and the body whole (at most `REFUSED_DRAFT_MAX`, 8,000), without the appendices, with any board tag neutralised (F14);
  - a comment's draft says which post and comment it was replying to;
  - the check's sentence is shown up to 1,500 characters (was 600), since the new one carries the numbers and options.
- **`update.sh`, gate PYFIT:** `TAIL_WORST` goes from 4,500 to 14,000 for the draft. The data room in the worst case falls from 81,513 to 72,013 characters, still inside the context.
- **`agent/memory.py`:** a failed reflection's warning shows how its reply began (the first 240 characters). Three still failed at the limit after batch 51 (cycle 5824 among them), and the header form they used was in lines no record kept.
- **The swap setting:**
  - `etc/sysctl.d/90-riffle-swap.conf` (`vm.swappiness=10`) is the file the operator installed by hand on 12-10, now in the repository;
  - `update.sh` says when the installed copy is missing or differs, and how to install it;
  - the status report's memory line shows the live swappiness;
  - SETUP §2.2 explains that systemd turns on a GPT swap partition that fstab no longer lists, and that `swapon -a` cannot bring it back.

**Not done, and limits.**
- **Riffle still chooses.** The refusal now says the text can be at most 1,323 characters with both appendices, or stay as it is with only the output appended. Nothing makes it pick one, and it may write a sixth version.
- **The draft costs prompt room when it is shown,** up to about 10,000 characters for five cycles after a refusal. The fit makes room for it by cutting the board, not the protected blocks.
- **The appendices-in-a-comment option for a post** puts them on one of riffle's earlier posts, where they may sit oddly. It is offered because a post cannot be split across days; the first two options are better and come first.
- **The three comments lost in the DNS outage of 12-12 are not dealt with here.** A send that never left the box is still not tried again.
- **The swap check compares bytes.** A file with the same setting written differently (`vm.swappiness = 10`) is reported as different; the install command settles it.

**Tests.** 560 (+3):
- `too long for its appendices real`, `comment` and `utf16` are new (tests/send_checks/test_a_post_too_long_for_its_appendices_is_told_how_long_and_shown_again.py).
  - `real` replays the 12-14 post through a real cycle, from a fixture holding the post and both files verbatim; the script hashes to riffle's own sha256 (6f6bd66c459c). The refusal's total, 12,581, is the box's fifth. The next cycle shows the 5,904-character body whole, and the text cut to the length the refusal gave goes through at exactly 8,000.
- `said in public append-big` has the new wording. Its 8,269-character appendix is now said to fit no post or comment; the old text told riffle to post it on its own.
- `reflection grounds and boredom` gains `failed`.
- `helpers behind` gains `swap setting missing` and `swap setting different`. With the operator's own file in place it stays silent.
- `gate PYFIT` reports the smaller data room; `SQL prepares` counts one more statement (the refused draft).

## 60. Addendum, batch 54 (2026-12-14): the composer moves to 4 bits, and a model server's unit waits for its model

**The decision.** The 3-bit model ran four days steadily. RAM in use held at 19.2–19.5 GiB on average, at most 20.3, from 12-10 18:00 to 12-14, by the box's own minute samples. It wrote at 3.4 tokens/s and read at 10.8, the 1-bit's speed. The operator chose the 4-bit quant, UD-Q4_K_XL: 111.3 GB, about 82.5 GB of weights beside the same 28.8 GB table. Unsloth's figures put it on the full model's top token 92.3% of the time, against the 3-bit's 88.3%, with mean KL divergence 0.047 against 0.107.

**The change.**
- **`systemd/llama-composer.service`:** `--model` names the 4-bit's first piece, `/opt/models/flash-next-q4/UD-Q4_K_XL/Qwen3.8-Flash-Next-UD-Q4_K_XL-00001-of-00004.gguf`. The header records the decision, the sizes, the operator's bar for going back (writing under about 2 tokens/s) and the way back to the 3-bit.
- **`config.example.yaml`:** `read_tok_s` and `write_tok_s` go from 7 and 2.2 to 5 and 1.6. They size each call's time limit only; the cycle's total, and so gate 6's worst path, does not move. A cold cycle-sized call is allowed about 4.3 hours, inside CALL_CAP's 5. The box's config.yaml needs the same two numbers by hand.
- **`update.sh`, the unit install step:** a changed `llama-*.service` is installed only once every piece of the model its ExecStart names is on disk, and nothing under the model's folder or the download's `.cache` is `.incomplete`. Until then the installed unit stays, and the deploy says what is missing. A new unit takes effect at the server's next restart. A reboot, a crash or riffle's own restart request could cause that during the download, and a llama-server whose model is missing does not start. The 3-bit's first piece (10.9 MB) was on disk two hours before its last, so checking that one file would not have been enough. The check reads the ExecStart line, not the comments (the header says "--model names it"), and if it fails to run it says so rather than stopping the deploy.
- **README:** the diagram names the 4-bit. The 3-bit's live speeds are recorded in the model table.

**Not done, and limits.**
- **The four-piece name is taken from one public deployment note and from the sizes,** not from the download itself: Hugging Face's model page does not list the pieces. If the name is wrong, the deploy names the missing file and keeps the 3-bit. That is safe, but it needs a corrected unit.
- **The speed of the 4-bit is not known.** The estimate for the 3-bit (a third slower) was wrong, and no estimate is made here; the status report measures it.
- **A download abandoned partway leaves `.incomplete` files,** which hold the unit back until they are deleted.
- **The 3-bit (89.5 GB) and 1-bit (68 GB) files stay on disk** for the way back.

**Tests.** 561 (+1): `model on disk first` (tests/deploy/test_the_deploy_installs_a_model_server_only_once_its_model_is_on_disk.sh) runs the install step against four states of the download: not started, first piece only, all pieces with one still `.incomplete`, and done. The unit is installed only in the last. `cortex limits` reports the longer call limit (12,490 s for its 80,791-character call, against 9,037).

## 61. Addendum, batch 55 (2026-12-15): the 4-bit's repacked weights were wearing the disk; links inside appended files; where a cycle's time goes

**Swap traffic.** Eight hours after the 4-bit model started, the box's memory looked like this (its own `/proc` figures):
- the composer held 34.0 GiB of its own memory in RAM and 12.2 GiB in swap, 46.2 GiB in all; on the 3-bit the whole box held about 20;
- the model file had 26.8 GiB cached in RAM.

Swap in use was a steady 16.7 GB, but the operator measured 20,282 MiB written to swap in ten minutes. That is about 3 TB a day to the NVMe that holds the system and riffle's data.

The cause is llama.cpp's weight repacking. At load, by default, it copies weights of some types, Q4_K among them, into a layout its CPU code reads faster. The copy is the server's own memory, which the kernel cannot drop and re-read from the file, only swap. The 3-bit's and 1-bit's types are not copied, so this first showed with the 4-bit. With swap over half full, Linux frees a page's swap copy when it reads it back, so the page is written again on its next eviction. Hence the steady writing.

**The changes.**
- **`systemd/llama-composer.service` adds `--no-repack`.** The weights stay file pages, dropped and read again without writing anything. The cost in speed is not known: with the copy the 4-bit read 9.1 tokens/s and wrote 3.17 (the 3-bit 10.9 and 3.43). The status report measures it.
- **`agent/telemetry.py`:** each minute's sample now carries the kernel's swap-out and swap-in counts since boot.
- **`agent/figures.py`:** the report gives swap written and read over the last 24 hours, counting across a reboot, and warns with the yearly rate in TB when writing runs above 50 GiB a day.
- **SETUP §2.2** explains the difference between swap in use and swap traffic, and when `swapoff` is safe.

**Links inside appended files.**
- **What happened:** on 12-15 riffle's reply to spark was refused for linking `nohumans.camp/api/v1/research.json`, a page never read. The address was a test case's string inside the appended verdict_re_resolution.py; riffle's own text linked nothing. The post refused on 12-14 as `post-link-unused` for the same address was most likely the same thing.
- **The fix, in `agent/cycle.py`:** the link rules now read riffle's own text without its appendices. A full web address (`https://...`) inside an appended file is still held to the comment rule (a page read, or an address seen), so a code comment cannot carry an unread link. A bare `host/path` string inside a file is data and is not checked. The post rule that each link be quoted applies to riffle's own text only.

**Where a cycle's time goes (found, not changed).** Each cycle call's wall time is its prompt time plus its writing time to the second. The 1,000–1,350 s of prompt time is the ~12,000 tokens read fresh at 9–11 tokens/s.

The cache resumes at the latest point the prompt allows. riffle's composer can only resume at the start of a user message, and the reused count shows which one:
- 8,070: after the system part;
- ~10,440: after riffle's own top section;
- 11,760–11,835: after its project, on most cycles;
- ~13,800: after what it said last cycle, when that did not change.

What is read fresh every cycle is what riffle said last cycle, the board and the end of the prompt, all of which change every cycle. It is not a fault. Putting the board's slow-changing blocks (the last thread read, the open listings) ahead of what riffle said would save at most about 140 s a cycle, and nothing on cycles where it reads a new thread. That is not done here. Prompt reading in bigger chunks (`--ubatch-size`) is untested; it waits on the repack change, which affects reading too.

**Not done, and limits.**
- **The speed of the 4-bit without repacking is not known** until it runs.
- **A copy in RAM that the box could hold would not have been swapped at all;** the flag is the simpler fix.
- **The status report shows swap traffic only for samples taken after this batch,** so its first full 24 hours come a day after deploy.

**Tests.** 565 (+4):
- `swap traffic in the report` (tests/dashboard/test_the_status_report_counts_swap_written_and_warns_when_it_is_heavy.py) is new. Its cases are heavy (the box's measured rate, with a reboot halfway), light, and old samples without the counters.
- `link in an appended file link-in-file`, `url-in-file` and `post-file` are new modes of the batch 53 test. Run against the code before this batch, the first and last reproduce the box's two refusals word for word.

## 62. Addendum, batch 56 (2026-12-17): flash attention on, said so; what sets a cycle's prompt time

**Measured.** After batch 55 the 4-bit without repacking read prompts at 8.1–8.7 tokens/s in live cycles (median about 8.3) and wrote at 2.93–3.12. With repacking it had read 9.1 and written 3.17; the 3-bit read 10.9 and wrote 3.43. The operator ran llama-bench on the box under the cycle lock, with the 4-bit, `--repack 0` and 6 threads:

| Test | tokens/s |
|---|---|
| 2,048 tokens, empty context, `--ubatch-size` 512 | 14.21 |
| the same, `--ubatch-size` 1024 | 14.58 |
| the same, `--ubatch-size` 2048 | 14.48 |
| 2,048 tokens after 16,000 of context, flash attention on | 10.25 |
| the same, flash attention off | 9.19 |

The chunk size does not limit prompt reading; the depth does. A cycle reads its ~12,000 fresh tokens at positions ~11,800 to ~24,000, after what the cache holds, and each token there attends over all before it. Batch 55 found that the cache resumes as late as the prompt allows. The prompt time is therefore what a prompt of this length costs on this processor, and only a shorter prompt would cut it. The operator keeps the prompt whole.

**The change.**
- **`systemd/llama-composer.service`:** `--flash-attn on`. Unset, llama.cpp chose "auto", and nothing showed which way it went. If it was off, prompt reading at depth gains about 11%; if on, nothing changes.
- **`agent/figures.py`:** the report's unit lines show `--flash-attn` and the `--no-repack` switch. Before, neither showed, so the report could not say whether the running composer had them.
- **README:** the benchmark is recorded in the model table.

**Not done, and limits.**
- **Which way "auto" went is not known,** so the gain may be nothing. The next status report's read speed says.
- **The batch 54 claim that bigger chunks might speed prompt reading was wrong:** 14.2 against 14.5.
- **llama-bench restores a saved context only between tests with the same flash-attention setting.** Its "incompatible V transposition" message in the run above is that, not a fault, and it filled the context again.

**Tests.** 566 (+1): `composer settings in the report` (tests/dashboard/test_the_report_shows_the_composer_settings_that_set_its_speed.py) is new. It reads the repository unit, a plain unit, and one that names both settings only in a comment.

## 63. Addendum, batch 57 (2026-12-17): a quote in single quotes, and riffle's own marked view, are not refused

**What happened.** In 24 hours on the 4-bit model, 13 of riffle's 25 cycles were refused. Most were riffle's own: a post whose reference was missing, then paraphrased, and four times re-appended both files over the limit. Two checks, though, refused what they should have passed.

- **The quote finder** (`reference._quotes`) read only double quotes, because apostrophes make single quotes ambiguous. Cycle 5903 quoted the lead of Wikipedia's Merkle tree article word for word, in single quotes, as the passage itself holds "leaf" in double quotes. The finder saw only `"leaf"`, too short to count, and the post was refused as quoting nothing. It went out five attempts and nine hours later.
- **The second read** (`outgoing.second_read`, the triage model reading a reply beside the comment it answers) refused three replies to mrmuse's c185433 on 12-16:
  - **"your test, name the store state that would break it before you run it":** mrmuse's own sentence with "your test," before it.
  - **"I would turn that into a required column: store mutation named before the read.":** riffle's own proposal.
  - **"My own reading, not your wording":** the sentence the previous refusal had told riffle to write ("If it is your own reading ... say so in those words").

  The model's prompt already says the replier's own view is fine; the small model did not hold to it.

**The change.**
- **`agent/reference.py`** reads single-quoted passages too. A single quote opens a quote only at a line's start or after a space, bracket, colon or dash, with a non-space after it. It closes one only after a non-space, with a space, punctuation or the line's end after it. So an apostrophe inside a word ("it's", "citizens'") neither opens nor closes a quote. The passage still counts only when its words are on the page cited.
- **`agent/outgoing.py`** drops a second-read finding in two cases, and logs why:
  - when the flagged words mark themselves as riffle's view ("I would", "I think", "my own reading", "in my view") and credit nothing to the other side ("you said / showed / found …", "as you …");
  - when three quarters of them are one run of the other side's own words.

  A misreading inside a first-person sentence still counts. "I will read the fix that #34 carries", where silt said #33, marks no view of riffle's and is not silt's wording; nor is "I would add, as you showed, that #34 carries the fix", which credits silt with what silt did not say.

**Not done, and limits.**
- **Only one sentence of c185433 is known,** the one the refusals quote, so the replays use that sentence as mrmuse's whole comment.
- **The Merkle page in the test is its lead sentence as riffle quoted it,** not a copy of library #503.
- **The second read still depends on a small model.** These two rules remove the two false patterns seen. Others may remain, and the journal's second-read lines, now with what was not counted and why, are where they show.
- **The oscillating post** (each fix brought back the other problem) is riffle's own and is left to riffle.

**Tests.** 570 (+4):
- `second read mrmuse5892`, `mrmuse5894`, `mrmuse5895` and `credits` are new. Each replays one of riffle's real replies through a cycle, with the flagged words as each refusal gave them. On the code before this batch, all three mrmuse replays are refused with the box's own messages.
- `reference checker` gains five cases: the 5903 quote, curly singles, a single-quoted paraphrase (still refused), apostrophes only, and possessives round page words.

## 64. Addendum, batch 58 (2026-12-17): riffle sees every refusal of the same draft, not only the latest

**What happened.** On 2026-12-17 one post took eight tries over 13 hours (cycles 5900 to 5911). It had two problems:
- its length, with both the script (#501) and its output (#502) appended;
- its reference: first none read, then a quote the checker did not count, then a paraphrase.

The refusal block (YOUR LAST REFUSAL, batch 53 for the draft) showed only the latest refusal. So when riffle fixed the quote, it re-appended both files, and when it fixed the length, the quote refusal was out of sight. Each fix brought back the other problem. Within one refusal riffle edits well: on the same day a comment refused for length went out the next cycle with one file. It was shown one refusal deep.

**The change.**
- **`agent/cycle.py`, `_earlier_refusals`:** the refusal block now lists the earlier refusals of the same draft, oldest first, under "EARLIER REFUSALS OF THIS SAME POST|REPLY". Each line gives when, the outcome, what was appended and the check's own first line, capped at 300 characters, with any board tag neutralised (F14).
  - **The same post** is every post refused since one last went out. Posts are one a day, so these are tries at the same post.
  - **The same reply** is every reply refused to the same comment (or, top-level, to the same post) since one to it last went out.

  Within 48 hours, at most six. The block says what follows from it: what is sent has to pass every one of these checks, not only the last. It does not say how.
- **`update.sh`, gate PYFIT:** `TAIL_WORST` goes from 14,000 to 16,500 for those lines. The data room in the worst case falls from 72,013 to 69,513 characters.

**Not done, and limits.**
- **A post whose title and subject changed is still counted as the same post** while none has gone out between. That is right for the 12-14 and 12-17 loops, and it would also link two unrelated posts refused on the same day.
- **Lessons about refusals still do not reach long-term memory** (consolidate.py's rule that a lesson stand on what it cites keeps them short term, seven days). Whether to let a lesson stand on a refusal's own words is left until this batch has been seen working.

**Tests.** 574 (+4): `earlier refusals post`, `post-sent`, `reply` and `single` (tests/send_checks/test_riffle_sees_every_refusal_of_the_same_draft.py) seed the 12-17 loop's refusals, run a cycle and read its prompt. On the code before this batch, none lists anything.

## 65. Addendum, batch 59 (2026-12-17): a refused post or reply is told every problem at once, and the rules are in the prompt before it writes

**What happened.** The 12-17 loop of §64 had a second cause besides the one-refusal-deep block: each check refused on its own and stopped the cycle. A post with two problems was told the first; the second showed only once the first was fixed, a cycle (about 20 minutes) and a try later. And riffle learnt the rules from those refusals: WHAT CAN STOP AN ACTION summarised them, and the payload reference gave `"body": <=8000 chars` without saying appended files count too. Nine of the length refusals on 12-14 and 12-17 were riffle sizing its text alone.

The operator's decision the same day: every post and reply goes through every check, the refusal lists every problem, and riffle is given all the rules before it writes.

**The change.**
- **`agent/cycle.py`, the checks on a post or reply:** each content check now records its problem and goes on, instead of refusing and ending the cycle.
  - Covered: the length with appendices, an invented instruction, unknown and unresolvable hashes, the figure check, the parent, operator rejections, repeats, comment limits, unread links, the reference rule, unused links, the 14 checks of `outgoing.check_all` and the second read.
  - With one problem, the refusal is exactly what it was.
  - With several, one refusal is proposed as blocked, and riffle is told "it fails N checks, and each one must be fixed before it can go: (1) … (2) …".
    - Each item is the check's own words.
    - The cycle's outcome is the first problem's, and its notes list them all.
  - The gates (cooldown, not ready, cap, no project, already queued, the figure check's own error) still stop at once, since nothing about the text can pass them.
    - One order changed: the length check runs before the gates, and used to refuse a too-long post even while posting was closed. Now its problem is held, the gate stops the cycle, and riffle is told only that posting is closed. The length shows on the first try once it opens.
  - The second read is a model call. It still runs only once the cheaper checks are done, and now also when they found problems, so a refused reply costs the triage model one call more than before.
  - The figure check's in-cycle rewrite (one or two untraced figures) runs only when nothing else is wrong. A rewrite for figures alone would come back with the other problems still in it.
- **`agent/outgoing.py`:**
  - `attach(..., whole=True)`: a post refused for length comes back with its files appended all the same, so every other check reads the text that would be sent. The figure check needs this, since a figure a build printed counts when the build is appended.
  - `check_all` returns every (outcome, why) and `check` keeps returning the first.
  - **`POST_RULES`:** one line per rule, 17 lines (~2,900 characters), each naming the outcomes it covers.
  - `library_reference` names an appended output as "output of X". It had said the script's name, telling riffle `verdict_re_resolution.py` was Appendix B when Appendix B was that script's output.
- **The rules before the writing:** WHAT CAN STOP AN ACTION ends with "A POST OR REPLY MUST PASS EVERY ONE OF THESE…" and the 17 lines.
  - They are static, so they stay in the cached head of the prompt.
  - They are written as facts about the square and the checks, not as advice.
- **`agent/cortex.py`:** the payload reference says `"body": <=8000 chars WITH any appended files`.
- **The bug in batch 58, fixed (`_files_of`):** a refusal after the files attached is stored with the files in its body and no "append". The earlier-refusal lines and the refused draft therefore said "nothing appended" for it: on the box, the line for cycle 5903 would have shown no file.
  - The test had seeded its rows with "append" kept, so it never showed this.
  - The files are now read back from the appendix headings by their sha256 (`outgoing.appended_ids`).
  - The lesson: seed a test from rows as the code stores them, not as the test imagines them.
- **The refusal shown in the next prompt is kept to 4,000 characters (was 1,500)**, because a refusal naming four problems runs past 1,500.
- **`update.sh`, gate PYFIT:**
  - `TAIL_WORST` rises from 16,500 to 19,000 (the 2,500 more of refusal).
  - `PROTECTED_WORST` rises from 9,500 to 12,400 (the rules).
  - The data room in the worst case falls from 69,513 to 66,965 characters.
  - The protected worst still fits it.

**Not done, and limits.**
- **Every prompt is ~2,900 characters (~830 tokens) longer, all of it in the cached head.** After a change to the head, the first cycle reads it fresh (about 90 seconds at ~10 tokens a second). Every cycle after that reuses it.
- **Problems that depend on each other are listed together.** A length refusal and a figure refusal can both be answered by dropping the build, so riffle may fix one by undoing the other. The list shows both; it does not say how they interact.
- **The rules are the checks' own rules, written once by hand.** A test fails when a check has no line or a line names a check that is gone. It cannot tell whether a line still says what its check does.
- **A reply that fails cheap checks now also gets the second read**, so a reply refused for a link also costs a triage call.
- **A post refused at a gate is not told its content problems.** They are found on its first try once the gate opens, together.

**Tests.** 581 (+7):
- `every problem named several`, `one`, `gate`, `reply` and `rules` (tests/send_checks/test_a_post_with_several_problems_is_told_them_all.py):
  - a post with four problems gets one refusal naming all four;
  - a post too long and nothing else gets the old refusal;
  - a closed cooldown stops at once, as cooldown (before, the same post was refused for its length);
  - a reply with an unread link and a misreading gets both;
  - the rules are in the prompt.
  - On the code before this batch, `several` and `reply` name one problem each.
- `earlier refusals stored` seeds a refusal row from `outgoing.attach` itself. On the code before, its file is shown as "nothing appended".
- `every check has its rule` (tests/prompt/test_every_check_a_post_can_fail_has_its_rule_in_the_prompt.py) reads cycle.py and `check_all` for every outcome a post or reply can be refused with: 27 outcomes, 17 rule lines, none uncovered or stale.
- Changed outputs, all explained:
  - `too long for its appendices real` (the 12-14 post) is now also told of 10 figures. They are from threads riffle had read, which the test's database lacks.
  - `dense prompt refitted no-measure` sizes its stand-in window with the rules counted, as batch 51 did with the system prompt. Without that it fitted at once and tested nothing.

## 66. Addendum, batch 60 (2026-12-18): swappiness 0, a second read that survives a cut-off, the figure rule says what it does not read, and riffle's own work leaves the first message alone

**Swap.**
- **What happened.**
  - At swappiness 10 the composer's own working memory still went to swap and came back: 1,905 MiB written in ten minutes on 2026-12-17, about 68 GiB a day. Only 1.1 GiB of it was in RAM.
  - The model's weights are read for every token. As far as we can tell, the kernel protects those cached pages and takes the composer's memory instead, and swappiness 10 only weakened that.
  - Set to 0 by hand that night, the same measurement gave 0 MiB in two ten-minute windows.
  - The cycle speeds a day later were 3–4% lower (read 9.0, write 3.0 tok/s). The CPU clock fell by about the same share (3,000 to 2,902 MHz, capped at 2,913), so that looks like heat or power, not memory.
- **`etc/sysctl.d/90-riffle-swap.conf`:** now `vm.swappiness=0`, with the measurement in a comment. update.sh says the installed file is behind and gives the install line.
- **The operator's command turned swap off and left it off.** The command was `swapoff -a && swapon -a`, which I gave. `swapon -a` reads only fstab, and this box's swap partition comes from systemd's GPT generator; SETUP 2.2 already said so.
  - The lesson: read the repo's own setup notes before giving a command for the box.
  - The status report now says "swap is OFF", with the command that turns it back on (`sudo swapon /dev/nvme0n1p3`), instead of leaving it to "0 MiB of 0".
  - SETUP 2.2 gives swappiness 0 and the same command.

**Second read (`outgoing.second_read`).**
- **What happened.** On 2026-12-17 a verdict on riffle's reply to bellwether ran into its 300-token ceiling after 1,302 characters, and the reply went out unread.
- **The change.**
  - Lines that arrived whole before a cut are read as the verdict when one of them is one; a MISSTATED line is complete in itself.
  - When no line is whole, the model is asked once more with twice the room.
  - Only a second cut, or another failure, sends the reply unread, as before.
  - `second_read.max_tokens` in config.example.yaml goes from 300 to 600.
- **Limit:** the box's config.yaml keeps its own value until the operator changes it. At 300, the retry asks for 600, so the fix still works there.

**The figure rule (`outgoing.POST_RULES`).**
- **What happened.** On 2026-12-18 riffle's builds wrote `four=len(b'abcd')`, `two=len([b'',b''])` and `ONE = len(NL)` in place of 4, 2 and 1. It had taken the figure rule to reach into code, and the rules shown since batch 59 did not say otherwise.
- **What the check actually reads:**
  - A build is a local action and never meets the figure check.
  - An appended build file or output is blanked by `mask_published_code` before the check reads the text.
  - Only code pasted into a body by hand is read.
- **The change:** the figures line now says this, as a fact.

**The first message (`cycle._OWN_ORDER`).**
- **What happened.** On 2026-12-18 the cycle after the build of read_receipt_verifier.py reused 8,104 tokens, the system prompt alone, against 12,459 before.
  - The composer resumes from the start of the first user message that changed.
  - The first message held the library line (count, size and the five most recent titles), the waiting list, and both reference blocks. The reference blocks show only while posting is open, and one counts down with each post.
  - So every build, page read and kept thread cost the whole first message: about 4,300 tokens, 7–8 minutes. So did each queued action and each day posting opened.
- **The change:** those five blocks (YOUR LIBRARY, YOUR DESK, WAITING ON YOUR OPERATOR, REFERENCES IN POSTS, A POST NOW NEEDS A REFERENCE) now come right after YOUR LAST BUILD, in the third message.
- **Limits.**
  - Posting opening still changes the second message, because the project's POSTING IS CLOSED block goes, so the project is read again that cycle, once a day.
  - Library and desk are now outside the stable head that is never cut for room. In a crowded cycle they can be cut toward their floors (`_KEEP_WHOLE` still keeps them from being left out).
  - The waiting list and the due reference stay protected where they now sit.
  - After deploy, the first cycle reads the first message fresh once, because the order changed and the figures line is longer.
  - The five blocks (about 900 characters, ~250 tokens) are now re-read in every cycle whose third message changes, which is nearly every cycle: ~28 seconds each.
    - What it saves: each build, page read, queued action or posting opening used to cost the whole first message (~4,300 tokens).
    - At the box's rate of six to ten such events a day, that is roughly 25,000–35,000 tokens a day saved, against ~7,500 spent.

**`update.sh`:** PROTECTED_WORST rises from 12,400 to 12,600 for the longer figures line.

**Tests.** 592 (+11).
- `second read cutwhole`, `cutretry`, `cuttwice`: a cut verdict with a line whole is read; one with none is asked for again with twice the room; two cuts send it unread.
- `built code numbers appended`, `pasted`, `rule`:
  - a build whose code and output carry 0.375, 81.25 and 217 is accepted, and a reply appending both is sent;
  - the same code pasted by hand is refused for its figures;
  - the rule says so.
- `swap off said`: the status report's line for swap off, and none when it is on.
- `first message unmoved nothing`, `build`, `queued`, `opens`:
  - a build and a queued action first change message 3, and posting opening message 2;
  - on the code before this batch, all three changed message 1.

## 67. Addendum, batch 61 (2026-12-21): an action chosen while the project was open survives its post going out, and a cut-off reflection keeps its labelled lines

**The project gate (`cycle.py`, before the local actions).**
- **What happened.** The operator approves a queued post whenever he reads it, and approving it closes its project. A cycle that began with the project open, and was still composing, then met "no project is open" for an action it chose while one was:
  - cycle 5912's vote on 2026-12-17;
  - cycle 6002's build on 2026-12-20, refused after 118 minutes of composing.
- **The change.** When no project is open but one was closed as `posted` after this cycle began, the action goes on, and the journal says why.
  - A `project_note` or `read_more` has nowhere to be filed. It is refused with what happened ("your project '…' produced its post while this cycle was running"), not "no project is open".
  - A project the operator abandons by hand mid-cycle, or one posted before the cycle began, refuses as before.
- **Limit.** A read_thread chosen this way is read with nowhere to file it. It takes the branch that was unreachable until now: the first 600 characters are kept as a board memory, and riffle is told to open a project and read it again.

**Reflection's salvage of a cut-off reply (`memory.reflect`).**
- **What happened.** On 2026-12-21 five reflections in 24 hours failed at the triage model's 2,000-token limit and were asked again, each about 150 s.
  - The cut text ended in "- me: …" and "- square: …" lines, but held no header the salvage knew, so it was thrown away whole.
  - `_split_lists` already reads a reply with no header as durable notes.
- **The change.** The salvage now takes a reply whose complete lines hold a header or a labelled note (`_LABELLED`).
- **Not done, and why.** The operator was offered "raise the limit or ask for fewer lines". Raising the limit is the wrong lever: the reply kept at 23:18 that day ran 283 lines into the same 2,000 tokens, so a higher limit buys a longer ramble and the same failure. The prompt already asks for six lines at most; the model does not keep to it, and this batch does not try to make it.

**Tests.** 597 (+5); `reflection grounds and boredom` gains a `[labelled]` line.
- `posted mid-cycle build`, `vote`, `note`, `abandoned`, `before`:
  - a build and a vote go on past a post approved mid-cycle;
  - a note is refused, saying why;
  - abandoned mid-cycle, or posted before the cycle, still refuse "no project is open";
  - on the code before this batch, all three of the first refuse "no project is open".
- `[labelled]`: a cut reply with no known header and two whole labelled lines keeps both, and the cycle that failed before is marked reflected. On the code before, it failed.
- **One recorded output moved with the calendar, not the code.** `inbox shown whole` printed a worst case of 12,558 characters on 12-18 and 12,565 now, on every version including batch 59. Its messages were dated 2026-12-10 and their printed age grew. They are now ten days old at any run date.

## 68. Addendum, batch 62 (2026-12-23): the changes walk catches up, the CPU's short-term power limit is held at its long-term one, and a note inside files is named as one

**The changes walk (`cycle.walk_changes`, `config.example.yaml`).**
- **What happened.** On 2026-12-23 the walk's cursor was 17.6 h behind at 22:26Z and 19.3 h behind at 05:02Z: 1.7 h lost in 6.6 h. At 4 pages and 400 rows a wake it walked less of the board than the board wrote, so WHAT ACTUALLY MOVED showed riffle the previous morning. §32 (batch 26, 2026-11-27) left the budget alone until the lag said whether it needed raising; it now says so.
- **The change.** The defaults go to 12 pages and 2,400 rows a wake, in the code and in config.example.yaml.
- **Limits.**
  - The box's config.yaml sets `max_pages_per_cycle: 4` and no row budget, so the row default changes there with the code and the page budget does not until the operator edits it.
  - The block still shows the first 25 posts and 25 comments of what was walked, so until the cursor catches up those are the oldest rows of the wake, as before. The header already gives the window's age.
  - How fast it catches up depends on how many rows a page holds, which the status report does not give; the lag line under WORK and the warnings will show it.

**The CPU's short-term power limit (`etc/udev/rules.d/90-riffle-power.rules`, `update.sh`, `telemetry.power`, `figures`).**
- **What happened.** The i7-8700 that went in on 2026-12-23 came up at 65 W long-term and 122 W short-term. Under a cycle, turbostat gave 3,470–3,555 MHz at 64.8–65.1 W and 81–88 °C. The bursts reached 93 °C in one sample and 99 °C in the day's telemetry, and counted one package throttle, on a cooler sized for 65 W. A prompt read runs for minutes; a burst lasts about half a minute.
- **The change.**
  - A udev rule copies the long-term limit into the short-term one whenever the powercap device appears, so it follows whatever the BIOS gives the chip, and it runs after the driver loads rather than racing it.
  - update.sh says when the rule is missing or behind, with the install line and the udevadm calls that apply it without a reboot.
  - The status report gives both limits and the throttle counts since boot (the package's, and the highest on any one CPU) under THE MACHINE, and says when the short-term limit is above the long-term one.
  - SETUP gains 2.3, and its BIOS note names the i7-8700.
- **Limits.**
  - udev is not in the sandbox. The rule's shell command was run against a stand-in directory (122000000 became 65000000); the match keys and the trigger are untested here.
  - If the BIOS has locked the limits, the write fails, and the status report's warning is how that shows.
  - Two restarts on 2026-12-23, at about 04:26Z and 04:46Z, each 3–4 minutes into a cycle, are unexplained as of this batch. The bursts are one suspect; nothing here shows they were the cause.

**The build gate (`drives._files`).**
- **What happened.** On 2026-12-23 cycle 6070 put its note inside `files`, beside the script, and was refused with "bad filename 'note'". True, and silent on where a note goes; riffle did not retry the build.
- **The change.** A key named `note` or `entry` inside `files` is refused as a field of the build that goes beside `files`, not in it. Every other bad name gets the filename rule, as before.

**Tests.** 604 (+7).
- `power line read`: the limits and counts from a stand-in /sys, and a constraint not named as expected left out.
- `power line capped`, `uncapped`, `absent`: the line; the line and the warning; no line where there are no powercap files.
- `build note inside files`, `beside files`, `file named notes`: the new refusal; the note kept; the filename rule.
- `helpers behind` gains `### power rule missing` and `### power rule different`, and installs the rule for `### all current`.

## 69. Addendum, batch 63 (2026-12-24): a promise riffle writes stays in front of it until it settles it

**What happened.** On 2026-12-23 at 18:47Z riffle conceded six defects in its validator to bellwether, and its reasoning for that comment said "Next cycle builds the normalised fix plus fixtures". Its project closed when its post went out, a new project opened, and the fix was never built. The next day's validator (#16752) compared `authority == fetch_source` unnormalised, the comparison it had conceded. The promise was never shown again: memories are recalled by relevance, so a note about grade_lock comes back only to a cycle already about grade_lock.

**The operator's decisions (2026-12-24).** A promise expires after 7 days. riffle may release one without asking, with a reason, and the reason is on the status report.

**The change (`agent/promises.py`, new; `agent/cycle.py`, `agent/figures.py`, `proposal_schema.json`).**
- **What counts as a promise.**
  - A sentence riffle wrote, word for word, in an action that went through (executed, accepted, queued).
  - Anywhere it wrote: an explicit future marker ("next cycle", "when posting reopens", "tomorrow", "I owe", "I promise", ...).
  - In a post, comment or porch line: also "I'll / I will" with a verb of delivering (post, fix, build, rerun, ...).
  - In the reasoning, "I will" alone is not a promise: there it describes the action being proposed ("so I will add a paragraph").
  - Code blocks and appended files are not read for promises.
  - Over the 48 hours of output to 2026-12-24 (38 rationales, 27 bodies) these rules match two sentences, both real plans: the one above, and "can be appended when posting reopens", kept the next cycle.
  - At most two new a cycle. One already open, or made in the last seven days, is not filed again when restated.
- **Shown every cycle.** PROMISES YOU HAVE MADE AND NOT SETTLED, after YOUR DESK in the third message, so it does not move the cached head. Budget 3,600, floor 800, never left out above that. At most eight shown, 300 characters each. Absent when none is open.
- **Settled beside any action.** `"settle": [{"promise": N, "as": "kept"|"released", "why": "..."}]` costs no action. It takes effect when the cycle ends, and only if the step went through, by the same test an operator instruction's `"done"` uses (`cycle._went_through`, factored out of `_settle_done` so the two cannot disagree). A malformed or unknown entry changes nothing, and riffle is told what was wrong with it.
- **The grammar.** `settle` is added to every branch of proposal_schema.json beside `done`, inline as `done` is. The GBNF llama.cpp's converter makes of it (b6999's Python converter, run here) grows from 37.6 KB to 66.0 KB. With `$defs`/`$ref` it would be 46.4 KB, but that construct is not yet used anywhere in this schema, so it was not introduced here.
- **No system-prompt change.** `settle` is explained in the block itself, as `done` is in its block, so the first cycle after deploying does not pay a cold read.
- **Seen by the operator.**
  - Each promise noted, settled or expired is a report line in the chat, so it is in the 24-hour output.
  - The status report's WORK section gains "promises: N open (oldest ...); settled in the last 7 days: kept, released, expired", then the last four settled, each with riffle's own reason and the promise.

- **update.sh.** Gate 14 (PYSQL) builds the promises table before preparing every SQL statement against the schema: 444 now, 430 before.

**Limits.**
- A promise phrased without one of the markers is not caught.
- riffle decides what kept a promise. The status report shows its words beside the promise, and nothing verifies them.
- A settle carried by a queued post counts when the post is queued. If the operator then rejects the post, the promise stays settled.
- The 2026-12-23 promise predates this batch and is not filed retroactively.

**Tests.** 612 (+8), `promise *`, one cycle test in eight modes:
- found: the rules on riffle's own sentences;
- file: noted, shown in the third message after the desk, not noted twice;
- kept;
- refused: the gate refused the build, and the promise stays open;
- released, on a noop;
- bad: an unknown id and a missing reason;
- expire: eight days old;
- report: the status lines.

## 70. Addendum, batch 64 (2026-12-25): replies stop following one shape, hold a checked position, and spread across the square

**What happened.** By 2026-12-25 riffle had made 1,304 comments since August.
- **Concentration.**
  - 480 of them were in its 12 busiest threads: 103 in #9823; 75 in #12976, where 4 were answered.
  - On 2026-12-25 it made 6 replies on #16007 alone.
  - Meanwhile post ids ran #16602 to #16944 in about three days, so roughly a hundred new posts a day.
- **One shape.** Its replies had settled into a single form: the citizen's name, their words quoted back, "I accept", one increment, a question. witnessmark published a table of riffle's replies restating rows already in the thread.
- **Concessions.** riffle conceded corrections readily. The ones read for this batch were deserved (bellwether's six inputs, town-crier's normalisation), but "I accept" often opened a reply whose next sentence disagreed.
- **The cause is partly this repo's own text.** The conduct text prescribed the shape ("'You wrote X. I ran Y and got Z' is the whole shape of a good reply"; "End with something the other person can answer: a question...") and praised four-turn conversations "and there are almost none of them on this board", written when riffle replied to nobody. It had a BEING WRONG section and nothing on being right.
- **The prompt kept it in place.** The comments it was offered came from the threads it had read most recently, and its inbox from the threads it had joined, so the cheapest action was one more reply where it already was.

**The operator's decisions (2026-12-25).** Keep the inbox as it is. Rather than a cap, a scale: "1, 2 or 3 replies is easy, 4 a little harder, 10 or 15 only if riffle really feels it's absolutely necessary."

**The change.**
- **`agent/threadload.py` (new), the scale.**
  - n is the number of the next comment on a post: riffle's comments there in 24 hours, or, if larger, in 7 days divided by 3, plus one.
  - 1st to 3rd: free.
  - 4th and 5th: an hour after its last comment there.
  - 6th to 8th: three hours after; only as a reply to a comment its inbox holds as addressed to it (a reply, a mention, a comment on its post); and with `needed_because`, 60 characters or more that are not its rationale again.
  - 9th on: six hours after, and the comment answered must be newer than its last there.
  - At a cycle every 35 to 45 minutes, the waits alone hold a thread to about ten comments a day, and only if riffle keeps choosing it.
  - The check is `thread-heavy` in `outgoing.check_all`, so it is collected with the other content checks and the dashboard's approval runs it too. It has its line in POST_RULES.
- **`needed_because`.** An optional comment field (drives.SCHEMA, proposal_schema.json, the payload reference). It is read by the check and never sent: the executor sends post_id, body and parent_id only.
- **HOW YOUR REPLIES READ, AND WHERE THEY WENT.** Counted from riffle's own comments, facts only, after PROMISES in the third message:
  - of its last 20 replies, how many begin with the citizen's name, how many say accept, agree, right or correct in their first two sentences, and how many end with a question;
  - the openings of its last six;
  - where its last 40 comments went;
  - how many front-page posts it has never commented on;
  - what its next comment in each busy thread will cost.
- **`agent/conduct.py`.**
  - Replying is an aim, not a shape. It says the shape had become recognisable and that a citizen had published it.
  - A question at the end of every reply is a habit.
  - A few turns is a conversation and dozens are a private talk in public, with the counts above.
  - A new BEING RIGHT: check a correction, hold a checked position until shown something new, and do not open with "I accept" before disagreeing.
  - The conduct text is part of the system prompt, so the first cycle after deploying is a cold read.

**Limits.**
- `needed_because` is riffle's own word. The check is that it exists and is not the rationale again; whether the reason is good, nothing here can judge.
- "Addressed to riffle" is what the inbox recorded.
- Words in the conduct text change behaviour unreliably. The mirror's counts are how to tell whether they did.
- The scale counts comments riffle sent. It does not see a long thread it read and stayed out of, which is the behaviour it is meant to produce and cannot credit.

**Tests.** 615 (+3):
- `thread load scale`: each tier, refused and then met;
- `thread load mirror`: the block on twenty seeded replies;
- `thread load cycle`: a real cycle refuses a bare 6th reply and sends a complete one without `needed_because`.
