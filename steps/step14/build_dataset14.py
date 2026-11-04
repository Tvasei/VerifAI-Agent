# ============================================================
# build_dataset14.py - Step 14, design adaptation 1: the
# counterfactual dataset, measured on the SANITIZED tree.
#
#   python3 build_dataset14.py     ->  step14/dataset14.json
#
# Runs every world's full test menu for real (in a scratch
# copy of its sanitized bench, so worlds13 stays pristine)
# and records, per world x test: pass count, golden,
# deviation flag, failing check names, all check names, and
# the witnessed Step 2 rows. Also records the spec excerpt
# path + topic words (Step 10's mechanical rule) and
# whether bench/uart_env.py exists (the env a checker claim
# would quote).
#
# Every cell is cross-checked against Step 10's dataset
# (built on the UNSANITIZED worlds): sanitization is
# supposed to be behaviour-inert, and any cell that
# disagrees fails this build loudly instead of being
# absorbed. Step 10's determinism premise (a test's outcome
# does not depend on what ran before it) is what makes the
# recorded outcomes a counterfactual dataset at all.
# ============================================================
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step13"))

import harness13  # noqa: E402  (points harness8 at worlds13)
from harness import TEST_META, tests_for_flavor  # noqa: E402

WORLDS13 = ROOT / "step13" / "worlds13"
STEP10_DATASET = json.loads(
    (ROOT / "step10" / "dataset.json").read_text())
TOPIC_WORDS = ("parity", "fifo", "break", "cts", "divisor",
               "baud", "stop", "frame", "flow")
VENV_BIN = str(Path(sys.prefix) / "bin")


def run_menu(world_dir, flavor):
    """Run the world's full menu in a scratch bench copy;
    return {test_id: record}."""
    scratch = Path(tempfile.mkdtemp(prefix="ds14_"))
    shutil.copytree(world_dir, scratch / "world")
    bench = scratch / "world" / "bench"
    out = {}
    for tid in tests_for_flavor(flavor):
        func, results_name, golden = (TEST_META[tid][1],
                                      TEST_META[tid][2],
                                      TEST_META[tid][5])
        results_file = bench / results_name
        if results_file.exists():
            results_file.unlink()
        env = dict(os.environ)
        env["PATH"] = VENV_BIN + ":" + env.get("PATH", "")
        env["PWD"] = str(bench)
        subprocess.run(["make", "-s", f"TESTCASE={func}"],
                       cwd=bench, env=env, capture_output=True,
                       text=True, timeout=900)
        if not results_file.exists():
            raise SystemExit(f"{world_dir.name}/{tid}: "
                             f"no results file produced")
        checks = json.loads(results_file.read_text())
        n_pass = sum(1 for c in checks if c["passed"])
        out[tid] = {
            "n_pass": n_pass,
            "n_checks": len(checks),
            "golden": golden,
            "deviation": n_pass < golden,
            "failing": [c["check"] for c in checks
                        if not c["passed"]],
            "check_names": [c["check"] for c in checks],
            "rows": TEST_META[tid][4]}
    shutil.rmtree(scratch, ignore_errors=True)
    return out


def main():
    index = json.loads(
        (WORLDS13 / "worlds_index.json").read_text())
    out_path = HERE / "dataset14.json"
    worlds = (json.loads(out_path.read_text())
              if out_path.exists() else {})
    for w in index["worlds"]:
        wid = w["world_id"]
        if wid in worlds:
            print(f"world {wid}: already recorded, skip",
                  flush=True)
            continue
        world_dir = WORLDS13 / w["dir"]
        flavor = w["bench"]
        tests = run_menu(world_dir, flavor)
        # Cross-check every cell against Step 10 (the
        # sanitization-invariance proof).
        old = STEP10_DATASET[wid]["tests"]
        for tid, rec in tests.items():
            o = old[tid]
            assert o["n_pass"] == rec["n_pass"] and \
                o["deviation"] == rec["deviation"], \
                (f"sanitization changed behaviour: world "
                 f"{wid} test {tid}: step10 n_pass="
                 f"{o['n_pass']} vs step14 {rec['n_pass']}")
        spec = None
        topics = []
        spec_dir = world_dir / "spec"
        if spec_dir.exists():
            md = sorted(spec_dir.glob("*.md"))
            if md:
                spec = f"spec/{md[0].name}"
                text = md[0].read_text().lower()
                topics = [t for t in TOPIC_WORDS if t in text]
        worlds[wid] = {
            "flavor": flavor, "tests": tests,
            "spec_excerpt": spec, "excerpt_topics": topics,
            "env_avail": (world_dir / "bench"
                          / "uart_env.py").exists()}
        devs = [t for t, r in tests.items() if r["deviation"]]
        print(f"world {wid}: flavor={flavor} "
              f"deviating={devs} spec={spec} "
              f"env={worlds[wid]['env_avail']}", flush=True)
        # Save after every world: the full build is ~140
        # simulations and must survive an interruption.
        out_path.write_text(json.dumps(worlds, indent=2))
    print(f"dataset14 written: {len(worlds)} worlds; every "
          f"cell agrees with Step 10's dataset "
          f"(sanitization invariance verified)")


if __name__ == "__main__":
    main()
