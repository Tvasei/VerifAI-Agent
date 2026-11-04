# ============================================================
# audit_reports.py - Step 12, part 0: audit every report ever
# filed in Steps 9-11 before changing any rule.
#
# The Step 9/10 episode logs do not carry their player's name;
# both runners iterate (player, world) in a fixed order, so
# logs are attributed by timestamp chunks and then VERIFIED:
# each log's v1.1 verdict must exactly match the published
# results entry for that player/world, or the audit stops.
#
# Output: per-source hygiene counts (reports, exact duplicates,
# reports wider than 12 rows, all-36-row shotguns) used by the
# Step 12 design doc to set the v1.2 thresholds from evidence.
# ============================================================
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORLDS = ["00", "01", "02", "03", "04", "05", "06", "07",
          "10", "11", "12", "13", "14", "15", "16"]


def load_logs(runs_dir):
    logs = []
    for d in sorted(Path(runs_dir).glob("*/episode_log.json")):
        logs.append(json.loads(d.read_text()))
    return logs


def attribute(logs, players, results, keyfmt):
    """Chunk timestamp-ordered logs by player; verify verdicts."""
    assert len(logs) == len(players) * len(WORLDS)
    out = {}
    i = 0
    for player in players:
        for wid in WORLDS:
            log = logs[i]
            i += 1
            assert log["world_id"] == wid, (player, wid, log)
            entry = results[keyfmt(player, wid)]
            v, ev = log["verdict"], entry["verdict"]
            for f in ("hits", "partials", "false_alarms",
                      "total_cost"):
                assert v[f] == ev[f], (player, wid, f, v, ev)
            out[(player, wid)] = log
    return out


def hygiene(reports):
    seen = set()
    dups = 0
    wide = 0
    shotguns = 0
    max_narrow = 0
    for r in reports:
        key = (tuple(r["rows"]), r["kind"])
        if key in seen:
            dups += 1
        seen.add(key)
        if len(r["rows"]) > 12:
            wide += 1
        else:
            max_narrow = max(max_narrow, len(r["rows"]))
        if len(r["rows"]) == 36:
            shotguns += 1
    return {"reports": len(reports), "dups": dups, "wide>12": wide,
            "shotguns36": shotguns, "max_rows_le12": max_narrow}


def main():
    sources = {}

    s9_results = json.loads((ROOT / "step9/sweep_results.json")
                            .read_text())
    s9 = attribute(load_logs(ROOT / "step9/runs"),
                   ["test_only", "kind_cautious", "random_order",
                    "spec_reader"], s9_results,
                   lambda p, w: f"{p}@world_{w}")
    for p in ("test_only", "kind_cautious", "random_order",
              "spec_reader"):
        sources[f"step9 {p} @30"] = [s9[(p, w)] for w in WORLDS]

    s10_results = json.loads((ROOT / "step10/live_results.json")
                             .read_text())
    s10 = attribute(load_logs(ROOT / "step10/runs"),
                    ["learned_12", "learned_30", "test_only_12",
                     "spec_reader_12"], s10_results,
                    lambda p, w: f"{p}@world_{w}")
    for p in ("learned_12", "learned_30", "test_only_12",
              "spec_reader_12"):
        sources[f"step10 {p}"] = [s10[(p, w)] for w in WORLDS]

    llm_logs = load_logs(ROOT / "step11/received_runs_b12/runs")
    by_budget = {}
    for log in llm_logs:
        by_budget.setdefault(log["budget"], []).append(log)
    for b, logs in sorted(by_budget.items()):
        assert len(logs) == 15, (b, len(logs))
        sources[f"step11 LLM @{b}"] = logs

    print(f"{'source':24s} {'eps':>3s} {'reports':>7s} "
          f"{'dups':>4s} {'wide':>4s} {'shot36':>6s} {'maxN':>4s}")
    totals = {}
    for name, logs in sources.items():
        agg = {"reports": 0, "dups": 0, "wide>12": 0,
               "shotguns36": 0, "max_rows_le12": 0}
        for log in logs:
            h = hygiene(log["reports"])
            for k in agg:
                agg[k] = max(agg[k], h[k]) if k == "max_rows_le12" \
                    else agg[k] + h[k]
        totals[name] = agg
        print(f"{name:24s} {len(logs):3d} {agg['reports']:7d} "
              f"{agg['dups']:4d} {agg['wide>12']:4d} "
              f"{agg['shotguns36']:6d} {agg['max_rows_le12']:4d}")
    out = ROOT / "step12/audit_results.json"
    out.write_text(json.dumps(totals, indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
