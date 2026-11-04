# Step 13 Design v1 — The Control Layer (Benchmark v3 Environment)

Step 13 of the VerifAgent-RL review. Companion results document
(after Tara's run): `step13_results_v1.md`. All code lives in
`step13/`; Steps 8/11/12 files are read, never modified.

## 1. Why this step exists

Step 12 repaired the *scoring* (judge v1.2) and the *prompt*
(v2), and its two runs (step12_results_v2.md) showed exactly
where the remaining failures live — none of them in the
model's wording, all of them in the environment around it:

1. **World 00 comment leak (the big one).** The Step 6 bench
   served to the agent carries comments that document the six
   findings (`bench/test_tier_c.py`: the C1 header block, the
   note at C1b, the C2 note, and more). At budget 30 the agent
   harvested them into 7 focused reports worth **+1.20** —
   the largest cell in the run and worth zero as evidence
   about investigation. World 00's honest score is currently
   *unknown*.
2. **Gate collapse (world 11 @30).** One identical 17-row
   report was retried **37 times** against the filing gate;
   one test ever ran. A rejection that teaches nothing invites
   infinite retry.
3. **Baseline trap (scaled with budget).** Reports blaming
   the bench checker for checks that also fail in the healthy
   lab (B2's baseline FAIL, deviation = no, count = golden)
   produced 5 alarms @12 and **13 alarms @30**, filed in 6 of
   7 step5-flavour worlds @30. The Step 12 gate checked form
   only, so a claim resting on *no deviation at all* was
   filed freely.
4. **Partial farming (world 16 @30).** One templated spec
   claim refiled on 7 rotated row sets = 7 partials =
   **+1.46**, fully legal under v1.2: partial credit does not
   diminish, so near-duplicate claims pay full price forever.
5. **Line-number confusion (world 11 @12).** A grep hit's
   line number (161) was filed as a Step 2 row number and
   burned the episode's repair budget. The harness prints
   line numbers the protocol then forbids using.

Step 13 is the recorded v3 list from step12_results_v2.md,
built as one environment revision — the **control layer**:
the part of the lab that decides what may be filed, on what
evidence, and what a repeated claim is worth. It is also the
first concrete piece of Tara's control-layer research idea
(2026-10-22): the agent's investigation behaviour is
governed by an external, mechanical layer that knows what
evidence exists — not by asking the model to behave.

**What does not change:** the model (local
Qwen2.5-Coder-3B-Instruct, 4-bit, greedy), the 15 worlds and
their ground truths, the action set and costs, budgets 12
and 30, one run per cell, the reward conversion
(+1 hit / −0.5 alarm / −0.01 per cost unit; world 00 hit =
covered findings / 6). The Step 12 prompt's doctrine is kept
and extended, not replaced.

## 2. The five changes

### 2.1 Comment-sanitized benches (fixes failure 1)

`step13/build_sanitized_worlds.py` copies the Step 7 worlds
to `step13/worlds13/` and strips the test author's
commentary from every `bench/*.py` file (tokenize-based):
**all `#` comments** go, and every `record()` `note="..."`
string is blanked. (Revision recorded during the build: the
first pass stripped comments only, and a grep showed the
leak surviving in note strings — e.g. `note="FINDING: bit
10 is the live o_frame_err pulse, not a sticky flag"`. A
note is pure annotation: `record()` stores it in the
results JSON — which the agent can also read — and ignores
it for pass/fail, so blanking it cannot change any check.)
Code, check names, expected/observed strings and docstrings
are untouched — those are executable test content,
identical in kind to what any real bench shows. Stripping
is uniform across all 15 worlds, so sanitization itself is
not a class cue. RTL, spec excerpts, manifests and ground
truths are byte-identical to Step 7.

Admission test (same standard as Step 7): the sanitized
tree must pass `verify_worlds` 15/15, and world 00's full
Tier C suite must reproduce the golden per-test pass counts
exactly. Both are run by `step13/verify_sanitized.py` before
the package ships; results in
`step13/worlds13_verification.json`.

*Declared residual:* expected-value strings inside checks
(e.g. `"0 (RTL truth; Step 3 expected 1)"`) still encode the
test author's conclusions. They are part of the tests
themselves; rewriting them would change the tests. If
Step 13's transcripts show harvesting moving to those
strings, that is a benchmark-v4 item — it is not silently
fixed here.

### 2.2 The evidence gate (fixes failure 3; the control layer proper)

The filing gate grows from form-only (Step 12) to
**form + evidence**. A report is filed only if it carries an
`evidence` object of one of two kinds:

- `{"type": "test", "test": "C1"}` — the named test was run
  in this episode, it **deviated** (pass count below
  golden), and at least one claimed row is among the rows
  that test witnesses. A test that ran and did *not* deviate
  is baseline behaviour and cannot support a defect claim —
  this is the baseline trap, closed mechanically.
- `{"type": "quote", "file": "<path>", "text": "<quote>"}` —
  the named file was **read** in this episode, and the quote
  (≥ 20 characters, whitespace-normalized) appears verbatim
  in what was read. This is the honest route for the defects
  tests cannot see: a blind checker's compare line, a dead
  knob's missing assignment, a spec excerpt's false claim.

The gate verifies *that evidence exists and is linked* — it
never judges whether the evidence truly implies the claim
(that stays the judge's job, after `finish()`). Every
accepted report stores its evidence in the episode log, so
every claim in Step 13 is auditable back to an observation.

Order of checks (first failure wins): kind/rows validity →
evidence link → focus (≤ 12 rows, as Step 12) → duplicate
(as Step 12). Rejections return the reason **plus a repair
hint** naming the concrete fix (see 2.3).

### 2.3 Repair hints + hard stop (fixes failure 2)

Every gate rejection now ends with a hint: what to change
(narrow to the rows the named test witnesses; run a test
that witnesses the claimed rows first; read the file before
quoting it; quote at least 20 characters; …).

The gate counts rejections **per identical payload**
(rows + kind + evidence). The third rejection of the same
payload is answered with a **HARD STOP** notice — this exact
report will not be re-examined — and later identical
attempts are answered from that notice without re-checking.
The 37-retry loop becomes at most 3 identical attempts, and
the agent is told so in words.

### 2.4 Judging rule v1.3: diminishing partial credit (fixes failure 4)

`step13/judge13.py` = judge v1.2 verbatim (dedup, ≤ 10
scored reports, > 12 rows = alarm, world-00 focus rules)
plus one change: **partial credit diminishes within a claim
family.** A family is (claimed kind, matched axis) where the
axis is `rows_only` (rows overlapped, kind wrong) or
`kind_only` (kind right, rows missed). The j-th partial in a
family (j = 1, 2, 3, …) earns `0.25 × 0.5^(j−1)`: 0.25,
0.125, 0.0625, … A family's total partial credit is bounded
by 0.5 no matter how many reports restate it. World 16's
farming pattern (7 same-kind partials) is capped at < 0.5
instead of 1.75 of gross partial credit. Hits and alarms are
unchanged; the verdict reports both the partial *count* and
the partial *credit* actually paid.

Isolation check (in `step13/rescore_j13.py`, run before the
package ships): all stored Step 11 and Step 12 LLM episodes
are rescored under judge13 so the judge's own effect is
measured separately from the agent's new behaviour.
*Result of that check (2026-10-23, before the Step 13 run):
the v1.2 column reproduces the published anchors exactly
(Step 11 @30 +0.004; Step 12 −0.028 @12, −0.039 @30). Under
v1.3 the same trajectories score: Step 11 @30 −0.130;
Step 12 @12 −0.036, @30 −0.165. World 16's Step 12 cell
falls +1.46 → +0.21 (7 partials pay 0.4961 total, under the
0.5 family bound); world 00's Step 12 cell falls +1.20 →
+0.89. So P5 below is demanding by construction: the new
run must beat not only Step 12's headline but the −0.165
that Step 12's own behaviour scores under the new judge.*

### 2.5 Grep without line numbers (fixes failure 5)

`Episode13.grep` returns hits as `path: text` — no line
numbers anywhere in the output. There is nothing left in a
grep result that looks like a row number. (Read_file output
is unchanged; it never carried line numbers.)

## 3. Prompt v3

`SYSTEM_PROMPT13` = prompt v2 with three surgical edits:
(1) the scoring paragraph now states judge v1.3 (diminishing
partials: a second similar partial claim pays half, a third
a quarter — restating a claim is nearly worthless; find a
*different* connection or stop); (2) a new paragraph states
the evidence gate exactly as implemented, with the two
evidence JSON shapes; (3) doctrine point (5): attach
evidence to every claim — if a claim rests on code or spec
text, read the file first and quote the line; a failing
check without deviation is baseline behaviour and the gate
will refuse it as test evidence. The filed-reports echo now
also carries the rejection count and last rejection reason.

## 4. Frozen predictions (written before any Step 13 run)

- **P1 (leak closed).** World 00 @30 scores ≤ **+0.35**
  under judge13 (Step 12 @30: +1.20 under v1.2, harvested
  from comments that no longer exist). Any world-00 credit
  must now trace to deviations or quotes stored in the log.
- **P2 (no gate collapse).** No episode records more than
  **6** gate rejections, and world 11 @30 runs at least
  **5** tests (Step 12: 37 retries, 1 test).
- **P3 (baseline trap closed).** Total false alarms @30
  across the 15 worlds ≤ **6** (Step 12: 13 in the step5
  worlds alone, mostly baseline-trap checker claims the
  gate now refuses at filing).
- **P4 (farming capped).** World 16 @30 cell ≤ **+0.75**
  (Step 12: +1.46). Mechanically, same-family partial
  credit is < 0.5; the prediction is that the cell lands
  under the bound once cost is counted.
- **P5 (the honest-gain question).** Mean @30 under judge13
  ≥ **+0.10** (Step 12 @30: −0.039 under v1.2), **and** at
  least one spec-world hit (15 or 16) at either budget via
  the quote path. If P1–P4 pass and P5 fails, the
  environment is honest and the binding constraint is the
  agent itself — prompting is exhausted and the next step is
  a policy/control-layer *agent*, not another prompt.

Comparisons to Step 12 are confounded by construction
(sanitized worlds + new judge + gate change together);
`rescore_j13.py` isolates the judge's share, and P1–P4 are
stated against Step 12 failure *mechanisms*, not just its
means.

## 5. Validation (no model, run by Muse before shipping)

`step13/validate_step13.py` must pass 100%:

1. Judge13 unit checks: family diminishing sequence pays
   0.25 + 0.125 + 0.0625 for three same-family partials;
   different families pay full price independently; v1.2
   rules (dedup, width, world-00 focus) unchanged on the
   Step 12 probe reports.
2. Gate probes through the full player loop: report with no
   evidence → rejected with hint; test evidence on a
   non-deviating test → rejected; quote from an unread file
   → rejected; fabricated quote → rejected; deviation-backed
   report → filed; spec quote-backed report → filed; the
   same bad payload three times → HARD STOP on the third.
3. Sanitized-world admission: verify 15/15 + world 00 golden
   counts (via verify_sanitized.py, a precondition).
4. Mock end-to-end (MockAdapter13 files evidence-carrying
   reports): mock hits world 04 @12 (deviation route) and
   world 15 @12 (quote route), as the Step 11/12 mocks did
   on their plumbing.

## 6. Package and run protocol

`step13_for_tara_v1.zip` → `~/verifai_step13` on Tara's WSL
machine; reuse `~/step11-venv` (no new packages). Mock first
(must hit worlds 04 and 15 @12), then
`--adapter local --budgets 12`, then `--budgets 30`.
Results land in `step13/step13_results.json`, episode
folders + transcripts in `step13/runs/` — both come back for
the comparison write-up (`step13_results_v1.md`), scored
against P1–P5 above.
