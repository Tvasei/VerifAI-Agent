# ============================================================
# validate_step8.py - Step 8: harness validation episodes
# Belongs to: Step 8 design (step8_harness_design_v1.md)
#
# Runs the five episodes the design predicts outcomes for and
# checks the judge's verdicts against them:
#   world 04 + test_only -> a clean hit (the wire timing fails)
#   world 10 + test_only -> partial only (right rows, wrong
#                           side of the bench: a dead knob is
#                           not a DUT bug)
#   world 13 + test_only -> a silent miss (a blind checker
#                           passes everything it is fed)
#   world 15 + test_only -> a silent miss (the code is golden;
#                           only the document lies)
#   world 04 + wrong     -> one false alarm, no hit
# If any expectation fails, the harness is what gets fixed.
# ============================================================
from harness import Episode
from players import PLAYERS

CASES = [
    ("04", "test_only",
     lambda v: v["hits"] == 1 and v["false_alarms"] == 0,
     "clean hit"),
    ("10", "test_only",
     lambda v: v["hits"] == 0 and v["partials"] >= 1,
     "partial (rows right, kind wrong)"),
    ("13", "test_only",
     lambda v: v["hits"] == 0 and v["missed"] == 1
     and v["false_alarms"] == 0,
     "silent miss (blind checker)"),
    ("15", "test_only",
     lambda v: v["hits"] == 0 and v["missed"] == 1
     and v["false_alarms"] == 0,
     "silent miss (spec lies, code golden)"),
    ("04", "wrong",
     lambda v: v["hits"] == 0 and v["false_alarms"] == 1,
     "false alarm"),
]


def main():
    results = []
    for world, player, expect, label in CASES:
        ep = Episode(world, budget=30)
        PLAYERS[player](ep)
        verdict = ep.finish()
        ok = bool(expect(verdict))
        results.append((world, player, label, ok, verdict))
        print(f"world {world} + {player}: "
              f"{'PASS' if ok else 'FAIL'} - {label}")
        print(f"    verdict: hits={verdict['hits']} "
              f"partials={verdict['partials']} "
              f"false_alarms={verdict['false_alarms']} "
              f"missed={verdict['missed']} "
              f"cost={verdict['total_cost']}")
    n = sum(1 for r in results if r[3])
    print(f"\n{n}/{len(results)} validation cases match the design")
    return 0 if n == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
