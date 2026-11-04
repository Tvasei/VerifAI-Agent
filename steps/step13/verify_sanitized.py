# ============================================================
# verify_sanitized.py - Step 13, design section 2.1:
# admission test for the sanitized world tree.
#
# 1. Re-runs Step 7's verify_worlds unchanged, with its
#    STEP7 pointer aimed at step13/worlds13: all 15 worlds
#    must be admitted (their planted defects must still
#    discriminate with the commentary stripped).
# 2. World 00's full Tier C suite must reproduce the golden
#    per-test pass counts exactly (the Step 8 harness
#    goldens) - the strongest check that stripping changed
#    nothing any test does.
#
# Run under the Step 4 venv python (cocotb):
#   step4/venv/bin/python3 step13/verify_sanitized.py
# Writes step13/worlds13_verification.json.
# ============================================================
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step7"))
sys.path.insert(0, str(ROOT / "step8"))

import verify_worlds as vw  # noqa: E402
from harness import TEST_META, tests_for_flavor  # noqa: E402

SANITIZED = HERE / "worlds13"
VENV_BIN = str(ROOT / "step4" / "venv" / "bin")


def world00_golden_check():
    bench = SANITIZED / "worlds" / "world_00_real" / "bench"
    results_file = bench / "tier_c_results.json"
    detail = {}
    ok_all = True
    for tid in tests_for_flavor("step6"):
        func = TEST_META[tid][1]
        golden = TEST_META[tid][5]
        if results_file.exists():
            results_file.unlink()
        env = dict(os.environ)
        env["PATH"] = VENV_BIN + ":" + env.get("PATH", "")
        env["PWD"] = str(bench)
        subprocess.run(["make", "-s", f"TESTCASE={func}"],
                       cwd=bench, env=env, capture_output=True,
                       text=True, timeout=900)
        if not results_file.exists():
            detail[tid] = "no results file"
            ok_all = False
            continue
        checks = json.loads(results_file.read_text())
        n_pass = sum(1 for c in checks if c["passed"])
        detail[tid] = f"{n_pass}/{golden} golden"
        ok_all = ok_all and n_pass == golden
    return ok_all, detail


def main():
    vw.STEP7 = SANITIZED
    rc = vw.main()
    if rc != 0:
        print("verify_worlds FAILED on the sanitized tree")
        return 1
    print("\nworld 00 full Tier C suite vs goldens ...",
          flush=True)
    ok, detail = world00_golden_check()
    for tid, line in detail.items():
        print(f"  {tid}: {line}")
    verdict = json.loads(
        (SANITIZED / "worlds_verification.json").read_text())
    verdict["00_golden_suite"] = {
        "outcome": "PASS" if ok else "FAIL", "detail": detail}
    (HERE / "worlds13_verification.json").write_text(
        json.dumps(verdict, indent=2))
    print("SANITIZED ADMISSION",
          "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
