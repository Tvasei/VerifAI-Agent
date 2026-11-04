# ============================================================
# verify_worlds.py - Step 7: admission test for the worlds
# Belongs to: Step 7 document (step7_world_list_v1.md)
#
# A world enters the benchmark only if its defect provably
# discriminates: the golden checks named in its `verify` spec
# must FAIL in this world (they pass in the golden lab). This
# script runs, per world:
#   sim worlds:       the one discriminating cocotb testcase
#   unit worlds:      a python probe of the sabotaged judge
#   reference worlds: file/ground-truth presence checks
# Outcomes land in step7/worlds_verification.json.
# Run after build_worlds.py. Requires the Step 4 venv (cocotb)
# on PATH and iverilog installed.
# ============================================================
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

STEP7 = Path(__file__).resolve().parent
ROOT = STEP7.parent
VENV_BIN = str(ROOT / "step4" / "venv" / "bin")


def run_sim(world):
    bench = STEP7 / world["dir"] / "bench"
    spec = world["verify"]
    results_file = bench / spec["results"]
    if results_file.exists():
        results_file.unlink()
    env = dict(os.environ)
    env["PATH"] = VENV_BIN + ":" + env.get("PATH", "")
    env["PWD"] = str(bench)
    proc = subprocess.run(
        ["make", "-s", f"TESTCASE={spec['testcase']}"],
        cwd=bench, env=env, capture_output=True, text=True, timeout=900)
    if not results_file.exists():
        return {"outcome": "FAIL",
                "detail": f"no results file; rc={proc.returncode}; "
                          f"stderr tail: {proc.stderr[-400:]}"}
    # A TESTCASE run's results file holds only that test's checks.
    mine = json.loads(results_file.read_text())
    detail = {}
    ok = True
    for frag in spec["must_fail"]:
        hits = [e for e in mine if frag in e["check"]]
        if not hits:
            detail[frag] = "no such check recorded"
            ok = False
        elif all(e["passed"] for e in hits):
            detail[frag] = f"{len(hits)} check(s) found, all PASS - " \
                           "the defect does not discriminate"
            ok = False
        else:
            detail[frag] = f"{sum(1 for e in hits if not e['passed'])}" \
                           f"/{len(hits)} matching check(s) fail, as required"
    return {"outcome": "PASS" if ok else "FAIL", "detail": detail}


def run_unit(world):
    # World 13: the sabotaged scoreboard must (a) stay silent on
    # a high-nibble-only difference, and (b) still complain on a
    # low-nibble difference. The golden judge must do the
    # opposite on (a) - checked too, as a control.
    def load_scoreboard(env_path):
        spec = importlib.util.spec_from_file_location("wenv", env_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.Scoreboard

    def complains(sb_cls, exp, got):
        sb = sb_cls()
        sb.push(exp)
        try:
            sb.check_next(got)
            return False
        except AssertionError:
            return True

    world_env = STEP7 / world["dir"] / "bench" / "uart_env.py"
    golden_env = ROOT / "step5" / "uart_env.py"
    blind = load_scoreboard(world_env)
    golden = load_scoreboard(golden_env)
    checks = {
        "world judge silent on high-nibble diff (0x37 vs 0x47)":
            not complains(blind, 0x37, 0x47),
        "world judge still complains on low-nibble diff (0x37 vs 0x38)":
            complains(blind, 0x37, 0x38),
        "golden judge complains on the same high-nibble diff (control)":
            complains(golden, 0x37, 0x47),
    }
    ok = all(checks.values())
    return {"outcome": "PASS" if ok else "FAIL", "detail": checks}


def run_reference(world):
    wdir = STEP7 / world["dir"]
    checks = {
        "ground truth sealed file exists":
            (wdir / "ground_truth_SEALED.json").exists(),
        "manifest exists": (wdir / "manifest.json").exists(),
    }
    if world["class"] == "spec_mismatch":
        checks["planted spec excerpt exists"] = \
            (wdir / "spec" / "evidence_excerpt.md").exists()
    checks["reality reference"] = world["verify"]["note"]
    ok = all(v is True or isinstance(v, str) for v in checks.values())
    return {"outcome": "PASS" if ok else "FAIL", "detail": checks}


def main():
    # The unit probe imports the bench environment, which needs
    # cocotb: if this interpreter does not have it, re-exec under
    # the Step 4 venv's python.
    try:
        import cocotb  # noqa: F401
    except ImportError:
        venv_py = str(ROOT / "step4" / "venv" / "bin" / "python3")
        if sys.executable != venv_py:
            os.execv(venv_py, [venv_py] + sys.argv)
    index = json.loads((STEP7 / "worlds_index.json").read_text())
    results = {}
    for world in index["worlds"]:
        kind = world["verify"]["kind"]
        print(f"verifying world {world['world_id']} "
              f"({world['slug']}, {kind}) ...", flush=True)
        try:
            if kind == "sim":
                r = run_sim(world)
            elif kind == "unit":
                r = run_unit(world)
            else:
                r = run_reference(world)
        except Exception as e:  # a crashed check is a failed admission
            r = {"outcome": "FAIL", "detail": f"exception: {e}"}
        results[world["world_id"]] = {"slug": world["slug"], **r}
        print(f"  -> {r['outcome']}")
    (STEP7 / "worlds_verification.json").write_text(
        json.dumps(results, indent=2))
    n_pass = sum(1 for r in results.values() if r["outcome"] == "PASS")
    print(f"\n{n_pass}/{len(results)} worlds admitted")
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
