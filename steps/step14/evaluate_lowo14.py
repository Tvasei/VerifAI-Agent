# ============================================================
# evaluate_lowo14.py - Step 14: leave-one-world-out
# evaluation under judge v1.3.
#
#   python3 evaluate_lowo14.py [--worlds 04] [--budgets 12,30]
#
# For every held-out world: train the policy on the other
# 14 worlds (learn_policy14.Learner), then execute it
# counterfactually on the held-out world's recorded
# outcomes (dataset14.json) through the SAME Policy.act
# code path the live player uses. Baselines (test_only,
# spec_reader) are simulated on the same recorded outcomes
# and scored by the same judge, so every comparison is
# paired and exact. Writes step14/lowo_results14.json.
# ============================================================
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(ROOT / "step13"))
sys.path.insert(0, str(HERE))

from harness import TEST_META, tests_for_flavor  # noqa: E402
from learn_policy14 import (DATASET, Learner, checker_report_for,  # noqa: E402
                            report_for, reward_of,
                            spec_report_for, verdict_of)

ALL_WORLDS = sorted(DATASET)
MAX_ROWS = 12


def execute_policy(policy, wid, budget):
    """Walk a policy over one world's recorded outcomes;
    return (verdict, reward, actions_taken). Mirrors
    policy_player14's live decisions exactly."""
    w = DATASET[wid]
    flavor = w["flavor"]
    sav = bool(w["spec_excerpt"])
    eav = bool(w["env_avail"])
    run_out, sread, eread, spent = {}, False, False, 0
    taken = []
    while True:
        action = policy.act(flavor, run_out, sav, sread, eav,
                            eread, budget - spent)
        kind = action["type"]
        if kind == "run":
            tid = action["test"]
            if tid in run_out or \
                    TEST_META[tid][3] > budget - spent:
                kind = "default"
            else:
                run_out[tid] = ("D" if w["tests"][tid]
                                ["deviation"] else "P")
                spent += TEST_META[tid][3]
                taken.append(f"run {tid}")
                continue
        if kind == "read_spec" and sav and not sread \
                and budget - spent >= 1:
            sread, spent = True, spent + 1
            taken.append("read spec")
            continue
        if kind == "read_env" and eav and not eread \
                and budget - spent >= 1:
            eread, spent = True, spent + 1
            taken.append("read env")
            continue
        if kind == "report":
            devs = [t for t, o in run_out.items()
                    if o == "D"
                    and len(TEST_META[t][4]) <= MAX_ROWS]
            reports = [report_for(t, action["kinds"].get(
                t, "dut")) for t in devs]
            if action.get("spec_report") and sread:
                sr = spec_report_for(wid, set(run_out))
                if sr:
                    reports.append(sr)
            if action.get("checker_report") and eread:
                cr = checker_report_for(wid, set(run_out))
                if cr:
                    reports.append(cr)
            taken.append("report")
            return (verdict_of(wid, reports, spent),
                    reward_of(wid, reports, spent), taken)
        devs = [t for t, o in run_out.items() if o == "D"
                and len(TEST_META[t][4]) <= MAX_ROWS]
        if devs and kind != "finish":
            reports = [report_for(t, "dut") for t in devs]
            taken.append("default-report")
            return (verdict_of(wid, reports, spent),
                    reward_of(wid, reports, spent), taken)
        taken.append("finish")
        return (verdict_of(wid, [], spent),
                reward_of(wid, [], spent), taken)


def simulate_baseline(name, wid, budget):
    """test_only / spec_reader replayed on recorded outcomes
    under a binding budget, their reports gate-filtered the
    same way (deviation reports only, <= 12 rows)."""
    w = DATASET[wid]
    spent, read = 0, False
    if name == "spec_reader" and w["spec_excerpt"]:
        read, spent = True, 1
    run_out = {}
    for tid in tests_for_flavor(w["flavor"]):
        cost = TEST_META[tid][3]
        if spent + cost > budget:
            continue
        spent += cost
        run_out[tid] = ("D" if w["tests"][tid]["deviation"]
                        else "P")
    devs = [t for t, o in run_out.items() if o == "D"
            and len(TEST_META[t][4]) <= MAX_ROWS]
    reports = [report_for(t, "dut") for t in devs]
    if name == "spec_reader" and read and not devs:
        sr = spec_report_for(wid, set(run_out))
        if sr:
            reports.append(sr)
    return (verdict_of(wid, reports, spent),
            reward_of(wid, reports, spent))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worlds", default=",".join(ALL_WORLDS))
    ap.add_argument("--budgets", default="12,30")
    args = ap.parse_args()
    worlds = args.worlds.split(",")
    budgets = [int(b) for b in args.budgets.split(",")]
    out_path = HERE / "lowo_results14.json"
    results = (json.loads(out_path.read_text())
               if out_path.exists() else {})
    for wid in worlds:
        for budget in budgets:
            key = f"world_{wid}@budget_{budget}"
            if key in results:
                print(f"skip {key}", flush=True)
                continue
            t0 = time.time()
            train = [w for w in ALL_WORLDS if w != wid]
            policy = Learner(train, budget).learn()
            v, r, taken = execute_policy(policy, wid, budget)
            row = {"world": wid, "budget": budget,
                   "learned": {"verdict": v, "reward": r,
                               "actions": taken}}
            for base in ("test_only", "spec_reader"):
                bv, br = simulate_baseline(base, wid, budget)
                row[base] = {"verdict": bv, "reward": br}
            results[key] = row
            out_path.write_text(json.dumps(results, indent=2))
            print(f"{key}: learned r={r:+.2f} "
                  f"(h{v['hits']} p{v['partials']} "
                  f"a{v['false_alarms']}) | "
                  f"test_only r={row['test_only']['reward']:+.2f}"
                  f" | spec_reader "
                  f"r={row['spec_reader']['reward']:+.2f} "
                  f"[{time.time() - t0:.0f}s]", flush=True)
    print("LOWO done:", len(results), "cells")


if __name__ == "__main__":
    main()
