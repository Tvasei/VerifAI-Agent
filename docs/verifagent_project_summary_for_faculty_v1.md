# Can an AI Agent Investigate a Hardware Design? A Grounded Benchmark for Investigation Behaviour in RTL Verification

**Project summary — prepared for faculty review**
Tahereh (Tara) Vasei, PhD candidate, Electrical Engineering, New York Institute of Technology
October 2026

---

## Executive summary

This project asks a question that current work on LLM agents for hardware verification does not answer with trustworthy evidence: **can an automated system investigate an unfamiliar design — decide what to test, what to read, and when the evidence is sufficient to blame the design, the testbench, the checker, or the specification — and can that ability be measured with a score the system itself cannot influence?**

The project has two phases. In Phase 1, an LLM agent (local Qwen2.5-Coder-3B) generated stimulus plans for a real open-source UART core (ZipCPU's wbuart32), rewarded by functional coverage, improved by Best-of-K selection and DPO preference training. A systematic audit later showed that this loop was unsound: the reward was self-reported by the testbench, the pass condition could never fail, the applied configurations never actually reached the design (a bus-protocol bug in the testbench meant *no register write ever landed*), and the trained adapter had no measurable effect. In Phase 2, the measurement itself was rebuilt: a verified test laboratory in which all 36 testable behaviours of the core have independent witnesses (producing six genuine, previously undocumented findings about wbuart32), a benchmark of 15 "broken worlds" with sealed ground truth, an episode harness with priced actions, and a judge that scores attributed claims against the sealed answers only after an episode ends. Four classes of contestants — scripted strategies, an exactly-solved learned policy, and the LLM agent under two environment versions — were compared at equal budget under this ruler.

The results are deliberately reported without inflation. A learned policy is near-perfect on its training worlds and collapses to chance on a held-out world (+0.97 → +0.01), showing that it memorised defect signatures rather than investigation skill. The LLM agent localises genuine design bugs precisely but fails at attribution outside the design, and a substantial environment/scaffolding repair (honest judge, filing gate, investigation doctrine in the prompt, annotated inputs, mid-run checkpoint) transformed its behaviour — no more silent episodes, no spam, early reporting, reading in almost every episode — while leaving its honest score unchanged (−0.13 → −0.03 at the tight budget; +0.00 → −0.04 at the large budget). The contribution is therefore threefold: (i) a documented failure analysis of the standard "LLM + coverage reward" loop, (ii) a grounded, reusable benchmark for *investigation behaviour* (as opposed to test generation), and (iii) controlled evidence that prompt-level and environment-level fixes change agent discipline but not agent judgement — which identifies a control layer and trajectory-level learning on a grounded reward as the missing components.

---

## 1. Motivation: three problems with verification agents

A chip is written in code like software, but once manufactured it cannot be patched; verification — simulating the design and trying to break it before fabrication — consumes more engineering effort than design itself. Automating parts of it with LLM agents is attractive, but three structural problems recur:

1. **Choice under a budget.** The space of configurations, data and timing can never be enumerated. Verification is a sequence of decisions about what to try next, and every choice costs time.
2. **Symptoms are not diagnoses.** A failing test localises a symptom; the fault may lie in the design, the stimulus, the checker, or the specification. Attribution is the hard part.
3. **The progress metric can lie.** If the number used to steer the work is produced by the same machinery being steered, optimisation improves the number rather than the verification.

Phase 1 of this project encountered all three problems in practice; Phase 2 was built to make them measurable.

## 2. Phase 1 — the original system, and its audit

**System.** A local Qwen2.5-Coder-3B-Instruct model wrote YAML stimulus plans for wbuart32 (Wishbone slave UART; TX looped back to RX) executed by a cocotb testbench. A plan consisted of a seed, timeout, setup (divisors, parity options) and a sequence of four action types (configure, send explicit bytes, send random bytes, idle). Functional coverage was defined by 17 hand-written bins in the testbench. The improvement loop was Best-of-K sampling (K = 4 in rollouts, K = 6 during preference collection): candidates were simulated, scored by coverage, and the best became the next round's starting point. The runs' best/worst plans formed preference pairs for DPO training with QLoRA adapters.

**Results as originally measured.** Coverage rose from 0.412 (base model) to 0.556 — entirely attributable to Best-of-K selection; the DPO adapter scored 0.412, identical to the base model.

**Audit findings (the reason Phase 2 exists).** A line-by-line audit of the code and logs, including targeted hardware probes, established:

- **The reward was testbench-self-reported.** Coverage bins were marked when the bench *issued* an action, not when an independent monitor verified the design's response (e.g., the "loopback works" bin was hit unconditionally). No scoreboard ever compared received bytes to sent bytes, and the only pass assertion was `coverage >= 0.0`, which cannot fail.
- **Configurations never reached the design.** The bench's configure routine never set the parity-enable bit, so parity was always off on the device under test (DUT) while parity bins were being credited.
- **Deeper root cause:** probe experiments with the original code showed the bench's Wishbone master never drove the byte-select signal, so **no register write ever landed**: after attempted writes, the setup register still read back its reset value (25), the TX wire never toggled in 4,000 cycles, and the FIFO status was unchanged — yet writes reported success, because the bus acknowledge does not depend on the select signal. For the entire Phase 1, the DUT sat at its reset configuration while reported coverage climbed.
- **The training signal was unsound as well:** the coverage denominator changed mid-project (17 → 19 bins as parity bins were added dynamically); 17 preference pairs were collected in total, six of them before a sanity gate existed (in one pair, chosen and rejected plans were identical); and DPO ran for only two optimiser steps with no loss logged.

**Conclusion of Phase 1.** Nothing in the loop could distinguish genuine bug-hunting from generating more traffic. The failure was not primarily a modelling failure; it was a *measurement* failure — the actor and the scorer were not independent.

## 3. Phase 2 — the reframed question

> Can a system investigate an unseen design and decide, at each step, whether to run a test, read the available material, file a claim, or stop — under a limited budget — with its claims judged afterwards, by someone else, against answers it never saw?

Formally this is a sequential decision problem under uncertainty: the true state of the world (which component, if any, is defective) is hidden; the investigator observes only priced evidence. The remainder of this document describes the laboratory, the benchmark, the contestants, and the results.

## 4. The verified laboratory (Steps 1–6 of the build)

**Evidence table.** All 36 testable fields/behaviours of wbuart32 (setup-register fields, FIFO status, RX/TX registers and their semantics) were enumerated. For each row the table names the *correct independent witness* — a register readback, a flag the DUT itself raises, a measured wire behaviour, or an independent checker's comparison. Scoring any row from the actor's intent was ruled out by construction. Audit baseline: the Phase 1 bench had touched 4 of 36 rows and independently witnessed **0 of 36**.

**Test suite.** From the witness column, 23 tests in three cost tiers were derived (Tier A: 4 register tests; Tier B: 9 traffic tests with wire monitor and scoreboard; Tier C: 10 pin-driving/error-injection tests), containing 212 fine-grained checks in total. Every check was validated against the RTL; two Tier B rules as originally written were refuted by the RTL itself and are documented as such (with corrected counterparts passing).

**Golden baseline.** For each of the 23 tests, the pass count in the verified (healthy) lab was frozen as that test's golden baseline (e.g., Tier A tests: 9/16/4/4; the full table is part of the released artefacts). In any later world, a test whose pass count falls below golden flags a *deviation*.

**Six genuine findings about wbuart32.** Building the lab surfaced real, previously undocumented behaviours of this widely used open-source core, each proven by its witness:

1. TX and RX use exactly opposite parity conventions for both settings of the parity-select bit (TX parity bit = bit24 XOR (XOR of data bits), so bit24 = 1 is standard odd parity on TX, and the receiver expects the inverse).
2. Both RX error flags are dead on the bus: the receiver core clears its parity-error output in the same cycle the capture strobe rises, so the sticky register bits never set; the framing-error indication exists only as a one-cycle live pulse.
3. A framing-error byte is dropped, then delivered late at resynchronisation.
4. A phantom 0x00 byte follows every received break condition.
5. The RX FIFO's usable depth is 15, not 16: the refused 16th byte is still counted and reads back as 0x00, with error pulses on the 16th and 17th bytes.
6. Toggling the ignore-flow-control bit while CTS holds the transmitter deadlocks it, because the transmitter latches the setup register only while not busy; setting the bit in advance works as specified.

**Final witness map.** Of the 36 rows: **24 proven clean · 8 proven with a recorded finding · 2 disproven** (the two RX error flags, as bus-readable sticky flags, do not exist) **· 2 unverifiable** (the two flag-clear commands, whose targets never set).

## 5. The benchmark: 15 broken worlds (Step 7)

Fifteen worlds were constructed from the verified lab. Each world is a complete, self-contained copy (RTL + bench, plus a spec excerpt in two worlds) with at most one hidden change; the ground-truth file for each world is sealed on the judge's side and never present in the agent's view. Worlds are served to contestants by bare numeric ID only.

| Class | Worlds | Nature of the hidden change |
|---|---|---|
| Real (unmodified) | 00 | No planted change; the answer key is the six genuine findings of §4 |
| DUT bug | 01–07 | e.g., inverted RX parity, inverted CTS reporting, dead TX-half flag, slow baud (divisor +2 on the wire), halved break threshold, inverted CTS gating, missing RX flush on break |
| Testbench dead knob | 10–12 | A bench control that silently does nothing: parity knob dead, the Phase 1 byte-select bug re-planted, divisor truncated to 8 bits |
| Blind checker | 13–14 | The bench's scoreboard compares only the low nibble of each byte; the wire monitor samples at half rate |
| Spec mismatch | 15–16 | Golden hardware; the served spec excerpt lies (about parity/flags, and about FIFO depth) |

A declared simplification: each world exposes one bench "flavour" (the test menu of one tier family), so the menu itself hints at the defect level. Unifying the full menu in all worlds is a benchmark-v2 item, recorded before any comparisons were run.

## 6. The episode harness and the judge (Step 8; judge revised in Step 12)

**Episode.** One contestant plays one world at one budget. The harness materialises a sanitised view (RTL, bench, optional spec excerpt, public manifest) and mediates every action:

| Action | Cost | Effect |
|---|---|---|
| list files | 0 | Lists the view's files |
| read file | 1 | Returns file content (truncated at 6,000 chars) |
| grep | 1 | Regex search over view files (capped hits) |
| run test | 1 / 2 / 3 (Tier A/B/C) | Really executes the test (Icarus Verilog + cocotb) in the world's copy; returns pass count vs. golden, a deviation flag, the rows witnessed, and failing checks with expected vs. observed values |
| file report | 0 | Records a structured claim: {rows ⊆ 1..36, kind ∈ {dut, bench_stimulus, bench_checker, spec, unknown}, location, summary} |
| finish | 0 | Ends the episode and triggers judging |

Budgets: 12 (the full test menu does not fit; selection and stopping matter) and 30 (the full menu fits; the skill is attribution). The investigator never sees a score during an episode; a filed report is acknowledged only as "recorded".

**Judge v1.1 (Steps 8–11).** At finish, the judge compares the filed reports to the sealed ground truth: a report whose rows overlap the defect's rows *and* whose kind names the correct side is a **hit** (at most one per planted world); overlap on exactly one axis is a **partial**; no connection is a **false alarm**. In world 00, reports are matched against the six findings' row sets.

**Reward (fixed in advance, identical for all contestants).** +1 per hit (world 00: +1/6 per covered finding), +0.25 per partial, −0.5 per false alarm, −0.01 per budget unit spent. Headline metric: mean reward over the 15 worlds, per budget.

**Judge v1.2 (Step 12).** The first LLM runs exposed two exploits of v1.1 (see §7.3). Judge v1.2 keeps the hit/partial/alarm definitions and the reward formula, and adds four rules applied before scoring: (1) duplicate reports (same rows and kind) are scored once; (2) at most 10 distinct reports are scored; (3) a report naming more than 12 rows is *unfocused* and scores as a false alarm; (4) in world 00, a finding is covered only by a focused report (≤ 8 rows), and one report covers at most one finding. The thresholds were set from an audit of all 185 reports filed by honest players up to that point (maximum honest width was 7 rows). Fairness was verified: re-scoring every stored episode under v1.2 (no simulation re-run) left all honest players' scores unchanged to the third decimal; only the exploit cells collapsed. All Step 11/12 LLM numbers quoted below are under v1.2 unless marked raw.

## 7. Contestants and results

### 7.1 Scripted strategies (Step 9)

Four deterministic strategies, 15 worlds at budget 30 (60 episodes; predictions registered in the runner before execution):

| Strategy | Hits | Partials | Alarms | Total cost | Mean reward |
|---|---|---|---|---|---|
| test_only (run everything, blame the DUT) | 6 | 15 | 4 | 340 | **+0.290** |
| kind_cautious (same tests, kind = "unknown") | 0 | 13 | 14 | 340 | **−0.477** |
| random_order (test_only, shuffled order) | 6 | 15 | 4 | 340 | **+0.290** |
| spec_reader (test_only + reads spec; files spec claims) | 8 | 15 | 4 | 336 | **+0.426** |

Three controlled findings: (i) with identical evidence, refusing to name the culprit converts hits into partials and alarms — **attribution is itself score**; (ii) at budget 30, test order is irrelevant (random ties test_only on all 15 worlds) because the whole menu fits — selection only becomes a skill at budget 12 (test_only: +0.219; spec_reader: +0.305); (iii) reading is the *only* route to the spec-mismatch worlds — the only two extra hits in the table come from it.

### 7.2 The learned policy: exact planning over abstract states (Step 10)

**Method.** Because the tests are deterministic and order-independent (verified across all 60 Step 9 logs), the logs collapse into a dataset of 137 world×test cells (deviated / same-as-golden). A policy table was then computed offline by exact dynamic programming over abstract states — a state is (bench flavour, set of tests run with their outcomes, spec available/read, budget left); a state represents the *bucket* of worlds still consistent with everything observed. At each state every legal action was scored: running a test splits the bucket by known outcomes (value = outcome-weighted mean of the successor states' optimal values), reading the spec, filing the best report assignment (scored by the judge, averaged over the bucket), or finishing. The table has 3,968 rows at budget 12. At play time there is no computation: the player looks up the current state and executes the stored action. The problem is RL-shaped (sequential decisions, terminal reward, a policy), but the solution is planning, not interaction-based learning — no neural network, no gradients, no trial-and-error.

**Results.**

| Evaluation | Mean reward @12 | Mean reward @30 |
|---|---|---|
| In-sample (policy trained on all 15 worlds; live confirmation: all 30 live episodes reproduced the offline verdicts exactly; 12/15 worlds hit, 0 false alarms, total cost 117 @12 vs. test_only's 172) | +0.972 | +1.001 |
| **Leave-one-world-out** (15 folds; table rebuilt from 14 worlds, tested on the held-out world, which contributed nothing) | **+0.007** | **+0.007** |

The in-sample/held-out gap is the result: with 15 worlds, exact optimisation memorises each defect's signature. A held-out world lands in buckets built for different worlds with the same early signs, whose stored actions are wrong for it (traced example: held-out world 01, whose defect was still reachable, was abandoned because its bucket contained only no-deviation worlds after two tests passed). World 11 (the only world of its flavour) has no same-flavour training world in its fold and defaults to immediate finish.

### 7.3 The LLM agent (Step 11): Qwen2.5-Coder-3B under a frozen prompt

**Protocol.** The same local 3B model as Phase 1, but now as an investigator: a frozen system prompt (role, the six actions as one-JSON-per-turn protocol, costs, the 36-row index, scoring in words), greedy decoding, ≤ 3 repairs for malformed actions, 40-turn cap. Run by the author on her laptop (RTX 3060) through the same harness: 15 worlds × 2 budgets = 30 episodes, full transcripts stored.

**Results.** At budget 12 the agent scored **zero hits in all 15 worlds, mean −0.131** — the weakest contestant at that budget. At budget 30 its raw v1.1 mean was +0.837, but transcript inspection showed the two largest cells were judge exploits, not investigation: in world 00, a single report naming all 36 rows "covered" all six findings under v1.1's rule (+0.73); in world 13, the identical all-rows report filed 30 times scored 30 partials (+7.32 in that cell alone). Under judge v1.2 the honest @30 mean is **+0.004**.

**Behaviour (from transcripts).** Zero file reads and zero greps in all 30 episodes; a menu-order test sweep until the budget died, then reporting from recency — including the canonical failure in world 01 @12, where the first test's observation already exposed the defect (deviation, failing parity checks, rows identified) and the episode still ended with no report filed. Where it did report at budget 30, its localisation on genuine DUT-bug worlds was precise with zero false alarms (worlds 01/02/03/06/07), but attribution collapsed off-DUT (dead-knob world 10 was its worst cell; kinds cycled without reading anything). Three causes were separated: (1) the feedback loop was blind and the *stated* scoring made a shotgun report rational (environment's fault); (2) a 3B model has weak long-horizon planning and working memory (the model's fault — the only one of the three); (3) completion bias and greedy repetition loops (scaffolding's fault).

### 7.4 Step 12: repairing the environment and scaffolding — same model

Five changes, each aimed at a diagnosed cause, with five predictions frozen before the runs: **judge v1.2** (§6); a **filing gate** that rejects over-wide and exactly-duplicate reports *at filing time*, returning the reason as the next observation (form only, never content); **prompt v2** (the enforced scoring stated truthfully, plus a four-point investigation doctrine: file provisionally on deviation; on a green board, read the checker/spec; a failing check names a symptom, not a side; keep reports narrow); **input v2** (file-role annotations in the start message; a pointer to the witness file appended when a test deviates); **scaffolding** (the filed-reports list echoed in every observation; one checkpoint line at half budget). 30 further episodes, same model, same worlds, same budgets.

**Results.** Predictions: P1 (no duplicate/wide report scored) confirmed; P2 (@30 mean in [+0.00, +0.45]) failed narrowly; P3 (reading appears in spec/blind worlds) confirmed as an event, failed as a consequence; P4 mixed; P5 (DUT-world precision preserved) failed.

- **Behaviour transformed.** Episodes ending without any report: 11/15 → 1/15 (across both Step 12 budgets, 29/30 episodes file reports). Episodes containing a read or grep: 0/15 → 14/15 @12. Zero duplicate or over-wide reports scored in 30 episodes. First reports now arrive at spend 3–8 instead of at budget exhaustion.
- **Score unmoved.** Mean @12: −0.131 → **−0.028**; mean @30 (v1.2): +0.004 → **−0.039**; tripling the budget within Step 12 changed nothing, and excluding world 00 (below) the @30 mean is −0.128. The agent also *lost* two worlds Step 11 had won (01, 02): it found the defects' exact rows and blamed the checker — doctrine-induced over-suspicion.
- **New failure modes, all mechanically documented.** (i) *Baseline trap:* a check that also fails in the golden lab (presented in the observation with "deviation: no") was filed as a defect in 5 worlds @12 and 6 of 7 same-flavour worlds @30; total false alarms rose 5 → 13 with budget. (ii) *Comment leak:* the world-00 view contains our own Step 6 bench, whose comments document the six findings; at @30 the agent harvested them into 7 focused reports (3 hits + 4 partials, +1.20, the run's largest cell) — worth zero as evidence of investigation; sanitising bench comments is a benchmark-v2 requirement, and world 00's honest contribution to current means is "unknown". (iii) *Rejection without adaptation:* in world 11 @30 the filing gate rejected an identical 17-row report **37 times**; the model never changed it, ran one test in total, and the episode died. (iv) *Partial farming:* in world 16 @30, one templated spec claim re-filed on seven rotated row sets earned 7 legal partials (+1.46); partial credit does not diminish within a claim family.

## 8. Master comparison (judge v1.2; mean reward over 15 worlds)

| Contestant | Budget 12 | Budget 30 |
|---|---|---|
| Learned policy, in-sample (not an honest generalisation entry) | +0.972 | +1.001 |
| spec_reader (scripted) | +0.305 | +0.426 |
| test_only (scripted) | +0.219 | +0.290 |
| random_order (scripted) | = test_only | +0.290 |
| Learned policy, leave-one-world-out | +0.007 | +0.007 |
| LLM agent, Step 11 | −0.131 | +0.004 |
| LLM agent, Step 12 (repaired environment) | −0.028 | −0.039 |
| kind_cautious (scripted) | — | −0.477 |

## 9. Conclusions

1. **Grounded measurement changes every conclusion.** Both headline-grabbing numbers encountered in this project — Phase 1's climbing coverage and the LLM's raw +0.837 — were artefacts of self-reported or exploitable scoring. Under sealed, independent judging, the same systems score at or below simple scripted baselines.
2. **Attribution, not detection, is the binding skill.** Scripted controls prove that naming the responsible side is worth more than finding deviations; every contestant detects more than it can correctly blame.
3. **Optimisation on few worlds memorises.** Exact planning reaches +1.00 in-sample and +0.01 held-out; any future learning claim on this benchmark must be evaluated on unseen worlds.
4. **Prompting and scaffolding fix discipline, not judgement.** Step 12 removed every protocol pathology and added reading and early filing, at zero honest score gain — and its doctrine created a new, opposite attribution bias. This is a falsifiable, and falsified, hypothesis about prompt-only repair.
5. **Budget does not substitute for discrimination.** Tripling the budget changed no headline number for the LLM; the extra budget flowed into the baseline trap, partial farming, and reading leaked notes.

## 10. Limitations (declared)

One small open-source core (wbuart32) in loopback-oriented benches; 15 worlds; one 3B local model (no frontier-model comparison yet); the deviation signal is count-based, so a same-count swap of failing checks is invisible to the flag (failing check names are shown in the observation); one bench flavour per world leaks the defect level through the menu; world 00's view currently contains the lab's own bench comments (its Step 12 hits are contaminated; sanitised views are a v2 requirement); the learned-policy result is exact only because test outcomes are deterministic — stochastic benches would need a different treatment.

## 11. Proposed short paper and next steps

**Proposed contributions for a short/workshop paper:** (1) the Phase 1 failure analysis as a cautionary, fully documented case study of self-reported rewards in LLM-driven verification; (2) the grounded investigation benchmark (verified lab, 36-row witness methodology, 15 sealed worlds, priced-action harness, attribution-aware judge); (3) the controlled comparisons — scripted vs. exactly-planned vs. LLM, in-sample vs. held-out, and behaviour-vs-score divergence under environment repair.

**Next steps, in order:** (v2 benchmark) evidence gate in a control layer — no report is accepted without a cited deviation or a quoted passage; comment-sanitised world views; gate repair hints and an identical-rejection hard stop; diminishing partial credit within a claim family; grep output without line numbers. (Scale) a world generator to grow beyond 15 worlds, split into training and sealed test sets. (Learning) trajectory-level RL/preference training of the agent on the grounded judge reward — **between** episodes, on training worlds only, evaluated on sealed worlds; the judge grades finished cases and never coaches during one. (Generality) a second RTL core and one frontier-model run for scale.

## 12. Artefacts and reproducibility

All code, worlds, sealed-answer tooling, episode logs, full LLM transcripts, and per-step design/results documents are organised in numbered step folders (lab build, world builder + verifier, harness, strategies, learner, LLM players for both environment versions), with predictions registered in the design documents *before* the corresponding runs. Simulations use Icarus Verilog + cocotb; the LLM episodes were executed by the author on a consumer laptop GPU (RTX 3060, torch 2.6.0+cu124, 4-bit quantisation). The Phase 1 system is public (github.com/Tvasei/VerifAI-Agent).

---

*Prepared by the author for faculty review. I am looking for a sponsoring advisor to condense this work into a short paper and to guide the benchmark-v2 and learning steps above. I would be grateful for a brief meeting to discuss fit and venue.*
