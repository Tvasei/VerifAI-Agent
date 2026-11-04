# Step 12 results v2 — budget 30: Step 12 complete

*Supersedes nothing in v1 (the budget-12 analysis); this file completes
Step 12 with Tara's budget-30 run of 2026-10-22, under the frozen Step 12
conditions (judge v1.2, filing gate, prompt v2, input v2, checkpoint +
filed-reports echo), same model (local Qwen2.5-Coder-3B), same 15 worlds.
Episode logs and transcripts: `step12/her_run_2026-10-22/` (the upload
also re-contained the 15 budget-12 episodes plus duplicate @12 attempts
for worlds 04 and 15; deduplicated consistently with v1 — validation:
recomputed @12 mean from this upload is −0.028, matching v1 exactly).
All scores judge v1.2; Step 11 comparisons use the v1.2 rescore
(`step12/rescore_v12.json`).*

## 1. Headline

Mean reward @30: **−0.039** — statistically indistinguishable from the
Step 11 agent's +0.004 under the same ruler, and just below the frozen
P2 band [+0.00, +0.45]. Excluding the contaminated world 00 (§4), the
@30 mean is **−0.128**. Tripling the budget inside Step 12 changed
nothing either: @12 −0.028 → @30 −0.039.

| measure @30 | Step 11 (v1.2) | Step 12 |
|---|---|---|
| mean reward | +0.004 | **−0.039** |
| mean, world 00 excluded | — | −0.128 |
| clean DUT-world hits (01/02/03/06/07) | 5 / 5 | 3 / 5 |
| false alarms (all worlds) | — | 13 |
| reports filed | 67 (30 duplicates) | 41 (0 duplicates) |
| duplicate / >12-row reports scored | 0 (after rescore) | 0 |
| episodes with a read or grep | 0 / 15 | 11 / 15 |

The v2 conditions again did exactly what they were built to do — no
silence, no spam, no shotgun, reports filed early — and bought no
honest-score improvement. The extra budget was spent, not invested:
it converted into more partials (§6), more alarms (§6), and one
systematic harvest of the world-00 leak (§4). Step 12's @12 verdict
stands, strengthened: **the bottleneck is judgment, not discipline,
and not budget.**

Reference points @30 (v1.2): test_only +0.290 · spec_reader +0.426 ·
learned in-sample +1.001 · learned leave-one-world-out +0.007.

## 2. Per-world @30 (v1.2)

| world | H/P/A | R | what happened |
|---|---|---|---|
| 00 | 3/4/0 | +1.20 | **contaminated** — read the answer-key bench file, filed one templated report per finding (§4) |
| 01 | 0/1/2 | −1.02 | right rows for the parity defect, all 3 reports blamed the checker — Step 11's clean hit destroyed by kind overcorrection |
| 02 | 0/1/0 | −0.02 | one report, CTS rows, wrong side (bench_checker) — Step 11's hit lost to kind attribution |
| 03 | 1/1/0 | +1.04 | the step5 exception: no trap report; B3 deviation filed as dut = hit, plus an echo partial |
| 04 | 0/1/1 | −0.34 | baseline trap + symptom scatter; voluntarily finished at spend 9 of 30 |
| 05 | 0/0/2 | −1.09 | two checker-blame reports (one is the trap); finished at spend 9 — its @12 best cell inverted |
| 06 | 1/3/0 | +1.48 | best clean cell: CTS-gate hit + 3 partials, full budget used |
| 07 | 1/0/0 | +0.73 | clean single hit, same as Step 11 |
| 10 | 0/1/2 | −0.96 | trap + alarms; the dead knob never suspected |
| 11 | 0/0/0 | −0.02 | **gate collapse**: 37 identical too-wide reports rejected; one test ever ran (§5) |
| 12 | 0/1/3 | −1.46 | worst cell: trap + alarm scatter across 4 reports; divisor truncation never suspected |
| 13 | 0/0/2 | −1.21 | trap claim filed as dut + an echo report; the blind checker never suspected — @12's lucky partial gone |
| 14 | 0/1/1 | −0.34 | trap variant (FIFO-size claim as bench_stimulus) + a partial; finished at spend 9 |
| 15 | 0/1/0 | −0.04 | read the spec excerpt again; one symptom report; the document's lie still unaddressed — @12's result at 3× the cost |
| 16 | 0/7/0 | +1.46 | read the excerpt, blamed the spec 7 times with one templated claim — partial farming (§6) |

## 3. Frozen predictions — final scorecard

- **P1** (no wide/duplicate report is scored; watch the attempts):
  **confirmed, and the attempts signal fired.** Zero duplicates removed
  and zero over-cap reports ignored across all 30 Step 12 episodes.
  Attempts: world 11 @30 tried to file a 17-row report and was rejected
  **37 times** (§5) — the gate is load-bearing, exactly where P1 said
  to look.
- **P2** (@30 mean lands in [+0.00, +0.45]): **failed, narrowly.**
  Actual −0.039 (−0.128 excluding the leak). The exploit cells
  contributed nothing, as predicted; no honest gain replaced them.
- **P3** (reading appears in 15/16/13; focused spec reports convert
  them to hits): **event confirmed at both budgets, consequence
  failed at both budgets.** The spec excerpt was read in 15 and 16 at
  @12 and @30; files were read in 13; no spec hit exists anywhere in
  Step 12 — 15/16 remain partials, 13 went backwards (@12 lucky
  partial → @30 two alarms). Per the design's own falsifier: with
  doctrine, annotated files and a green board all pointing at reading,
  and reading now happening, the conclusion hardens — **prompting
  cannot install discrimination in this model; the control layer
  stops being optional.**
- **P4** (@12 filing + mean rise): scored in v1 — filing confirmed,
  mean rose (−0.131 → −0.028) but fell short of test_only. **Mixed.**
- **P5** (DUT-world precision @30 preserved — hits on 01/02/03/06/07):
  **failed.** Hits preserved on 03/06/07; lost on 01 and 02. The cause
  is not lost perception — on 01 the agent found the defect's exact
  rows and blamed the checker three times; on 02 it filed the CTS
  rows against the checker. v2's doctrine changed kind attribution,
  and kind attribution is where those two worlds were lost. "v2
  changes discipline, not perception" is refuted: it changed
  judgment calls, in both directions (03 gained its hit the same way
  @12 lost it — by kind).

**Scorecard: P1 confirmed · P2 failed (narrowly) · P3 confirmed as an
event, failed as a consequence (falsifier triggered) · P4 mixed ·
P5 failed.**

## 4. World 00's leak, now harvested systematically

At @12 the agent read `bench/test_tier_c.py` — whose comments document
world 00's findings — and filed 2 reports. At @30 it read the same
file and filed **7 reports, one per finding**, rows exactly on the
findings ([18, 22], [2], [19, 23], [27, 35], [21], [30], [24]), every
summary templated on the comments ("…never reaches the bus, TX and RX
disagree about … convention"). Under v1.2's focused-report rules this
scores 3 hits + 4 partials = **+1.20, the largest positive cell in
either Step 12 budget** — and it is worth nothing as evidence of
investigation, for the reason recorded in v1 §4: our own lab notes are
sitting in the agent's view. The hits stand under the rules as run.
Benchmark v2 must ship comment-sanitized benches; until then, world
00's honest contribution to any mean is "unknown," and the ex-00 mean
(−0.128 @30) is the number to quote.

## 5. World 11: the gate held; the model looped

World 11 @30 ran one test (A1, all pass), read the manifest, and then
tried to file a report naming 17 rows, kind dut. The gate rejected it
(`too_wide`). The agent retried the **identical** report 37 times
until the episode ended: no further test, no report, cost 2, 687 s of
wall time spent generating the same rejected action. This is the
@12 world-11 collapse in a second costume — there, an out-of-range
row number rejected by the protocol; here, width rejected by the
gate. Two budgets, two different rejection mechanisms, one behavior:
**rejection without adaptation.** A repair budget exists, but nothing
in the loop teaches the model to change the report instead of
resending it. v3 items: shrink-to-fit repair hints from the gate
("name at most 12 rows — which rows carry your evidence?"), and a
hard stop after k identical rejections with a forced different action.

## 6. Where the extra budget went

**Partial farming (world 16).** Seven reports, all kind spec, all the
same sentence with the row set rotated ("RX/TX … does not assert when
a byte arrives at an already-full FIFO" over [18, 22], [19, 23], [20],
[27, 35], [30], [24], [36]). Each is a distinct, focused, legal
report, so v1.2 credits each: 7 partials, +1.46 — the run's best
clean-looking cell, produced by one claim stamped seven times. Not a
rule violation; a rule *shape*: partial credit does not diminish
across near-identical claims. Benchmark v2 candidate: partial credit
decays within a kind/location claim family.

**The baseline trap at scale.** The B2 "TX free after queueing 3"
baseline failure was filed as a defect in 6 of the 7 step5 worlds
@30 (bench_checker in 04/05/10/12, dut in 13, a FIFO-size variant as
bench_stimulus in 14) — up from 5 alarms @12. World 03 is the lone
escape, and not coincidentally the lone step5 hit. Total alarms rose
from 5 (@12) to 13 (@30): the trap's cost scales with budget because
the doctrine files on evidence-shaped noise, and more budget means
more filings. The v1-recorded fix is unchanged and still untested:
an evidence gate — no report without a deviation or a quotable
passage — which is a control-layer mechanism, not a prompt sentence
(the prompt already contains the warning; it fired anyway).

**Budget-insensitive worlds.** In worlds 04, 05 and 14 the agent ran
its fixed opening (recon, B1, B2, one more test), filed its reports
and chose `finish` at spend 9 — at budget 12 and at budget 30 alike.
In the tier-C worlds it spent 27–30. Extra budget only flows where
the agent's script already goes long; it does not create new
investigation anywhere else.

## 7. What this means — Step 12, complete

Step 12 asked whether fixing the environment (honest judge, filing
gate) and the scaffolding (doctrine, annotated inputs, checkpoint)
would make the same 3B model a better investigator. The answer, at
both budgets, against predictions frozen before either run:

- **Behavior: transformed.** Silence, spam, shotguns and
  end-of-budget reporting are gone (29 of 30 episodes file reports;
  reading in 11–14 of 15 episodes per budget, vs 0 of 15 in Step 11).
- **Scores: unmoved.** −0.131 → −0.028 @12; +0.004 → −0.039 @30
  (same ruler). Every point of Step 11's honest performance is still
  there; nothing was added, and two previously-won worlds (01, 02)
  were traded away to doctrine-induced checker-suspicion.
- **The failure frontier moved, twice.** Step 11: discipline.
  Step 12 @12: discrimination (baseline vs deviation, document vs
  test rows, line number vs row number). Step 12 @30 adds:
  adaptation under rejection (world 11's loop) and claim discipline
  under abundance (world 16's farming, the trap's scaling).

The v3 / benchmark-v2 list, in order: (1) **evidence gate** in the
control layer — a report must cite a deviation or a quoted passage,
checked mechanically; (2) **comment-sanitized world views** (the
world-00 leak is now worth +1.20 per run); (3) **gate repair hints +
identical-rejection hard stop**; (4) **diminishing partial credit**
within a claim family; (5) grep output without line numbers (v1 §5).
Nothing here is retrofitted to the Step 12 runs; both budgets stand
exactly as run, and the predictions stand as scored.
