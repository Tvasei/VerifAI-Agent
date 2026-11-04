# Step 7 — Broken-Worlds Benchmark: README

The catalogue is `../step7_world_list_v1.md` (design rules, all 15
worlds, ground-truth summaries). This file is the operating manual
for whoever runs or extends the benchmark — in particular the
Step 8 agent harness.

## Regenerating and re-verifying

```
cd step7
python3 build_worlds.py     # rebuilds worlds/ from golden sources
python3 verify_worlds.py    # admission: every world must discriminate
```

`build_worlds.py` is destructive only inside `step7/worlds/` and
never touches the golden sources in `step4/`, `step5/`, `step6/` or
`local/`. Each mutation anchor must match its golden file exactly
once or the build stops. `verify_worlds.py` needs iverilog and
re-execs itself under the Step 4 venv python when cocotb is
missing; outcomes land in `worlds_verification.json`. Current
state: **15/15 worlds admitted.**

## How Step 8 must expose a world to an agent

- Refer to worlds by **bare ID only** ("world 04"). Directory
  names carry slugs that describe the defect, and
  `ground_truth_SEALED.json` *is* the answer key: neither may be
  visible to the agent. The harness should serve the agent a
  view containing only `manifest.json`'s listed contents
  (`rtl/`, `bench/`, and `spec/evidence_excerpt.md` where listed).
- The judge reads `ground_truth_SEALED.json` and
  `worlds_index.json` (the machine-readable class/defect index).
- Costs and scoring are Step 8's design; the ground truth's
  `cheapest_witness` field records, per world, the cheapest honest
  way the defect can be found — useful when calibrating the cost
  ledger so that the cheap witness is actually cheap.

## Bench flavors

Each world's `bench/` is a self-contained copy of one golden
bench (step4 = Tier A, step5 = Tier B, step6 = Tier C) whose
Makefile points at the world's own `rtl/` via `$(CURDIR)`.
`$(CURDIR)`, not `$(PWD)`: a harness that launches make as a
subprocess with `cwd=` set does not update the `PWD` environment
variable, and `$(PWD)`-based paths silently resolve to the wrong
tree. That cost one debugging round during Step 7; it is fixed in
every generated Makefile.

## Extending the benchmark

Add a definition to `WORLDS` in `build_worlds.py` (follow the
existing entries: one defect, anchored edit or planted document,
ground truth with affected Step-2 rows, symptoms, and a cheapest
witness, plus a `verify` spec whose named golden checks fail in
the new world and pass in the golden lab). Rebuild, re-verify,
and update the catalogue tables in `../step7_world_list_v1.md`.
A world that cannot state which golden check it breaks is not
ready to admit.
