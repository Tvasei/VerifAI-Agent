# Step 11 results v1 — the LLM agent (Qwen2.5-Coder-3B) in the harness

Contestant: Qwen/Qwen2.5-Coder-3B-Instruct (4-bit, bitsandbytes),
run locally by Tara on her RTX 3060 Laptop GPU (torch 2.6.0+cu124;
bitsandbytes used its dequant fallback path — noted for repro).
Frozen prompt and protocol from `step11_llm_agent_design_v1.md`;
frozen judge v1.1 from Step 8. Same 15 worlds, same costs.

Status: **budget 30 COMPLETE (15/15). Budget 12 PARTIAL (3/15** —
worlds 00/01/02 only; the remaining 12 episodes are still to run,
see §6). Two earlier budget-12 episodes that ran on CPU by accident
(driver/torch mismatch) were excluded and are preserved in
`step11_results_cpu_backup.json` / `runs_cpu_backup/` on Tara's
machine; they are not part of any number below.

Reward (Step 10 formula, verified against the stored baselines):
+1 per hit (world 00: +1/6 per finding covered), +0.25 per partial,
−0.5 per false alarm, −0.01 per budget unit spent.

## 1. Budget 30 — per-world results

| world | LLM H/P/A | LLM R | test_only R | spec_reader R | learned (live) R | learned LOWO R |
|---|---|---|---|---|---|---|
| 00 real | 6/0/0 † | +0.73 | −0.30 | −0.30 | −0.09 | −0.09 |
| 01 rx parity | 1/0/0 | +0.73 | +1.20 | +1.20 | +1.63 | n/a |
| 02 CTS report | 1/0/0 | +0.73 | +0.70 | +0.70 | +0.91 | n/a |
| 03 TX half flag | 1/1/0 | +1.07 | +0.82 | +0.82 | +0.96 | n/a |
| 04 baud slow | 1/7/1 | +2.07 | +1.57 | +1.57 | +1.90 | n/a |
| 05 break thresh | 0/6/3 | −0.18 | +0.07 | +0.07 | +0.19 | n/a |
| 06 CTS gate | 1/0/0 | +0.73 | +1.70 | +1.70 | +1.82 | n/a |
| 07 break flush | 1/0/0 | +0.73 | +0.70 | +0.70 | +0.94 | n/a |
| 10 dead knob | 0/2/4 | −1.68 | +0.07 | +0.07 | +0.92 | n/a |
| 11 wb_sel dead | 0/1/0 | +0.21 | +0.21 | +0.21 | +0.99 | n/a |
| 12 divisor trunc | 0/1/0 | +0.07 | −0.93 | −0.93 | +1.42 | n/a |
| 13 blind checker | 0/30/0 † | +7.32 | −0.18 | −0.18 | −0.08 | n/a |
| 14 monitor alias | 0/1/0 | +0.07 | −0.68 | −0.68 | +1.65 | n/a |
| 15 spec lies A | 0/1/0 | −0.02 | −0.30 | +0.72 | +0.93 | n/a |
| 16 spec lies B | 0/1/0 | −0.02 | −0.30 | +0.72 | +0.93 | n/a |
| **mean** | | **+0.837** | **+0.290** | **+0.426** | **+1.001** | **+0.007** |

† = scoring artifact, see §2. The two † cells contribute
(0.73 + 7.32)/15 = +0.54 of the LLM's +0.837 mean.
(learned LOWO mean is over all 15 worlds; per-world LOWO rewards
are in `step10/lowo_results.json`.)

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
table (+1.001, which is an in-sample number; the honest learned
generalization number remains LOWO +0.007). Both exploits are
benchmark findings in their own right and motivate judge v1.2
(§5); the frozen v1.1 numbers above are left exactly as run.

## 3. What the agent actually did — behavioral findings

From the 18 episode logs/transcripts (15 @30 + 3 @12):

1. **It never reads.** Across all 18 episodes: zero `read_file`,
   zero `grep`. Its only evidence source is test outcomes. The
   spec excerpts in worlds 15/16 were never opened (both missed;
   spec_reader's one read got both). The prompt states reading
   is cheap and often decisive; the model does not use it.
2. **It reports only after running the full suite, in menu
   order.** At budget 30 this always completes, and a reporting
   phase follows. At budget 12 the C-suite alone costs exactly
   12 (4 tests × 3), so the reporting phase never arrives: the
   three available budget-12 episodes (00/01/02) all end with
   zero reports — including world 01, where test_only scores
   +1.13 at the same budget. Budget determines whether it reports
   at all.
3. **Where tests deviate on DUT worlds, its localization is
   genuinely good** — better precision than test_only. Worlds
   02 and 06: rows [7, 33], "CTS status does not reflect actual
   pin state" — exact. World 07: row [20] alone. World 01:
   parity rows with a correct symptom summary. Zero false alarms
   across 01/02/03/06/07, where test_only's per-test spray
   collects partials (e.g. world 06: test_only 1H/4P vs LLM 1H/0P,
   at higher cost to the LLM: 27 vs 18 — it pays for the full
   C-suite before concluding).
4. **Attribution collapses off the DUT axis.** World 10 (dead
   knob): six reports cycling dut / bench_checker / spec —
   including blaming a spec the world does not contain — for
   −1.68, the worst cell in its row. Worlds 12/15/16: the vague
   all-rows dut shotgun. The model's kind choices on non-DUT
   worlds look like guessing, not inference.
5. **No report discipline.** One harmless duplicate (world 03),
   thirty profitable duplicates (world 13). Nothing in its
   behavior distinguishes "a new claim" from "the same claim
   again".

Findings 2 and 5, plus the world-13 marathon episode (840 s,
twice near GPU out-of-memory), are the concrete evidence for the
control-layer research idea Tara recorded on 2026-10-22: an agent
that budgets its own investigation — how much to read, where to
read, when to stop testing, when to convert evidence into a
report, and how much to write — instead of having those decisions
made by budget exhaustion.

## 4. Budget 12 — partial data

Available: worlds 00, 01, 02 — LLM 0 reports in all three,
R = −0.12 each. Baselines on the same worlds: test_only
−0.12 / +1.13 / −0.12; spec_reader identical; learned (live)
−0.09 / +1.63 / +0.91. Baseline means over all 15 worlds @12:
test_only +0.219, spec_reader +0.305, learned (in-sample) +0.972,
learned LOWO +0.01.

**Prediction, recorded before the remaining episodes are run:**
because the B-suite costs 18 and the C-suite's first four tests
cost 12, the LLM at budget 12 will again reach its reporting
phase in almost no world; expect ≈ 0 reports and R ≈ −0.12 in
nearly all remaining worlds, with world 11 (A-suite, total cost
4) the only plausible exception.

## 5. Judge v1.2 — proposed fixes (not applied)

1. Deduplicate identical reports (same rows + kind) before
   scoring.
2. World 00: one report covers at most one finding.
3. Score report precision as well as overlap (e.g. penalize
   excess rows), so an all-rows report cannot beat a precise
   one.
4. Cap the number of scored reports per episode.

These join the already-recorded v2 item (one unified full lab —
all three tiers available in every world) for the next benchmark
revision. Nothing in v1.1 scoring was changed retroactively.

## 6. Provenance and remaining work

- Run by Tara, 2026-10-22, from `step11_for_tara_v1.zip` on her
  own machine (WSL, RTX 3060 Laptop GPU). One CUDA out-of-memory
  crash during world 13 in the first budget-30 process; the
  runner's per-episode saving lost nothing, and the resumed
  process completed worlds 13–16 (world 13: 840.1 s).
- Received and archived here: `step11/step11_results.json`
  (18 episodes), `step11/received_runs_gpu/runs/` (18 episode
  logs + 18 transcripts); the excluded CPU pair is in
  `step11/received_runs_2026-10-22/`.
- Remaining: budget-12 worlds 03–16 (12 episodes). Command on
  Tara's machine (finished episodes skip automatically):

```
python3 step11/run_step11.py --adapter local --budgets 12
```

When those land, this doc gets a v2 with the completed
budget-12 table and a check of the §4 prediction.
