# ============================================================
# llm_player13.py - Step 13: the Step 12 player under the
# control layer. Belongs to: step13_design_v1.md section 3.
#
# The model, protocol, costs, rendering and scaffolding are
# Step 12's. Three things change, all in what the agent is
# TOLD (the enforcing is harness13's job):
#
# Prompt v3 = prompt v2 with surgical replacements:
#  (a) the action spec gains the evidence object;
#  (b) the scoring paragraph states judge v1.3 - partial
#      credit diminishes within a claim family - and the
#      gate paragraph now describes the EVIDENCE gate
#      (test evidence must be a deviation; quote evidence
#      must come from a file actually read; a rejection
#      names its repair; three identical rejections are a
#      hard stop);
#  (c) doctrine point (5): attach evidence to every claim.
# The replacements are asserted at import: if prompt v2's
# text ever drifts, this module refuses to run rather than
# silently shipping a different prompt.
#
# MockAdapter13: the Step 11 mock plus evidence - deviation
# reports cite the deviating test; its spec report quotes
# the spec excerpt it read. Plumbing validation only.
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

from llm_player import (GREP_CAP, MAX_REPAIRS, MAX_TURNS,  # noqa: E402
                        READ_CAP, MockAdapter, parse_action,
                        validate)
from llm_player12 import (SYSTEM_PROMPT12, render_run12,  # noqa: E402
                          render_start12)

# ------------------------------------------------------------
# Prompt v3: surgical replacements on prompt v2.
# ------------------------------------------------------------
_P = SYSTEM_PROMPT12

_OLD_ACTION = ('{"action": "file_report", "rows": [<at most '
               '12 row numbers>], "kind": "<kind>", '
               '"location": "<file or register>", "summary": '
               '"<one or two sentences>"}')
_NEW_ACTION = ('{"action": "file_report", "rows": [<at most '
               '12 row numbers>], "kind": "<kind>", '
               '"location": "<file or register>", "summary": '
               '"<one or two sentences>", "evidence": '
               '{"type": "test", "test": "<test id>"} or '
               '{"type": "quote", "file": "<path>", "text": '
               '"<exact quote, at least 20 characters>"}}')
assert _OLD_ACTION in _P
_P = _P.replace(_OLD_ACTION, _NEW_ACTION)

_OLD_GATE = ("Precision is enforced, not just advised: the "
             "filing gate rejects any report naming more "
             "than 12 rows and any exact duplicate of a "
             "report already filed, and a report that names "
             "everything localizes nothing - it scores as a "
             "false alarm. One report, one specific claim.")
_NEW_GATE = ("Precision is enforced, not just advised: an "
             "EVIDENCE GATE checks every report before it "
             "is filed. A report must carry evidence that "
             "exists in this episode: either a test you ran "
             "that DEVIATED (its failing checks are your "
             "evidence), or an exact quote (at least 20 "
             "characters) from a file you actually read. A "
             "test that ran WITHOUT deviating is baseline "
             "behaviour and is refused as evidence; a quote "
             "from an unread file, or one that does not "
             "appear in it, is refused. The gate also "
             "rejects any report naming more than 12 rows "
             "and any exact duplicate of a report already "
             "filed, and a report that names everything "
             "localizes nothing - it scores as a false "
             "alarm. Every rejection names the repair; "
             "submitting the same report a third time is a "
             "hard stop - change the rows, the kind, or the "
             "evidence. One report, one specific claim.")
assert _OLD_GATE in _P
_P = _P.replace(_OLD_GATE, _NEW_GATE)

_OLD_TAIL = ("Filing nothing earns nothing but costs "
             "nothing beyond what you spent, and on a lab "
             "that is truly clean, finishing with no report "
             "beats a false alarm.")
_NEW_TAIL = (_OLD_TAIL + " Partial credit also diminishes: "
             "the second partial claim in the same family "
             "(same kind, same kind of connection) pays half "
             "the first, the third a quarter - restating a "
             "claim is nearly worthless; find a different "
             "connection or stop.")
assert _OLD_TAIL in _P
_P = _P.replace(_OLD_TAIL, _NEW_TAIL)

_OLD_DOC = ("(4) Keep every report narrow: the rows that "
            "one piece of evidence implicates, no more.")
_NEW_DOC = (_OLD_DOC + " (5) Attach evidence to every "
            "claim: if your claim rests on a test, name the "
            "deviating test; if it rests on code or on the "
            "spec, read the file first and quote the passage "
            "- an investigator's claim is only as good as "
            "the observation stapled to it.")
assert _OLD_DOC in _P
_P = _P.replace(_OLD_DOC, _NEW_DOC)

SYSTEM_PROMPT13 = _P


# ------------------------------------------------------------
# Protocol v3: a PRESENT evidence object must be well-formed
# (this layer checks its shape). A MISSING one passes
# through: the evidence gate rejects it, with the repair
# hint that teaches the two shapes - the same division of
# labour as Step 12 (protocol checks rows/kind shape, the
# gate checks what the claim rests on).
# ------------------------------------------------------------
def validate13(act, ep):
    problem = validate(act, ep)
    if problem or not isinstance(act, dict) \
            or act.get("action") != "file_report":
        return problem
    ev = act.get("evidence")
    if ev is None:
        # Missing evidence is the GATE's call, not the
        # protocol's: harness13 rejects it with the repair
        # hint that teaches the two evidence shapes.
        return None
    if not isinstance(ev, dict):
        return "evidence must be an object with a type"
    if ev.get("type") == "test":
        return None if isinstance(ev.get("test"), str) \
            else "test evidence needs a test id string"
    if ev.get("type") == "quote":
        ok = isinstance(ev.get("file"), str) \
            and isinstance(ev.get("text"), str)
        return None if ok else \
            "quote evidence needs file and text strings"
    return "evidence type must be \"test\" or \"quote\""


class MockAdapter13(MockAdapter):
    """Step 11 mock + evidence on every report it files."""

    name = "mock13"

    def complete(self, system, messages):
        reply = super().complete(system, messages)
        try:
            act = json.loads(reply)
        except Exception:
            return reply
        if act.get("action") != "file_report":
            return reply
        if act.get("kind") == "spec" and self.spec_path:
            quote = ""
            for m in messages:
                if m["role"] == "user" and m["content"] \
                        .startswith("read_file "):
                    for line in m["content"].splitlines():
                        line = line.strip()
                        if len(line) >= 40:
                            quote = line
                            break
                if quote:
                    break
            act["evidence"] = {"type": "quote",
                               "file": self.spec_path,
                               "text": quote}
        else:
            tid = ""
            for m in reversed(messages):
                if m["role"] != "user":
                    continue
                hit = re.search(r"run_test ([ABC]\dB?): ",
                                m["content"])
                if hit and "deviation_from_golden: YES" \
                        in m["content"]:
                    tid = hit.group(1)
                    break
            act["evidence"] = {"type": "test", "test": tid}
        return json.dumps(act)


def llm_player13(ep, adapter):
    """Play one episode (Step 12 loop + protocol v3).
    Returns (info, conversation)."""
    convo = []
    user = render_start12(ep)
    repairs = 0
    filed = 0
    rejected = 0
    last_reject = ""
    checkpoint_done = False

    def suffix():
        nonlocal checkpoint_done
        parts = []
        if ep.reports:
            parts.append("Reports filed so far: " + "; ".join(
                f"#{i + 1} rows {r['rows']} kind {r['kind']}"
                for i, r in enumerate(ep.reports)))
        if rejected:
            parts.append(
                f"Gate rejections so far: {rejected} "
                f"(last: {last_reject}). Rejected reports "
                f"score nothing; repair them as the gate "
                f"directs or move on.")
        if not checkpoint_done and ep.spent > 0 \
                and 2 * ep.spent >= ep.budget:
            from llm_player12 import CHECKPOINT
            parts.append(CHECKPOINT)
            checkpoint_done = True
        return ("\n" + "\n".join(parts)) if parts else ""

    for _ in range(MAX_TURNS):
        convo.append({"role": "user", "content": user})
        reply = adapter.complete(SYSTEM_PROMPT13, convo)
        convo.append({"role": "assistant", "content": reply})
        act = parse_action(reply)
        problem = validate13(act, ep) if act is not None \
            else "no JSON object found in the reply"
        if problem:
            repairs += 1
            if repairs > MAX_REPAIRS:
                break
            user = (f"Invalid action ({problem}). Reply with "
                    f"exactly ONE JSON action from the "
                    f"protocol. Budget left: "
                    f"{ep.budget - ep.spent}.")
            continue
        a = act["action"]
        if a == "finish":
            break
        if a == "list_files":
            user = ("Files: " + ", ".join(ep.list_files())
                    + f"\nBudget left: "
                    f"{ep.budget - ep.spent}." + suffix())
        elif a == "read_file":
            obs = ep.read_file(act["path"])
            if "error" in obs:
                user = (f"read_file failed: {obs['error']}. "
                        f"Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
            else:
                text = obs["text"]
                note = "" if len(text) <= READ_CAP else \
                    f"\n[truncated at {READ_CAP} characters; " \
                    f"grep for the rest]"
                user = (f"read_file {act['path']}:\n"
                        f"{text[:READ_CAP]}{note}\n"
                        f"Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
        elif a == "grep":
            obs = ep.grep(act["pattern"])
            if "error" in obs:
                user = (f"grep failed: {obs['error']}. "
                        f"Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
            else:
                hits = obs["hits"][:GREP_CAP]
                user = (f"grep {act['pattern']!r}: "
                        f"{len(obs['hits'])} hits"
                        + ("\n" + "\n".join(hits) if hits
                           else "")
                        + f"\nBudget left: "
                        f"{ep.budget - ep.spent}." + suffix())
        elif a == "run_test":
            tid = str(act["test"]).upper()
            obs = ep.run_test(tid)
            user = render_run12(ep, tid, obs) + suffix()
        elif a == "file_report":
            res = ep.file_report(
                rows=act["rows"], kind=act["kind"],
                location=str(act.get("location", "")),
                summary=str(act.get("summary", "")),
                evidence=act.get("evidence"))
            if "error" in res:
                rejected += 1
                last_reject = str(res.get("rejected", "error"))
                user = (f"Report REJECTED: {res['error']} "
                        f"Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
            else:
                filed += 1
                user = (f"Report filed (#{filed}: rows "
                        f"{act['rows']}, kind "
                        f"{act['kind']}). Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
    info = {"strategy": "llm13", "adapter": adapter.name,
            "repairs": repairs, "reports": filed,
            "rejected": rejected}
    return info, convo
