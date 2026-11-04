# Step 10 Results — The Learned Policy (v1)

**What was built** (`step10/`, design in
`step10_learned_policy_design_v1.md`). A policy — state
(tests run, their pass/deviate outcomes, spec read or not,
budget left) → action (run a test / read the spec / report
with chosen kinds / finish) — learned by exact dynamic
programming over merged states, maximizing the Step 8 judge's
reward (+1 hit, +0.25 partial, −0.5 alarm, −0.01 per unit
spent; world 00's findings weighted 1/6 each). Learning ran
**offline** on a counterfactual dataset built from Step 9's
logs (`build_dataset.py`): the lab is deterministic and its
tests independent — the build *verified* identical outcomes
for every test across all 60 Step 9 episodes rather than
assuming it — so any policy can be scored exactly through the
harness's own judge without new simulations.

**A catch, recorded before the results.** The first live
smoke test diverged from the offline score on world 15: the
offline spec-indictment used topic rows harvested from
spec_reader's full-suite episode, crediting the policy with
evidence it never gathered. The rule was tightened to the
mechanical form a live player can actually compute (rows of
tests *run so far* whose check names mention the excerpt's
topics), the dataset was rebuilt, and every number below is
from the corrected rule. This is what the live-confirmation
protocol exists to catch.

## Generalization: leave-one-world-out (reward per world)

Train on 14 worlds, play the held-out one. Baselines replayed
on the same recorded outcomes, same judge, paired exactly.

| World | learned@12 | test_only@12 | spec_reader@12 | learned@30 | spec_reader@30 |
|---|---|---|---|---|---|
| 00 | −0.09 | −0.12 | −0.12 | −0.09 | −0.30 |
| 01 | −0.06 | **+1.13** | **+1.13** | −0.06 | **+1.20** |
| 02 | −0.06 | −0.12 | −0.12 | −0.06 | **+0.70** |
| 03 | −0.06 | **+0.88** | **+0.88** | −0.06 | **+0.82** |
| 04 | +0.17 | **+1.13** | **+1.13** | +0.17 | **+1.57** |
| 05 | −0.06 | +0.13 | +0.13 | −0.06 | +0.07 |
| 06 | **+0.91** | +0.13 | +0.13 | **+0.91** | +1.70 |
| 07 | −0.06 | **+0.88** | **+0.88** | −0.06 | **+0.70** |
| 10 | −0.06 | −0.12 | −0.12 | −0.06 | +0.07 |
| 11 | +0.00 | +0.21 | +0.21 | +0.00 | +0.21 |
| 12 | −0.06 | −0.87 | −0.87 | −0.06 | −0.93 |
| 13 | −0.08 | −0.12 | −0.12 | −0.08 | −0.18 |
| 14 | −0.31 | +0.38 | +0.38 | −0.31 | **−0.68** |
| 15 | −0.04 | −0.12 | **+0.90** | −0.04 | **+0.72** |
| 16 | −0.04 | −0.12 | +0.15 | −0.04 | **+0.72** |
| **Mean** | **+0.01** | +0.22 | **+0.31** | **+0.01** | **+0.43** |

(test_only@30 means: +0.29.)

**Reading.** The learned policy **does not generalize at this
scale** — and the table shows precisely how. Its wins over
test_only (8 of 15 at budget 12) are defensive: it abstains or
stops early on worlds where reporting is a losing bet (00,
02@12, 10@12, 12, 13), surrendering at most a few hundredths.
Its losses are offensive: on 01, 03, 07 it walks away from
hits worth ~+1.0 that exhaustive testing collects, because in
the training fold those worlds' early-test outcomes merge
into states whose occupants are the no-deviation worlds —
"C9 and C3 pass" genuinely *meant* "nothing here" for every
training world that reached that state. With ~7 worlds per
bench flavor, defect signatures do not correlate across
worlds strongly enough for adaptive selection to beat
completeness, and a hand-written rule (spec_reader) remains
the best generalizer. The policy's one clear adaptive win is
world 06 at budget 12 (+0.91 vs +0.13): there the binding
budget makes test_only stop before the discriminating tests,
and the policy's learned order reaches them.

## Capability: the full-train policy, played live

Trained on all 15 worlds and played through the real harness
(60 live episodes, `step10/runs/`; baselines live at budget
12). **All 30 learned-policy episodes reproduce their offline
verdicts exactly** — hits, partials, alarms and cost — so the
live machinery and the offline learner are the same game.

| | learned@12 | learned@30 | test_only@12 | spec_reader@12 |
|---|---|---|---|---|
| Worlds hit (of 15) | **12** | **12** | 4 | 5 |
| False alarms (total) | **0** | **0** | 2 | 2 |
| Total cost | **117** | 126 | 172 | 162 |

In-sample, the policy is everything the design hoped: it hits
the dead-knob worlds test_only misattributes (10, 11, 12),
hits 14, and on the spec worlds plays the line *read (1) →
C1 (3) → C5 (3) → indict the document* — a hit at cost 7
where spec_reader pays 28–30. It misses only world 00 (runs a
few tests, finds no deviation, correctly declines to invent a
report — the six findings stay invisible, as they are to
every strategy that trusts the suite) and world 13 (silent by
construction), with world 05 at its known partial ceiling.
test_only's collapse from 6 hits (budget 30, Step 9) to 4
(budget 12) confirms the budget binds exactly as designed.

The distance between the two tables **is** Step 10's result:
in-sample mean reward +0.97 against held-out +0.01 measures
how much of the policy is memorized defect signatures versus
transferable investigation skill — at 15 worlds, nearly all
of it is memorization. That is a property of the benchmark's
size, now quantified, and it names the honest next moves if
the line is continued: generate worlds in families (tens per
defect class, so states populate), give the state features of
the *evidence* rather than test identities, or put an LLM
agent — whose prior knowledge substitutes for the missing
worlds — into the same harness, against these same baselines
and this same judge.

## State

Steps 1–10 are complete: a verified lab, six genuine findings
in a widely used open-source UART, a 15-world benchmark with
sealed ground truth, a validated harness, scripted baselines,
and a learned policy whose generalization gap is measured
rather than asserted. All artifacts live step by step under
`~/workspace/verifagent-rl-review/` (`step2`–`step10` docs at
its root, code and episode logs in each step's folder).
