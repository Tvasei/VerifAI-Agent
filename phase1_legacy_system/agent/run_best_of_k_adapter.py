# agent/run_best_of_k_adapter.py
import json
import re
from rich import print

from agent.prompt import SYSTEM, make_prompt
from agent.llm_local_adapter import LocalLLMAdapter
from agent.eval_one import run_sim, coverage_value, read_text, eval_plan_yaml, PLAN

def extract_yaml(text: str) -> str:
    """Extracts pure YAML and fixes common indentation mistakes."""
    # Matches ```yaml, takes everything until ``` OR end of string ($)
    match = re.search(r'```(?:yaml)?\n(.*?)(?:\n```|$)', text, re.DOTALL)
    if match:
        text = match.group(1)
        
    # Fallback: strip any stray backticks or tags just in case
    text = text.replace("```yaml", "").replace("```", "")
    text = text.replace("BEGIN_PLAN_YAML", "").replace("END_PLAN_YAML", "")
    
    # AUTO-FIXER: If the model forgets to indent parameters, force them over 2 spaces.
    for param in ["count", "cycles", "bytes", "data"]:
        text = text.replace(f"\n  {param}:", f"\n    {param}:")
        
    return text.strip()

def main(k=4):
    run_sim()
    base_cov, base_rep = coverage_value()
    plan_text = read_text(PLAN)
    cov_json = json.dumps(base_rep, indent=2)

    llm = LocalLLMAdapter()
    prompt = make_prompt(plan_text, cov_json)
    
    # PROMPT INJECTION: Strongly remind the model about YAML indentation
    prompt += (
        "\n\nCRITICAL YAML RULE: When adding parameters to an action in the stimulus list, "
        "you MUST indent them under the action. "
        "Example:\n  - action: loopback_send_random\n    count: 16\n    cycles: 2"
    )

    cands = []
    for i in range(k):
        raw_output = llm.generate_diff(
            SYSTEM, 
            prompt, 
            temperature=0.2, 
            top_p=0.95,
            max_new_tokens=512
        )
        
        clean_yaml = extract_yaml(raw_output)
        res = eval_plan_yaml(clean_yaml, baseline_cov=base_cov)
        cands.append({"diff": clean_yaml, "raw": raw_output, **res})
        
        print(f"[{i}] ok={res['ok']} reward={res['reward']:.3f} cov={res['coverage']:.3f}")
        if not res['ok']:
            print(f"    Error: {res.get('error', 'Unknown error')}")

    best = max(cands, key=lambda x: x["reward"])
    print("\nBEST (adapter):")
    print(best["diff"])
    print({"reward": best["reward"], "coverage": best["coverage"], "missed": best.get("report", {}).get("missed_bins", [])[:10]})

if __name__ == "__main__":
    main()