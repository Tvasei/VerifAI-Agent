# ============================================================
# insample14.py - Step 14: train the full-train policies
# (all 15 worlds) at budgets 12 and 30, export them
# (policy_full_12.json / policy_full_30.json), and execute
# them counterfactually on every world. The live run
# (run_live14.py) must bit-match these verdicts.
#
#   python3 insample14.py
# Writes step14/insample_results14.json.
# ============================================================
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

from evaluate_lowo14 import ALL_WORLDS, execute_policy  # noqa: E402
from learn_policy14 import Learner  # noqa: E402


def main():
    out = {}
    for budget in (12, 30):
        t0 = time.time()
        learner = Learner(ALL_WORLDS, budget)
        policy = learner.learn()
        (HERE / f"policy_full_{budget}.json").write_text(
            json.dumps(policy.to_json()))
        reads = sum(1 for a in learner.table.values()
                    if a["type"] in ("read_spec", "read_env"))
        print(f"budget {budget}: table {len(learner.table)} "
              f"states, {reads} read states "
              f"[{time.time() - t0:.0f}s]", flush=True)
        tot = 0.0
        for wid in ALL_WORLDS:
            v, r, taken = execute_policy(policy, wid, budget)
            out[f"{wid}@{budget}"] = {
                "verdict": v, "reward": r, "actions": taken}
            tot += r
            print(f"  world {wid}: r={r:+.2f} h={v['hits']} "
                  f"p={v['partials']} a={v['false_alarms']} "
                  f"cost={v['total_cost']} via {taken}",
                  flush=True)
        print(f"  IN-SAMPLE MEAN @{budget}: {tot / 15:+.3f}",
              flush=True)
    (HERE / "insample_results14.json").write_text(
        json.dumps(out, indent=2))
    print("insample written")


if __name__ == "__main__":
    main()
