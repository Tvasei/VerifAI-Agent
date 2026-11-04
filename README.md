# VerifAgent-RL — A Grounded Benchmark for Investigation Behaviour of AI Agents in RTL Verification

**Can an AI agent investigate a hardware design — decide what to test, what to read, and when the evidence is sufficient to blame the design, the testbench, the checker, or the specification — and can that ability be measured with a score the system itself cannot influence?**

This repository is the full, rebuilt version of the project formerly published here as **VerifAI-Agent**. The original system is preserved, as-is, under [`phase1_legacy_system/`](phase1_legacy_system/) — because its audit is Part 1 of the story.

---

## The short version

**Phase 1 — the original system, and its audit.** A local Qwen2.5-Coder-3B model generated YAML stimulus plans for ZipCPU's [wbuart32](https://github.com/ZipCPU/wbuart32) UART core, rewarded by testbench-reported functional coverage, improved by Best-of-K selection and DPO preference training. Reported coverage rose 0.412 → 0.556. A later line-by-line audit with targeted hardware probes showed the loop was unsound:

- Coverage bins were marked when the bench *issued* an action, not when an independent monitor verified the response; the only pass assertion was `coverage >= 0.0`, which cannot fail.
- The configure routine never set the parity-enable bit, so parity was always off on the DUT while parity bins were credited.
- The bench's Wishbone master never drove the byte-select signal, so **no register write ever landed**: after attempted writes the setup register still read back its reset value (25) and the TX wire never toggled in 4,000 cycles — while reported coverage climbed.
- The DPO adapter scored exactly the base model (0.412); the entire gain was Best-of-K selection.

The failure was a *measurement* failure: the actor and the scorer were not independent.

**Phase 2 — the measurement, rebuilt.**

- **Verified laboratory** (`steps/step4`–`step6`, `docs/step2_evidence_table_v1.md`): all 36 testable behaviours of wbuart32 given independent witnesses; 23 tests, 212 checks, frozen golden baselines. Building it surfaced **six genuine, previously undocumented findings** about wbuart32 (opposite TX/RX parity conventions; both RX error flags dead on the bus; a framing-error byte delivered late; a phantom `0x00` after every break; RX FIFO usable depth 15, not 16; a flow-control toggle deadlock). Witness map: 24 proven clean · 8 proven with a finding · 2 disproven · 2 unverifiable.
- **Benchmark** (`steps/step7`): 15 "broken worlds" — 1 real, 7 DUT bugs, 3 testbench dead knobs, 2 blind checkers, 2 specification lies — served by bare numeric ID, ground truth sealed on the judge's side.
- **Harness & judge** (`steps/step8`, `steps/step13`): priced actions (run test / read / grep / file an attributed claim / stop) at budgets 12 and 30; claims scored post-episode against the sealed answers (+1 hit, +0.25 partial, −0.5 false alarm, −0.01 per budget unit).
- **Control layer** (`steps/step13`): comment-sanitised world views and an **evidence gate** — a claim is accepted only with a cited test deviation or a verbatim quoted passage — plus diminishing partial credit (judge v1.3). It closed every documented exploit: comment-leak harvesting, the baseline trap, duplicate/shotgun reporting, and partial farming.

## Headline results (judge v1.3, mean reward over 15 worlds)

| Contestant | Budget 12 | Budget 30 |
|---|---|---|
| Planned policy (exact DP), in-sample † | +1.131 | +1.146 |
| Scripted `spec_reader` | +0.296 | +0.353 |
| Scripted `test_only` | +0.210 | +0.217 |
| LLM agent (Qwen2.5-Coder-3B), control layer | −0.016 | −0.130 |
| LLM agent, original environment (re-scored) | −0.152 | −0.130 |
| Planned policy, leave-one-world-out | −0.185 | −0.185 |

† Not an honest generalisation entry — the same policy collapses to −0.185 on held-out worlds.

Three controlled conclusions:

1. **Attribution, not detection, is the binding skill.** Every contestant detects more than it can correctly blame; scripted controls price the difference.
2. **Environment repair fixes discipline, not judgement.** Two repair rounds removed every protocol pathology (silence, spam, leakage, unsupported claims) at zero honest score gain. In the final environment the LLM executed **zero read actions in 30 episodes** — even after its gate refused claims 16 times with the explicit hint to read and quote instead — while the planned policy, which can compute the value of reading, reads in 11 of 15 episodes and hits the one world reachable only by reading and quoting the checker.
3. **Optimisation on few worlds memorises.** In-sample +1.15 vs held-out −0.19 is the memorisation measure at 15 worlds; the binding constraint is now the number of worlds, not the planner or the judge.

Full per-step designs, frozen predictions, and results: [`docs/`](docs/). Paper draft: [`paper/isqed_paper_draft_v2.tex`](paper/isqed_paper_draft_v2.tex).

## Repository layout

| Path | Contents |
|---|---|
| `phase1_legacy_system/` | The original VerifAI-Agent system, unchanged — the audited Phase 1 |
| `steps/step4`–`step6/` | Verified laboratory: register probes, traffic & error-injection suites |
| `steps/step7/` | World builder + the 15 benchmark worlds (see sealed-files note below) |
| `steps/step8/` | Episode harness and judge (v1.1) |
| `steps/step9/` | Scripted strategies |
| `steps/step10/` | Exact-DP planned policy + leave-one-world-out evaluation |
| `steps/step11/`–`step12/` | LLM agent runs; judge v1.2 + filing gate + prompt v2 |
| `steps/step13/` | Control layer: sanitised worlds, evidence gate, judge v1.3 |
| `steps/step14/` | Planned policy rebuilt against the control-layer lab |
| `docs/` | Per-step design documents, results, and the project summary |
| `paper/` | Paper drafts (v2 is current; v1 is the submitted version's source) |

## Running it

Requirements: Python 3, [Icarus Verilog](https://steveicarus.github.io/iverilog/), and [cocotb](https://www.cocotb.org). Simulations run locally; LLM episodes additionally need the local model (Qwen2.5-Coder-3B-Instruct, 4-bit) as configured in the step players.

```bash
# Build and verify the 15 worlds
python steps/step7/build_worlds.py
python steps/step7/verify_worlds.py

# Build the sanitised (control-layer) worlds and verify them
python steps/step13/build_sanitized_worlds.py
python steps/step13/verify_sanitized.py
```

Each step's design document in `docs/` states its frozen predictions before its results document scores them; start with `docs/step13_results_v1.md` and `docs/step14_results_v1.md` for the current state.

## What is *not* in this repository

- **Sealed ground-truth files** (`ground_truth_SEALED.json`, one per world) are withheld so the benchmark stays sealed for future contestants; the judge code that consumes them is included. Reviewers: available on request.
- **Episode run dumps and full LLM transcripts** (several hundred MB) are archived privately and available on request; all scores in `docs/` are recomputed from them by the included re-scoring scripts.
- Virtual environments, simulation build products, and caches (see `.gitignore`).

## Status

Work-in-progress paper submitted to **ISQED 2027** (Agentic AI for Electronic Design track), based on the v1 draft (Steps 1–12). The v2 draft in `paper/` adds Steps 13–14. Next step, fixed by the held-out result rather than by preference: a world generator (≈100 training / ≈30 sealed test worlds) and trajectory-level learning between episodes, evaluated once on the sealed worlds. Not yet done, and not claimed anywhere in this repository.

## License / credit

The wbuart32 core is by ZipCPU and remains under its own license (see the copies under the world directories). Everything else in this repository is the author's work.
