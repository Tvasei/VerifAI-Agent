# ============================================================
# run_live14.py - Step 14: live confirmation through the
# real Step 13 harness (Episode13, real simulations).
#
#   python3 run_live14.py [--budgets 12,30]
#
# Plays the exported full-train policies on every world.
# Results in step14/live_results14.json, episode folders in
# step14/runs/. Resumable (finished episodes are skipped).
#
# The protocol's check: each live verdict must EQUAL its
# offline in-sample verdict (insample_results14.json) on
# hits / partials / partial_credit / false alarms / cost,
# and the gate must have rejected NOTHING (the policy files
# only gate-legal reports, by construction). Any mismatch
# is printed as MISMATCH, never silently absorbed.
# ============================================================
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step11"))
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(ROOT / "step13"))
sys.path.insert(0, str(HERE))

from harness13 import Episode13  # noqa: E402
from policy_player14 import player_for_budget  # noqa: E402

WORLDS = ["00", "01", "02", "03", "04", "05", "06", "07",
          "10", "11", "12", "13", "14", "15", "16"]
OUT = HERE / "live_results14.json"
RUNS = HERE / "runs"
INSAMPLE = json.loads((HERE / "insample_results14.json")
                      .read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--budgets", default="12,30")
    ap.add_argument("--worlds", default=",".join(WORLDS))
    args = ap.parse_args()
    RUNS.mkdir(exist_ok=True)
    results = (json.loads(OUT.read_text()) if OUT.exists()
               else {})
    players = {}
    for budget in [int(b) for b in args.budgets.split(",")]:
        for wid in args.worlds.split(","):
            key = f"learned14@world_{wid}@budget_{budget}"
            if key in results:
                print(f"skip {key}", flush=True)
                continue
            if budget not in players:
                players[budget] = player_for_budget(budget)
            ep = Episode13(wid, budget=budget)
            t0 = time.time()
            info = players[budget](ep)
            verdict = ep.finish()
            dest = RUNS / ep.run_id
            shutil.move(str(ep.run_dir), str(dest))
            ref = INSAMPLE[f"{wid}@{budget}"]["verdict"]
            fields = ("hits", "partials", "partial_credit",
                      "false_alarms", "total_cost")
            same = all(verdict[f] == ref[f] for f in fields)
            note = "offline-match OK" if same else \
                "MISMATCH vs offline!"
            if info.get("gate_rejections"):
                note += f" GATE-REJECTED x" \
                        f"{info['gate_rejections']}!"
            results[key] = {"config": "learned14", "world": wid,
                            "budget": budget, "verdict": verdict,
                            "info": info,
                            "seconds": round(time.time() - t0, 1),
                            "offline_match": note}
            OUT.write_text(json.dumps(results, indent=2))
            v = verdict
            print(f"{key}: hits={v['hits']} "
                  f"partials={v['partials']} "
                  f"credit={v.get('partial_credit')} "
                  f"alarms={v['false_alarms']} "
                  f"cost={v['total_cost']} {note} "
                  f"[{results[key]['seconds']}s]", flush=True)
    print(f"LIVE COMPLETE: {len(results)} episodes")


if __name__ == "__main__":
    main()
