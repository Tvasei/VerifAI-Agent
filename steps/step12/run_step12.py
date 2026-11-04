# ============================================================
# run_step12.py - Step 12: play the LLM agent (prompt v2,
# input v2, filing gate, judge v1.2) on the Step 7 worlds.
#
#   python3 run_step12.py --adapter mock
#   python3 run_step12.py --adapter local \
#       --model Qwen/Qwen2.5-Coder-3B-Instruct
#   python3 run_step12.py --adapter api \
#       --base-url https://api.openai.com/v1 --model <id>
#
# Same protocol as Step 11's runner: verdicts land in
# step12/step12_results.json after every episode
# (resumable, finished episodes are skipped); episode
# folders land in step12/runs/ with a transcript beside
# each. Send step12/runs/ and step12_results.json back
# for the comparison write-up.
# ============================================================
import argparse
import json
import shutil
import sys
import time
from pathlib import Path

STEP12 = Path(__file__).resolve().parent
ROOT = STEP12.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step11"))
sys.path.insert(0, str(STEP12))
from harness12 import Episode12  # noqa: E402
import llm_player12  # noqa: E402
import llm_player  # noqa: E402  (adapters live there)

ALL_WORLDS = ["00", "01", "02", "03", "04", "05", "06", "07",
              "10", "11", "12", "13", "14", "15", "16"]
OUT = STEP12 / "step12_results.json"
RUNS = STEP12 / "runs"


def build_adapter(args):
    if args.adapter == "mock":
        return llm_player.MockAdapter()
    if args.adapter == "local":
        return llm_player.TransformersAdapter(
            model_name=args.model)
    return llm_player.OpenAICompatAdapter(
        base_url=args.base_url, model=args.model)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default="mock",
                    choices=["mock", "local", "api"])
    ap.add_argument("--model",
                    default="Qwen/Qwen2.5-Coder-3B-Instruct")
    ap.add_argument("--base-url", default="")
    ap.add_argument("--worlds", default=",".join(ALL_WORLDS))
    ap.add_argument("--budgets", default="12,30")
    args = ap.parse_args()
    RUNS.mkdir(exist_ok=True)
    results = (json.loads(OUT.read_text()) if OUT.exists()
               else {})
    adapter = None
    for wid in args.worlds.split(","):
        for budget in [int(b) for b in
                       args.budgets.split(",")]:
            key = f"{args.adapter}@world_{wid}@budget_{budget}"
            if key in results:
                print(f"skip {key}", flush=True)
                continue
            if adapter is None:
                adapter = build_adapter(args)
            if hasattr(adapter, "reset"):
                adapter.reset()
            ep = Episode12(wid, budget=budget)
            t0 = time.time()
            info, convo = llm_player12.llm_player12(ep, adapter)
            verdict = ep.finish()
            dest = RUNS / ep.run_id
            shutil.move(str(ep.run_dir), str(dest))
            (RUNS / f"{ep.run_id}_transcript.json").write_text(
                json.dumps({"world": wid, "budget": budget,
                            "adapter": adapter.name,
                            "model": getattr(adapter,
                                             "model_name",
                                             getattr(adapter,
                                                     "model",
                                                     "")),
                            "system":
                                llm_player12.SYSTEM_PROMPT12,
                            "conversation": convo}, indent=1))
            results[key] = {"adapter": args.adapter,
                            "world": wid, "budget": budget,
                            "verdict": verdict, "info": info,
                            "seconds": round(time.time() - t0, 1)}
            OUT.write_text(json.dumps(results, indent=2))
            v = verdict
            print(f"{key}: hits={v['hits']} "
                  f"partials={v['partials']} "
                  f"alarms={v['false_alarms']} "
                  f"cost={v['total_cost']} "
                  f"[{results[key]['seconds']}s]", flush=True)
    print(f"STEP12 RUN COMPLETE: {len(results)} episodes")


if __name__ == "__main__":
    main()
