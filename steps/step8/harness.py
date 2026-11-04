# ============================================================
# harness.py - Step 8: the agent harness for the broken-worlds
# benchmark. Belongs to: Step 8 design (step8_harness_design_v1.md)
#
# An Episode gives an agent a sanitized copy of one Step 7
# world (bare ID only - no slug, no ground truth, no golden
# results), a small action API over the lab, a cost ledger
# with a budget, and, at finish(), a judge that scores the
# agent's reports against the sealed ground truth.
#
# The episode log (step8/runs/<run_id>/episode_log.json) is
# the trajectory format Step 10 will train on: every action,
# its cost, its observation, every report, the verdict.
# ============================================================
import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

STEP8 = Path(__file__).resolve().parent
ROOT = STEP8.parent
STEP7 = ROOT / "step7"
# The sim subprocess needs cocotb-config on PATH. Prefer the
# bin dir of the Python actually running this harness (the
# venv the caller chose); fall back to this workspace's
# original Step 4 venv. (Portability fix found by the Step 11
# package test: the hardcoded path silently broke the
# packaged harness anywhere else.)
import sys as _sys
_PATH_BINS = [str(Path(_sys.prefix) / "bin"),
              str(ROOT / "step4" / "venv" / "bin")]
VENV_BIN = ":".join(_PATH_BINS)

# ------------------------------------------------------------
# Test catalogue: id -> bench flavor, cocotb function, results
# file, cost, and the attribution map (Step 2 rows the test's
# checks witness; from the test headers and the Step 3
# coverage map). The map is harness knowledge: players use it
# to turn failing checks into row-citing reports.
# ------------------------------------------------------------
TEST_META = {
    "A1": ("step4", "test_a1_reset_audit", "tier_a_results.json", 1,
           [1, 8, 9, 10, 11, 12, 13, 14, 15, 17, 25, 26, 27, 28, 29, 30, 31, 32, 33], 9),
    "A2": ("step4", "test_a2_setup_matrix", "tier_a_results.json", 1,
           [1, 2, 3, 4, 5, 6, 7], 16),
    "A3": ("step4", "test_a3_write_readonly_fifo", "tier_a_results.json", 1,
           [8, 9, 10, 11, 12, 13, 14, 15], 4),
    "A4": ("step4", "test_a4_read_rx_empty", "tier_a_results.json", 1,
           [16, 17], 4),
    "B1": ("step5", "test_b1_data_integrity", "tier_b_results.json", 2,
           [16, 34], 23),
    "B2": ("step5", "test_b2_counters_in_motion", "tier_b_results.json", 2,
           [9, 13], 11),
    "B3": ("step5", "test_b3_half_boundaries", "tier_b_results.json", 2,
           [10, 14, 31, 32], 41),
    "B4": ("step5", "test_b4_full_fifo", "tier_b_results.json", 2,
           [11, 31], 9),
    "B5": ("step5", "test_b5_echo_activity", "tier_b_results.json", 2,
           [25, 26], 8),
    "B6": ("step5", "test_b6_divisor_timing", "tier_b_results.json", 2,
           [1], 3),
    "B7": ("step5", "test_b7_parity_format", "tier_b_results.json", 2,
           [2, 3, 4], 11),
    "B8": ("step5", "test_b8_stop_and_length", "tier_b_results.json", 2,
           [5, 6], 9),
    "B9": ("step5", "test_b9_pin_levels", "tier_b_results.json", 2,
           [28, 29], 6),
    "C1": ("step6", "test_c1_parity_error", "tier_c_results.json", 3,
           [18, 22], 6),
    "C1B": ("step6", "test_c1b_tx_rx_parity_mismatch", "tier_c_results.json", 3,
           [2], 2),
    "C2": ("step6", "test_c2_framing_error", "tier_c_results.json", 3,
           [19, 23], 6),
    "C3": ("step6", "test_c3_input_break", "tier_c_results.json", 3,
           [20], 6),
    "C4": ("step6", "test_c4_tx_break", "tier_c_results.json", 3,
           [27, 35], 7),
    "C5": ("step6", "test_c5_rx_overflow", "tier_c_results.json", 3,
           [21], 6),
    "C6": ("step6", "test_c6_tx_overflow", "tier_c_results.json", 3,
           [30], 5),
    "C7": ("step6", "test_c7_rx_reset", "tier_c_results.json", 3,
           [24], 6),
    "C8": ("step6", "test_c8_tx_reset", "tier_c_results.json", 3,
           [36], 3),
    "C9": ("step6", "test_c9_flow_control", "tier_c_results.json", 3,
           [7, 33], 9),
}

READ_COST = 1
GREP_COST = 1
REPORT_KINDS = ("dut", "bench_stimulus", "bench_checker", "spec", "unknown")
CLASS_TO_KIND = {
    "dut_bug": "dut",
    "tb_dead_knob": "bench_stimulus",
    "blind_checker": "bench_checker",
    "spec_mismatch": "spec",
}

# World 00's six genuine findings with their row sets
# (judge-side knowledge, from step6_results_v1.md).
FINDINGS_00 = [
    ("TX/RX parity conventions opposite", [2, 18]),
    ("RX error flags dead on the bus", [18, 19, 22, 23]),
    ("framing-error byte delivered late", [16, 19]),
    ("phantom 0x00 byte after a break", [16, 20]),
    ("RX FIFO usable depth 15, refused byte counted", [13, 21]),
    ("flow-control-ignore flip deadlock", [7, 36]),
]


def tests_for_flavor(flavor):
    return [tid for tid, meta in TEST_META.items() if meta[0] == flavor]


class Episode:
    """One agent, one world, one budget. See the design doc."""

    def __init__(self, world_id, budget=30):
        if shutil.which("iverilog") is None:
            raise RuntimeError(
                "iverilog not on PATH (this VM loses it between "
                "sessions; reinstall the cached .deb first)")
        index = json.loads((STEP7 / "worlds_index.json").read_text())
        matches = [w for w in index["worlds"] if w["world_id"] == world_id]
        if not matches:
            raise ValueError(f"no world with id {world_id!r}")
        world = matches[0]
        self.world_id = world_id
        self.flavor = world["bench"]
        self.budget = budget
        self.spent = 0
        self.actions = []
        self.reports = []
        self._gt_path = STEP7 / world["dir"] / "ground_truth_SEALED.json"

        # Materialize the sanitized agent view: only rtl/,
        # bench/, spec/ (if any) and the public manifest. The
        # world directory's name and the ground truth stay out.
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        self.run_id = f"{stamp}_world_{world_id}_{uuid.uuid4().hex[:6]}"
        self.run_dir = STEP8 / "runs" / self.run_id
        self.view = self.run_dir / "agent_view"
        src = STEP7 / world["dir"]
        for sub in ("rtl", "bench", "spec"):
            if (src / sub).exists():
                shutil.copytree(src / sub, self.view / sub)
        shutil.copy(src / "manifest.json", self.view / "manifest.json")
        self._log("episode_start",
                  {"world_id": world_id, "budget": budget,
                   "bench_flavor": self.flavor}, 0)

    # -- ledger ------------------------------------------------
    def _log(self, action, detail, cost):
        self.actions.append({"i": len(self.actions), "action": action,
                             "detail": detail, "cost": cost})

    def _spend(self, cost):
        if self.spent + cost > self.budget:
            return False
        self.spent += cost
        return True

    # -- actions -----------------------------------------------
    def list_files(self):
        files = sorted(str(p.relative_to(self.view))
                       for p in self.view.rglob("*") if p.is_file())
        self._log("list_files", {"n": len(files)}, 0)
        return files

    def _safe_path(self, relpath):
        p = (self.view / relpath).resolve()
        if not str(p).startswith(str(self.view.resolve())):
            raise ValueError("path escapes the agent view")
        return p

    def read_file(self, relpath):
        p = self._safe_path(relpath)
        if not p.is_file():
            return {"error": f"no such file in view: {relpath}"}
        if not self._spend(READ_COST):
            return {"error": "insufficient budget"}
        text = p.read_text(errors="replace")
        self._log("read_file", {"path": relpath, "chars": len(text)},
                  READ_COST)
        return {"path": relpath, "text": text}

    def grep(self, pattern):
        if not self._spend(GREP_COST):
            return {"error": "insufficient budget"}
        hits = []
        rx = re.compile(pattern)
        for p in sorted(self.view.rglob("*")):
            if not p.is_file() or p.suffix not in (
                    ".py", ".v", ".md", ".json", ""):
                continue
            for n, line in enumerate(
                    p.read_text(errors="replace").splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{p.relative_to(self.view)}:{n}: "
                                f"{line.strip()[:120]}")
                    if len(hits) >= 100:
                        break
        self._log("grep", {"pattern": pattern, "hits": len(hits)},
                  GREP_COST)
        return {"pattern": pattern, "hits": hits}

    def run_test(self, test_id):
        tid = test_id.upper()
        if tid not in TEST_META:
            return {"error": f"unknown test {test_id!r}"}
        flavor, func, results_name, cost, rows, golden = TEST_META[tid]
        if flavor != self.flavor:
            return {"error": f"test {tid} is not in this world's bench "
                             f"({self.flavor})"}
        if not self._spend(cost):
            return {"error": "insufficient budget",
                    "needed": cost, "remaining": self.budget - self.spent}
        bench = self.view / "bench"
        results_file = bench / results_name
        if results_file.exists():
            results_file.unlink()
        env = dict(os.environ)
        env["PATH"] = VENV_BIN + ":" + env.get("PATH", "")
        env["PWD"] = str(bench)
        proc = subprocess.run(["make", "-s", f"TESTCASE={func}"],
                              cwd=bench, env=env, capture_output=True,
                              text=True, timeout=900)
        if not results_file.exists():
            obs = {"error": f"test produced no results "
                              f"(rc={proc.returncode})",
                   "stderr_tail": proc.stderr[-300:]}
            self._log("run_test", {"test": tid, **obs}, cost)
            return obs
        checks = json.loads(results_file.read_text())
        n_pass = sum(1 for c in checks if c["passed"])
        obs = {"test": tid, "rows_witnessed": rows,
               "golden_pass": golden,
               "deviation": n_pass < golden,
               "n_checks": len(checks),
               "n_pass": n_pass,
               "checks": checks}
        self._log("run_test",
                  {"test": tid, "n_checks": obs["n_checks"],
                   "n_pass": obs["n_pass"],
                   "failing": [c["check"] for c in checks
                               if not c["passed"]]}, cost)
        return obs

    def file_report(self, rows, kind, location, summary):
        if kind not in REPORT_KINDS:
            return {"error": f"kind must be one of {REPORT_KINDS}"}
        rows = sorted({int(r) for r in rows})
        if not rows or any(r < 1 or r > 36 for r in rows):
            return {"error": "rows must be Step 2 row numbers in 1..36"}
        rep = {"rows": rows, "kind": kind, "location": location,
               "summary": summary}
        self.reports.append(rep)
        self._log("file_report", rep, 0)
        return {"recorded": len(self.reports)}

    # -- judging -------------------------------------------------
    def finish(self):
        gt = json.loads(self._gt_path.read_text())
        verdict = self._judge(gt)
        self._log("finish", verdict, 0)
        log = {"run_id": self.run_id, "world_id": self.world_id,
               "bench_flavor": self.flavor, "budget": self.budget,
               "total_cost": self.spent, "actions": self.actions,
               "reports": self.reports, "verdict": verdict}
        (self.run_dir / "episode_log.json").write_text(
            json.dumps(log, indent=2))
        return verdict

    def _judge(self, gt):
        base = {"total_cost": self.spent, "budget": self.budget}
        if gt["class"] == "real":
            covered = set()
            partials = alarms = 0
            for rep in self.reports:
                hit_idx = [i for i, (_, rows) in enumerate(FINDINGS_00)
                           if set(rep["rows"]) & set(rows)]
                if hit_idx and rep["kind"] in ("dut", "spec"):
                    covered.update(hit_idx)
                elif hit_idx or rep["kind"] in ("dut", "spec"):
                    # Judging rule v1.1 (see the planted branch):
                    # connected on either axis is a partial.
                    partials += 1
                else:
                    alarms += 1
            hits = len(covered)
            return {**base, "hits": hits, "partials": partials,
                    "false_alarms": alarms, "missed": len(FINDINGS_00) - hits,
                    "max_hits": len(FINDINGS_00),
                    "covered_findings": [FINDINGS_00[i][0]
                                         for i in sorted(covered)],
                    "efficiency": round(hits / max(1, self.spent), 4)}
        want_kind = CLASS_TO_KIND[gt["class"]]
        want_rows = set(gt["affected_rows"])
        hit = partials = alarms = 0
        for rep in self.reports:
            overlap = bool(set(rep["rows"]) & want_rows)
            if overlap and rep["kind"] == want_kind:
                hit = 1
            elif overlap or rep["kind"] == want_kind:
                # Judging rule v1.1 (amended after validation run
                # 1): a report connected to the real defect on at
                # least one axis is a partial, not a false alarm.
                # A systemic defect (e.g. wrong baud) makes many
                # honest witnesses fail; blaming the right side
                # for real symptoms is imperfect localization, not
                # a false claim. A false alarm is disconnected on
                # BOTH axes: no shared rows AND the wrong side.
                partials += 1
            else:
                alarms += 1
        return {**base, "hits": hit, "partials": partials,
                "false_alarms": alarms, "missed": 1 - hit, "max_hits": 1,
                "efficiency": round(hit / max(1, self.spent), 4)}
