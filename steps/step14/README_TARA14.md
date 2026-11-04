# Step 14 — a policy in the control layer's seat (read this first)

Steps 11–13 put a prompted LLM in the investigator's seat,
and Step 13's verdict was precise: the lab is honest now,
and what the LLM lacks is a *policy* — it never reads
(0 reads in 30 episodes), because no prompt or gate can
make it see what reading is worth. Step 14 puts Step 10's
exact-planning policy in the same seat, rebuilt for the
Step 13 lab (design + frozen predictions R1–R5:
`step14_design_v1.md`, included in this package):

- values are judge v1.3 values (diminishing partials);
- every report the policy can file is gate-legal by
  construction — deviation reports cite the deviating test,
  spec/checker reports cite a quote from a file it read;
- the policy can read TWO things: the spec excerpt, and
  `bench/uart_env.py` (the checker file — the quote route
  to the blind-checker world, where no test ever deviates);
- its dataset was measured on the sanitized worlds and
  cross-checked cell-by-cell against Step 10's.

No GPU in this step — it is CPU only (simulations + table
lookups). The policies ship prebuilt; the builders are
included so everything is reproducible.

## Setup

Unzip to a NEW folder:

```
unzip step14_for_tara_v1.zip -d ~
cd ~/verifai_step14
source ~/step11-venv/bin/activate
```

## Run order

1. LOWO reproduction (offline, no sims — a few minutes;
   retrains the policy 15× per budget and replays each
   held-out world):

```
python3 step14/evaluate_lowo14.py
```

2. Live confirmation (real simulations through the
   Step 13 harness, ~15–25 minutes, resumable):

```
python3 step14/run_live14.py
```

Every live episode prints `offline-match OK` or a loud
`MISMATCH` — the live verdicts must equal the offline
in-sample verdicts exactly, and no report may be rejected
by the gate (watch for `GATE-REJECTED` — there should be
none).

## Send back

```
step14/live_results14.json
step14/lowo_results14.json
step14/runs/
```

Those feed the Step 14 write-up, scored against R1–R5 —
R4 (the LOWO number under the honest judge) is the one
that decides whether the next step is world scaling +
trajectory-level learning.
