# Step 12 — run instructions (Tara)

Same model, same machine setup as Step 11. What changed is the lab:
judge v1.2, a filing gate that rejects shotgun/duplicate reports, a
v2 prompt, annotated file lists, and a mid-budget checkpoint. The
full design is in `step12_design_v1.md` at the review root (ask Muse
for it in the chat if you don't have it).

## Setup (WSL)

Unzip `step12_for_tara_v1.zip` anywhere new, then:

```
cp -r ~/Downloads/step12_for_tara_v1/verifai_step12 ~/
cd ~/verifai_step12
source ~/step11-venv/bin/activate
python3 step12/run_step12.py --adapter mock
```

Use the SAME venv as Step 11 (`~/step11-venv`) — Step 12 needs no new
packages. Adjust the Downloads path above if you unzipped elsewhere.

Expected mock results (the mock's reports are narrow, so the new
gate accepts them):

```
mock@world_04: hits=1 ...
mock@world_15: hits=1 ...
```

## The real run

```
python3 step12/run_step12.py --adapter local --budgets 12
python3 step12/run_step12.py --adapter local --budgets 30
```

- Same rules as Step 11: verdicts are saved after every episode,
  finished episodes are skipped if you stop and restart, and a fresh
  process per command keeps the GPU happy.
- Check free disk space first (Step 11's C: incident): keep at
  least ~10 GB free.
- If a CUDA out-of-memory error stops a run mid-sweep, just rerun
  the same command (finished episodes skip). If it repeats, run
  with this prefix:

```
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True python3 step12/run_step12.py --adapter local --budgets 30
```

## Send back

- `step12/step12_results.json`
- the whole `step12/runs/` folder (zipped)

That's everything the comparison write-up needs: per-episode
verdicts under judge v1.2, gate-rejection counts in each episode's
info, and the full transcripts (look for whether the agent reads
files this time, and what it does after a gate rejection).
