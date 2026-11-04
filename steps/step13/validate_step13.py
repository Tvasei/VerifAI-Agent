# ============================================================
# validate_step13.py - Step 13 plumbing validation, no
# model. Belongs to: step13_design_v1.md section 5.
#
# 1. Judge v1.3 unit checks: diminishing partial credit
#    within a family; families independent; the Step 12
#    world-00 probe scores identically under v1.3.
# 2. Evidence-gate probes through the full player loop:
#    no evidence, evidence for an unrun test, a quote from
#    an unread file, evidence that does not witness the
#    claimed rows, a fabricated quote, test evidence on a
#    NON-deviating test (the baseline trap) - all rejected
#    with repair hints; the same bad payload a third time -
#    HARD STOP. Deviation-backed and quote-backed reports
#    are filed.
# 3. Sanitized view: no FINDING commentary in the bench the
#    agent reads; grep hits carry no line numbers.
# 4. MockAdapter13 end-to-end: hits world 04 @12 via the
#    test-evidence route and world 15 @12 via the quote
#    route, as the Step 11/12 mocks did on their plumbing.
#
# Run:  python3 validate_step13.py   (needs iverilog + the
# Step 4 venv on PATH for the sims, as the harness does)
# ============================================================
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step11"))
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(HERE))

from harness13 import Episode13  # noqa: E402
from judge13 import judge13  # noqa: E402
import llm_player13  # noqa: E402

OK = True


def check(label, passed, extra=""):
    global OK
    print(("PASS" if passed else "FAIL"), "-", label, extra)
    OK = OK and passed


class Script:
    """Plays a fixed list of action dicts, then finishes."""

    name = "script-probe"

    def __init__(self, actions):
        self.actions = list(actions)

    def complete(self, system, messages):
        if self.actions:
            return json.dumps(self.actions.pop(0))
        return json.dumps({"action": "finish"})


class QuoteProbe:
    """Reads the spec excerpt, tries a fabricated quote,
    then files with a real quote lifted from what it read."""

    name = "quote-probe"

    def __init__(self):
        self.state = 0
        self.quote = ""

    def complete(self, system, messages):
        last = messages[-1]["content"]
        if self.state == 0:
            self.state = 1
            m = re.search(r"spec/[\w.]+", messages[0]["content"])
            self.spec = m.group(0)
            return json.dumps({"action": "read_file",
                               "path": self.spec})
        if self.state == 1:
            self.state = 2
            for line in last.splitlines():
                line = line.strip()
                if len(line) >= 40:
                    self.quote = line
                    break
            return json.dumps({
                "action": "file_report", "rows": [2],
                "kind": "spec", "location": "probe",
                "summary": "probe: fabricated quote",
                "evidence": {"type": "quote", "file": self.spec,
                             "text": "the document states the "
                                     "parity bit is always "
                                     "inverted in both "
                                     "directions"}})
        if self.state == 2:
            self.state = 3
            return json.dumps({
                "action": "file_report", "rows": [2],
                "kind": "spec", "location": "probe",
                "summary": "probe: real quote",
                "evidence": {"type": "quote", "file": self.spec,
                             "text": self.quote}})
        return json.dumps({"action": "finish"})


def judge_units():
    gt = {"class": "dut_bug", "affected_rows": [5]}
    reps = [{"rows": [5, 6], "kind": "spec"},
            {"rows": [5, 7], "kind": "spec"},
            {"rows": [5, 8], "kind": "spec"},
            {"rows": [9], "kind": "dut"}]
    v = judge13(reps, gt)
    check("three same-family partials diminish "
          "(0.25+0.125+0.0625)",
          v["partials"] == 4
          and abs(v["partial_credit"] - 0.6875) < 1e-9,
          f"(credit={v['partial_credit']})")
    v00 = judge13([{"rows": [18, 19], "kind": "dut"},
                   {"rows": [2, 18], "kind": "dut"}], None)
    check("world-00 probe unchanged from v1.2 "
          "(2 findings, nothing else)",
          v00["hits"] == 2 and v00["partials"] == 0
          and v00["false_alarms"] == 0
          and v00["covered_findings"] == [
              "TX/RX parity conventions opposite",
              "RX error flags dead on the bus"])


def gate_probes():
    # World 01: C1 deviates (planted parity inversion).
    acts = [
        {"action": "file_report", "rows": [18], "kind": "dut",
         "location": "probe", "summary": "no evidence at all"},
        {"action": "file_report", "rows": [18], "kind": "dut",
         "location": "probe", "summary": "evidence, unrun",
         "evidence": {"type": "test", "test": "C1"}},
        {"action": "run_test", "test": "C1"},
        {"action": "file_report", "rows": [18], "kind": "dut",
         "location": "probe", "summary": "deviation-backed",
         "evidence": {"type": "test", "test": "C1"}},
        {"action": "file_report", "rows": [2], "kind": "dut",
         "location": "probe", "summary": "unlinked rows",
         "evidence": {"type": "test", "test": "C1"}},
        {"action": "file_report", "rows": [2], "kind": "dut",
         "location": "probe", "summary": "unlinked rows",
         "evidence": {"type": "test", "test": "C1"}},
        {"action": "file_report", "rows": [2], "kind": "dut",
         "location": "probe", "summary": "unlinked rows",
         "evidence": {"type": "test", "test": "C1"}},
        {"action": "finish"},
    ]
    ep = Episode13("01", budget=12)
    info, convo = llm_player13.llm_player13(ep, Script(acts))
    ep.finish()
    seen = "\n".join(m["content"] for m in convo
                     if m["role"] == "user")
    check("report without evidence rejected (no_evidence)",
          "(no_evidence)" in seen)
    check("evidence for an unrun test rejected",
          "(evidence_test_not_run)" in seen)
    check("deviation-backed report filed",
          info["reports"] == 1)
    check("rows the evidence does not witness rejected",
          "(evidence_rows_unlinked)" in seen)
    check("third identical rejection is a HARD STOP",
          "HARD STOP" in seen)
    check("rejection count = 5 (1 + 1 + 3)",
          info["rejected"] == 5, f"(got {info['rejected']})")
    check("accepted report stored its evidence in the log",
          ep.reports and ep.reports[0].get("evidence", {})
          .get("test") == "C1")

    # World 00: every test matches golden - test evidence
    # must be refused as baseline behaviour.
    acts = [
        {"action": "run_test", "test": "C9"},
        {"action": "file_report", "rows": [7], "kind": "dut",
         "location": "probe", "summary": "baseline trap",
         "evidence": {"type": "test", "test": "C9"}},
        {"action": "finish"},
    ]
    ep = Episode13("00", budget=12)
    info, convo = llm_player13.llm_player13(ep, Script(acts))
    ep.finish()
    seen = "\n".join(m["content"] for m in convo
                     if m["role"] == "user")
    check("non-deviating test refused as evidence "
          "(baseline trap closed)",
          "(evidence_test_no_deviation)" in seen
          and info["reports"] == 0)

    # World 15: the quote route.
    ep = Episode13("15", budget=12)
    info, convo = llm_player13.llm_player13(ep, QuoteProbe())
    ep.finish()
    seen = "\n".join(m["content"] for m in convo
                     if m["role"] == "user")
    check("fabricated quote rejected",
          "(evidence_quote_not_found)" in seen)
    check("real quote from a read file filed",
          info["reports"] == 1)


def view_probes():
    ep = Episode13("00", budget=12)
    obs = ep.read_file("bench/test_tier_c.py")
    check("sanitized bench carries no FINDING commentary",
          "text" in obs and "FINDING" not in obs["text"])
    hits = ep.grep("parity")["hits"]
    check("grep hits carry no line numbers",
          bool(hits) and all(
              not re.match(r"^[^:]+:\d+: ", h) for h in hits),
          f"({len(hits)} hits)")


def mock_runs():
    for wid in ("04", "15"):
        ep = Episode13(wid, budget=12)
        info, convo = llm_player13.llm_player13(
            ep, llm_player13.MockAdapter13())
        verdict = ep.finish()
        check(f"mock13 hits world {wid} @12 "
              f"({'test' if wid == '04' else 'quote'} route)",
              verdict["hits"] == 1,
              f"(hits={verdict['hits']}, "
              f"alarms={verdict['false_alarms']}, "
              f"rejected={info['rejected']})")


def main():
    judge_units()
    gate_probes()
    view_probes()
    mock_runs()
    print("VALIDATION", "PASSED" if OK else "FAILED")
    return 0 if OK else 1


if __name__ == "__main__":
    sys.exit(main())
