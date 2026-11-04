# Step 13 — the control layer (read this first)

Same worlds, same model, same budgets as Step 12. What
changed is the lab around the agent — the five fixes Step
12's results pointed to (full design + the frozen
predictions P1–P5: `step13_design_v1.md`, included in this
package):

1. **Sanitized benches.** All bench comments and `record()`
   note strings are stripped from the world files — the
   Step 6 findings the agent harvested from comments in
   Step 12 are simply not in the text anymore. Tests,
   checks and goldens are unchanged (admission: 15/15
   worlds verified, world 00 reproduces its golden counts
   exactly; see `step13/worlds13_verification.json`).
2. **Evidence gate.** A report is filed only with evidence
   that exists: a test that ran and *deviated*, or an exact
   quote from a file the agent actually read. A
   non-deviating test is refused as evidence (the baseline
   trap, closed mechanically).
3. **Repair hints + hard stop.** Every rejection names the
   fix; the third identical rejection is a hard stop.
4. **Judge v1.3.** Partial credit diminishes within a claim
   family (0.25, 0.125, 0.0625, …) — world 16's farming
   pattern now caps under 0.5 per family.
5. **Grep without line numbers.**

## Setup

Unzip to a NEW folder (do not overwrite Step 12):

```
unzip step13_for_tara_v1.zip -d ~
cd ~/verifai_step13
```

Reuse the Step 11 venv — no new packages:

```
source ~/step11-venv/bin/activate
```

Check free disk space first (as always, keep ≥ ~10 GB free
on C:). `iverilog` must be on PATH, as before.

## Run order

1. Plumbing validation (no model, ~1 minute):

```
python3 step13/validate_step13.py
```

Expect the last line: `VALIDATION PASSED` (16 checks:
judge arithmetic, gate probes, both mock routes).

2. Mock episodes through the real runner (no model):

```
python3 step13/run_step13.py --adapter mock --worlds 04,15 --budgets 12
```

Expect `hits=1` on both (world 04 via a deviating test,
world 15 via a quoted spec passage).

3. The real run — budget 12 first, then 30 (resumable;
finished episodes are skipped):

```
python3 step13/run_step13.py --adapter local --budgets 12
python3 step13/run_step13.py --adapter local --budgets 30
```

Same overnight scale as Steps 11/12. If CUDA runs out of
memory, the Step 11 fallback applies (fresh shell,
`PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`).

## Send back

```
step13/step13_results.json
step13/runs/   (the whole folder)
```

Those two are everything the Step 13 write-up needs: the
results are scored against predictions P1–P5 in the design
doc — including the honest-gain question (P5), which is
the one that decides what the next step is.
