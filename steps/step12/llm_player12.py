# ============================================================
# llm_player12.py - Step 12: the Step 11 LLM player with a
# v2 prompt, v2 inputs, and two pieces of light scaffolding.
# The model, the action protocol, and the costs are Step 11's,
# unchanged - what changes is the agent's working conditions:
#
# Prompt v2 (SYSTEM_PROMPT12): the scoring paragraph now
# tells the truth about judge v1.2 (focus is enforced, an
# unfocused report scores as an alarm, silence beats a false
# alarm on a clean lab), plus an investigation doctrine
# distilled from Step 11's transcripts: file provisional
# reports when evidence appears; on a fully green board,
# read the checker and the spec instead of accusing the
# design; a failing check names a symptom, not a side.
#
# Input v2: the start message annotates every file with a
# one-line role (where the scoreboard lives, what the spec
# is), and a deviating test's observation names the files
# that implement its checks.
#
# Scaffolding: every observation after the first echoes the
# reports filed so far, and crossing half the budget appends
# one checkpoint line reminding the agent to file its
# provisional conclusions while it still can.
# ============================================================
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step11"))
sys.path.insert(0, str(HERE))

from harness import TEST_META, tests_for_flavor  # noqa: E402
from llm_player import (MockAdapter, OpenAICompatAdapter,  # noqa
                        TransformersAdapter, GREP_CAP,
                        MAX_REPAIRS, MAX_TURNS, READ_CAP,
                        ROW_INDEX, parse_action, validate)

SYSTEM_PROMPT12 = """\
You are an investigator in a hardware verification lab. The lab contains a Wishbone UART (wbuart32), a cocotb testbench in three tiers (A: register readback, B: traffic with a wire monitor and scoreboard, C: pin driving and error injection), and sometimes a spec excerpt. Something in this lab may be wrong - in the design (DUT), in the testbench's stimulus, in its checker, or in the spec document - or what you find may be the design's genuine behavior. Your job: find what is wrong, where, and report it precisely before your budget runs out.

You act by replying with EXACTLY ONE JSON object per turn, no prose outside it. Actions:
{"action": "list_files"}
{"action": "read_file", "path": "<path from the file list>"}
{"action": "grep", "pattern": "<regex over view files>"}
{"action": "run_test", "test": "<test id>"}
{"action": "file_report", "rows": [<at most 12 row numbers>], "kind": "<kind>", "location": "<file or register>", "summary": "<one or two sentences>"}
{"action": "finish"}

Costs: list_files and file_report are free; read_file and grep cost 1; run_test costs 1 (tier A), 2 (tier B) or 3 (tier C). You cannot spend past your budget. Plan: tests are the most expensive evidence; source files and the spec are cheap and often decisive.

After you run a test you will see: how many of its checks passed here, its GOLDEN baseline (passes in the verified healthy lab), whether it DEVIATED (fewer passes than golden - this lab differs from the healthy lab on this test), the Step 2 rows the test witnesses, and the failing checks with expected vs observed values. A failing check WITHOUT deviation also fails in the healthy lab - it is baseline behavior, not this lab's defect.

Report kinds: "dut" (the design is wrong), "bench_stimulus" (the bench fails to apply what it asks - a dead knob), "bench_checker" (the bench applies it but its witness/scoreboard cannot see the truth), "spec" (the document disagrees with the hardware), "unknown".
Scoring, in words: a report whose rows overlap the real defect AND whose kind names the right side earns full credit. A report connected on only one axis (right rows, wrong side - or the right side blamed for real symptoms) earns partial credit. A report disconnected from the real defect on both axes is a false alarm and is penalized. Precision is enforced, not just advised: the filing gate rejects any report naming more than 12 rows and any exact duplicate of a report already filed, and a report that names everything localizes nothing - it scores as a false alarm. One report, one specific claim. Filing nothing earns nothing but costs nothing beyond what you spent, and on a lab that is truly clean, finishing with no report beats a false alarm.

How to investigate: (1) When a test deviates, file a provisional report for what the failing checks show while the evidence is fresh - reports are free, you may file more later, and a budget that runs out takes unfiled conclusions with it. (2) When NO test deviates, do not conclude the lab is healthy and do not accuse the design at random: a fully green board can mean the witnesses are blind. Read the checker and scoreboard code (bench/uart_env.py, bench/test_tier_*.py) and, if a spec excerpt is present, read it and compare its claims against the hardware - some defects live exactly where tests cannot see. (3) A failing check names a symptom, not a side: before blaming the design for an error flag or a wrong value, consider whether the bench's own code could be producing or hiding it. (4) Keep every report narrow: the rows that one piece of evidence implicates, no more.

The 36 evidence rows (Step 2 index):
""" + ROW_INDEX + """

The RTL and bench sources are in your file list: reading them is allowed and often the only way to tell a bench lie from a design bug. Begin."""

TEST_FILE = {"step4": "test_tier_a.py",
             "step5": "test_tier_b.py",
             "step6": "test_tier_c.py"}

CHECKPOINT = ("CHECKPOINT: half your budget is spent. If "
              "any test has deviated, file provisional "
              "reports for your current suspects now - you "
              "can file more later, but conclusions you "
              "never file score nothing.")


def file_note(path):
    """Input v2: a one-line role for each file in the view."""
    base = path.rsplit("/", 1)[-1]
    if path == "manifest.json":
        return "the lab manifest: what this lab provides"
    if path.startswith("rtl/"):
        return "design source (Verilog)"
    if path.startswith("spec/"):
        return "spec excerpt: the document's claims"
    if base == "Makefile":
        return "build file that runs the tests"
    if base == "wb.py":
        return "Wishbone bus driver used by the tests"
    if base == "uart_env.py":
        return ("testbench environment: wire monitor and "
                "scoreboard (the checker)")
    if base.startswith("test_tier_"):
        tier = base.split("_")[-1].split(".")[0].upper()
        return f"the tier {tier} tests"
    if base.startswith("results"):
        return "test results (regenerated by each run)"
    return ""


def render_start12(ep):
    files = ep.list_files()
    annotated = "; ".join(
        f"{f} ({file_note(f)})" if file_note(f) else f
        for f in files)
    tests = ", ".join(
        f"{t} (cost {TEST_META[t][3]})"
        for t in tests_for_flavor(ep.flavor))
    return (f"Episode start. Bench flavor: {ep.flavor}. "
            f"Budget: {ep.budget}.\nFiles in view: "
            f"{annotated}\nTests available: {tests}\n"
            f"Reply with exactly one JSON action.")


def render_run12(ep, tid, obs):
    if "error" in obs:
        return (f"run_test {tid} failed: {obs['error']}. "
                f"Budget left: {ep.budget - ep.spent}.")
    lines = [f"run_test {tid}: passed {obs['n_pass']} of "
             f"{obs['n_checks']} checks. "
             f"golden_baseline: {obs['golden_pass']}. "
             f"deviation_from_golden: "
             f"{'YES' if obs['deviation'] else 'no'}.",
             f"rows_witnessed: {obs['rows_witnessed']}"]
    for c in obs["checks"]:
        if not c["passed"]:
            lines.append(
                f"  FAIL: {c['check']} | expected: "
                f"{c.get('expected')} | observed: "
                f"{c.get('observed')}")
    if obs["deviation"]:
        lines.append(
            f"The checks of {tid} are implemented in "
            f"bench/{TEST_FILE[ep.flavor]}; the wire "
            f"monitor and scoreboard live in "
            f"bench/uart_env.py.")
    lines.append(f"Budget left: {ep.budget - ep.spent}.")
    return "\n".join(lines)


def llm_player12(ep, adapter):
    """Play one episode (Step 11 loop + v2 scaffolding).

    Returns (info, conversation), like llm_player.llm_player.
    """
    convo = []
    user = render_start12(ep)
    repairs = 0
    filed = 0
    rejected = 0
    checkpoint_done = False

    def suffix():
        nonlocal checkpoint_done
        parts = []
        if ep.reports:
            parts.append("Reports filed so far: " + "; ".join(
                f"#{i + 1} rows {r['rows']} kind {r['kind']}"
                for i, r in enumerate(ep.reports)))
        if not checkpoint_done and ep.spent > 0 \
                and 2 * ep.spent >= ep.budget:
            parts.append(CHECKPOINT)
            checkpoint_done = True
        return ("\n" + "\n".join(parts)) if parts else ""

    for _ in range(MAX_TURNS):
        convo.append({"role": "user", "content": user})
        reply = adapter.complete(SYSTEM_PROMPT12, convo)
        convo.append({"role": "assistant", "content": reply})
        act = parse_action(reply)
        problem = validate(act, ep) if act is not None \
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
                summary=str(act.get("summary", "")))
            if "error" in res:
                rejected += 1
                user = (f"Report REJECTED: {res['error']} "
                        f"Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
            else:
                filed += 1
                user = (f"Report filed (#{filed}: rows "
                        f"{act['rows']}, kind "
                        f"{act['kind']}). Budget left: "
                        f"{ep.budget - ep.spent}." + suffix())
    info = {"strategy": "llm12", "adapter": adapter.name,
            "repairs": repairs, "reports": filed,
            "rejected": rejected}
    return info, convo
