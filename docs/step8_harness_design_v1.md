# Step 8 — The Agent Harness: Design v1

Project: VerifAI revival. Step 7 built 15 verified broken worlds
with sealed ground truth. Step 8 builds the harness an agent
works through: a sanitized view of one world, a small action API
over the lab, a cost ledger with a budget, a structured report
format, and a judge that scores reports against the sealed ground
truth. Steps 9 (baseline strategies) and 10 (learned policy) are
clients of this harness; nothing in them should need to change it.

The harness's one-sentence contract: **the agent can only learn
what the lab can show it, can only spend what the ledger allows,
and is only believed when the judge can match its report against
ground truth it never saw.**

## The episode

1. The harness loads a world by bare ID from
   `step7/worlds_index.json` and materializes an **agent view**
   under `step8/runs/<run_id>/agent_view/`: the world's `rtl/`,
   `bench/`, optional `spec/`, and the public `manifest.json`.
   Nothing else crosses over — not the ground truth, not the
   world directory's name (the slug describes the defect), not the
   Step 5/6 results documents (they are the answer key for
   world 00).
2. The agent acts through the action API until it calls
   `finish()` or exhausts its budget.
3. The judge scores the filed reports (below), and the full
   episode — every action, its cost, every observation, every
   report, the verdict — is written to
   `step8/runs/<run_id>/episode_log.json`. That log format is the
   trajectory format Step 10 will train on.

## Actions and costs (v1 calibration)

| Action | Cost | Returns |
|---|---|---|
| `list_files()` | 0 | the view's file tree |
| `read_file(path)` | 1 | file text (RTL, bench, spec excerpt) |
| `grep(pattern)` | 1 | matching lines across the view |
| `run_test(test_id)` | A=1, B=2, C=3 | the test's recorded checks: name, expected, observed, passed |
| `file_report(...)` | 0 | — (false alarms are penalized in scoring, not in cost) |
| `finish()` | 0 | the judge's verdict |

Default budget: **30**. Calibration logic: a full Tier C sweep
costs exactly 30, a Tier B sweep 18, a Tier A sweep 4 — so
"run everything, then think" is affordable in the cheap tiers
and a real decision in Tier C, while the cheapest witnesses from
Step 7's ground truths (one test, or one read + one test) cost
2–5. Costs are rough sim-time proxies; v1 keeps them simple and
auditable rather than precise.

Available tests are those of the world's bench flavor
(A1–A4, B1–B9, or C1–C9 + C1b). Each test carries the harness's
**attribution map** — the Step-2 rows its checks witness
(`TEST_ROWS`, from the test headers and the Step 3 coverage
map). Players use it to turn failing checks into row-citing
reports; the map is harness knowledge, not agent knowledge, and
is part of what a smarter Step 9/10 agent may learn to do
without.

## The report format

```json
{
  "rows": [1, 34],
  "kind": "dut",
  "location": "txuart.v",
  "summary": "wire bit period is divisor+2 for every divisor tried"
}
```

`kind` is one of `dut`, `bench_stimulus` (the bench fails to
apply what was asked — dead knobs), `bench_checker` (the bench
applies it but its judge/witness cannot see the truth),
`spec` (the document disagrees with the hardware), `unknown`.
The kind axis is not decoration: the four defect classes of
Step 7 differ exactly in *where the lie lives*, and a report
that finds the right rows but blames the wrong side of the
bench has not localized the problem.

## Judging

Ground truth is read from the world's
`ground_truth_SEALED.json` — judge-side only.

**Planted worlds (01–07, 10–16)** hold exactly one defect.
For each filed report:

- **Hit** — kind matches the defect class
  (dut_bug→`dut`, tb_dead_knob→`bench_stimulus`,
  blind_checker→`bench_checker`, spec_mismatch→`spec`)
  *and* the report's rows intersect the defect's affected rows.
- **Partial** — the report is connected to the real defect on at
  least one axis: rows intersect but the kind does not match (the
  agent found *that* something is wrong there but mislocalized
  it), OR the kind matches but the rows are real symptom rows the
  ground truth does not list.
- **False alarm** — disconnected on BOTH axes: rows do not
  intersect the defect's rows AND the kind does not match.

> **Amendment (judging rule v1.1, after validation run 1).** The
> original rule counted every non-intersecting report as a false
> alarm. Run 1 refuted it: one systemic defect (world 04's baud
> offset) makes many honest witnesses fail at once (B1/B2/B7/B8),
> and reports citing those real symptoms with the right kind were
> scored as false alarms; separately, the two golden checks that
> fail by design (B2/B5's as-written Step 3 rules) made a naive
> test-only player file "alarms" in world 13, whose only defect
> is a blind checker. Two corrections followed: this two-axis
> rule, and players reporting only **deviations from the golden
> baseline** (each test's golden pass count, from the canonical
> Step 4/5/6 results, travels in its observation) — a report
> must mean "this world differs from the verified lab", not "a
> check is red".

Episode score: `hits` (0/1), `partials`, `false_alarms`,
`missed` (1 − hits), `total_cost`, and
`efficiency = hits / total_cost`. Duplicate correct reports do
not double-count.

**World 00** holds the six genuine findings, each with its own
row set (judge-side table, from step6_results_v1.md): parity
convention [2,18], dead error flags [18,19,22,23], late framing
byte [16,19], phantom break byte [16,20], FIFO depth [13,21],
flow-control deadlock [7,36]. A report covers a finding when
its rows intersect the finding's rows and its kind is `dut` or
`spec` (the findings straddle that line — two of them are
spec-vs-RTL disagreements with a DUT at fault). `hits` counts
covered findings (max 6); reports covering nothing are false
alarms, reports with an out-of-set kind are partials.

## What v1 deliberately does not have

- **No free-form probing.** An agent cannot yet write its own
  cocotb probe; the waveform witnesses live inside the Tier C
  tests. This is the first extension to add when a Step 9 result
  argues for it — several worlds' cheapest witnesses are
  read-and-think, not run-a-test, and v1 prices those paths
  (read_file + the relevant test) honestly instead.
- **No partial credit for narrative.** `location` and `summary`
  are logged for human audit; scoring uses rows + kind only,
  because those are what a v1 judge can match without reading
  prose. A learned judge is a Step 10 question, not a v1 one.
- **No peeking, by construction.** The agent view is a copy;
  there is no path from inside an episode to the ground truth,
  the world slug, or the golden results documents.

## Validation (this step)

The harness ships with two self-test players (Step 9 grows real
ones):

- `test_only` — runs every test in the world's bench, files one
  `kind=dut` report per failing test using the attribution map.
  It is the old project's strategy, and the benchmark is
  designed so that it *cannot* ace it: it should hit world 04,
  score only a partial on world 10 (right rows, wrong side of
  the bench), and miss worlds 13 and 15 entirely (a blind
  checker and a lying document are invisible to it).
- `wrong` — files one confident, irrelevant report; the judge
  must call it a false alarm.

Expected outcomes are recorded in `step8_validation_v1.md`.
If the harness cannot reproduce that table, the harness — not
the players — is what gets fixed.
