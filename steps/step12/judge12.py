# ============================================================
# judge12.py - Step 12: judging rule v1.2 (a pure function).
#
# v1.2 exists because Step 11's transcripts showed the v1.1
# rule paying for degenerate reports (step11_results_v2.md
# section 6). It changes ONLY how reports are scored; the
# hit / partial / false-alarm meanings of v1.1 are kept.
#
# Rules, in order (thresholds set from the Step 12 audit of
# all 185 stored reports: every honest player in Steps 9-11
# filed 0 duplicates and no report wider than 7 rows):
#   1. Deduplicate reports by (rows, kind); later copies are
#      ignored (dupes_removed in the verdict).
#   2. At most MAX_SCORED (10) distinct reports are scored.
#   3. A report naming more than MAX_ROWS (12) rows is
#      UNFOCUSED: it is scored as connected on neither axis,
#      i.e. a false alarm, whatever its kind. Naming
#      everything localizes nothing.
#   4. World 00: a finding is covered only by a FOCUSED
#      report (at most FOCUS_00 = 8 rows; the largest finding
#      names 4), and one report covers at most one finding -
#      the overlapped finding with the most shared rows.
#      A focused dut/spec report that connects on kind only
#      is still a partial; an unfocused one is an alarm.
#
# reward(world, verdict) applies the project conversion:
#   planted: +1 per hit, +0.25 per partial, -0.5 per alarm;
#   world 00: hits are divided by 6 (six findings);
#   minus 0.01 per unit of cost, in both cases.
# ============================================================

MAX_SCORED = 10
MAX_ROWS = 12
FOCUS_00 = 8

CLASS_TO_KIND = {
    "dut_bug": "dut",
    "tb_dead_knob": "bench_stimulus",
    "blind_checker": "bench_checker",
    "spec_mismatch": "spec",
}

# World 00's six genuine findings (same list as the v1.1
# judge, from step6_results_v1.md).
FINDINGS_00 = [
    ("TX/RX parity conventions opposite", [2, 18]),
    ("RX error flags dead on the bus", [18, 19, 22, 23]),
    ("framing-error byte delivered late", [16, 19]),
    ("phantom 0x00 byte after a break", [16, 20]),
    ("RX FIFO usable depth 15, refused byte counted", [13, 21]),
    ("flow-control-ignore flip deadlock", [7, 36]),
]


def dedup_reports(reports):
    """(scored_reports, n_dupes_removed, n_over_cap)."""
    seen = set()
    uniq = []
    dupes = 0
    for rep in reports:
        key = (tuple(sorted(rep["rows"])), rep["kind"])
        if key in seen:
            dupes += 1
            continue
        seen.add(key)
        uniq.append(rep)
    over = max(0, len(uniq) - MAX_SCORED)
    return uniq[:MAX_SCORED], dupes, over


def judge12(reports, gt):
    """Score one episode's reports against a ground truth.

    gt is the world's ground-truth dict, or None for world 00
    (whose truth is the FINDINGS_00 list, as in v1.1). Returns
    a verdict dict in the v1.1 shape plus v1.2 bookkeeping.
    """
    scored, dupes, over = dedup_reports(reports)
    extra = {"dupes_removed": dupes, "over_cap_ignored": over,
             "judge": "v1.2"}
    if gt is None:
        return _judge_00(scored, extra)

    want_rows = set(gt["affected_rows"])
    want_kind = CLASS_TO_KIND[gt["class"]]
    hits = partials = alarms = 0
    hit = False
    for rep in scored:
        rows = set(rep["rows"])
        if len(rows) > MAX_ROWS:
            alarms += 1            # rule 3: unfocused
            continue
        overlap = bool(rows & want_rows)
        kind_ok = rep["kind"] == want_kind
        if overlap and kind_ok:
            hit = True
        elif overlap or kind_ok:
            partials += 1
        else:
            alarms += 1
    if hit:
        hits = 1
    missed = 0 if hit else 1
    return {"hits": hits, "partials": partials,
            "false_alarms": alarms, "missed": missed,
            "max_hits": 1, **extra}


def _judge_00(scored, extra):
    covered = set()
    partials = alarms = 0
    for rep in scored:
        rows = set(rep["rows"])
        kind_ok = rep["kind"] in ("dut", "spec")
        if len(rows) > MAX_ROWS:
            alarms += 1            # rule 3: unfocused
            continue
        overlaps = [(len(rows & set(frows)), i)
                    for i, (_, frows) in enumerate(FINDINGS_00)
                    if rows & set(frows)]
        if overlaps and kind_ok and len(rows) <= FOCUS_00:
            best = max(overlaps)[1]      # rule 4: one finding
            if best in covered:
                partials += 1            # already covered
            else:
                covered.add(best)
        elif overlaps or kind_ok:
            # Connected on one axis, but too wide to credit a
            # finding (or the kind is off): a partial.
            partials += 1
        else:
            alarms += 1
    return {"hits": len(covered), "partials": partials,
            "false_alarms": alarms,
            "missed": len(FINDINGS_00) - len(covered),
            "max_hits": len(FINDINGS_00),
            "covered_findings": [FINDINGS_00[i][0]
                                 for i in sorted(covered)],
            **extra}


def reward(world_id, verdict, total_cost):
    """The project reward conversion, unchanged from v1.1."""
    if world_id == "00":
        pos = verdict["hits"] / 6.0
    else:
        pos = float(verdict["hits"])
    return (pos + 0.25 * verdict["partials"]
            - 0.5 * verdict["false_alarms"]
            - 0.01 * total_cost)
