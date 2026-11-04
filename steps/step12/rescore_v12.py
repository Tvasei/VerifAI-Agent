# ============================================================
# rescore_v12.py - Step 12: rescore every stored episode of
# Steps 9-11 under judging rule v1.2 (judge12.py), without
# re-running any simulation. Reports and costs are taken from
# the stored episode logs; attribution of the Step 9/10 logs
# reuses audit_reports.attribute (verdict-verified).
#
# Output: rescore_v12.json + a printed table of mean reward
# v1.1 -> v1.2 per player, and the LLM's per-world detail.
# ============================================================
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "step12"))

from audit_reports import attribute, load_logs, WORLDS  # noqa
from judge12 import judge12, reward  # noqa

STEP7 = ROOT / "step7"


def load_gts():
    index = json.loads((ROOT / "step7/worlds_index.json")
                       .read_text())
    gts = {}
    for w in index["worlds"]:
        if w["world_id"] == "00":
            gts["00"] = None
        else:
            gts[w["world_id"]] = json.loads(
                (STEP7 / w["dir"] / "ground_truth_SEALED.json")
                .read_text())
    return gts


def collect():
    """{(source, budget): {world_id: episode_log}}"""
    out = {}
    s9_results = json.loads((ROOT / "step9/sweep_results.json")
                            .read_text())
    s9 = attribute(load_logs(ROOT / "step9/runs"),
                   ["test_only", "kind_cautious", "random_order",
                    "spec_reader"], s9_results,
                   lambda p, w: f"{p}@world_{w}")
    for p in ("test_only", "kind_cautious", "random_order",
              "spec_reader"):
        out[(f"step9 {p}", 30)] = {w: s9[(p, w)] for w in WORLDS}

    s10_results = json.loads((ROOT / "step10/live_results.json")
                             .read_text())
    s10 = attribute(load_logs(ROOT / "step10/runs"),
                    ["learned_12", "learned_30", "test_only_12",
                     "spec_reader_12"], s10_results,
                    lambda p, w: f"{p}@world_{w}")
    for p, b in (("learned_12", 12), ("learned_30", 30),
                 ("test_only_12", 12), ("spec_reader_12", 12)):
        out[(f"step10 {p}", b)] = {w: s10[(p, w)] for w in WORLDS}

    llm = {}
    for log in load_logs(ROOT / "step11/received_runs_b12/runs"):
        llm.setdefault(log["budget"], {})[log["world_id"]] = log
    for b, worlds in llm.items():
        out[("step11 LLM", b)] = worlds
    return out


def main():
    gts = load_gts()
    sources = collect()
    table = {}
    detail = {}
    for (name, budget), worlds in sorted(sources.items()):
        r11 = r12 = 0.0
        per_world = {}
        for wid in WORLDS:
            log = worlds[wid]
            cost = log["total_cost"]
            a = reward(wid, log["verdict"], cost)
            v12 = judge12(log["reports"], gts[wid])
            b = reward(wid, v12, cost)
            r11 += a
            r12 += b
            per_world[wid] = {"v1.1": round(a, 3),
                              "v1.2": round(b, 3),
                              "verdict12": {k: v12[k] for k in
                                            ("hits", "partials",
                                             "false_alarms",
                                             "dupes_removed")}}
        table[f"{name} @{budget}"] = {
            "mean_v1.1": round(r11 / len(WORLDS), 3),
            "mean_v1.2": round(r12 / len(WORLDS), 3)}
        detail[f"{name} @{budget}"] = per_world

    print(f"{'source':26s} {'v1.1':>7s} {'v1.2':>7s}")
    for k, v in table.items():
        print(f"{k:26s} {v['mean_v1.1']:7.3f} {v['mean_v1.2']:7.3f}")
    print("\nLLM @30 per world (v1.1 -> v1.2):")
    for wid in WORLDS:
        d = detail["step11 LLM @30"][wid]
        v = d["verdict12"]
        print(f"  world {wid}: {d['v1.1']:6.2f} -> "
              f"{d['v1.2']:6.2f}   (H{v['hits']} P{v['partials']} "
              f"A{v['false_alarms']}, dupes removed "
              f"{v['dupes_removed']})")
    out = HERE / "rescore_v12.json"
    out.write_text(json.dumps({"table": table, "detail": detail},
                              indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
