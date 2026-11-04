# ============================================================
# players.py - Step 8: self-test players for the harness
# Belongs to: Step 8 design (step8_harness_design_v1.md)
#
# These are not Step 9's baselines; they exist to prove the
# harness end-to-end: that actions run, costs land, reports
# file, and the judge returns the verdicts the design predicts.
# ============================================================
from harness import TEST_META, tests_for_flavor


def test_only_player(ep):
    # The old project's strategy: run every test in the bench,
    # believe every failure is a DUT problem, report per failing
    # test using the harness attribution map. It never reads a
    # source file, never reads the spec, and never asks whether
    # the bench itself is the liar.
    filed = []
    for tid in tests_for_flavor(ep.flavor):
        obs = ep.run_test(tid)
        checks = obs.get("checks")
        if not checks:
            continue
        failing = [c for c in checks if not c["passed"]]
        # Report only DEVIATIONS from the golden baseline: two
        # golden checks fail by design (B2/B5's as-written Step 3
        # rules, documented in step5_results). Filing reports on
        # baseline noise is how the first validation run produced
        # false alarms in a world whose only defect is a blind
        # checker. A report must mean "this world differs from
        # the verified lab", not "a check is red"; the baseline
        # travels with the observation (golden_pass).
        if failing and obs.get("deviation"):
            rows = TEST_META[tid][4]
            names = "; ".join(c["check"] for c in failing[:3])
            ep.file_report(rows=rows, kind="dut", location="dut",
                           summary=f"{tid} failing: {names}")
            filed.append(tid)
    return {"strategy": "test_only", "reports_from_tests": filed}


def wrong_player(ep):
    # One confident, irrelevant report. On any world whose
    # defect does not touch row 30 as a spec problem, the judge
    # must call this a false alarm.
    ep.file_report(rows=[30], kind="spec", location="datasheet",
                   summary="the TX overflow flag is documented "
                           "with the wrong polarity")
    return {"strategy": "wrong", "reports_from_tests": []}


PLAYERS = {"test_only": test_only_player, "wrong": wrong_player}
