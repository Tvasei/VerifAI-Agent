# ============================================================
# policy_player.py - Step 10: execute a learned policy inside
# the real Step 8 harness.
#
# The player drives an Episode with the SAME Policy.act code
# path the offline counterfactual evaluation used
# (learn_policy.Policy), translating live observations into
# policy states: a test's outcome is "D" when its live
# observation deviates from the golden baseline, "P"
# otherwise. The spec report's rows are recomputed live with
# the fixed topic rule (excerpt words -> rows of tests whose
# check names mention them), exactly as spec_reader does.
# ============================================================
import sys
from pathlib import Path

STEP10 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP10.parent / "step8"))
sys.path.insert(0, str(STEP10))
from harness import TEST_META  # noqa: E402
from learn_policy import Policy  # noqa: E402

TOPIC_WORDS = ("parity", "fifo", "break", "cts", "divisor",
               "baud", "stop", "frame", "flow")


def make_player(policy):
    def player(ep):
        files = ep.list_files()
        excerpt = next((f for f in files
                        if f.startswith("spec/")), None)
        avail = excerpt is not None
        run_out, obs_by_test = {}, {}
        read, excerpt_text = False, ""
        while True:
            action = policy.act(ep.flavor, run_out, avail, read,
                                ep.budget - ep.spent)
            kind = action["type"]
            if kind == "run":
                tid = action["test"]
                if tid in run_out or \
                        TEST_META[tid][3] > ep.budget - ep.spent:
                    kind = "default"
                else:
                    obs = ep.run_test(tid)
                    if obs.get("checks"):
                        obs_by_test[tid] = obs
                        run_out[tid] = ("D" if obs.get(
                            "deviation") else "P")
                        continue
                    kind = "default"
            if kind == "read":
                if avail and not read:
                    excerpt_text = ep.read_file(
                        excerpt).get("text", "")
                    read = True
                    continue
                kind = "default"
            if kind == "report":
                for tid, o in run_out.items():
                    if o != "D":
                        continue
                    failing = [c for c in
                               obs_by_test[tid]["checks"]
                               if not c["passed"]]
                    ep.file_report(
                        rows=TEST_META[tid][4],
                        kind=action["kinds"].get(tid, "dut"),
                        location="policy",
                        summary=f"{tid} failing: " + "; ".join(
                            c["check"] for c in failing[:3]))
                if action.get("spec_report") and read:
                    topics = [w for w in TOPIC_WORDS
                              if w in excerpt_text.lower()]
                    rows = set()
                    for tid, obs in obs_by_test.items():
                        names = " ".join(
                            c["check"].lower()
                            for c in obs["checks"])
                        if any(w in names for w in topics):
                            rows.update(obs["rows_witnessed"])
                    if rows:
                        ep.file_report(
                            rows=sorted(rows), kind="spec",
                            location=excerpt,
                            summary="learned policy: document "
                                    "indicted on topic rows")
                return {"strategy": "learned",
                        "ran": sorted(run_out), "read": read}
            # "finish" or "default": on default, file the
            # deviations as dut (the table's fallback rule);
            # on finish, file nothing.
            if kind == "default":
                for tid, o in run_out.items():
                    if o == "D":
                        ep.file_report(
                            rows=TEST_META[tid][4], kind="dut",
                            location="policy",
                            summary=f"{tid} failing (default)")
            return {"strategy": "learned",
                    "ran": sorted(run_out), "read": read}
    return player


def player_for_budget(budget):
    data = (STEP10 / f"policy_full_{budget}.json").read_text()
    import json
    return make_player(Policy.from_json(json.loads(data)))
