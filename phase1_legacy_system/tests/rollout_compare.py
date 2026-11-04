import json
import textwrap
from pathlib import Path
import matplotlib.pyplot as plt

from agent.prompt import SYSTEM, make_prompt
from agent.llm_local import LocalLLM
from agent.llm_local_adapter import LocalLLMAdapter

# CHANGED: We now import eval_plan_yaml instead of eval_diff
from agent.eval_one import run_sim, coverage_value, read_text, eval_plan_yaml, PLAN

ROOT = Path(__file__).resolve().parents[1]

def extract_updated_yaml(raw: str) -> str:
    """Bulletproof extractor to handle missing tags or markdown."""
    raw = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if "BEGIN_PLAN_YAML" in raw:
        raw = raw.split("BEGIN_PLAN_YAML", 1)[-1]
    if "END_PLAN_YAML" in raw:
        raw = raw.split("END_PLAN_YAML", 1)[0]
    raw = raw.replace("```yaml", "").replace("```", "")
    clean_yaml = textwrap.dedent(raw).strip() + "\n"
    
    lines = clean_yaml.split('\n')
    if len(lines) > 0 and not lines[-1].strip().endswith(("[", "]", '"', "'", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "none", "odd", "even", "configure", "loopback_send", "loopback_send_random", "idle")):
        lines = lines[:-1]
    return "\n".join(lines) + "\n"


def one_rollout(llm, steps=15, k=4, label="base"):
    covs = []
    for t in range(steps):
        run_sim()
        base_cov, base_rep = coverage_value()
        plan_text = read_text(PLAN)
        prompt = make_prompt(plan_text, json.dumps(base_rep, indent=2))

        best_cov = base_cov
        best_reward = -1e9
        best_diff = None

        for _ in range(k):
            raw_out = llm.generate_diff(SYSTEM, prompt, temperature=0.8, top_p=0.9)
            
            # Extract the pure YAML before evaluating
            new_yaml = extract_updated_yaml(raw_out)
            res = eval_plan_yaml(new_yaml, baseline_cov=base_cov)
            
            if res["reward"] > best_reward:
                best_reward = res["reward"]
                best_cov = res["coverage"]
                best_diff = new_yaml # Save the clean YAML

        covs.append(best_cov)
        print(f"{label} t={t} cov={best_cov:.3f} reward={best_reward:.3f}")
        
        # IMPORTANT: If the AI found a better plan, save it so the next iteration builds on it!
        if best_diff is not None and best_reward > 0:
            PLAN.write_text(best_diff, encoding="utf-8")

    return covs

def main():
    base = LocalLLM()
    adapter = LocalLLMAdapter()

    # Save the initial plan so both models start from the exact same baseline
    initial_plan = read_text(PLAN)

    print("\n--- Running Base Untrained LLM ---")
    cov_base = one_rollout(base, label="base")

    # Reset the plan back to the baseline before running the adapter
    PLAN.write_text(initial_plan, encoding="utf-8")

    print("\n--- Running Fine-Tuned Adapter LLM ---")
    cov_adpt = one_rollout(adapter, label="adapter")

    # Clean up by restoring the original plan
    PLAN.write_text(initial_plan, encoding="utf-8")

    # Generate the Graph
    plt.plot(cov_base, label="Base Model (Untrained)")
    plt.plot(cov_adpt, label="Adapter Model (Fine-Tuned)")
    plt.xlabel("Iteration Step")
    plt.ylabel("Hardware Coverage (%)")
    plt.title("Coverage vs Iteration (Base vs Fine-Tuned)")
    plt.legend()
    
    out = ROOT / "logs" / "compare.png"
    out.parent.mkdir(exist_ok=True)
    plt.savefig(out, dpi=160)
    print(f"\nSUCCESS! Graph saved to {out}")

if __name__ == "__main__":
    main()