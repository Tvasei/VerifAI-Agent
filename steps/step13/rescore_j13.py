# ============================================================
# rescore_j13.py - Step 13, design section 2.4: isolate the
# judge v1.3 change by rescoring every stored LLM episode of
# Steps 11 and 12 under judge12 and judge13, without
# re-running anything. Reports and costs come from the
# stored episode logs.
#
# Sanity anchors (published): step11 LLM @30 under v1.2 =
# +0.004; step12 LLM = -0.028 @12 and -0.039 @30 under v1.2.
# The judge12 column must reproduce those before the
# judge13 column means anything.
#
# Output: rescore_j13.json + a printed table.
# Run:  python3 rescore_j13.py
# ============================================================
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "step12"))
sys.path.insert(0, str(HERE))

from judge12 import judge12, reward as reward12  # noqa: E402
from judge13 import judge13, reward as reward13  # noqa: E402

WORLDS = ["00", "01", "02", "03", "04", "05", "06", "07",
          "10", "11", "12", "13", "14", "15", "16"]

SOURCES = {
    # Step 11's canonical batch is received_runs_b12 alone
    # (30 logs, both budgets; reproduces the published
    # anchors). received_runs_2026-10-22 holds 4 stray @12
    # logs from a partial re-send - an earlier version of
    # this script let them overwrite 4 canonical cells and
    # misreported step11 @12 as -0.030 under v1.3; the
    # correct value is -0.152. See step13_results_v1.md.
    "step11 LLM": [ROOT / "step11/received_runs_b12/runs"],
    "step12 LLM": [ROOT / "step12/received_runs_2026-10-22/runs",
                   ROOT / "step12/her_run_2026-10-22/runs"],
}


def load_gts():
    index = json.loads((ROOT / "step7/worlds_index.json")
                       .read_text())
    gts = {}
    for w in index["worlds"]:
        if w["world_id"] == "00":
            gts["00"] = None
        else:
            gts[w["world_id"]] = json.loads(
                (ROOT / "step7" / w["dir"]
                 / "ground_truth_SEALED.json").read_text())
    return gts


def load_logs(runs_dir):
    out = {}
    for d in sorted(Path(runs_dir).glob("*/episode_log.json")):
        log = json.loads(d.read_text())
        out[(log["world_id"], log["budget"])] = log
    return out


def main():
    gts = load_gts()
    table = {}
    detail = {}
    for name, dirs in SOURCES.items():
        logs = {}
        for d in dirs:
            if d.exists():
                logs.update(load_logs(d))
        for budget in (12, 30):
            cells = {}
            m12 = m13 = 0.0
            for wid in WORLDS:
                log = logs.get((wid, budget))
                if log is None:
                    cells[wid] = "missing"
                    continue
                cost = log["total_cost"]
                v12 = judge12(log["reports"], gts[wid])
                v13 = judge13(log["reports"], gts[wid])
                a = reward12(wid, v12, cost)
                b = reward13(wid, v13, cost)
                m12 += a
                m13 += b
                cells[wid] = {
                    "v1.2": round(a, 3), "v1.3": round(b, 3),
                    "partials": v13["partials"],
                    "partial_credit": v13["partial_credit"]}
            n = sum(1 for v in cells.values() if v != "missing")
            table[f"{name} @{budget}"] = {
                "mean_v1.2": round(m12 / n, 3) if n else None,
                "mean_v1.3": round(m13 / n, 3) if n else None,
                "n_worlds": n}
            detail[f"{name} @{budget}"] = cells

    print(f"{'source':16s} {'v1.2':>7s} {'v1.3':>7s}")
    for k, v in table.items():
        print(f"{k:16s} {v['mean_v1.2']!s:>7s} "
              f"{v['mean_v1.3']!s:>7s}   (n={v['n_worlds']})")
    for src in ("step11 LLM @30", "step12 LLM @30"):
        print(f"\n{src} per world (v1.2 -> v1.3):")
        for wid in WORLDS:
            c = detail[src][wid]
            if c != "missing":
                print(f"  world {wid}: {c['v1.2']:6.2f} -> "
                      f"{c['v1.3']:6.2f}   (partials "
                      f"{c['partials']}, credit "
                      f"{c['partial_credit']})")
    out = HERE / "rescore_j13.json"
    out.write_text(json.dumps({"table": table,
                               "detail": detail}, indent=2))
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
