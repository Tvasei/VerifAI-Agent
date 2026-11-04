# ============================================================
# run_sweep.py - Step 9: run every baseline strategy on every
# Step 7 world at one equal budget and record the verdicts.
#
#   python3 run_sweep.py
#
# Results land in step9/sweep_results.json (written after every
# episode, so an interrupted sweep resumes where it stopped -
# episodes are deterministic). Episode folders are MOVED into
# step9/runs/ so each step keeps its own artifacts.
#
# Predictions, fixed before the first run (from the Step 7/8
# design documents):
#   - test_only hits most dut_bug worlds, scores partials on
#     the dead-knob worlds (10-12), and misses the blind
#     checkers (13-14), the spec worlds (15-16) and world 00.
#   - kind_cautious files the same rows with kind "unknown":
#     partials wherever test_only hits, no hits at all - the
#     measured price of not committing to a kind.
#   - random_order ties test_only wherever the budget does not
#     bind (single-tier worlds); any difference is world 00.
#   - spec_reader ties test_only on 13 worlds and is the only
#     scripted strategy with a mechanism that can hit 15/16.
# ============================================================
import json
import shutil
import sys
import time
from pathlib import Path

STEP9 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP9.parent / "step8"))
sys.path.insert(0, str(STEP9))
from harness import Episode  # noqa: E402
import strategies  # noqa: E402

WORLDS = ["00", "01", "02", "03", "04", "05", "06", "07",
          "10", "11", "12", "13", "14", "15", "16"]
BUDGET = 30
OUT = STEP9 / "sweep_results.json"
RUNS = STEP9 / "runs"


def main():
    RUNS.mkdir(exist_ok=True)
    results = (json.loads(OUT.read_text()) if OUT.exists()
               else {})
    for name, player in strategies.PLAYERS.items():
        for wid in WORLDS:
            key = f"{name}@world_{wid}"
            if key in results:
                print(f"skip {key}", flush=True)
                continue
            ep = Episode(wid, budget=BUDGET)
            t0 = time.time()
            info = player(ep)
            verdict = ep.finish()
            shutil.move(str(ep.run_dir), str(RUNS / ep.run_id))
            results[key] = {
                "strategy": name, "world": wid,
                "verdict": verdict, "info": info,
                "seconds": round(time.time() - t0, 1)}
            OUT.write_text(json.dumps(results, indent=2))
            v = verdict
            print(f"{key}: hits={v['hits']} "
                  f"partials={v['partials']} "
                  f"alarms={v['false_alarms']} "
                  f"missed={v['missed']} cost={v['total_cost']}",
                  flush=True)
    print(f"SWEEP COMPLETE: {len(results)} episodes")


if __name__ == "__main__":
    main()
