import json, os
from pathlib import Path
from rich import print

from agent.prompt import SYSTEM, make_prompt
from agent.llm_local import LocalLLM
from agent.eval_one import run_sim, coverage_value, read_text, eval_diff, ROOT, PLAN

def main(k=4, temperature=0.8):
    # baseline run
    run_sim()
    base_cov, base_rep = coverage_value()
    plan_text = read_text(PLAN)
    cov_json = json.dumps(base_rep, indent=2)

    llm = LocalLLM()
    prompt = make_prompt(plan_text, cov_json)

    cands = []
    for i in range(k):
        diff = llm.generate_diff(SYSTEM, prompt, temperature=temperature, top_p=0.9)
        res = eval_diff(diff, baseline_cov=base_cov)
        cands.append({"diff": diff, **res})
        print(f"[{i}] ok={res['ok']} reward={res['reward']:.3f} cov={res['coverage']:.3f}")

    best = max(cands, key=lambda x: x["reward"])
    print("\nBEST:")
    print(best["diff"])
    print({"reward": best["reward"], "coverage": best["coverage"], "missed": best.get("report", {}).get("missed_bins", [])[:10]})

if __name__ == "__main__":
    main()
