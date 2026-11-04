# Step 13 Results v1 — The Control Layer, Run

Step 13 of the VerifAgent-RL review. Design and frozen
predictions: `step13_design_v1.md`. Code: `step13/`. Runs:
Tara's machine, 2026-10-23 (results + logs archived in
`step13/received_runs_2026-10-23/`). All scores under judge
v1.3 unless a column says otherwise.

## 1. Headline

**The environment is now honest, and the agent is the
constraint.** Every Step 12 pathology the control layer was
built against is gone or mechanically blocked: no leak to
harvest (world 00 filed nothing at either budget), no gate
collapse (21 rejections across 30 episodes, max 4 in one
episode, vs 37 in a single Step 12 episode), the baseline
trap refused at filing 16 times, partial farming absent
(world 16 silent at both budgets). Scores, however, did not
rise: **mean −0.016 @12 and −0.130 @30 under judge v1.3** —
the best LLM numbers on this ruler at @12, a tie with
Step 11's rescored @30 — because the run's central fact is
behavioural:

> **In 30 episodes the agent executed zero `read_file` and
> zero `grep` actions.** The quote route — the only route
> to the blind-checker and spec worlds — was never used
> once. Sixteen times the gate refused a claim and its
> repair hint said, in so many words, *read the file and
> quote it instead*; the model never did.

Step 12's P3 falsifier ("prompting cannot install
discrimination") is now superseded by something stronger:
a mechanical gate with explicit repair instructions cannot
install *reading* either. Reading is a policy behaviour.
That is the result Step 13 was built to be able to say.

## 2. Frozen-prediction scorecard (from step13_design_v1.md)

- **P1 (leak closed) — CONFIRMED.** World 00 @30 = **−0.27**
  (bound: ≤ +0.35; Step 12 @30 was +1.20 harvested from
  comments). The agent ran 9 tests, attempted one report on
  a non-deviating test, was refused, and filed nothing.
  World 00's honest score is finally known: this agent
  finds none of the six findings when it must earn them.
- **P2 (no gate collapse) — CONFIRMED on rejections,
  MISSED on its test-count clause.** Max rejections in any
  episode: **4** (bound ≤ 6; Step 12's worst episode had
  37). World 11 @30, however, ran **4 tests, not ≥ 5** — not
  a collapse but the opposite failure: it filed A2's
  deviation as a partial at spend 4 and *finished
  voluntarily with 26 budget unspent*. The pathology
  changed sign; the clause as written fails.
- **P3 (baseline trap closed) — CONFIRMED.** Total false
  alarms @30: **5** (bound ≤ 6; Step 12 @30 had 13 in the
  step5 worlds alone). The trap itself was attempted
  repeatedly and refused at the gate (see §4) instead of
  scored.
- **P4 (farming capped) — CONFIRMED, by absence.** World 16
  @30 = **−0.27** (bound ≤ +0.75; Step 12: +1.46). Note the
  mechanism honestly: the diminishing-credit bound was
  never stress-tested, because the agent filed nothing in
  world 16 at either budget. The one place diminishing
  credit visibly operated is world 14 @30 (two partials
  paying 0.25 + 0.125 = 0.375).
- **P5 (honest gain) — FAILED, both halves.** Mean @30 =
  **−0.130**, not ≥ +0.10. Spec-world hits: **zero** at
  both budgets — worlds 15/16 ran their full suites, never
  opened the spec excerpt, and filed nothing. Per the
  design doc's own terms, this is the branch where
  "prompting is exhausted and the next step is a
  policy/control-layer *agent*, not another prompt."

## 3. The numbers

Per-world rewards (judge v1.3):

| world | @12 | @30 | note |
|---|---|---|---|
| 00 real | −0.12 | −0.27 | silent both budgets; 1 refusal @30 |
| 01 rx_parity_invert | +0.13 | −1.02 | @30: 3 reports → 1 partial, 2 alarms |
| 02 cts_report_invert | −0.12 | −0.02 | silent @12; 1 partial @30 |
| 03 tx_half_flag_dead | +0.13 | −0.05 | partial both budgets |
| 04 tx_baud_slow | −0.31 | −0.31 | 1 partial + 1 alarm, early finish (cost 6) |
| 05 break_threshold_half | −0.62 | −0.68 | gate refused its baseline claims (see §4) |
| 06 cts_gate_invert | +0.13 | **+0.73** | **hit @30** |
| 07 break_no_rx_flush | **+0.88** | **+0.73** | **hit both budgets** |
| 10 setup_parity_dead_knob | −0.12 | −0.05 | silent @12; 1 partial @30 |
| 11 wb_sel_dead | +0.13 | +0.21 | partial both; @30 finished at spend 4 |
| 12 divisor_truncated | −0.12 | −0.16 | silent both; 3 refusals @30 |
| 13 scoreboard_nibble_blind | −0.12 | −0.22 | silent both; 4 refusals @30 (see §4) |
| 14 monitor_half_rate | +0.13 | −0.30 | @30: 2 partials (0.375) + 1 alarm |
| 15 spec_parity_and_flag_lies | −0.12 | −0.27 | silent both; spec never read |
| 16 spec_fifo_depth_lie | −0.12 | −0.27 | silent both; spec never read |
| **mean** | **−0.016** | **−0.130** | alarms total: 2 @12, 5 @30 |

Master table — every contestant rescored under judge v1.3
(scripted/learned players from their stored Step 9/10
reports; LLM rows from stored trajectories; Step 13 is the
only live v1.3 run):

| contestant | @12 | @30 |
|---|---|---|
| learned policy, in-sample (not honest) | +0.918 | +0.920 |
| spec_reader (scripted) | +0.296 | +0.353 |
| test_only (scripted) | +0.210 | +0.217 |
| random_order (scripted) | — | +0.217 |
| **LLM step 13 (control layer)** | **−0.016** | **−0.130** |
| LLM step 12 (rescored) | −0.036 | −0.165 |
| LLM step 11 (rescored) | −0.152 | −0.130 |
| kind_cautious (scripted) | — | −0.502 |

*Correction, recorded:* the interim @12 message quoted
"step11 @12 = −0.03 under v1.3", taken from an early
rescore in which 4 stray @12 logs from a partial re-send
overwrote canonical cells. The canonical value is
**−0.152** (its v1.2 anchor −0.131 reproduces exactly).
`step13/rescore_j13.py` is fixed and its JSON regenerated;
no other quoted number was affected.

## 4. Behaviour: what the agent actually did

**Tests, only tests.** 30/30 episodes used `run_test` as
their sole evidence action: 4–15 test runs per episode,
including repeated suites (world 03 @30 ran 15 tests; world
11 @12 ran the A suite three times). Every one of the 20
filed reports cites test evidence. Reads: **0**. Greps:
**0**. This is a regression against Step 12 @12, where
14/15 episodes read at least one file — prompt v3's
gate-centred framing ("file only what a deviation proves")
suppressed the very behaviour its quote route requires.
A control layer can forbid unsupported claims; it cannot,
by wording, create the missing action.

**The gate's 21 rejections, by reason:**
`evidence_test_no_deviation` **16** · `evidence_rows_unlinked` 3 ·
`duplicate` 2. Three spotlights:

- **World 05, both budgets:** the agent tried to file on
  B2's and B5's baseline FAILs — in Step 12 those claims
  were filed and scored as alarms. Here the gate refused
  both, with the hint naming the quote alternative. The
  agent's one filed report (B1 deviation, wrong kind)
  still cost it an alarm — attribution, not evidence, is
  its remaining test-side weakness.
- **World 13 @30:** the blind-checker world working as
  designed — no test deviates, so no test-evidence claim
  can exist. The agent tried four times, was refused four
  times (the fourth attempt at one payload hit the HARD
  STOP), and never took the hint's exit: read
  `bench/uart_env.py` and quote the compare line. This
  single episode is the whole Step 13 story in miniature.
- **World 00 @30:** one no-deviation filing attempt,
  refused; then silence. Compare Step 12 @30: seven
  comment-harvested reports, +1.20. The leak is closed
  and the honest baseline for world 00 is silence.

**Premature finishing** is the new minor pathology: world
11 @30 finished at spend 4/30 after one partial; world 04
stopped at cost 6 at both budgets. Budget left on the
table is unscored evidence never gathered — the mirror
image of Step 11's budget-death filing failures.

## 5. Interpretation

Three steps of environment repair (v1.1 → v1.2 scoring,
gate; v1.3 evidence gate, sanitization, diminishing
credit) have now each done exactly what they claimed to do
— and the LLM's honest score has moved from +0.004
(Step 11 @30 under v1.2) to −0.130 on a stricter ruler that
its own Step 12 behaviour scores −0.165 on. The
environment line of work has reached its conclusion:
**the lab no longer pays for noise, and the agent's
remaining deficit is a policy deficit** — it does not
read, it misattributes kinds on test evidence (worlds 01,
05, 14), and it stops early. None of those are fixable by
another prompt paragraph; Step 12 and Step 13 both
demonstrated the attempt.

The standing counter-example is Step 10: the exact-DP
policy's table contains 175 *read* actions — a planner
that evaluates futures reads when reading is worth its
cost, because it can see the value; a prompted model
cannot be told into seeing it. LOWO (+0.007) showed the
planner's own weakness: it memorized signatures instead of
learning investigation. The open problem the project now
points at, precisely: **an investigation policy that
generalizes — learned or planned — under an honest,
evidence-gated judge.**

## 6. Next step (proposal, awaiting Tara's go-ahead)

Step 14, as recorded in the v3 plan and now forced by P5's
failure branch: put a *policy* in the Step 13 seat.
Concretely, in design-doc-first order:

1. Rebuild Step 10's exact-DP machinery against the
   sanitized worlds and the evidence gate (its report-now
   evaluation must only propose gate-legal reports:
   deviation-backed, or quote-backed from files the
   abstract state records as read — the state gains a
   read-set component).
2. Evaluate LOWO again under judge v1.3: does an
   evidence-constrained planner keep its in-sample
   discipline and do any better out-of-sample?
3. Only then, trajectory-level learning between episodes
   (the reward's legitimate place, per the settled rule:
   it teaches between episodes, never during one),
   trained on training worlds and judged on sealed fresh
   worlds — which requires the world-scaling build
   (variants beyond the current 15).

No Step 14 code is written until Tara approves the design,
per the standing workflow.
