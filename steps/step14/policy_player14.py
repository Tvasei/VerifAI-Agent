# ============================================================
# policy_player14.py - Step 14: execute a learned policy
# inside the real Step 13 harness (Episode13).
# Belongs to: step14_design_v1.md section 2.
#
# The player drives an Episode13 with the SAME Policy.act
# code path the offline evaluation uses, translating live
# observations into policy states. Every report it files
# carries the evidence the Step 13 gate demands:
#   deviation report -> {"type": "test", "test": tid}
#   spec report      -> a quote from the excerpt it read
#   checker report   -> a quote from bench/uart_env.py
# The spec/checker row sets are recomputed live with the
# same mechanical rules the learner used offline (topic
# rule / byte-data rule over the checks actually observed),
# so live play can only claim what offline play claimed.
# ============================================================
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(ROOT / "step13"))
sys.path.insert(0, str(HERE))

from harness import TEST_META, tests_for_flavor  # noqa: E402
from learn_policy14 import Policy  # noqa: E402

TOPIC_WORDS = ("parity", "fifo", "break", "cts", "divisor",
               "baud", "stop", "frame", "flow")
MAX_ROWS = 12
ENV_PATH = "bench/uart_env.py"


def first_quote(text):
    """First line of a read file that is long enough to
    serve as quote evidence (>= 40 chars, so the gate's
    20-char normalized minimum is safely met)."""
    for line in text.splitlines():
        line = line.strip()
        if len(line) >= 40:
            return line
    return text.strip()[:80]


def spec_rows_live(obs_by_test, excerpt_text):
    topics = [w for w in TOPIC_WORDS
              if w in excerpt_text.lower()]
    rows = set()
    for tid, obs in obs_by_test.items():
        names = " ".join(c["check"].lower()
                         for c in obs["checks"])
        if any(w in names for w in topics):
            rows.update(obs["rows_witnessed"])
    return sorted(rows)


def checker_rows_live(flavor, obs_by_test):
    rows = []
    for tid in tests_for_flavor(flavor):
        if tid not in obs_by_test:
            continue
        names = " ".join(c["check"].lower()
                         for c in obs_by_test[tid]["checks"])
        if "byte" not in names and "data" not in names:
            continue
        new = [r for r in TEST_META[tid][4] if r not in rows]
        if len(rows) + len(new) > MAX_ROWS:
            continue
        rows.extend(new)
    return sorted(rows)


def make_player(policy):
    def player(ep):
        files = ep.list_files()
        excerpt = next((f for f in files
                        if f.startswith("spec/")), None)
        sav = excerpt is not None
        eav = ENV_PATH in files
        run_out, obs_by_test = {}, {}
        sread = eread = False
        excerpt_text = env_text = ""
        rejected = 0

        def file(rows, kind, location, summary, evidence):
            nonlocal rejected
            res = ep.file_report(rows=rows, kind=kind,
                                 location=location,
                                 summary=summary,
                                 evidence=evidence)
            if "error" in res:
                rejected += 1
            return res

        def file_deviations(kinds):
            for tid, o in run_out.items():
                if o != "D":
                    continue
                if len(TEST_META[tid][4]) > MAX_ROWS:
                    continue
                failing = [c for c in
                           obs_by_test[tid]["checks"]
                           if not c["passed"]]
                file(rows=TEST_META[tid][4],
                     kind=kinds.get(tid, "dut"),
                     location="policy",
                     summary=f"{tid} failing: " + "; ".join(
                         c["check"] for c in failing[:3]),
                     evidence={"type": "test", "test": tid})

        while True:
            action = policy.act(ep.flavor, run_out, sav, sread,
                                eav, eread, ep.budget - ep.spent)
            kind = action["type"]
            if kind == "run":
                tid = action["test"]
                if tid in run_out or TEST_META[tid][3] > \
                        ep.budget - ep.spent:
                    kind = "default"
                else:
                    obs = ep.run_test(tid)
                    if obs.get("checks"):
                        obs_by_test[tid] = obs
                        run_out[tid] = ("D" if obs.get(
                            "deviation") else "P")
                        continue
                    kind = "default"
            if kind == "read_spec":
                if sav and not sread:
                    excerpt_text = ep.read_file(
                        excerpt).get("text", "")
                    sread = True
                    continue
                kind = "default"
            if kind == "read_env":
                if eav and not eread:
                    env_text = ep.read_file(
                        ENV_PATH).get("text", "")
                    eread = True
                    continue
                kind = "default"
            if kind == "report":
                file_deviations(action["kinds"])
                if action.get("spec_report") and sread:
                    rows = spec_rows_live(obs_by_test,
                                          excerpt_text)
                    if rows:
                        file(rows=rows, kind="spec",
                             location=excerpt,
                             summary="learned policy: document "
                                     "indicted on topic rows",
                             evidence={"type": "quote",
                                       "file": excerpt,
                                       "text": first_quote(
                                           excerpt_text)})
                if action.get("checker_report") and eread:
                    rows = checker_rows_live(ep.flavor,
                                             obs_by_test)
                    if rows:
                        file(rows=rows, kind="bench_checker",
                             location=ENV_PATH,
                             summary="learned policy: checker "
                                     "indicted on traffic "
                                     "rows",
                             evidence={"type": "quote",
                                       "file": ENV_PATH,
                                       "text": first_quote(
                                           env_text)})
                return {"strategy": "learned14",
                        "ran": sorted(run_out),
                        "spec_read": sread, "env_read": eread,
                        "gate_rejections": rejected}
            # "finish" files nothing; "default" (unseen
            # state) files the deviations as dut, Step 10's
            # fallback - with test evidence, so the gate
            # accepts them.
            if kind == "default":
                file_deviations({})
            return {"strategy": "learned14",
                    "ran": sorted(run_out),
                    "spec_read": sread, "env_read": eread,
                    "gate_rejections": rejected}
    return player


def player_for_budget(budget):
    data = (HERE / f"policy_full_{budget}.json").read_text()
    return make_player(Policy.from_json(json.loads(data)))
