# ============================================================
# validate_step12.py - Step 12 plumbing validation, no model:
#
# 1. A scripted GateProbe adapter plays world 00 and tries,
#    in order: a 36-row shotgun report (the gate must reject
#    it as too wide), a precise report on rows [18, 19] (must
#    be filed), the same report again (the gate must reject
#    it as a duplicate), and a precise report on rows [2, 18]
#    (must be filed). Judge v1.2 must then credit exactly
#    the two findings those reports name - one finding per
#    report - and nothing else.
# 2. The Step 11 MockAdapter plays world 04 @12 through the
#    full Step 12 loop and must still hit, as it did in
#    Step 11 (its deviation reports are narrow, so the gate
#    accepts them).
#
# Run:  python3 validate_step12.py
# ============================================================
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step11"))
sys.path.insert(0, str(HERE))

from harness12 import Episode12  # noqa: E402
import llm_player12  # noqa: E402
import llm_player  # noqa: E402


class GateProbe:
    name = "gate-probe"

    def __init__(self):
        self.script = [
            {"action": "file_report",
             "rows": list(range(1, 37)), "kind": "dut",
             "location": "probe",
             "summary": "probe: shotgun over all rows"},
            {"action": "file_report", "rows": [18, 19],
             "kind": "dut", "location": "probe",
             "summary": "probe: RX error flags claim"},
            {"action": "file_report", "rows": [18, 19],
             "kind": "dut", "location": "probe",
             "summary": "probe: RX error flags claim"},
            {"action": "file_report", "rows": [2, 18],
             "kind": "dut", "location": "probe",
             "summary": "probe: parity conventions claim"},
            {"action": "finish"},
        ]

    def complete(self, system, messages):
        return json.dumps(self.script.pop(0))


def main():
    ok = True

    ep = Episode12("00", budget=12)
    info, convo = llm_player12.llm_player12(ep, GateProbe())
    verdict = ep.finish()
    seen = "\n".join(m["content"] for m in convo
                     if m["role"] == "user")
    checks = [
        ("shotgun rejected as too wide",
         "Report REJECTED" in seen and "at most 12" in seen),
        ("duplicate rejected",
         seen.count("Report REJECTED") == 2
         and "already filed" in seen),
        ("two precise reports filed", info["reports"] == 2),
        ("two gate rejections counted", info["rejected"] == 2),
        ("judge v1.2 credits exactly 2 findings",
         verdict["hits"] == 2),
        ("no partials or alarms",
         verdict["partials"] == 0
         and verdict["false_alarms"] == 0),
        ("the two named findings are the covered ones",
         verdict["covered_findings"] == [
             "TX/RX parity conventions opposite",
             "RX error flags dead on the bus"]),
    ]
    for label, passed in checks:
        print(("PASS" if passed else "FAIL"), "-", label)
        ok = ok and passed

    ep = Episode12("04", budget=12)
    info, convo = llm_player12.llm_player12(
        ep, llm_player.MockAdapter())
    verdict = ep.finish()
    mock_ok = verdict["hits"] == 1
    print(("PASS" if mock_ok else "FAIL"),
          "- mock still hits world 04 @12 through Step 12",
          f"(hits={verdict['hits']}, "
          f"alarms={verdict['false_alarms']})")
    ok = ok and mock_ok

    print("VALIDATION", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
