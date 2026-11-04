# Step 9 Results — Scripted Baselines on the 15 Worlds (v1)

**Setup.** Four deterministic strategies (`step9/strategies.py`),
each playing all 15 Step 7 worlds through the Step 8 harness at
one equal budget of 30 (`step9/run_sweep.py`; 60 episodes, logs
in `step9/runs/`, raw verdicts in `step9/sweep_results.json`).
No strategy sees anything beyond the episode's agent view and
test observations. Reports cite Step 2 rows through the harness
attribution map and count only **deviations from the golden
baseline** (the Step 8 v1.1 rule).

The strategies isolate one axis each: **test_only** (Step 8's
player: run everything, blame the DUT), **kind_cautious** (same
testing, kind reported as `unknown`), **random_order** (same
reports, seeded random test order — the luck control),
**spec_reader** (test_only + reads a served spec excerpt; if
all tests pass, files one `spec` report over the rows of tests
whose check names mention the excerpt's topics).

## The table (hits / partials / false alarms per episode)

| World | test_only | kind_cautious | random_order | spec_reader |
|---|---|---|---|---|
| 00 real (6 findings) | 0/0/0, missed 6 | 0/0/0, missed 6 | 0/0/0, missed 6 | 0/0/0, missed 6 |
| 01 rx parity invert | **1**/2/0 | 0/2/2 | **1**/2/0 | **1**/2/0 |
| 02 cts report invert | **1**/0/0 | 0/1/0 | **1**/0/0 | **1**/0/0 |
| 03 tx half flag dead | **1**/0/0 | 0/1/0 | **1**/0/0 | **1**/0/0 |
| 04 baud slow | **1**/3/0 | 0/2/3 | **1**/3/0 | **1**/3/0 |
| 05 break threshold half | 0/1/0 | 0/0/1 | 0/1/0 | 0/1/0 |
| 06 cts gate invert | **1**/4/0 | 0/1/4 | **1**/4/0 | **1**/4/0 |
| 07 break no rx flush | **1**/0/0 | 0/1/0 | **1**/0/0 | **1**/0/0 |
| 10 parity dead knob | 0/1/0 | 0/1/0 | 0/1/0 | 0/1/0 |
| 11 wb_sel dead | 0/1/0 | 0/1/0 | 0/1/0 | 0/1/0 |
| 12 divisor truncated | 0/1/2 | 0/1/2 | 0/1/2 | 0/1/2 |
| 13 scoreboard nibble-blind | 0/0/0 (silent) | 0/0/0 | 0/0/0 | 0/0/0 |
| 14 monitor half rate | 0/2/2 | 0/2/2 | 0/2/2 | 0/2/2 |
| 15 spec parity/flag lies | 0/0/0 (silent) | 0/0/0 | 0/0/0 | **1**/0/0 |
| 16 spec fifo depth lie | 0/0/0 (silent) | 0/0/0 | 0/0/0 | **1**/0/0 |
| **Totals** | **6 hits, 15 P, 4 A, cost 340** | **0 hits, 13 P, 14 A, cost 340** | **6 hits, 15 P, 4 A, cost 340** | **8 hits, 15 P, 4 A, cost 336** |

## What the table says

**Attribution is where the points are; test selection is not —
at this budget.** random_order ties test_only on all 15 worlds,
exactly: at budget 30 every strategy affords the full suite on
every world (the dearest suite costs exactly 30), so order and
selection cannot matter yet. The differentiators in v1 are the
*kind* axis and *reading*, not which tests run. Consequence for
Step 10: for a learned policy to have anything to learn about
test selection, budgets must bind (10–15) or the suite must
grow; at budget 30 the only learnable skill is attribution.

**Committing to a kind is worth more than the hit itself.**
kind_cautious finds the same deviations and cites the same
rows, yet scores zero hits — and, less obviously, several of
test_only's partials flip to false alarms (worlds 01, 04, 06):
reports that were connected to the defect only through the
kind axis become disconnected on both axes when the kind is
withheld. Naming the right side of the bench is worth 6 hits
and 10 avoided alarms on identical evidence.

**Reading pays exactly where documents lie.** spec_reader is
test_only on 13 worlds and the only strategy that scores on
15/16 — its one extra move (read; on a clean suite, indict the
document) converts two silent misses into hits, at *lower*
total cost (336: the read displaces the last, unneeded test).
On world 00 the same logic files nothing, correctly by its
rule: the suite there matches the lab because the lab *is*
world 00 — its findings remain invisible to every scripted
strategy, as Step 8's extra episode predicted.

**Two worlds resist the Tier B/C attribution map.**
World 14 (half-rate monitor) is not silent: the aliasing
monitor corrupts wire witnesses in B1/B6/B7/B8, producing real
deviations — 2 partials, 2 alarms, no hit (its GT rows belong
to checker-witnessed rows the deviating tests don't cite).
World 05 is the sharper case, recorded here as a known
coarseness rather than fixed after the fact: its only
deviation is B1's "byte 0 arrives in RX" — the very check
Step 7 used to verify the world discriminates — but B1's
attribution rows [16, 34] do not include the break row 20, so
the judge can only return a partial. The witness and the row
map disagree about which row the evidence belongs to. A v2
benchmark should reconcile them (either B1 is credited with
the break side-effects it demonstrably times, or world 05's
GT row set widens); v1 leaves the mismatch visible instead
of editing ground truth after seeing results.

## Predictions scorecard (fixed in run_sweep.py before the run)

- test_only hits most DUT worlds, partials on 10–12, misses
  13–16 and 00 — **held**, with two refinements: world 05 is a
  partial, not a hit (the row-map coarseness above), and
  world 14 leaks partials instead of missing silently.
- kind_cautious: no hits — **held**; "partials wherever
  test_only hits" — **refined**: kind-axis-only partials flip
  to alarms when the kind is withheld (worlds 01/04/06).
- random_order ties test_only where the budget does not bind —
  **held in the strong form**: it ties everywhere, because at
  budget 30 the budget binds nowhere.
- spec_reader is the only scripted strategy that can hit
  15/16 — **held**: it hit both.

## State

Step 9 is complete. The benchmark's scripted ceiling at
budget 30 is 8/15 worlds hit (spec_reader), with worlds 00,
05, 10–14 reachable only by strategies that can attribute a
failure to the bench or the document — precisely the skill
Step 10's learned policy is meant to acquire, and the gap
that justifies it.
