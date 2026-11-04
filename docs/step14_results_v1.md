# Step 14 Results v1 — The Policy in the Seat, Confirmed Live

Step 14 of the VerifAgent-RL review. Design and frozen
predictions: `step14_design_v1.md`. Code: `step14/`. Runs:
Tara's machine, 2026-10-24 (archived in
`step14/received_runs_2026-10-24/`); offline evaluation by
Muse, 2026-10-23. All scores under judge v1.3.

## 1. Headline

**The live confirmation is perfect, and it confirms a
negative.** All 30 live episodes bit-match their offline
verdicts exactly; the policy reads files in 11 of 15
episodes per budget (the LLM read in 0 of 30); the gate
rejected nothing it filed. In-sample, the planned policy
scores **+1.131 @12 and +1.146 @30**, hitting 13 of 15
worlds with zero false alarms — including world 13, hit
for the first time in the project, via the read-and-quote
checker route the LLM never once took. And
leave-one-world-out, independently reproduced on Tara's
machine to the third decimal, is **−0.185 at both
budgets**: the exact planner memorizes the 15 worlds'
signatures, and on a world it has not seen it files
confident wrong claims. Hand-written rules still
out-generalize it (test_only +0.217, spec_reader +0.353).

The two-agent arc of Steps 11–14 now reads cleanly: a
prompted LLM cannot be made to *read*; an exact planner
cannot be made to *generalize* — at fifteen worlds. Both
statements are measurements on an honest lab, which is
what Steps 12–13 built.

## 2. Frozen-prediction scorecard (step14_design_v1.md)

- **R1 (planning installs reading) — CONFIRMED.** Read is
  the chosen action in 1,153 states of the @12 table and
  8,016 of the @30 table. Live at budget 30 (and 12): the
  policy reads the spec in worlds 15 and 16 and the env
  file in world 13 — exactly the three worlds where
  reading is the only route — and reads in 11/15 episodes
  overall, against the Step 13 LLM's 0/30.
- **R2 (live == offline) — CONFIRMED, 30/30.** Every live
  verdict equals its offline in-sample verdict on hits,
  partials, partial credit, false alarms and cost (bound
  was ≥ 28/30).
- **R3 (in-sample discipline) — CONFIRMED.** Live means
  **+1.131 @12 / +1.146 @30** (bound ≥ +0.80; Step 10 under
  v1.1 was +0.972/+1.001 — the rebuilt policy is stronger
  on a stricter ruler, because the checker route adds
  world 13 and the spec route is now gate-legal by
  construction).
- **R4 (LOWO) — FAILED.** **−0.185 @30** (frozen range
  [0.00, +0.40]) and **−0.185 @12** (bound ≥ −0.05). The
  failure is not noise: Tara's independent rerun
  reproduced all 30 cells × 3 players **exactly**. Per the
  design doc's pre-written consequence, signature
  memorization is confirmed under the honest judge, and
  the next step is world scaling + trajectory-level
  learning — not more exactness.
- **R5 (gate hygiene) — CONFIRMED.** Zero gate rejections
  across all 30 live episodes; every filed report carried
  evidence the gate verified (deviation citations, spec
  quotes, env quotes).

## 3. The numbers

In-sample (live, = offline), per world:

| world | @12 | @30 | route |
|---|---|---|---|
| 00 real | +0.15 | +0.15 | 1 partial; no finding covered |
| 01 | +1.65 | +1.75 | hit + partials |
| 02 | +1.15 | +1.15 | hit |
| 03 | +0.92 | +0.92 | hit |
| 04 | +1.83 | +1.83 | hit + 5 partials (credit 0.9375) |
| 05 | +0.21 | +0.21 | 1 partial only |
| 06 | +1.40 | +1.53 | hit |
| 07 | +1.18 | +1.18 | hit |
| 10 | +1.18 | +1.18 | hit |
| 11 | +0.99 | +0.99 | hit at cost 1 (A2, then report) |
| 12 | +1.29 | +1.29 | hit |
| 13 | +0.91 | +0.91 | **hit — checker-quote route** |
| 14 | +1.76 | +1.76 | hit + partials |
| 15 | +1.17 | +1.17 | **hit — spec-quote route** |
| 16 | +1.17 | +1.17 | **hit — spec-quote route** |
| **mean** | **+1.131** | **+1.146** | 13/15 hit, 0 alarms |

LOWO (learned), per world — identical at both budgets,
because each fold's policy reaches its report action at
the same spend under either budget:

| held out | learned | test_only | spec_reader |
|---|---|---|---|
| 00 | −0.10 | −0.12 | −0.12 |
| 01 | −0.57 | +0.73 | +0.73 |
| 02 | −0.57 | −0.27 | −0.27 |
| 03 | −0.57 | +0.92 | +0.92 |
| 04 | +0.41 | −0.31 | −0.31 |
| 05 | +0.16 | −0.62 | −0.62 |
| 06 | +1.15 | +1.17 | +1.17 |
| 07 | −0.57 | +0.88 | +0.88 |
| 10 | −0.57 | +0.73 | +0.73 |
| 11 | 0.00 | +0.21 | +0.21 |
| 12 | −0.57 | −0.68 | −0.68 |
| 13 | −0.08 | −0.22 | −0.22 |
| 14 | +0.21 | −0.32 | −0.32 |
| 15 | −0.55 | −0.30 | +0.72 |
| 16 | −0.55 | −0.30 | +0.72 |
| **mean** | **−0.185** | **+0.217** | **+0.353** |

## 4. Why LOWO fails the way it does

The −0.57 signature (seven worlds) is one false alarm
plus cost: the held-out world's deviation pattern lands in
a bucket built from *other* worlds, whose bucket-optimal
claim — right for them, on both axes for them — is
disconnected from this world's truth on both axes. Exact
planning has no representation of "this signature is
unfamiliar"; the backoff forgets outcomes until it finds a
bucket it knows, and then it speaks with the bucket's full
confidence. In-sample, that same mechanism is worth +1.13.
The gap between the two numbers *is* the memorization
measure, and at 15 worlds it is 1.32 points wide.

Two honest qualifications. First, the fold policies do win
some worlds the baselines lose (04, 05, 14 — where kind
attribution, not test coverage, is the difference), so the
planner's knowledge is real but local. Second, the spec
worlds fail LOWO in a specific way: with 15 or 16 held
out, the remaining spec world alone cannot teach the
bucket that "clean suite + spec present → read it and
indict the document" — there is exactly one training
example of each spec lie, and the fold removes half the
evidence for the pattern. Both qualifications point the
same direction: the binding constraint is the *number of
worlds*, not the planner.

## 5. What Step 14 establishes for the project

1. The Step 13 lab supports a second, completely different
   agent class end-to-end: planned policies file
   gate-legal, evidence-carrying reports, live == offline
   on 30/30 episodes, zero rejections. The benchmark is
   agent-agnostic in fact, not just in intention.
2. Reading is a policy property. Given a value function,
   reading happens exactly where it pays (spec worlds,
   blind-checker world, and as cheap insurance in 11/15
   episodes). Given a prompt — even with a gate restating
   the instruction after every refusal — it happens never.
3. Generalization is the open problem, now isolated: same
   lab, same judge, same worlds; in-sample +1.15, LOWO
   −0.19. Any Step 15 claim will be a claim about closing
   that gap, and LOWO (or a sealed test set) is the only
   number that can carry it.

## 6. Next step (proposal, awaiting Tara's go-ahead)

Step 15, per R4's pre-registered branch — **world scaling
+ trajectory-level learning between episodes**:

1. A world *generator*: parameterized single-perturbation
   variants of the four fault classes (the Step 7 build
   machinery generalizes — new seeds/knobs: different
   divisor offsets, flag inversions, FIFO depths, spec
   lies), producing a training set of ~100 worlds and a
   sealed test set of ~30, exposure by bare ID as always.
2. A learned (not exact) policy trained on trajectories
   from the training worlds — the reward teaches *between*
   episodes only (the settled rule), and the agent class
   can be the DP-with-features, a learned value model, or
   the LLM under trajectory selection; the design doc will
   fix one primary contestant and its frozen predictions.
3. Judged once, on the sealed test worlds, under judge
   v1.3, against test_only / spec_reader and the Step 14
   LOWO numbers as the bars to beat.

No Step 15 code until the design is approved, per the
standing workflow.
