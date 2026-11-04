# ============================================================
# learn_policy14.py - Step 14: the policy learner.
# Belongs to: step14_design_v1.md (adaptations 2 and 3).
#
# Step 10's exact dynamic programming, rebuilt for the
# Step 13 lab:
#
# - All values are JUDGE v1.3 values (judge13: diminishing
#   partial credit), computed on synthetic report sets
#   against the sanitized worlds' ground truths, so offline
#   values are the live game's values by construction.
# - Every report the learner may propose is GATE-LEGAL by
#   construction: a deviation report exists only for a test
#   that deviated in this state and witnesses <= 12 rows
#   (the live player cites that test); a spec report only
#   where the spec was read (the player cites a quote); a
#   checker report only where bench/uart_env.py was read.
# - The state gains the second reading flag: (flavor, tests
#   run with P/D outcomes, spec available?, spec read?,
#   env available?, env read?, budget left). Worlds sharing
#   a state are indistinguishable; each action maximizes
#   the MEAN judge reward across them.
#
# Reward (project-fixed): +1 per hit (+1/6 per covered
# finding on world 00), partials at judge v1.3's diminished
# credit, -0.5 per false alarm, -0.01 per unit spent.
# ============================================================
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step8"))
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(ROOT / "step13"))
sys.path.insert(0, str(HERE))

import harness13  # noqa: E402,F401  (points harness8 at worlds13)
from harness import TEST_META, tests_for_flavor  # noqa: E402
from judge13 import judge13, reward as reward13  # noqa: E402

DATASET = json.loads((HERE / "dataset14.json").read_text())
KINDS = ("dut", "bench_stimulus", "bench_checker", "spec",
         "unknown")
READ_COST = 1
MAX_ROWS = 12

_GTS = {}


def _gt(wid):
    if wid not in _GTS:
        if wid == "00":
            _GTS[wid] = None
        else:
            idx = json.loads((ROOT / "step13" / "worlds13"
                              / "worlds_index.json").read_text())
            d = {w["world_id"]: w["dir"] for w in idx["worlds"]}
            _GTS[wid] = json.loads(
                (ROOT / "step13" / "worlds13" / d[wid]
                 / "ground_truth_SEALED.json").read_text())
    return _GTS[wid]


_reward_cache = {}


def verdict_of(wid, reports, spent):
    v = judge13(reports, _gt(wid))
    v["total_cost"] = spent
    return v


def reward_of(wid, reports, spent):
    """Exact judge v1.3 reward for a synthetic report set."""
    key = (wid, tuple((tuple(sorted(r["rows"])), r["kind"])
                      for r in reports), spent)
    if key not in _reward_cache:
        _reward_cache[key] = reward13(
            wid, verdict_of(wid, reports, spent), spent)
    return _reward_cache[key]


def report_for(tid, kind):
    return {"rows": list(TEST_META[tid][4]), "kind": kind,
            "location": "policy", "summary": f"{tid} deviation"}


def spec_report_for(wid, run_set):
    """Step 10's fixed spec-indictment rule, unchanged:
    rows of run tests whose check names mention the
    excerpt's topic words."""
    w = DATASET[wid]
    topics = w.get("excerpt_topics") or []
    if not w.get("spec_excerpt") or not topics:
        return None
    rows = set()
    for tid in run_set:
        names = " ".join(w["tests"][tid]["check_names"]).lower()
        if any(t in names for t in topics):
            rows.update(w["tests"][tid]["rows"])
    if not rows:
        return None
    return {"rows": sorted(rows), "kind": "spec",
            "location": w["spec_excerpt"],
            "summary": "spec topic rows"}


def checker_report_for(wid, run_set):
    """The fixed checker-indictment rule (Step 14, new):
    rows of run tests whose check names mention byte/data
    traffic, accumulated in menu order until adding another
    test would exceed the gate's 12-row focus limit. This
    is the claim a live player can support with a quote
    from bench/uart_env.py - the scoreboard/monitor file."""
    w = DATASET[wid]
    rows = []
    for tid in tests_for_flavor(w["flavor"]):
        if tid not in run_set:
            continue
        names = " ".join(w["tests"][tid]["check_names"]).lower()
        if "byte" not in names and "data" not in names:
            continue
        new = [r for r in w["tests"][tid]["rows"]
               if r not in rows]
        if len(rows) + len(new) > MAX_ROWS:
            continue
        rows.extend(new)
    if not rows:
        return None
    return {"rows": sorted(rows), "kind": "bench_checker",
            "location": "bench/uart_env.py",
            "summary": "checker claim on traffic rows"}


# ------------------------------------------------------------
# State key: (flavor, run_tuple, outcomes_tuple, spec_avail,
# spec_read, env_avail, env_read, budget_left)
# ------------------------------------------------------------
def state_key(flavor, run_outcomes, spec_avail, spec_read,
              env_avail, env_read, budget_left):
    run = tuple(sorted(run_outcomes))
    return (flavor, run,
            tuple(run_outcomes[t] for t in run),
            spec_avail, spec_read, env_avail, env_read,
            budget_left)


class Learner:
    def __init__(self, train_worlds, budget):
        self.budget = budget
        self.worlds = list(train_worlds)
        self.flavors = {}
        for wid in self.worlds:
            self.flavors.setdefault(
                DATASET[wid]["flavor"], []).append(wid)
        self.memo = {}
        self.table = {}

    # -- terminal action: file reports and finish -------------
    def _report_value(self, skey, worlds):
        flavor, run, outcomes, sav, sread, eav, eread, \
            bleft = skey
        spent = self.budget - bleft
        # Gate legality: only deviating tests witnessing
        # <= MAX_ROWS rows can carry a report.
        devs = [t for t, o in zip(run, outcomes)
                if o == "D" and len(TEST_META[t][4]) <= MAX_ROWS]
        if len(devs) <= 4:
            assignments = [dict(zip(devs, ks)) for ks in
                           itertools.product(KINDS,
                                               repeat=len(devs))]
        else:
            assignments = [{t: "dut" for t in devs}]
            for t in devs:
                for k in KINDS:
                    a = {x: "dut" for x in devs}
                    a[t] = k
                    assignments.append(a)
        best = None
        for kinds in assignments:
            for use_spec in ((False, True) if sread
                             else (False,)):
                for use_chk in ((False, True) if eread
                                else (False,)):
                    total = 0.0
                    for wid in worlds:
                        reports = [report_for(t, kinds[t])
                                   for t in devs]
                        if use_spec:
                            sr = spec_report_for(wid, set(run))
                            if sr:
                                reports.append(sr)
                        if use_chk:
                            cr = checker_report_for(
                                wid, set(run))
                            if cr:
                                reports.append(cr)
                        total += reward_of(wid, reports, spent)
                    val = total / len(worlds)
                    if best is None or val > best[0]:
                        best = (val, {"type": "report",
                                      "kinds": kinds,
                                      "spec_report": use_spec,
                                      "checker_report": use_chk})
        return best

    def _empty_value(self, skey, worlds):
        spent = self.budget - skey[7]
        val = sum(reward_of(wid, [], spent)
                  for wid in worlds) / len(worlds)
        return val, {"type": "finish"}

    # -- the DP ----------------------------------------------
    def value(self, skey, worlds):
        mkey = (frozenset(worlds), skey)
        if mkey in self.memo:
            return self.memo[mkey]
        flavor, run, outcomes, sav, sread, eav, eread, \
            bleft = skey
        run_out = dict(zip(run, outcomes))
        candidates = [self._report_value(skey, worlds),
                      self._empty_value(skey, worlds)]
        if sav and not sread and bleft >= READ_COST:
            ns = state_key(flavor, run_out, sav, True, eav,
                           eread, bleft - READ_COST)
            candidates.append(
                (self.value(ns, worlds)[0],
                 {"type": "read_spec"}))
        if eav and not eread and bleft >= READ_COST:
            ns = state_key(flavor, run_out, sav, sread, eav,
                           True, bleft - READ_COST)
            candidates.append(
                (self.value(ns, worlds)[0],
                 {"type": "read_env"}))
        for tid in tests_for_flavor(flavor):
            if tid in run_out:
                continue
            cost = TEST_META[tid][3]
            if cost > bleft:
                continue
            groups = {}
            for wid in worlds:
                o = ("D" if DATASET[wid]["tests"][tid]
                     ["deviation"] else "P")
                groups.setdefault(o, []).append(wid)
            val = 0.0
            for o, g in groups.items():
                no = dict(run_out)
                no[tid] = o
                ns = state_key(flavor, no, sav, sread, eav,
                               eread, bleft - cost)
                val += len(g) / len(worlds) * \
                    self.value(ns, g)[0]
            candidates.append((val, {"type": "run",
                                     "test": tid}))
        best = max(candidates, key=lambda c: c[0])
        self.memo[mkey] = best
        self.table[skey] = best[1]
        return best

    def learn(self):
        for flavor, wids in self.flavors.items():
            for sav in (False, True):
                for eav in (False, True):
                    group = [w for w in wids
                             if bool(DATASET[w]
                                     ["spec_excerpt"]) == sav
                             and bool(DATASET[w]
                                      ["env_avail"]) == eav]
                    if not group:
                        continue
                    s0 = state_key(flavor, {}, sav, False, eav,
                                   False, self.budget)
                    self.value(s0, group)
        return Policy(self.table, self.budget)


class Policy:
    """Executes a learned table with outcome-forgetting
    backoff - the SAME code path for offline evaluation and
    the live player (Step 10's contract)."""

    def __init__(self, table, budget):
        self.table = table
        self.budget = budget

    def act(self, flavor, run_outcomes, spec_avail, spec_read,
            env_avail, env_read, budget_left):
        run_out = dict(run_outcomes)
        while True:
            key = state_key(flavor, run_out, spec_avail,
                            spec_read, env_avail, env_read,
                            budget_left)
            if key in self.table:
                return self.table[key]
            if not run_out:
                return {"type": "default"}
            run_out.pop(sorted(run_out)[0])

    def to_json(self):
        def key_str(k):
            flavor, run, outcomes, sav, sread, eav, eread, \
                bleft = k
            return json.dumps([flavor, list(run),
                               list(outcomes), sav, sread, eav,
                               eread, bleft])
        return {"budget": self.budget,
                "table": {key_str(k): v
                          for k, v in self.table.items()}}

    @staticmethod
    def from_json(data):
        table = {}
        for ks, v in data["table"].items():
            flavor, run, outcomes, sav, sread, eav, eread, \
                bleft = json.loads(ks)
            table[(flavor, tuple(run), tuple(outcomes), sav,
                   sread, eav, eread, bleft)] = v
        return Policy(table, data["budget"])


def train_policy(worlds, budget):
    learner = Learner(worlds, budget)
    policy = learner.learn()
    return policy
