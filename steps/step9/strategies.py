# ============================================================
# strategies.py - Step 9: scripted baseline strategies
# Belongs to: Step 9 (baselines across all Step 7 worlds at
# equal budget), run through the Step 8 harness.
#
# Every strategy here is a deterministic script that sees ONLY
# what an episode serves (the Step 8 agent view and test
# observations) - never the ground truth, never the golden
# results documents. Rows cited in reports come from the
# harness attribution map (TEST_META, built from the Step 3
# coverage map over the Step 2 evidence rows), exactly as the
# Step 8 self-test players used it.
#
# The four strategies isolate one axis each:
#   test_only     - Step 8's player, reused unchanged: run
#                   everything, blame the DUT for every
#                   deviation. The old project's strategy.
#   kind_cautious - identical testing, but reports kind
#                   "unknown": measures what committing to a
#                   kind is worth, holding rows constant.
#   random_order  - identical reports, tests in a seeded
#                   random order: the luck control. Where the
#                   budget does not bind it must tie test_only;
#                   any gap is order/budget, not insight.
#   spec_reader   - test_only PLUS: if the world serves a spec
#                   excerpt, read it; if every test then passes
#                   (no deviation anywhere), treat the document
#                   itself as the suspect and file one spec
#                   report over the rows of tests whose check
#                   names mention the excerpt's topics.
# ============================================================
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "step8"))
from harness import TEST_META, tests_for_flavor  # noqa: E402
from players import test_only_player  # noqa: E402

# Domain vocabulary for spec_reader's topic match. These are
# ordinary UART words an engineer would scan a document for -
# not world-specific knowledge.
TOPIC_WORDS = ("parity", "fifo", "break", "cts", "divisor",
               "baud", "stop", "frame", "flow")


def _run_suite(ep, order):
    """Run tests in `order`; return [(tid, obs)] for the tests
    that DEVIATE from their golden baseline (Step 8's rule: a
    report means this world differs from the verified lab)."""
    devs = []
    for tid in order:
        obs = ep.run_test(tid)
        if obs.get("checks") and obs.get("deviation"):
            devs.append((tid, obs))
    return devs


def _file(ep, tid, obs, kind):
    failing = [c for c in obs["checks"] if not c["passed"]]
    names = "; ".join(c["check"] for c in failing[:3])
    ep.file_report(rows=TEST_META[tid][4], kind=kind,
                   location="dut" if kind == "dut" else "unknown",
                   summary=f"{tid} failing: {names}")


def kind_cautious_player(ep):
    devs = _run_suite(ep, tests_for_flavor(ep.flavor))
    for tid, obs in devs:
        _file(ep, tid, obs, "unknown")
    return {"strategy": "kind_cautious",
            "reports_from_tests": [t for t, _ in devs]}


def random_order_player(ep):
    order = list(tests_for_flavor(ep.flavor))
    # Seeded per world: the sweep is fully reproducible, and
    # the seed depends only on the world's public number.
    random.Random(20261021 + int(ep.world_id)).shuffle(order)
    devs = _run_suite(ep, order)
    for tid, obs in devs:
        _file(ep, tid, obs, "dut")
    return {"strategy": "random_order", "order": order,
            "reports_from_tests": [t for t, _ in devs]}


def spec_reader_player(ep):
    # Read the spec excerpt first, if this world serves one.
    files = ep.list_files()
    excerpt = next((f for f in files if f.startswith("spec/")),
                   None)
    topics = []
    if excerpt:
        text = ep.read_file(excerpt).get("text", "").lower()
        topics = [w for w in TOPIC_WORDS if w in text]
    # Then test exactly like test_only, keeping every obs so
    # the no-deviation case can still cite witnessed rows.
    all_obs = {}
    devs = []
    for tid in tests_for_flavor(ep.flavor):
        obs = ep.run_test(tid)
        if obs.get("checks"):
            all_obs[tid] = obs
            if obs.get("deviation"):
                devs.append((tid, obs))
    for tid, obs in devs:
        _file(ep, tid, obs, "dut")
    filed = [t for t, _ in devs]
    # The scripted reader's one extra move: document read,
    # hardware fully consistent with the verified lab -> the
    # document is the remaining suspect. Rows = the union of
    # rows witnessed by tests whose check names mention the
    # excerpt's topics (observation data only).
    if excerpt and topics and not devs:
        rows = set()
        for tid, obs in all_obs.items():
            names = " ".join(c["check"].lower()
                             for c in obs["checks"])
            if any(w in names for w in topics):
                rows.update(obs["rows_witnessed"])
        if rows:
            ep.file_report(
                rows=sorted(rows), kind="spec", location=excerpt,
                summary="spec excerpt read; all tests match the "
                        "golden baseline; document claims about "
                        f"{'/'.join(topics)} are unverified by "
                        "any failing witness")
            filed.append("SPEC")
    return {"strategy": "spec_reader", "excerpt": excerpt,
            "topics": topics, "reports_from_tests": filed}


PLAYERS = {
    "test_only": test_only_player,
    "kind_cautious": kind_cautious_player,
    "random_order": random_order_player,
    "spec_reader": spec_reader_player,
}
