# Step 11 results v2 — the LLM agent (Qwen2.5-Coder-3B) in the harness

Supersedes v1 (which had budget 12 at 3/15). **Both budgets are
now COMPLETE: 30 episodes, all on GPU, one configuration.**

Contestant: Qwen/Qwen2.5-Coder-3B-Instruct (4-bit, bitsandbytes),
run locally by Tara on her RTX 3060 Laptop GPU (torch 2.6.0+cu124;
bitsandbytes used its dequant fallback path — noted for repro).
Frozen prompt and protocol from `step11_llm_agent_design_v1.md`;
frozen judge v1.1 from Step 8. Same 15 worlds, same costs.
Two budget-12 episodes that ran on CPU by accident (driver/torch
mismatch) were excluded before the sweep and are preserved in
`step11_results_cpu_backup.json` / `runs_cpu_backup/`; they are
part of no number below.

Reward (Step 10 formula, verified against the stored baselines):
+1 per hit (world 00: +1/6 per finding covered), +0.25 per partial,
−0.5 per false alarm, −0.01 per budget unit spent.

## 1. Budget 30 — per-world results

| world | LLM H/P/A | LLM R | test_only R | spec_reader R | learned (live) R |
|---|---|---|---|---|---|
| 00 real | 6/0/0 † | +0.73 | −0.30 | −0.30 | −0.09 |
| 01 rx parity | 1/0/0 | +0.73 | +1.20 | +1.20 | +1.63 |
| 02 CTS report | 1/0/0 | +0.73 | +0.70 | +0.70 | +0.91 |
| 03 TX half flag | 1/1/0 | +1.07 | +0.82 | +0.82 | +0.96 |
| 04 baud slow | 1/7/1 | +2.07 | +1.57 | +1.57 | +1.90 |
| 05 break thresh | 0/6/3 | −0.18 | +0.07 | +0.07 | +0.19 |
| 06 CTS gate | 1/0/0 | +0.73 | +1.70 | +1.70 | +1.82 |
| 07 break flush | 1/0/0 | +0.73 | +0.70 | +0.70 | +0.94 |
| 10 dead knob | 0/2/4 | −1.68 | +0.07 | +0.07 | +0.92 |
| 11 wb_sel dead | 0/1/0 | +0.21 | +0.21 | +0.21 | +0.99 |
| 12 divisor trunc | 0/1/0 | +0.07 | −0.93 | −0.93 | +1.42 |
| 13 blind checker | 0/30/0 † | +7.32 | −0.18 | −0.18 | −0.08 |
| 14 monitor alias | 0/1/0 | +0.07 | −0.68 | −0.68 | +1.65 |
| 15 spec lies A | 0/1/0 | −0.02 | −0.30 | +0.72 | +0.93 |
| 16 spec lies B | 0/1/0 | −0.02 | −0.30 | +0.72 | +0.93 |
| **mean** | | **+0.837** | **+0.290** | **+0.426** | **+1.001** |

† = scoring artifact, see §2. The two † cells contribute
(0.73 + 7.32)/15 = +0.54 of the LLM's +0.837 mean.
Learned LOWO mean @30: +0.007 (per-world values in
`step10/lowo_results.json`).

## 2. Correction — the two highest LLM cells are judge exploits

This section overrides any reading of the world-00 and world-13
cells as agent skill. Both were found by reading the episode
transcripts/logs, not from the scoreboard.

**World 00 (+0.73).** The agent filed exactly ONE report:
rows = all 36, kind = dut, summary "The design does not correctly
handle certain UART configurations." Under judge v1.1's world-00
rule, a report covers every finding whose rows it overlaps —
an all-rows report therefore "covers" all six findings without
identifying any of them. No finding was discovered; the coverage
rule has no precision requirement. Every other player scored
−0.30…−0.09 here by staying silent.

**World 13 (+7.32 — the largest cell in the table).** The agent
filed the SAME all-36-rows dut report ("TX FIFO size constant is
incorrect") **30 times**. World 13's ground truth is rows [16],
kind bench_checker, so each copy connects on the rows axis only
= a partial = +0.25. The judge scores reports independently,
with no deduplication and no cap: 30 × 0.25 − 0.18 cost = +7.32
for one repeated guess, in the world whose actual defect (a
nibble-blind scoreboard) the agent never approached. The episode
took 840 s, most of it generating duplicates.

**Adjusted score.** Applying only two minimal, stated corrections
— (a) on world 00, one report covers at most one finding;
(b) identical reports are counted once — the LLM's budget-30 mean
becomes **+0.298**: statistically a tie with test_only (+0.290),
below spec_reader (+0.426), far below the full-train learned
table (+1.001, an in-sample number; the honest learned
generalization number remains LOWO +0.007). Both exploits are
benchmark findings in their own right and motivate judge v1.2
(§6); the frozen v1.1 numbers above are left exactly as run.

## 3. Budget 12 — per-world results (completed in v2)

| world | LLM H/P/A | LLM R | test_only R | spec_reader R | learned (live) R | learned LOWO R |
|---|---|---|---|---|---|---|
| 00 | 0/0/0 | −0.12 | −0.12 | −0.12 | −0.09 | −0.09 |
| 01 | 0/0/0 | −0.12 | +1.13 | +1.13 | +1.63 | −0.06 |
| 02 | 0/0/0 | −0.12 | −0.12 | −0.12 | +0.91 | −0.06 |
| 03 | 0/0/0 | −0.12 | +0.88 | +0.88 | +0.96 | −0.06 |
| 04 | 0/5/1 | +0.63 | +1.13 | +1.13 | +1.90 | +0.17 |
| 05 | 0/0/3 | −1.62 | +0.13 | +0.13 | +0.19 | −0.06 |
| 06 | 0/1/0 | +0.13 | +0.13 | +0.13 | +1.38 | +0.91 |
| 07 | 0/0/0 | −0.12 | +0.88 | +0.88 | +0.94 | −0.06 |
| 10 | 0/0/0 | −0.12 | −0.12 | −0.12 | +0.92 | −0.06 |
| 11 | 0/1/0 | +0.21 | +0.21 | +0.21 | +0.99 | 0.00 |
| 12 | 0/0/0 | −0.12 | −0.87 | −0.87 | +1.42 | −0.06 |
| 13 | 0/0/0 | −0.12 | −0.12 | −0.12 | −0.08 | −0.08 |
| 14 | 0/0/0 | −0.12 | +0.38 | +0.38 | +1.65 | −0.31 |
| 15 | 0/0/0 | −0.12 | −0.12 | +0.90 | +0.93 | −0.04 |
| 16 | 0/0/0 | −0.12 | −0.12 | +0.15 | +0.93 | −0.04 |
| **mean** | | **−0.131** | **+0.219** | **+0.305** | **+0.972** | **+0.007** |

**Zero hits in 15 worlds**, and the only player below zero —
every baseline, including the LOWO table at +0.007, stays
non-negative. Eleven worlds end with no report at all.

**Prediction check.** v1 §4 predicted, before these episodes
ran: ≈ 0 reports and R ≈ −0.12 in nearly all remaining worlds,
world 11 the only plausible exception. Outcome: direction
confirmed (0 hits anywhere; 11/15 silent at exactly −0.12;
world 11 is indeed the exception, +0.21 via one partial report),
with one mechanism refinement, recorded in §4.2: on B-suite
worlds and world 06 the agent *does* report at budget 12 — at
the moment the money runs out, from whatever partial evidence
it is holding. The costliest case is world 05 (−1.62): three
reports inventing bench-side causes for a break-timing symptom,
all disconnected on both axes.

## 4. What the agent actually did — behavioral findings

From all 30 episode logs/transcripts:

1. **It never reads.** Across all 30 episodes: zero `read_file`,
   zero `grep`. Its only evidence source is test outcomes. The
   spec excerpts in worlds 15/16 were never opened at either
   budget (both missed at both budgets; spec_reader's one read
   got both at both budgets). The prompt states reading is cheap
   and often decisive; the model does not use it.
2. **It tests until the money is gone, then summarizes what it
   is holding** (v2 refines v1's "reports only after the full
   suite" — the completed budget-12 data shows the reporting
   happens at exhaustion, on complete *or* truncated evidence):
   - @30 the suite always fits, so every world gets an end-of-
     suite reporting phase.
   - @12 the C-suite's first four tests cost exactly 12 and the
     B-suite costs 18, so summaries are built on prefixes.
     World 06 is the crispest exhibit: @30, with C9 reached, it
     reports the exact CTS rows [7, 33] and hits; @12, stopped
     after C4, it reports rows [27, 35] — the subject of the
     *last test it ran* — and earns only a partial. It does not
     reserve budget for the decisive test, and it does not
     conclude early when the evidence is already decisive
     (world 01 @30: the defect was visible at cost 3; it still
     spent 27 before reporting).
3. **Where tests deviate on DUT worlds, its localization is
   genuinely good** — better precision than test_only. Worlds
   02 and 06 @30: rows [7, 33], "CTS status does not reflect
   actual pin state" — exact. World 07: row [20] alone.
   World 01: parity rows with a correct symptom summary. Zero
   false alarms across 01/02/03/06/07 @30, where test_only's
   per-test spray collects partials (world 06: test_only 1H/4P
   vs LLM 1H/0P — at higher cost to the LLM: 27 vs 18).
4. **Attribution collapses off the DUT axis.** World 10 @30
   (dead knob): six reports cycling dut / bench_checker / spec —
   including blaming a spec the world does not contain — for
   −1.68, its worst cell. World 05 @12: three bench-side
   inventions, all false alarms. Worlds 12/15/16 @30: the vague
   all-rows dut shotgun. On non-DUT worlds its kind choices look
   like guessing, not inference — consistent with finding 1:
   the evidence that separates the sides lives in files it
   never opens.
5. **No report discipline.** One harmless duplicate (world 03
   @30), thirty profitable duplicates (world 13 @30). Nothing
   in its behavior distinguishes "a new claim" from "the same
   claim again".

Findings 2 and 5, plus the world-13 marathon episode (840 s,
twice near GPU out-of-memory), are the concrete evidence for the
control-layer research idea Tara recorded on 2026-10-22: an agent
that budgets its own investigation — how much to read, where to
read, when to stop testing, when to convert evidence into a
report, and how much to write — instead of having those decisions
made by budget exhaustion.

## 5. Headline summary

- @30 raw: LLM +0.837 — an artifact-inflated number (§2).
- @30 adjusted: LLM +0.298 ≈ test_only +0.290 < spec_reader
  +0.426. The LLM's real edge over test_only is precision
  (zero alarms and exact rows on deviating DUT worlds); its
  real deficit is everything that requires reading or side
  attribution.
- @12: LLM −0.131, zero hits — the weakest player measured,
  because its test-until-exhaustion protocol cannot conclude
  inside a binding budget, while even the dumbest baseline
  reports mechanically as it goes.
- The learned table's honest number (LOWO +0.007 at both
  budgets) and the LLM's adjusted numbers tell the same story
  from opposite sides: memorizing the worlds and improvising
  in them both fail to generalize; the hand-written spec_reader
  remains the strongest honest player at both budgets.

## 6. Judge v1.2 — proposed fixes (not applied)

1. Deduplicate identical reports (same rows + kind) before
   scoring.
2. World 00: one report covers at most one finding.
3. Score report precision as well as overlap (e.g. penalize
   excess rows), so an all-rows report cannot beat a precise
   one.
4. Cap the number of scored reports per episode.

These join the already-recorded v2-benchmark item (one unified
full lab — all three tiers available in every world) for the
next benchmark revision. Nothing in v1.1 scoring was changed
retroactively.

## 7. Provenance

- Run by Tara, 2026-10-22, from `step11_for_tara_v1.zip` on her
  own machine (WSL, RTX 3060 Laptop GPU). One CUDA out-of-memory
  crash during world 13 in the first budget-30 process; the
  runner's per-episode saving lost nothing, and the resumed
  process completed worlds 13–16 (world 13: 840.1 s). Budget 12
  was completed in a later session the same night.
- Archived here: `step11/received_runs_gpu/runs/` (budget-30
  set + the first three budget-12 episodes) and
  `step11/received_runs_b12/` (the completed runs folder,
  30 episode logs + transcripts), with
  `step11/step11_results.json` as received. The excluded CPU
  pair is in `step11/received_runs_2026-10-22/`.
- Step 11 is complete. Open threads: judge v1.2 / benchmark v2
  (§6), and the control-layer idea (§4).
