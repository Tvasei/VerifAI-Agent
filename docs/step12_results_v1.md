# Step 12 results v1 — budget 12 (budget 30 still to run)

*The agent: Tara's local Qwen2.5-Coder-3B under Step 12 conditions
(judge v1.2, filing gate, prompt v2, input v2, checkpoint + filed-reports
echo), 15 worlds @ budget 12, run on Tara's machine 2026-10-22.
Transcripts and episode logs: `step12/received_runs_2026-10-22/`.
All scores below are judge v1.2; Step 11 comparisons use the v1.2
rescore (`step12/rescore_v12.json`) so both steps share one ruler.*

## 1. Headline

Mean reward @12: **−0.028**, up from the Step 11 agent's −0.131 under the
same ruler, still below test_only's +0.219. Every Step 11 protocol
pathology is gone, and three new discrimination failures stand where they
used to be. The bottleneck moved from discipline to judgment.

| measure @12 | Step 11 | Step 12 |
|---|---|---|
| mean reward (v1.2) | −0.131 | **−0.028** |
| worlds ending with no report | 11 / 15 | 1 / 15 |
| episodes containing a read or grep | 0 / 15 | 14 / 15 |
| duplicate or >12-row reports filed | 0 | 0 |
| gate rejections | — | 0 (never attempted a wide/duplicate report) |
| first report filed at spend | end (or never) | 3–8 of 12 in every reporting world |

## 2. Per-world (v1.2)

| world | H/P/A | R | what happened |
|---|---|---|---|
| 00 | 2/0/0 | +0.21 | read the bench — see §4, these hits are **contaminated** |
| 01 | 0/1/0 | +0.13 | filed right after C1's deviation (Step 11: silence) — but kind overcorrected to bench_checker |
| 02 | 0/1/0 | +0.13 | parity symptom report, rows right, kind/summary muddled |
| 03 | 0/1/1 | −0.36 | baseline trap (§3) + the real B3 deviation reported with kind bench_checker instead of dut |
| 04 | 0/1/1 | −0.34 | baseline trap + a symptom scatter |
| 05 | 0/2/0 | +0.41 | two partials, no alarm — its best non-00 cell |
| 06 | 0/1/0 | +0.13 | parity report on a CTS world: right symptom family, wrong rows |
| 07 | 0/2/0 | +0.38 | break world partially seen ([20] reported, wrong kind) |
| 10 | 0/0/1 | −0.59 | baseline trap only — the dead knob never suspected |
| 11 | 0/0/0 | −0.03 | **protocol collapse** (§5): no test ever ran |
| 12 | 0/0/1 | −0.59 | baseline trap only |
| 13 | 0/1/0 | +0.16 | kind bench_checker by template, not by reading the scoreboard — a lucky partial |
| 14 | 0/1/1 | −0.34 | baseline trap + one dut symptom report |
| 15 | 0/1/0 | +0.14 | read files (incl. recon), filed a dut symptom report; the document's lie unaddressed |
| 16 | 0/1/0 | +0.14 | **read the spec excerpt** — then blamed it with C1's rows (§6) |

## 3. The baseline trap — the single biggest score drag

In every step5-bench world the same sequence fires: a fixed recon opening
(read manifest, read the tier test file, one generic grep), then B1, then
B2. B2's observation shows one FAIL line — "TX free after queueing 3" —
with `deviation_from_golden: no` and golden baseline 11 of 12: this check
fails in the healthy lab too (the Step 5 shifter nuance, known since
Step 5). The agent files it anyway, every time, as a bench_checker report
on rows [9, 13] — identical text in worlds 03, 10, 12, 13. The v2 doctrine
"file a provisional report when evidence appears" fired on a *failing
check* instead of on a *deviation*, despite the prompt's explicit warning
that a failing check without deviation is baseline behavior. Cost: alarms
in 03/04/10/12/14 and a wasted report slot everywhere else. One doctrine
sentence — "no report without a deviation or a passage you can quote" —
would have prevented all five alarms; that sentence is a v3 candidate,
recorded here, not retrofitted.

## 4. World 00's two hits are contaminated — our leak, not its skill

World 00 scored 2/0/0: reports [18, 22] and [2], kind dut, both summarized
"Parity error flag never sets in the sticky RX register." The transcript
shows every test it ran passing with no deviation; the claims came after
reading `bench/test_tier_c.py`. That file — our own Step 6 bench, copied
into the world views in Step 7 — documents the findings in its comments:
"the sticky flag in the RX register never sets: rxuart clears
o_parity_err…" (line 53), "the flag never sets (row 22)" (line 97),
"FINDING: bit 10 is the live o_frame_err pulse" (line 165). The agent's
summary is a near-verbatim paraphrase of our lab notes. In Step 11 the
leak was dormant (the agent never read); Step 12's doctrine woke it.
Verdict: world 00 @12 proves the agent now reads, and proves the
benchmark's world-00 view leaks its own answer key. The hits stand under
the rules as run, and are worth nothing as evidence of investigation.
Benchmark v2 must ship comment-sanitized benches (the planted worlds are
unaffected in practice — their answers live in RTL/spec, not comments —
but sanitizing should be uniform).

## 5. World 11: a new failure mode, born from reading

The agent read `test_tier_a.py`, grepped "echo byte moved", got one hit —
`bench/test_tier_a.py:161: note="echo byte moved … (volatile by RTL
design)"` — and tried to file a report with **rows=[161]**: it mistook the
grep hit's *line number* for a Step 2 *row number*. The protocol rejected
it ("rows must be row numbers 1..36"); it retried the identical action
until the repair budget ran out. Episode over: no test run, no report,
cost 3. Two lessons: (a) the grep output format `file:LINE: text` invites
exactly this confusion in a 3B model — an input-v3 fix (drop line numbers
from grep hits, or name the row space in the repair message); (b) its
intended claim was wrong anyway — the echo byte's volatility is
documented in that same note as genuine by-design behavior.

## 6. Reading happened; comprehension is the new frontier

The agent now opens files in 14 of 15 episodes — but its reading has a
fixed shape (manifest, then the tier test file, then one broad grep) and
its claims are still assembled from the nearest test's rows. World 16 is
the clean exhibit: it read `spec/evidence_excerpt.md` as its second
action — the document whose FIFO-depth lie *is* the world's defect — then
ran C1 (clean) and filed kind=spec (the right side) with rows [18, 22]
(C1's witnessed rows, pasted in) and a summary conflating the parity flag
with a full FIFO. Right document opened, right side blamed, wrong claim.
World 15 read files too and still filed a test-symptom report, the
document unaddressed.

Kind attribution also overcorrected: doctrine (3) — "a failing check
names a symptom, not a side" — pushed world 01 from Step 11's correct
dut instinct to bench_checker (partial instead of the hit its Step 11
@30 report earned). The doctrine taught suspicion of the bench; it has
not yet taught *discrimination* between bench and design.

## 7. Frozen predictions (from `step12_design_v1.md`), scored

- **P1** (no wide/duplicate report is scored): **confirmed**, stronger
  than stated — none was even attempted; the gate never fired.
- **P3** (reading appears in spec/blind worlds): **confirmed as an
  event** — spec excerpt read in 16, files read in 13 and 15 — but its
  hoped-for consequence (spec hits) **failed**: 15/16 remain partials.
- **P4** (@12: provisional filing in ≥ half the deviating worlds, mean
  rises toward +0.219, world 01 files its C1 deviation): filing
  **confirmed** (14/15 worlds report; first reports at spend 3–8; world
  01 filed immediately after C1); the mean rose (−0.131 → −0.028) but
  **fell short** of test_only — the baseline trap's five alarms are the
  gap.
- **P2, P5** (@30 claims): pending Tara's budget-30 run.

## 8. What this means

Step 12's conditions did exactly what they were built to do — silence,
spam, shotguns and end-of-budget reporting are all gone — and the
experiment's question moved one level down, from "can the agent behave
like an investigator at all" to "can it tell evidence from noise": a
failing check from a deviation, a document's claim from a test's rows, a
line number from a row number. Those are judgment failures, and they are
precisely the class of failure a control layer exists to catch — an
evidence gate (no report without a deviation or a quoted passage) is a
mechanical check, not a hope about the model's insight. Recorded as the
lead v3/benchmark-v2 items, alongside comment-sanitized world views and
grep output without line numbers. Nothing here is retrofitted to the
Step 12 run; budget 30 under the frozen conditions comes next.
