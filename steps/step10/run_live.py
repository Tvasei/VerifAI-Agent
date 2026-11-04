# ============================================================
# run_live.py - Step 10: live confirmation through the real
# Step 8 harness.
#
#   python3 run_live.py
#
# Plays the exported full-train policies (budgets 12 and 30)
# and the two Step 9 baselines at budget 12 on every world,
# for real (simulations run; nothing is replayed). Results in
# step10/live_results.json, episode folders in step10/runs/.
# Resumable like the Step 9 sweep.
#
# The protocol's check: each learned-policy live verdict must
# EQUAL its offline in-sample counterfactual verdict
# (insample_results.json) on hits / partials / false alarms /
# cost. Any mismatch is a policy-player bug and is printed as
# MISMATCH, never silently absorbed.
# ============================================================
import json
import shutil
import sys
import time
from pathlib import Path

STEP10 = Path(__file__).resolve().parent
ROOT = STEP10.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step9"))
sys.path.insert(0, str(STEP10))
from harness import Episode  # noqa: E402
from strategies import PLAYERS as S9_PLAYERS  # noqa: E402
from policy_player import player_for_budget  # noqa: E402

WORLDS = ["00", "01", "02", "03", "04", "05", "06", "07",
          "10", "11", "12", "13", "14", "15", "16"]
OUT = STEP10 / "live_results.json"
RUNS = STEP10 / "runs"
INSAMPLE = json.loads((STEP10 / "insample_results.json")
                      .read_text())

CONFIGS = [("learned_12", 12, None), ("learned_30", 30, None),
           ("test_only_12", 12, "test_only"),
           ("spec_reader_12", 12, "spec_reader")]


def main():
    RUNS.mkdir(exist_ok=True)
    results = (json.loads(OUT.read_text()) if OUT.exists()
               else {})
    players = {}
    for name, budget, s9name in CONFIGS:
        for wid in WORLDS:
            key = f"{name}@world_{wid}"
            if key in results:
                continue
            if name not in players:
                players[name] = (player_for_budget(budget)
                                 if s9name is None
                                 else S9_PLAYERS[s9name])
            ep = Episode(wid, budget=budget)
            t0 = time.time()
            info = players[name](ep)
            verdict = ep.finish()
            shutil.move(str(ep.run_dir), str(RUNS / ep.run_id))
            note = ""
            if name.startswith("learned"):
                ref = INSAMPLE[f"{wid}@{budget}"]["verdict"]
                same = all(verdict[f] == ref[f] for f in
                           ("hits", "partials", "false_alarms",
                            "total_cost"))
                note = ("offline-match OK" if same else
                        "MISMATCH vs offline!")
            results[key] = {"config": name, "world": wid,
                            "verdict": verdict, "info": info,
                            "seconds": round(time.time() - t0, 1),
                            "offline_match": note}
            OUT.write_text(json.dumps(results, indent=2))
            v = verdict
            print(f"{key}: hits={v['hits']} "
                  f"partials={v['partials']} "
                  f"alarms={v['false_alarms']} "
                  f"cost={v['total_cost']} {note}", flush=True)
    print(f"LIVE COMPLETE: {len(results)} episodes")


if __name__ == "__main__":
    main()
