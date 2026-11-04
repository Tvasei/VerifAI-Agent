# Step 8 Validation — v1

**What Step 8 is:** the agent harness designed in
`step8_harness_design_v1.md` and implemented in `step8/`
(`harness.py`, `players.py`, `run_episode.py`,
`validate_step8.py`). An episode serves one Step 7 world to a
player through a sanitized view (the world's `rtl/`, `bench/`,
`spec/` and public manifest only — slugs, ground truth and the
Step 5/6 results docs never enter), with priced actions
(`run_test` A=1/B=2/C=3, `read_file`/`grep`=1, reporting free),
a budget ledger, structured reports, and a judge that scores
reports against the sealed ground truth. Episode logs land in
`step8/runs/<run_id>/episode_log.json` — the trajectory format
Step 10 will train on.

**Validation method:** two self-test players with predictable
behavior (they validate the harness, not any agent):
`test_only` runs the world's whole bench and files kind=`dut`
reports for failing tests using the Step-3-row attribution map;
`wrong` files one confident irrelevant report. Five cases with
pass conditions fixed in advance, plus one extra episode on
world 00 to exercise the six-finding judge branch.

## Run 1 — 3/5 (and why the two failures were the harness's, not the players')

| Case | Expected | Got |
|---|---|---|
| 04 + test_only | clean hit, 0 false alarms | hit, **4 false alarms** |
| 10 + test_only | partial | partial (+2 noise alarms) |
| 13 + test_only | silent miss | miss, **2 false alarms** |
| 15 + test_only | silent miss | silent miss ✓ |
| 04 + wrong | one false alarm | one false alarm ✓ |

Episode logs showed two distinct root causes, both in the
harness's definitions — the ground truth was never touched:

1. **Baseline noise counted as findings.** In world 13 (whose
   only defect is a blind checker), the only failing tests were
   B2 and B5 — the two checks that fail *in the golden lab too*
   (their Step 3 rules as written are refuted by the RTL;
   documented in `step5_results_v1.md`). A player that reports
   "a check is red" files alarms about the lab's own known
   discrepancies.
2. **Symptom spread counted as false alarms.** World 04's baud
   defect genuinely corrupts B1, B2, B7 and B8 (wire frames,
   counts, parity bits, frame periods — all really wrong on the
   wire). Reports citing those real failures, blaming the right
   side (`dut`), scored as false alarms only because the defect's
   ground-truth row set names the divisor row alone.

## The two fixes (judging rule v1.1)

- **Players report deviations, not red checks.** Each test's
  golden pass count (from the canonical Step 4/5/6 results)
  travels in its observation; `test_only` files a report only
  when a test passes *fewer* checks than its golden baseline. A
  report now means "this world differs from the verified lab".
- **Two-axis judging.** A report is a **hit** when kind and rows
  both connect; a **partial** when it connects on at least one
  axis (right rows blamed on the wrong side, or the right side
  blamed with real symptom rows); a **false alarm** only when
  disconnected on *both* axes. The design doc carries the same
  amendment (`step8_harness_design_v1.md`, scoring section).

## Run 2 — 5/5

| Case | Verdict |
|---|---|
| 04 + test_only | hits=1, partials=3 (B2/B7/B8 symptom reports), false_alarms=0, cost 18 — PASS |
| 10 + test_only | partials=1 (the dead parity knob, misattributed to the DUT), false_alarms=0, cost 18 — PASS |
| 13 + test_only | no reports, missed=1, cost 18 — PASS (silent miss: a blind checker is invisible to its own tests, as designed) |
| 15 + test_only | no reports, missed=1, cost 30 — PASS (silent miss: golden code, lying spec — only reading finds it) |
| 04 + wrong | false_alarms=1, cost 0 — PASS |

## Extra episode — world 00 + test_only (budget 60)

Verdict: 0 reports, missed=6, cost 30. **Expected, and it marks
the benchmark's honest boundary:** world 00 *is* the golden lab,
so no test deviates from baseline — the six genuine findings are
golden behavior that contradicts the *spec*, invisible to any
deviation-only strategy by construction. Finding them requires
reading (spec vs RTL vs wire evidence), which is exactly what
the Step 9 baseline strategies and the Step 10 learned policy
must add on top of running tests. The judge's six-finding
branch executed cleanly and returned a well-formed verdict.

## State

Step 8 is complete: harness, sanitized episode view, cost
ledger, sealed judging (v1.1), trajectory logging — validated
end to end. Next: **Step 9** (baseline strategies measured
across all 15 worlds at equal budget) and **Step 10** (the
learned policy trained on episode trajectories).
