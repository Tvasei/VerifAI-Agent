# Step 11 — the LLM agent run (for Tara)

## What this package is

Everything needed to play the Step 11 experiment on your
machine: the Step 8 harness, the 15 Step 7 worlds, and the
Step 11 LLM player. The contestant is your local
Qwen2.5-Coder-3B-Instruct — the same model as your original
VerifAI project — seated in the harness exactly like every
earlier player: it sees only the sanitized view and the
priced actions, rendered as text, and answers with one JSON
action per turn. The design (frozen prompt, protocol,
evaluation) is in the design doc Muse sent with this
package (`step11_llm_agent_design_v1.md`).

The plumbing is already validated end-to-end with a mock
adapter (worlds 04 and 15 at budget 12, real simulations):
the loop, the judging and the transcripts all work. The
mock is not a contestant; it only proves the pipes.

## Setup (WSL, one time)

You need one Python environment that has BOTH the sim stack
and the model stack, plus Icarus Verilog:

```
sudo apt install iverilog
python3 -m venv ~/step11-venv
source ~/step11-venv/bin/activate
pip install -r requirements_step11.txt
```

(If pip's torch wheel does not match your CUDA, install
torch the way you did for the original project first, then
the rest.) The model (~2 GB) downloads from HuggingFace on
the first local run.

## Run order

Unzip so the folders sit as `step8/`, `step7/`, `step11/`
side by side, and work from that root.

1. Verify the install with the mock (no GPU, ~1 minute):

```
python3 step11/run_step11.py --adapter mock --worlds 04,15 --budgets 12
```

Expect two lines ending in hits=1 for both worlds.

2. The real run — budget 12 first (15 episodes):

```
python3 step11/run_step11.py --adapter local --budgets 12
```

3. Then budget 30:

```
python3 step11/run_step11.py --adapter local --budgets 30
```

Each episode is roughly 10–20 model calls with a growing
conversation, so expect several minutes per episode on a
small GPU — the full 30 episodes are an overnight-scale
run, not a coffee-scale one. The runner saves after every
episode and skips finished ones, so you can stop and resume
freely; `--worlds 01,02,03` runs a subset.

## Send back

Zip and send these two things; the comparison write-up
(`step11_results_v1.md`, against test_only, spec_reader and
the learned policy) is done from them on Muse's side:

```
step11/step11_results.json
step11/runs/
```

The runs folder holds, per episode, the harness log and a
`*_transcript.json` — the agent's complete conversation,
so every decision it made is auditable.
