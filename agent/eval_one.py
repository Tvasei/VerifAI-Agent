# agent/eval_one.py
import os, json, subprocess, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "plans" / "plan.yaml"
COV_OUT = ROOT / "logs" / "last_cov.json"


def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")


def run_sim(verbose: bool = False):
    env = os.environ.copy()
    env["PLAN_PATH"] = str(PLAN)
    env["COV_OUT"] = str(COV_OUT)

    # IMPORTANT: don't hide stderr/stdout while you debug
    if verbose:
        subprocess.check_call(["make", "-C", str(ROOT / "sim")], env=env)
    else:
        subprocess.check_call(
            ["make", "-C", str(ROOT / "sim")],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def coverage_value():
    rep = json.loads(read_text(COV_OUT))
    return float(rep["coverage"]), rep


class _PlanOverride:
    """Context manager: temporarily overwrite plans/plan.yaml then restore."""
    def __init__(self, new_text: str):
        self.new_text = (new_text or "").replace("\r\n", "\n").replace("\r", "\n")
        self.old_text = None

    def __enter__(self):
        self.old_text = read_text(PLAN)
        PLAN.write_text(self.new_text.rstrip() + "\n", encoding="utf-8")
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.old_text is not None:
            PLAN.write_text(self.old_text.rstrip() + "\n", encoding="utf-8")
        return False


def eval_plan_yaml(new_plan_yaml: str, baseline_cov: float, verbose: bool = False):
    """
    Evaluate a candidate that is FULL YAML text for plans/plan.yaml.
    Returns ok/reward/coverage/report or ok=False with error.
    """
    try:
        import yaml
        obj = yaml.safe_load(new_plan_yaml)
        if not isinstance(obj, dict) or "setup" not in obj or "stimulus" not in obj:
            raise ValueError("plan must be YAML mapping with keys including setup, stimulus")
        if not isinstance(obj["setup"], dict):
            raise ValueError("setup must be a mapping")
        if not isinstance(obj["stimulus"], list):
            raise ValueError("stimulus must be a list")
    except Exception as e:
        return {"ok": False, "reward": -3.0, "coverage": baseline_cov, "error": f"yaml_invalid: {e}"}

    with _PlanOverride(new_plan_yaml):
        try:
            run_sim(verbose=verbose)
            cov, rep = coverage_value()
            reward = (cov - baseline_cov) * 10.0
            return {"ok": True, "reward": reward, "coverage": cov, "report": rep}
        except Exception as e:
            return {"ok": False, "reward": -3.0, "coverage": baseline_cov, "error": str(e)}
