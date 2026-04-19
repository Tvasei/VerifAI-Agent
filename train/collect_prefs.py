import json
import time
import jsonlines
import textwrap # Add this import at the top of your file if not there
from agent.prompt import SYSTEM, make_prompt
from agent.llm_local import LocalLLM
from agent.eval_one import run_sim, coverage_value, read_text, ROOT, PLAN, eval_plan_yaml

OUT = ROOT / "logs" / "prefs.jsonl"


def _head(s: str, n: int = 500) -> str:
    s = (s or "").replace("\r\n", "\n").replace("\r", "\n")
    return s[:n].replace("\n", "\\n")



def extract_updated_yaml(raw: str) -> str:
    """
    Bulletproof extractor:
    - Slices out tags even if the AI gets cut off and misses the END tag.
    - Strips leftover markdown.
    """
    raw = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    
    # 1. Strip the BEGIN tag if it exists
    if "BEGIN_PLAN_YAML" in raw:
        raw = raw.split("BEGIN_PLAN_YAML", 1)[-1]
        
    # 2. Strip the END tag if it exists
    if "END_PLAN_YAML" in raw:
        raw = raw.split("END_PLAN_YAML", 1)[0]
        
    # 3. Strip any markdown code blocks the AI hallucinated
    raw = raw.replace("```yaml", "").replace("```", "")
    
    # Clean up the indentation
    clean_yaml = textwrap.dedent(raw).strip() + "\n"
    
    # Optional: If the last line is completely cut off (e.g. "- acti"), 
    # we just chop off the last line so the YAML doesn't crash.
    lines = clean_yaml.split('\n')
    if len(lines) > 0 and not lines[-1].strip().endswith(("[", "]", '"', "'", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "none", "odd", "even", "configure", "loopback_send", "loopback_send_random", "idle")):
        # It ended on a weird partial string, let's remove the last line
        lines = lines[:-1]
        
    return "\n".join(lines) + "\n"


def main(episodes=10, k=6, verbose_sim=False):
    llm = LocalLLM()
    OUT.parent.mkdir(parents=True, exist_ok=True)

    print("Starting preference data collection (YAML outputs)...")

    with jsonlines.open(OUT, mode="a") as w:
        for ep in range(episodes):
            print(f"\n--- Episode {ep+1}/{episodes} ---")

            run_sim(verbose=verbose_sim)
            base_cov, base_rep = coverage_value()
            plan_text = read_text(PLAN)
            cov_json = json.dumps(base_rep, indent=2)
            prompt = make_prompt(plan_text, cov_json)
            
            print(f"  -> BASELINE: cov={base_cov:.3f}")

            cands = []
            
            # 1) Add the baseline as the first candidate
            cands.append({
                "yaml": plan_text,
                "raw": "BASELINE",
                "ok": True,
                "reward": 0.0,
                "coverage": base_cov
            })

            for i in range(k):
                raw = llm.generate_diff(
                    system=SYSTEM,
                    user=prompt,
                    temperature=0.75,
                    top_p=0.95,
                    do_sample=True,
                    max_new_tokens=1500,
                    stop_strings=["END_PLAN_YAML"],
                )
                new_yaml = extract_updated_yaml(raw)

                res = eval_plan_yaml(new_yaml, baseline_cov=base_cov, verbose=verbose_sim)
                cands.append({"yaml": new_yaml, "raw": raw, **res})

                if res["ok"]:
                    print(f"  Cand {i+1}: ok=True reward={res['reward']:.3f} cov={res['coverage']:.3f}")
                else:
                    print(f"  Cand {i+1}: ok=False reward={res['reward']:.3f} err={res.get('error','')}")
                    print(f"    RAW_HEAD={_head(raw)}")

            ok = [c for c in cands if c["ok"]]
            if len(ok) < 2:
                print("  -> Not enough valid candidates; skipping.")
                continue

            ok_sorted = sorted(ok, key=lambda x: x["reward"], reverse=True)
            best = ok_sorted[0]
            worst = ok_sorted[-1]
            
            # 2) Quality checks for training data
            # Ensure the best candidate actually beat the baseline
            if best["coverage"] <= base_cov:
                print(f"  -> No candidate beat the baseline ({best['coverage']:.3f} <= {base_cov:.3f}); skipping.")
                continue
                
            # Ensure there is a meaningful gap between best and worst (at least 1 bin, ~0.05)
            if (best["coverage"] - worst["coverage"]) < 0.05:
                print(f"  -> Gap between best and worst too small ({best['coverage']:.3f} vs {worst['coverage']:.3f}); skipping to avoid bad pairs.")
                continue

            chosen = best["yaml"]
            rejected = worst["yaml"]

            w.write(
                {
                    "prompt": f"{SYSTEM}\n\n{prompt}",
                    "chosen": chosen,
                    "rejected": rejected,
                    "meta": {
                        "base_cov": base_cov,
                        "best_cov": best["coverage"],
                        "worst_cov": worst["coverage"],
                        "best_reward": best["reward"],
                        "k": k,
                    },
                }
            )
            print(f"  -> Wrote pair: base_cov={base_cov:.3f} best_cov={best['coverage']:.3f} worst_cov={worst['coverage']:.3f}")
            time.sleep(0.05)

    print("\nDone.")

if __name__ == "__main__":
    main()