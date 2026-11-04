# ============================================================
# run_episode.py - Step 8: run one episode from the shell
# Belongs to: Step 8 design (step8_harness_design_v1.md)
#
# Usage:
#   python3 run_episode.py --world 04 --player test_only
#   python3 run_episode.py --world 10 --player test_only --budget 20
# Prints the judge's verdict; the full episode log lands in
# step8/runs/<run_id>/episode_log.json.
# ============================================================
import argparse
import json

from harness import Episode
from players import PLAYERS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True)
    ap.add_argument("--player", required=True, choices=sorted(PLAYERS))
    ap.add_argument("--budget", type=int, default=30)
    args = ap.parse_args()

    ep = Episode(args.world, budget=args.budget)
    info = PLAYERS[args.player](ep)
    verdict = ep.finish()
    print(json.dumps({"player": args.player, **info,
                      "verdict": verdict,
                      "log": str(ep.run_dir / "episode_log.json")},
                     indent=2))


if __name__ == "__main__":
    main()
