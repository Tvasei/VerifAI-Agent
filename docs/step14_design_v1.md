# Step 14 Design v1 — A Policy in the Control Layer's Seat

Step 14 of the VerifAgent-RL review. Results document (after
the run): `step14_results_v1.md`. All code in `step14/`;
Steps 8–13 files are read, never modified.

## 1. Why this step exists

Step 13 ended the environment-repair line with a precise
verdict (step13_results_v1.md §5): the lab no longer pays
for noise, and the LLM's remaining deficit is a **policy
deficit** — in 30 episodes it ran zero reads, filed only on
deviations, misattributed kinds, and stopped early; sixteen
explicit gate hints to "read the file and quote it" were
ignored sixteen times. Step 12 had already shown prompting
cannot install discrimination; Step 13 showed a mechanical
gate cannot install *reading* either.

The standing counter-example is Step 10: the exact-DP
policy's table contains 175 read actions. A planner that
evaluates futures reads when reading is worth its cost,
because it can compute the value of knowing. Step 14 asks
the question Step 13's P5 failure branch prescribed:

> Under the honest, evidence-gated lab (sanitized worlds,
> evidence gate, judge v1.3), what does a *planned* policy
> do — and does it generalize any better than it did under
> the old judge (LOWO +0.007 under v1.1)?

## 2. What Step 14 is (and is not)

Step 14 is Step 10's machinery rebuilt against the Step 13
lab, with three adaptations — nothing else changes. It is
**not** trajectory-level learning and **not** world
scaling; those remain recorded next steps, gated on what
LOWO says here.

**Adaptation 1 — the dataset is measured on the sanitized
tree.** `build_dataset14.py` runs every world's full menu
in `step13/worlds13` directly (137 world×test cells) and
cross-checks every cell against Step 10's dataset: any
disagreement fails the build loudly. (Sanitization is
supposed to be behaviour-inert; this proves it cell by
cell, not by sampling.) Per world it also records the spec
excerpt path + topic words (Step 10's mechanical rule) and
whether `bench/uart_env.py` exists.

**Adaptation 2 — all values are judge v1.3 values, and
every report the policy can propose is gate-legal by
construction.** Synthetic report sets are scored by
`judge13` (diminishing partial credit included). A report
candidate exists only where the live player could file it
through the evidence gate:

- a **deviation report** for a test that deviated in this
  state (the live player cites that test as evidence) —
  restricted to tests witnessing ≤ 12 rows, the gate's
  focus limit;
- a **spec report** (Step 10's topic rule, unchanged) —
  available only in states where the spec was read (the
  live player cites a quote from it);
- a **checker report** (new) — available only in states
  where `bench/uart_env.py` was read (the live player
  cites a quote from it). Its rows are computed by a fixed
  mechanical rule: the rows of tests run so far whose check
  names mention `byte` or `data`, accumulated in menu order
  until adding another test would exceed 12 rows; kind is
  `bench_checker`. This is the quote route to the
  blind-checker world (13), where no test ever deviates and
  Step 10's policy could not score at all.

**Adaptation 3 — the state gains the second reading
flag.** State = (flavour, tests run with P/D outcomes,
spec available?, spec read?, env available?, env read?,
budget left). The DP (exact, memoized, per flavour — Step
10's algorithm verbatim in structure) scores every legal
action at every state: run an unrun affordable test, read
the spec, read the env, file-reports-now (kind assignments
searched as in Step 10, now over gate-legal candidates,
with independent spec/checker toggles), or finish empty.
Values are mean judge-v1.3 rewards over the worlds
indistinguishable in that state. The player is a pure
table lookup with Step 10's outcome-forgetting backoff,
one code path shared by offline evaluation and live play.

**Evaluation protocol** (mirrors Step 10): full-train
policies at budgets 12 and 30; offline in-sample values;
**LOWO** — 15 folds, policy retrained per fold, held-out
world executed counterfactually through the same
`Policy.act` path, paired baselines (test_only,
spec_reader) replayed on the same recorded outcomes under
judge v1.3; then **live confirmation** — the exported
policies played through the real Step 13 harness
(`Episode13`, real sims), where each live verdict must
bit-match its offline verdict (hits / partials /
partial_credit / false alarms / total cost), mismatches
printed loudly, never absorbed.

## 3. Frozen predictions (written before the DP is run)

- **R1 (planning installs reading).** In the full-train
  tables, `read` is the chosen action in at least one
  reachable state at each budget; and in live play at
  budget 30, the policy reads the spec in worlds 15 and 16
  and reads the env in world 13 — the three worlds where
  reading is the only route to a hit. (The Step 13 LLM's
  live read count, for contrast: 0 in 30 episodes.)
- **R2 (live == offline).** At least 28 of 30 live
  episodes bit-match their offline verdicts.
- **R3 (in-sample discipline kept).** Live in-sample means
  ≥ **+0.80** at both budgets (Step 10 under v1.1:
  +0.972 / +1.001; the v1.3 ruler and gate legality cost
  something, not much).
- **R4 (LOWO — the honest question).** LOWO mean under
  v1.3 lands in **[0.00, +0.40] @30** and ≥ **−0.05 @12**
  (paired references: test_only +0.217/+0.210, spec_reader
  +0.353/+0.296, LLM step 13 −0.130 @30). If LOWO @30 ≤ 0
  again, signature memorization is confirmed under the
  honest judge too, and the project's next step is world
  scaling + trajectory-level learning — not more exactness.
- **R5 (gate hygiene).** Zero gate rejections across all
  30 live policy episodes: the policy only ever files what
  the gate accepts, by construction — a single rejection
  means the construction is wrong somewhere.

## 4. Package and run protocol

`step14_for_tara_v1.zip` → `~/verifai_step14`; reuse
`~/step11-venv`, no new packages, no GPU (this step is
CPU: simulations + table lookups). The package ships with
`dataset14.json` and both exported policies prebuilt (and
the builders, so everything is reproducible). Run order:
LOWO reproduction (offline, minutes), then the live
confirmation:

```
python3 step14/evaluate_lowo14.py
python3 step14/run_live14.py
```

Send back `step14/live_results14.json`,
`step14/lowo_results14.json`, and `step14/runs/`.
