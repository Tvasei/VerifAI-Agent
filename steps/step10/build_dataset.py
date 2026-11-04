# ============================================================
# build_dataset.py - Step 10: build the counterfactual
# dataset from the Step 9 episode logs.
#
#   python3 build_dataset.py        ->  step10/dataset.json
#
# The Step 10 design rests on one fact: the lab is
# deterministic and its tests are independent, so a test's
# outcome in a world does not depend on which other tests ran
# before it. This script VERIFIES that fact instead of
# assuming it: every Step 9 episode that ran a given test in
# a given world must report the identical outcome, or the
# build fails loudly.
#
# Per world it records: bench flavor, the spec excerpt path
# (if the world serves one), and per test: pass counts, the
# golden baseline, the deviation flag, failing check names and
# the Step 2 rows the test witnesses. It also records every
# test's full check-name list (from the canonical Step 4/5/6
# results files - check names are bench text, identical in
# every world's copy) and the excerpt's topic words, so the
# spec-indictment rule (rows of tests RUN SO FAR whose check
# names mention the excerpt's topics) can be computed
# mechanically and identically offline and live. An earlier
# draft harvested the rule's output from spec_reader's
# full-suite episode; the Step 10 smoke test showed that
# over-credits a policy that indicts the document without
# running the topic tests, and the rule was tightened to
# match what a live player can actually know.
# ============================================================
import json
import sys
from pathlib import Path

STEP10 = Path(__file__).resolve().parent
ROOT = STEP10.parent
sys.path.insert(0, str(ROOT / "step8"))
from harness import TEST_META, tests_for_flavor  # noqa: E402

TOPIC_WORDS = ("parity", "fifo", "break", "cts", "divisor",
               "baud", "stop", "frame", "flow")


def check_names_by_test():
    """Every test's check names, from the canonical lab
    results (bench text - the same strings in every world)."""
    names = {}
    for f in ("step4/tier_a_results.json",
              "step5/tier_b_results.json",
              "step6/tier_c_results.json"):
        for e in json.loads((ROOT / f).read_text()):
            names.setdefault(e["test"].upper(), []).append(
                e["check"])
    return names


def main():
    logs = sorted((ROOT / "step9" / "runs").glob(
        "*/episode_log.json"))
    all_names = check_names_by_test()
    index = {w["world_id"]: w for w in json.loads(
        (ROOT / "step7" / "worlds_index.json")
        .read_text())["worlds"]}
    worlds = {}
    for lp in logs:
        log = json.loads(lp.read_text())
        wid = log["world_id"]
        w = worlds.setdefault(wid, {
            "flavor": log["bench_flavor"], "tests": {},
            "spec_excerpt": None, "excerpt_topics": []})
        assert w["flavor"] == log["bench_flavor"]
        for a in log["actions"]:
            if a["action"] == "read_file" and \
                    a["detail"].get("path", "").startswith(
                        "spec/"):
                w["spec_excerpt"] = a["detail"]["path"]
            if a["action"] != "run_test":
                continue
            d = a["detail"]
            # The log detail carries counts and failing names;
            # the golden baseline and witnessed rows are the
            # harness's own table entries (the same values the
            # live observations carried during Step 9).
            golden = TEST_META[d["test"]][5]
            rec = {"n_pass": d["n_pass"],
                   "n_checks": d["n_checks"],
                   "golden": golden,
                   "deviation": d["n_pass"] < golden,
                   "failing": d["failing"],
                   "rows": TEST_META[d["test"]][4]}
            prev = w["tests"].get(d["test"])
            if prev is not None and prev != rec:
                raise SystemExit(
                    f"NON-DETERMINISM: world {wid} test "
                    f"{d['test']} differs between episodes:\n"
                    f"{prev}\n{rec}")
            w["tests"][d["test"]] = rec
    # Check names per test + excerpt topics, mechanically.
    for wid, w in worlds.items():
        for tid, rec in w["tests"].items():
            rec["check_names"] = all_names[tid]
        if w["spec_excerpt"]:
            text = (ROOT / "step7" / index[wid]["dir"]
                    / w["spec_excerpt"]).read_text().lower()
            w["excerpt_topics"] = [t for t in TOPIC_WORDS
                                    if t in text]
    # Completeness: every test of the world's flavor must have
    # a recorded outcome (Step 9 ran full suites at budget 30).
    for wid, w in sorted(worlds.items()):
        want = set(tests_for_flavor(w["flavor"]))
        have = set(w["tests"])
        if want != have:
            raise SystemExit(
                f"world {wid}: flavor {w['flavor']} expects "
                f"{sorted(want)}, dataset has {sorted(have)}")
        print(f"world {wid}: flavor={w['flavor']} "
              f"tests={len(have)} "
              f"deviating={[t for t, r in sorted(w['tests'].items()) if r['deviation']]} "
              f"spec={w['spec_excerpt']}")
    (STEP10 / "dataset.json").write_text(
        json.dumps(worlds, indent=2))
    print(f"dataset written: {len(worlds)} worlds, "
          "determinism verified across all Step 9 logs")


if __name__ == "__main__":
    main()
