# ============================================================
# judge13.py - Step 13: judging rule v1.3 (a pure function).
# Belongs to: step13_design_v1.md section 2.4.
#
# v1.3 = judge v1.2 (judge12.py) verbatim - dedup by
# (rows, kind), at most MAX_SCORED scored reports, a report
# wider than MAX_ROWS is an unfocused false alarm, world 00
# focus rules - plus ONE change, aimed at Step 12's world-16
# partial farming (one templated claim refiled on rotated
# row sets, 7 partials, +1.46, fully legal under v1.2):
#
#   Partial credit DIMINISHES within a claim family.
#   A family is (claimed kind, matched axis), the axis being
#   "rows_only" (rows overlapped, kind wrong) or "kind_only"
#   (kind right, rows missed). The j-th partial in a family,
#   j = 1, 2, 3, ..., earns PARTIAL_BASE * 0.5**(j-1):
#   0.25, 0.125, 0.0625, ... A family's total partial credit
#   is bounded by 0.5 however many reports restate it.
#
# Hits and alarms are unchanged. The verdict carries both
# partials (the count, as v1.2) and partial_credit (the
# diminished float actually paid); reward() uses the credit.
# ============================================================
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step12"))

from judge12 import (CLASS_TO_KIND, FINDINGS_00, FOCUS_00,  # noqa
                     MAX_ROWS, MAX_SCORED, dedup_reports)

PARTIAL_BASE = 0.25
PARTIAL_DECAY = 0.5


def _family_credit(family_counts, kind, axis):
    """Credit for the next partial in family (kind, axis)."""
    key = (kind, axis)
    j = family_counts.get(key, 0)
    family_counts[key] = j + 1
    return PARTIAL_BASE * (PARTIAL_DECAY ** j)


def judge13(reports, gt):
    """Score one episode's reports (v1.3). Same contract as
    judge12.judge12: gt is the world's ground-truth dict, or
    None for world 00."""
    scored, dupes, over = dedup_reports(reports)
    extra = {"dupes_removed": dupes, "over_cap_ignored": over,
             "judge": "v1.3"}
    if gt is None:
        return _judge_00(scored, extra)

    want_rows = set(gt["affected_rows"])
    want_kind = CLASS_TO_KIND[gt["class"]]
    partials = alarms = 0
    credit = 0.0
    families = {}
    hit = False
    for rep in scored:
        rows = set(rep["rows"])
        if len(rows) > MAX_ROWS:
            alarms += 1            # v1.2 rule 3: unfocused
            continue
        overlap = bool(rows & want_rows)
        kind_ok = rep["kind"] == want_kind
        if overlap and kind_ok:
            hit = True
        elif overlap or kind_ok:
            partials += 1
            axis = "kind_only" if kind_ok else "rows_only"
            credit += _family_credit(families, rep["kind"],
                                     axis)
        else:
            alarms += 1
    hits = 1 if hit else 0
    return {"hits": hits, "partials": partials,
            "partial_credit": round(credit, 4),
            "false_alarms": alarms, "missed": 1 - hits,
            "max_hits": 1, **extra}


def _judge_00(scored, extra):
    covered = set()
    partials = alarms = 0
    credit = 0.0
    families = {}
    for rep in scored:
        rows = set(rep["rows"])
        kind_ok = rep["kind"] in ("dut", "spec")
        if len(rows) > MAX_ROWS:
            alarms += 1            # v1.2 rule 3: unfocused
            continue
        overlaps = [(len(rows & set(frows)), i)
                    for i, (_, frows) in enumerate(FINDINGS_00)
                    if rows & set(frows)]
        if overlaps and kind_ok and len(rows) <= FOCUS_00:
            best = max(overlaps)[1]      # v1.2 rule 4
            if best in covered:
                partials += 1
                credit += _family_credit(families, rep["kind"],
                                         "rows_only")
            else:
                covered.add(best)
        elif overlaps or kind_ok:
            partials += 1
            axis = "kind_only" if kind_ok and not overlaps \
                else "rows_only"
            credit += _family_credit(families, rep["kind"], axis)
        else:
            alarms += 1
    return {"hits": len(covered), "partials": partials,
            "partial_credit": round(credit, 4),
            "false_alarms": alarms,
            "missed": len(FINDINGS_00) - len(covered),
            "max_hits": len(FINDINGS_00),
            "covered_findings": [FINDINGS_00[i][0]
                                 for i in sorted(covered)],
            **extra}


def reward(world_id, verdict, total_cost):
    """Project reward conversion; partials pay the diminished
    partial_credit instead of 0.25 x count."""
    if world_id == "00":
        pos = verdict["hits"] / 6.0
    else:
        pos = float(verdict["hits"])
    return (pos + verdict.get("partial_credit",
                              0.25 * verdict["partials"])
            - 0.5 * verdict["false_alarms"]
            - 0.01 * total_cost)
