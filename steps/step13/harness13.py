# ============================================================
# harness13.py - Step 13: the control layer. Belongs to:
# step13_design_v1.md sections 2.2, 2.3, 2.5.
#
# Episode13 = the Step 8 Episode, served from the SANITIZED
# world tree (step13/worlds13), with three changes, all in
# the lab and none in the agent:
#
# 1. An EVIDENCE GATE on file_report. Step 12's gate checked
#    form (focus, duplicates); this gate also checks that
#    the report carries evidence that exists in this episode:
#      {"type": "test", "test": "C1"} - that test ran here,
#        it DEVIATED from golden, and it witnesses at least
#        one claimed row. (A non-deviating test is baseline
#        behaviour: the Step 12 baseline trap, closed.)
#      {"type": "quote", "file": p, "text": q} - file p was
#        READ here and q (>= MIN_QUOTE chars, whitespace-
#        normalized) appears in what was read. The route for
#        defects tests cannot see: blind checkers, dead
#        knobs, spec lies.
#    The gate verifies the link exists; whether the evidence
#    truly implies the claim is the judge's business, after
#    finish(). Accepted reports store their evidence in the
#    episode log.
# 2. REPAIR HINTS + HARD STOP. Every rejection names the
#    concrete fix. Rejections are counted per identical
#    payload (rows + kind + evidence); the HARD_STOP_AT-th
#    rejection of the same payload answers with a hard-stop
#    notice, and later identical attempts get that notice
#    without re-checking. (Step 12, world 11 @30: one report
#    retried 37 times against a gate that taught nothing.)
# 3. GREP WITHOUT LINE NUMBERS. Hits come back as
#    "path: text". Step 12's world 11 @12 episode died
#    filing a grep line number as a Step 2 row; there is
#    now nothing in grep output that looks like a row.
#
# Judging is rule v1.3 (judge13.py).
# ============================================================
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(HERE))

import harness as harness8  # noqa: E402
from harness import Episode, REPORT_KINDS, TEST_META  # noqa
from judge12 import MAX_ROWS  # noqa: E402
from judge13 import judge13  # noqa: E402

# Point the Step 8 Episode machinery at the sanitized tree
# (same index format, same relative dirs; only the bench
# commentary differs).
harness8.STEP7 = HERE / "worlds13"

MIN_QUOTE = 20
HARD_STOP_AT = 3


def _norm(text):
    return re.sub(r"\s+", " ", text).strip()


class Episode13(Episode):
    """Step 8 Episode + evidence gate + judge v1.3,
    served from the sanitized worlds."""

    def __init__(self, *args, **kwargs):
        # Episode state the gate needs, created before the
        # base constructor starts logging actions.
        self._test_outcomes = {}   # test id -> deviation bool
        self._read_texts = {}      # view path -> text read
        self._reject_counts = {}   # payload key -> rejections
        self._hard_stopped = set()
        super().__init__(*args, **kwargs)

    # -- observation bookkeeping ------------------------------
    def read_file(self, relpath):
        obs = super().read_file(relpath)
        if "text" in obs:
            self._read_texts[relpath] = obs["text"]
        return obs

    def run_test(self, test_id):
        obs = super().run_test(test_id)
        if "deviation" in obs:
            self._test_outcomes[obs["test"]] = obs["deviation"]
        return obs

    def grep(self, pattern):
        # Design 2.5: same search as Step 8, but hits carry
        # no line numbers (":NNN:" is stripped from the
        # "path:NNN: text" format the base harness emits).
        obs = super().grep(pattern)
        if "hits" in obs:
            obs["hits"] = [re.sub(r"^([^:]+):\d+: ", r"\1: ", h)
                           for h in obs["hits"]]
        return obs

    # -- the evidence gate -------------------------------------
    def _reject(self, key, reason, msg):
        n = self._reject_counts.get(key, 0) + 1
        self._reject_counts[key] = n
        self._log("file_report_rejected",
                  {"reason": reason, "count": n}, 0)
        if n >= HARD_STOP_AT:
            self._hard_stopped.add(key)
            msg += (f" HARD STOP: this exact report has now "
                    f"been rejected {n} times and will not be "
                    f"re-examined. Change the rows, the kind, "
                    f"or the evidence - resubmitting it "
                    f"unchanged cannot succeed.")
        return {"error": msg, "rejected": reason,
                "rejections_for_this_report": n}

    def _check_evidence(self, rows, evidence):
        """(ok, reason, hint) for the evidence link."""
        if not isinstance(evidence, dict) \
                or "type" not in evidence:
            return (False, "no_evidence",
                    "attach evidence: {\"type\": \"test\", "
                    "\"test\": \"<a test that deviated>\"} or "
                    "{\"type\": \"quote\", \"file\": \"<a file "
                    "you read>\", \"text\": \"<exact quote>\"}")
        etype = evidence["type"]
        if etype == "test":
            tid = str(evidence.get("test", "")).upper()
            if tid not in TEST_META:
                return (False, "evidence_test_unknown",
                        f"no test named {tid!r} exists; name "
                        f"one of this lab's tests")
            if tid not in self._test_outcomes:
                return (False, "evidence_test_not_run",
                        f"test {tid} has not been run in this "
                        f"episode; run it first, and file only "
                        f"if it deviates")
            if not self._test_outcomes[tid]:
                return (False, "evidence_test_no_deviation",
                        f"test {tid} ran and did NOT deviate - "
                        f"its failures are baseline behaviour, "
                        f"present in the healthy lab too, so "
                        f"they cannot support a defect claim. "
                        f"If you believe the checker or the "
                        f"spec is at fault, read the relevant "
                        f"file and cite it as a quote instead")
            witnessed = set(TEST_META[tid][4])
            if not witnessed & set(rows):
                return (False, "evidence_rows_unlinked",
                        f"test {tid} witnesses rows "
                        f"{sorted(witnessed)}, none of which "
                        f"you claimed; claim rows the evidence "
                        f"implicates, or cite different evidence")
            return (True, "", "")
        if etype == "quote":
            path = evidence.get("file", "")
            text = evidence.get("text", "")
            if path not in self._read_texts:
                return (False, "evidence_file_not_read",
                        f"file {path!r} has not been read in "
                        f"this episode; read_file it first, "
                        f"then quote from what you saw")
            if len(_norm(str(text))) < MIN_QUOTE:
                return (False, "evidence_quote_short",
                        f"the quote is under {MIN_QUOTE} "
                        f"characters; quote the full line or "
                        f"passage your claim rests on")
            if _norm(str(text)) not in _norm(
                    self._read_texts[path]):
                return (False, "evidence_quote_not_found",
                        "that quote does not appear in the "
                        "file as read; copy the passage "
                        "exactly (whitespace aside)")
            return (True, "", "")
        return (False, "evidence_type_unknown",
                "evidence type must be \"test\" or \"quote\"")

    def file_report(self, rows, kind, location, summary,
                    evidence=None):
        if kind not in REPORT_KINDS:
            return {"error": f"kind must be one of "
                             f"{REPORT_KINDS}"}
        try:
            rows = sorted({int(r) for r in rows})
        except (TypeError, ValueError):
            return {"error": "rows must be Step 2 row "
                             "numbers"}
        if not rows or any(r < 1 or r > 36 for r in rows):
            return {"error": "rows must be Step 2 row "
                             "numbers in 1..36"}
        key = (tuple(rows), kind,
               _norm(str(sorted(
                   (evidence or {}).items()))) if isinstance(
                   evidence, dict) else "")
        if key in self._hard_stopped:
            self._log("file_report_rejected",
                      {"reason": "hard_stopped"}, 0)
            return {"error": "report rejected by the filing "
                             "gate: HARD STOP - this exact "
                             "report was already rejected "
                             f"{HARD_STOP_AT} times and will "
                             "not be re-examined. Change the "
                             "rows, the kind, or the evidence.",
                    "rejected": "hard_stopped"}
        # Gate rule 1 (Step 13): the evidence link.
        ok, reason, hint = self._check_evidence(rows, evidence)
        if not ok:
            return self._reject(
                key, reason,
                f"report rejected by the evidence gate "
                f"({reason}). Repair: {hint}.")
        # Gate rule 2 (Step 12): focus.
        if len(rows) > MAX_ROWS:
            return self._reject(
                key, "too_wide",
                f"report rejected by the filing gate: it "
                f"names {len(rows)} rows; one report may name "
                f"at most {MAX_ROWS}. Repair: narrow it to "
                f"the rows your evidence actually implicates "
                f"- one report, one claim.")
        # Gate rule 3 (Step 12): no exact duplicates.
        for rep in self.reports:
            if (tuple(rep["rows"]), rep["kind"]) == \
                    (tuple(rows), kind):
                return self._reject(
                    key, "duplicate",
                    "report rejected by the filing gate: an "
                    "identical report (same rows and kind) is "
                    "already filed. Repair: duplicates are "
                    "not scored; file only new claims, with "
                    "new evidence.")
        result = super().file_report(rows, kind, location,
                                     summary)
        self.reports[-1]["evidence"] = evidence
        self._log("file_report_evidence",
                  {"report": len(self.reports),
                   "evidence": evidence}, 0)
        result["gate"] = "accepted (evidence verified)"
        return result

    def _judge(self, gt):
        if self.world_id == "00":
            verdict = judge13(self.reports, None)
        else:
            verdict = judge13(self.reports, gt)
        verdict["total_cost"] = self.spent
        verdict["budget"] = self.budget
        verdict["efficiency"] = (verdict["hits"] / self.spent
                                 if self.spent else 0.0)
        return verdict
