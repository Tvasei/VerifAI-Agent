# ============================================================
# learn_policy.py - Step 10: the policy learner.
# Belongs to: step10_learned_policy_design_v1.md
#
# Learns a policy (state -> action) by exact dynamic
# programming over merged abstract states, per bench flavor,
# on a training set of worlds from dataset.json. A state is
# everything an investigator has legitimately seen: the tests
# run so far with their outcomes (pass / deviate), whether a
# spec excerpt is available and was read, and the remaining
# budget. Worlds sharing a state are indistinguishable to the
# policy, so each chosen action maximizes the MEAN judge
# reward across the training worlds in that state - the
# policy can only exploit regularities several worlds share.
#
# All scoring goes through the Step 8 harness's own judge
# (Episode._judge on synthetic report sets), so offline values
# are the live game's values by construction.
#
# Reward (fixed in the design doc): +1 per hit (+1/6 per
# covered finding on world 00), +0.25 per partial report,
# -0.5 per false alarm, -0.01 per unit spent.
# ============================================================
import itertools
import json
import shutil
import sys
from pathlib import Path

STEP10 = Path(__file__).resolve().parent
ROOT = STEP10.parent
sys.path.insert(0, str(ROOT / "step8"))
from harness import Episode, TEST_META, tests_for_flavor  # noqa: E402

DATASET = json.loads((STEP10 / "dataset.json").read_text())
KINDS = ("dut", "bench_stimulus", "bench_checker", "spec",
         "unknown")
READ_COST = 1

_judges = {}


def _judge_ep(wid):
    if wid not in _judges:
        ep = Episode(wid, budget=10 ** 6)
        gt = json.loads(Path(ep._gt_path).read_text())
        _judges[wid] = (ep, gt)
    return _judges[wid]


def cleanup_judges():
    for ep, _ in _judges.values():
        shutil.rmtree(ep.run_dir, ignore_errors=True)
    _judges.clear()


_reward_cache = {}


def verdict_of(wid, reports, spent):
    ep, gt = _judge_ep(wid)
    ep.reports = reports
    ep.spent = spent
    return ep._judge(gt)


def reward_of(wid, reports, spent):
    """Exact judge reward for a synthetic report set."""
    key = (wid, tuple((tuple(sorted(r["rows"])), r["kind"])
                      for r in reports), spent)
    if key not in _reward_cache:
        v = verdict_of(wid, reports, spent)
        hits = v["hits"] / 6 if wid == "00" else v["hits"]
        _reward_cache[key] = (
            hits + 0.25 * v["partials"]
            - 0.5 * v["false_alarms"] - 0.01 * spent)
    return _reward_cache[key]


def report_for(tid, kind):
    return {"rows": list(TEST_META[tid][4]), "kind": kind,
            "location": "policy", "summary": f"{tid} deviation"}


def spec_report_for(wid, run_set):
    """The fixed spec-indictment rule, computed mechanically
    from the tests run so far: rows of run tests whose check
    names mention the excerpt's topic words. Identical inputs
    (excerpt text, bench check names) are available to a live
    player, and policy_player.py computes it the same way -
    a policy may only indict the document over evidence it
    actually gathered."""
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


# ------------------------------------------------------------
# State handling. A state key is:
#   (flavor, run_tuple, outcomes_tuple, spec_avail, spec_read,
#    budget_left)
# where outcomes_tuple aligns with sorted(run_tuple) and each
# entry is "P" (pass, matched golden) or "D" (deviated).
# ------------------------------------------------------------
def state_key(flavor, run_outcomes, spec_avail, spec_read,
              budget_left):
    run = tuple(sorted(run_outcomes))
    return (flavor, run,
            tuple(run_outcomes[t] for t in run),
            spec_avail, spec_read, budget_left)


class Learner:
    def __init__(self, train_worlds, budget):
        self.budget = budget
        self.worlds = list(train_worlds)
        self.flavors = {}
        for wid in self.worlds:
            self.flavors.setdefault(
                DATASET[wid]["flavor"], []).append(wid)
        self.memo = {}
        self.table = {}   # state_key -> chosen action (dict)

    # -- terminal action: file reports and finish -------------
    def _report_value(self, skey, worlds):
        flavor, run, outcomes, avail, read, bleft = skey
        spent = self.budget - bleft
        devs = [t for t, o in zip(run, outcomes) if o == "D"]
        # Candidate kind assignments for the deviating tests.
        if len(devs) <= 4:
            assignments = [dict(zip(devs, ks)) for ks in
                           itertools.product(KINDS,
                                               repeat=len(devs))]
        else:
            # Per-test independent candidates + the all-dut
            # default; exact search is 5^|D| and |D| >= 5 only
            # occurs on near-full suites.
            assignments = [{t: "dut" for t in devs}]
            for t in devs:
                for k in KINDS:
                    a = {x: "dut" for x in devs}
                    a[t] = k
                    assignments.append(a)
        best = None
        for kinds in assignments:
            for use_spec in ((False, True) if read else
                             (False,)):
                total = 0.0
                for wid in worlds:
                    reports = [report_for(t, kinds[t])
                               for t in devs]
                    if use_spec:
                        sr = spec_report_for(wid, set(run))
                        if sr:
                            reports.append(sr)
                    total += reward_of(wid, reports, spent)
                val = total / len(worlds)
                if best is None or val > best[0]:
                    best = (val, {"type": "report",
                                  "kinds": kinds,
                                  "spec_report": use_spec})
        return best

    def _empty_value(self, skey, worlds):
        spent = self.budget - skey[5]
        val = sum(reward_of(wid, [], spent)
                  for wid in worlds) / len(worlds)
        return val, {"type": "finish"}

    # -- the DP ----------------------------------------------
    def value(self, skey, worlds):
        mkey = (frozenset(worlds), skey)
        if mkey in self.memo:
            return self.memo[mkey]
        flavor, run, outcomes, avail, read, bleft = skey
        run_out = dict(zip(run, outcomes))
        candidates = [self._report_value(skey, worlds),
                      self._empty_value(skey, worlds)]
        # READ the spec excerpt.
        if avail and not read and bleft >= READ_COST:
            ns = state_key(flavor, run_out, avail, True,
                           bleft - READ_COST)
            candidates.append(
                (self.value(ns, worlds)[0], {"type": "read"}))
        # RUN one more test.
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
                ns = state_key(flavor, no, avail, read,
                               bleft - cost)
                val += len(g) / len(worlds) * \
                    self.value(ns, g)[0]
            candidates.append((val, {"type": "run",
                                     "test": tid}))
        best = max(candidates, key=lambda c: c[0])
        self.memo[mkey] = best
        self.table[skey] = best[1]
        return best

    def learn(self):
        """Run the DP from every reachable initial state and
        return a Policy over the learned table."""
        for flavor, wids in self.flavors.items():
            for avail in (False, True):
                group = [w for w in wids
                         if bool(DATASET[w]["spec_excerpt"])
                         == avail]
                if not group:
                    continue
                s0 = state_key(flavor, {}, avail, False,
                               self.budget)
                self.value(s0, group)
        return Policy(self.table, self.budget)


class Policy:
    """Executes a learned table with outcome-forgetting
    backoff - the SAME code path for offline counterfactual
    evaluation and for the live harness player, so the live
    confirmation in run_live.py tests exactly what the
    offline evaluation measured."""

    def __init__(self, table, budget):
        self.table = table
        self.budget = budget

    def act(self, flavor, run_outcomes, spec_avail, spec_read,
            budget_left):
        run_out = dict(run_outcomes)
        while True:
            key = state_key(flavor, run_out, spec_avail,
                            spec_read, budget_left)
            if key in self.table:
                return self.table[key]
            if not run_out:
                # Unseen initial state: cheapest-test default.
                return {"type": "default"}
            # Forget the alphabetically-first run test and
            # retry (budget_left is kept: it is spent fact,
            # not evidence).
            run_out.pop(sorted(run_out)[0])

    def to_json(self):
        def key_str(k):
            flavor, run, outcomes, avail, read, bleft = k
            return json.dumps([flavor, list(run), list(outcomes),
                               avail, read, bleft])
        return {"budget": self.budget,
                "table": {key_str(k): v
                          for k, v in self.table.items()}}

    @staticmethod
    def from_json(data):
        table = {}
        for ks, v in data["table"].items():
            flavor, run, outcomes, avail, read, bleft = \
                json.loads(ks)
            table[(flavor, tuple(run), tuple(outcomes), avail,
                   read, bleft)] = v
        return Policy(table, data["budget"])


def train_policy(worlds, budget):
    learner = Learner(worlds, budget)
    policy = learner.learn()
    return policy
