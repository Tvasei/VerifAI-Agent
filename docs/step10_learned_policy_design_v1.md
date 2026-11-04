# Step 10 Design — A Learned Policy for the Broken-Worlds Benchmark (v1)

## What is being learned

A **policy**: a mapping from everything an investigator has
legitimately seen so far in an episode — which tests were run,
which of them deviated from the golden baseline, whether a spec
excerpt exists and was read, how much budget remains — to the
next action: run a specific test, read the spec, file reports
(with a *kind* per report), or finish. The policy is trained to
maximize the Step 8 judge's verdict per unit cost. This is the
project's candidate research contribution in concrete form: a
learned strategy for choosing between *testing* and *checking
the available evidence*, scored on genuine problems at equal
total cost.

Step 9 fixed the design constraints:

- **Attribution is the valuable skill.** Withholding the kind
  cost 6 hits and 10 extra alarms on identical evidence. The
  policy must learn kind assignment, not just test choice.
- **Budgets must bind.** At budget 30 the full suite always
  fits and test selection is meaningless (random_order tied
  test_only on all 15 worlds). Step 10 therefore trains and
  evaluates at **budget 12** (binding: 6 Tier B tests, 4 Tier C
  tests) with budget 30 kept as a reference point.

## The enabling fact: Step 9's logs are a counterfactual dataset

The lab is deterministic and its tests are independent — a
test's outcome does not depend on which tests ran before it
(each run is a fresh simulation). Step 9 therefore already
recorded every test's outcome in every world. Any policy —
any test subset, any order, any report assignment — can be
scored **exactly, offline**, by replaying its decisions
against those recorded outcomes and calling the harness's own
judge on the reports it would file. Learning needs no new
simulations; the live harness is used afterwards only to
*confirm* that the learned policy, executed for real, reproduces
its offline scores bit for bit.

Stated limitation: this counterfactual completeness is a
property of *this* bench. A stateful bench (tests that warm up
shared state, order-dependent outcomes) would break it, and
the method would need on-policy rollouts instead.

## Reward (fixed before learning)

Per planted world: **+1 per hit, +0.25 per partial report,
−0.5 per false alarm, −0.01 per unit of budget spent.**
World 00 (six findings): the same terms with its hit count
divided by 6, so no world outweighs another in training.

## The learner

Exact dynamic programming over **merged abstract states**,
per bench flavor. A state is: the set of tests already run,
each run test's outcome (pass / deviate), whether the spec was
read, and the remaining budget. Worlds sharing a state are
indistinguishable to the policy, so the DP chooses the action
with the best *mean* reward across the training worlds in
that state — the policy can only exploit regularities that
several worlds share. At a reporting state, the kind for each
deviating test's report is chosen to maximize the same mean
reward (exact enumeration while ≤4 tests deviate; per-test
argmax beyond that). Unseen states fall back by forgetting the
oldest outcome, then to a fixed default (cheapest unrun test;
report as `dut`).

## Evaluation protocol

1. **Leave-one-world-out (offline).** Fifteen folds: train the
   policy on 14 worlds, score it counterfactually on the held-
   out world, at budgets 12 and 30. Baselines (test_only,
   spec_reader) are scored on the same folds from the same
   logs, so every comparison is paired and exact.
2. **Live confirmation.** The exported policy (trained on all
   15 worlds) plays every world through the real Step 8
   harness at budgets 12 and 30, and the two baselines play
   budget 12 live. Live verdicts must equal the offline
   counterfactual verdicts for the same strategy/world/budget;
   any mismatch is a bug in the policy player, reported as such.

## What v1 is not

No LLM participates in v1: the policy is an explicit decision
table learned from judge rewards — the simplest object that
can carry the research claim, and the baseline any future LLM
agent must beat on this benchmark. Fifteen deterministic
worlds is a small universe; LOWO measures generalization to an
unseen *defect*, not to unseen hardware. Both limits are
properties of the benchmark at this stage, stated rather than
smoothed over.
