# Step 11 Design — An LLM Agent in the Step 8 Seat (v1)

## The question

Step 10's learned policy generalized at +0.01 held-out reward
against spec_reader's +0.31/+0.43: at 15 worlds, a policy with
no prior knowledge mostly memorizes. Step 11 asks the
follow-up the benchmark was built for: **does an investigator
with prior knowledge — an LLM that can read the spec, the RTL
and the bench code, and reason about what it sees — beat the
scripted strategies and the learned table on defects it has
never seen, at equal budget, under the same sealed judge?**

## The contestant and the seal

The agent is Qwen2.5-Coder-3B-Instruct (the original VerifAI
project's model), run locally by Tara through the
transformers adapter in `step11/llm_player.py` (an
OpenAI-compatible adapter is included for API models). The
agent is **not** Muse: Muse built the worlds and holds the
answer key, and the whole point of the Step 7/8 seal is that
the contestant must not. The agent receives only what the
Step 8 harness serves every player — the sanitized view and
priced actions — rendered as text. The harness process, not
the agent, enforces the seal, whoever hosts the run.

**Contamination note, stated in advance:** the base model
may know the wbuart32 design from pretraining. The planted
defects, the worlds, and the ground truth are original to
this project and appear in no training corpus; prior
knowledge of the UART can help the agent investigate, but it
cannot tell it which world it is in.

## The protocol (frozen before any run)

- One system prompt, fixed in `llm_player.py`: the role, the
  lab (wbuart32, Wishbone, the three bench tiers), the action
  vocabulary as exact JSON shapes, the costs, the report kinds,
  the 36-row index from Step 2 (what each row *means* — lab
  documentation, not answers), and the scoring in words
  (right rows + right kind = full credit; one axis right =
  partial; unrelated claims are penalized; budget spent is
  gone).
- Each turn, the harness renders the latest observation as
  text: budget left, and for a test its pass count, golden
  baseline, deviation flag, the Step 2 rows the test witnesses,
  and the failing checks with expected vs observed values;
  for a read, the file text (first 6000 characters); for a
  grep, up to 40 hit lines. The agent replies with exactly
  one JSON action. Malformed replies get a repair request
  (max 3 per episode), then the episode auto-finishes; a hard
  cap of 40 actions bounds every episode.
- Temperature 0. Model name and settings are recorded in
  every episode transcript (`step11/runs/`), next to the full
  conversation — the agent's reasoning is auditable line by
  line, which no earlier player offered.

## Evaluation

All 15 worlds at budgets 12 and 30, same judge, verdicts
compared against the published baselines: test_only and
spec_reader (Step 9 at 30, Step 10 live at 12) and the
learned policy (LOWO +0.01 held-out; in-sample live numbers
are *not* the bar — the LLM's worlds are all unseen, so its
honest comparison class is LOWO and the scripted strategies).
Hits, partials, false alarms and cost per world, plus the
mean judge reward under the Step 10 reward, go into
`step11_results_v1.md` when Tara returns the episode logs.

## What v1 does not do

No fine-tuning, no DPO round, no prompt iteration against
the worlds: the prompt is frozen before the first episode,
and any prompt change after seeing results would be a new
version, reported as such. One model, one prompt, 30
episodes — a measurement, not a tuning exercise.
