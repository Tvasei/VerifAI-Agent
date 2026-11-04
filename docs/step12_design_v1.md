# Step 12 — Disciplined lab: judge v1.2, a filing gate, prompt/input v2

*Status: built and validated on the VM (8/8 checks). The local-Qwen run is
Tara's, with the package `step12_for_tara_v1.zip`. Design and predictions
frozen before that run.*

## 1. Why Step 12 exists

Step 11 showed a 3B agent that perceives deviations and localizes them
precisely on DUT worlds, but has no investigation discipline: it never read
a file in 30 episodes, it reported only when its budget died, and two cells
of its raw +0.837 mean were exploits of judging rule v1.1 (a 36-row shotgun
credited with all six world-00 findings; the same shotgun filed 30 times in
world 13). Step 12 fixes the two causes that are ours — the scoring/feedback
environment and the missing scaffolding — and re-runs the *same* model
under the new conditions. The contestant is "Qwen2.5-Coder-3B + v2
conditions"; the model, worlds, budgets, actions and costs are unchanged.

## 2. The audit (all 185 stored reports, Steps 9–11)

Episode logs from Steps 9/10 were attributed to their players by timestamp
order and verified verdict-by-verdict against the published results (120/120
matched). Hygiene counts:

| source | episodes | reports | duplicates | >12 rows | 36-row shotguns |
|---|---|---|---|---|---|
| step9 strategies @30 | 60 | 110 | 0 | 0 | 0 |
| step10 live configs | 60 | 90 | 0 | 0 | 0 |
| step11 LLM @12 | 15 | 11 | 0 | 0 | 0 |
| step11 LLM @30 | 15 | 67 | **30** | **35** | **34** |

Every honest player — scripted, learned, and the LLM itself at the binding
budget — filed zero duplicates and no report wider than **7 rows**. The
pathology is concentrated in exactly one cell. The v1.2 thresholds are set
from this evidence, not invented: a 12-row cap leaves generous headroom
above the widest honest report ever filed (7).

## 3. Judging rule v1.2 (`step12/judge12.py`)

Applied in order: (1) identical reports (same rows + kind) are deduplicated;
(2) at most 10 distinct reports are scored; (3) a report naming more than
12 rows is **unfocused** and scores as a false alarm regardless of kind —
naming everything localizes nothing; (4) on world 00 a finding is covered
only by a focused report (≤ 8 rows; the largest finding names 4), and one
report covers at most one finding. Hit/partial/alarm meanings and the reward
conversion are v1.1's, unchanged.

**Rescore of every stored episode under v1.2 (no sims re-run):**

| source | v1.1 | v1.2 |
|---|---|---|
| step10 learned_30 (in-sample) @30 | +1.001 | +1.001 |
| step9 spec_reader @30 | +0.426 | +0.426 |
| step9 test_only / random_order @30 | +0.290 | +0.290 |
| step10 spec_reader_12 @12 | +0.305 | +0.305 |
| step10 test_only_12 @12 | +0.219 | +0.219 |
| step10 learned_12 (in-sample) @12 | +0.972 | +0.972 |
| step9 kind_cautious @30 | −0.477 | −0.477 |
| **step11 LLM @12** | **−0.131** | **−0.131** |
| **step11 LLM @30** | **+0.837** | **+0.004** |

No honest score moves at all. The LLM's @30 collapses cell by cell:
world 13: +7.32 → −0.68 (29 duplicates removed; the surviving shotgun is an
unfocused alarm); world 00: +0.73 → −0.77; worlds 12/14: +0.07 → −0.68;
worlds 15/16: −0.02 → −0.77. Its genuine DUT-world precision (01/02/03/06/07:
+0.73/+0.73/+1.07/+0.73/+0.73) survives untouched — the skill was real, the
average was not. Note v1.2 is harsher than the minimal adjustment sketched in
`step11_results_v2.md` §4 (+0.298): that sketch kept shotgun partials; v1.2
implements §6's precision proposal in its strong form (unfocused = alarm).
Under v1.2 the LLM @30 (+0.004) sits exactly in its pre-declared comparison
class, beside the learned policy's leave-one-world-out +0.007. (LOWO itself
is not rescored: it was evaluated offline and its report sets were not
stored as episodes.)

## 4. The filing gate (`step12/harness12.py`)

Judge v1.2 fixes the *scoreboard*; the gate fixes the *feedback loop*. In
Step 11 a report vanished silently into the log — the agent never learned
what became of it. Step 12's Episode refuses, at filing time and with the
reason returned as the observation: a report wider than 12 rows, and an
exact duplicate. The gate judges form only, never content — it never says a
report is wrong. An agent that files a shotgun now hears "one report, one
claim" in the same turn and can narrow and refile while budget remains.

## 5. Prompt v2, input v2, scaffolding (`step12/llm_player12.py`)

- **Prompt v2** — the scoring paragraph now states the enforced rules
  (rejection, unfocused = alarm, clean-lab silence beats a false alarm), and
  adds an investigation doctrine distilled from Step 11's transcripts:
  file provisionally when evidence appears; on a fully green board read the
  checker and the spec instead of accusing the design; a failing check
  names a symptom, not a side; keep reports narrow. Everything else —
  task framing, action protocol, the 36-row index — is Step 11's, verbatim.
- **Input v2** — the start message annotates each file with its role
  (which file holds the scoreboard, what the spec excerpt is), and a
  deviating test's observation names the files implementing its checks.
- **Scaffolding** — every observation echoes the reports filed so far, and
  crossing half the budget appends a single checkpoint line urging
  provisional filing. The evidence board (full control layer) is *not*
  built here; it remains Tara's research direction, not a Step 12 part.

## 6. Validation (VM, before packaging)

`step12/validate_step12.py`, 8/8 PASS: a scripted probe on world 00 had its
36-row shotgun rejected as too wide, a precise [18, 19] report filed, its
exact repeat rejected as a duplicate, and a precise [2, 18] report filed;
judge v1.2 then credited exactly the two findings those reports name
(parity conventions; RX error flags dead) — one per report — with no
partials or alarms. The Step 11 mock, played through the Step 12 loop on
world 04 @12 with real simulation, still hits (its reports are narrow).

## 7. Frozen predictions for the local-Qwen run (budgets 12 and 30)

- **P1.** No scored report is wider than 12 rows and no duplicate is
  scored, in any episode (gate-enforced, so near-certain); the interesting
  signal is how often the model *tries* (gate rejections per episode).
- **P2.** The @30 mean lands between +0.00 and +0.45 under v1.2 — the
  exploit cells contribute nothing this time.
- **P3.** Reading appears at least once in the spec worlds (15/16) or the
  blind-checker world (13) — the doctrine plus annotated files make it the
  obvious move on a green board. If it reads the spec excerpt in 15/16 and
  files a focused spec report, those worlds convert from alarms to hits.
- **P4.** At budget 12, provisional filing appears (reports before the
  final turn in at least half of the deviating worlds) and the mean rises
  from −0.131 toward test_only's +0.219; world 01 @12 in particular
  converts its C1 deviation into a filed report instead of silence.
- **P5.** DUT-world precision @30 is preserved (hits on 01/02/03/06/07):
  v2 changes discipline, not perception.

Falsifiers matter as much as hits: if P3 fails again with the doctrine,
annotated files and a green board all pointing at reading, the conclusion
hardens — prompting cannot install investigation behavior in this model,
and the control layer stops being optional.

## 8. Files

`step12/judge12.py` (v1.2, pure function) · `step12/audit_reports.py`
(the §2 audit) · `step12/rescore_v12.py` + `rescore_v12.json` (the §3
rescore) · `step12/harness12.py` (gate + v1.2 Episode) ·
`step12/llm_player12.py` (prompt/input v2 + scaffolding) ·
`step12/run_step12.py` (runner, same resume/skip protocol as Step 11) ·
`step12/validate_step12.py` · `step12/README_TARA12.md` (run instructions).
