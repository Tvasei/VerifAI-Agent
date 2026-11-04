# ============================================================
# harness12.py - Step 12: the Step 8 Episode plus two changes
# that live in the LAB, not in the agent:
#
# 1. A filing GATE on file_report. Form only, never content:
#    it rejects (a) a report naming more than MAX_ROWS rows
#    and (b) an exact duplicate of a report already filed,
#    returning the reason to the agent as the observation.
#    The gate never says whether a report is RIGHT.
# 2. Judging rule v1.2 (judge12.py) in place of v1.1.
#
# Everything else - the view, the actions, the costs, the
# sealed ground truth - is the Step 8 harness, untouched.
# ============================================================
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(HERE))

from harness import Episode, REPORT_KINDS  # noqa: E402
from judge12 import judge12, MAX_ROWS  # noqa: E402


class Episode12(Episode):
    """Step 8 Episode + filing gate + judge v1.2."""

    def file_report(self, rows, kind, location, summary):
        if kind not in REPORT_KINDS:
            return {"error": f"kind must be one of "
                             f"{REPORT_KINDS}"}
        try:
            rows = sorted({int(r) for r in rows})
        except (TypeError, ValueError):
            return {"error": "rows must be Step 2 row numbers"}
        if not rows or any(r < 1 or r > 36 for r in rows):
            return {"error": "rows must be Step 2 row numbers "
                             "in 1..36"}
        # Gate rule 1: focus. A report is ONE claim about a
        # specific part of the lab; naming everything is not
        # a claim.
        if len(rows) > MAX_ROWS:
            msg = (f"report rejected by the filing gate: it "
                   f"names {len(rows)} rows; one report may "
                   f"name at most {MAX_ROWS}. Narrow it to "
                   f"the rows your evidence actually "
                   f"implicates - one report, one claim.")
            self._log("file_report_rejected",
                      {"rows": rows, "kind": kind,
                       "reason": "too_wide"}, 0)
            return {"error": msg, "rejected": "too_wide"}
        # Gate rule 2: no duplicates. Identical resubmissions
        # carry no new evidence and are not scored.
        key = (tuple(rows), kind)
        for rep in self.reports:
            if (tuple(rep["rows"]), rep["kind"]) == key:
                msg = ("report rejected by the filing gate: "
                       "an identical report (same rows and "
                       "kind) is already filed. Duplicates "
                       "are not scored; file only new claims.")
                self._log("file_report_rejected",
                          {"rows": rows, "kind": kind,
                           "reason": "duplicate"}, 0)
                return {"error": msg, "rejected": "duplicate"}
        result = super().file_report(rows, kind, location,
                                     summary)
        result["gate"] = "accepted"
        return result

    def _judge(self, gt):
        # judge12 is a pure function of (reports, truth); the
        # episode adds the same bookkeeping fields the v1.1
        # verdict carries (cost, budget, efficiency).
        if self.world_id == "00":
            verdict = judge12(self.reports, None)
        else:
            verdict = judge12(self.reports, gt)
        verdict["total_cost"] = self.spent
        verdict["budget"] = self.budget
        verdict["efficiency"] = (verdict["hits"] / self.spent
                                 if self.spent else 0.0)
        return verdict
