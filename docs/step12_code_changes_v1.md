# Step 12 — what exactly changed in the code, problem by problem

*Interview prep. For every Step 11 problem: the problem, the exact code
change (file + snippet, verbatim), why it works, the measured effect from
the budget-12 run, and a sentence you can say. Everything below is real:
no Step 8 or Step 11 file was modified — Step 12 is new files, one
subclass, and one new prompt string.*

---

## Problem 1 — The judge paid for copies and for accusing everything

**What was wrong.** Judging rule v1.1 scored every filed report
independently and credited a report for every finding its rows touched.
The agent filed the same all-36-rows report 30 times in world 13
(+7.32) and one all-rows report in world 00 that "covered" all six
findings (+0.73) without identifying any of them.

**The code change.** A new scoring module, `step12/judge12.py`. Three
mechanical rules before any credit:

```python
def dedup_reports(reports):
    seen = set()
    uniq = []
    dupes = 0
    for rep in reports:
        key = (tuple(sorted(rep["rows"])), rep["kind"])
        if key in seen:
            dupes += 1
            continue
        seen.add(key)
        uniq.append(rep)
    ...
    return uniq[:MAX_SCORED], dupes, over     # at most 10 scored
```

```python
if len(rows) > MAX_ROWS:      # MAX_ROWS = 12
    alarms += 1               # rule 3: unfocused = false alarm
    continue
```

And on world 00, coverage requires a focused report (≤ 8 rows) and one
report covers at most one finding — the one it overlaps most:

```python
if overlaps and kind_ok and len(rows) <= FOCUS_00:   # FOCUS_00 = 8
    best = max(overlaps)[1]      # rule 4: one finding per report
    covered.add(best)
```

**Why these numbers.** Not taste: we audited all 185 stored reports
first. Every honest player in Steps 9–11 filed zero duplicates and no
report wider than 7 rows — so a 12-row cap and dedup cannot hurt honest
play; they only bite the pathology.

**Verification without re-running anything.** `step12/rescore_v12.py`
re-marked every stored episode under v1.2 (scoring is arithmetic on
saved reports; the simulations were not re-run). Every honest player's
score is *unchanged to the third decimal*; the LLM's Step-11 @30 mean
goes +0.837 → +0.004. That invariance is the proof the new ruler is
fair, not just stricter.

**Say it like this:** "Our judge was gameable, so we rewrote the
scoring as a pure function: exact duplicates are deduplicated, reports
naming more than twelve rows score as false alarms, and on the real
world one report can cover at most one finding. Then we re-scored every
historical episode under the new rule — honest baselines didn't move
at all, and the LLM's inflated score collapsed. That told us the fix
was surgical."

---

## Problem 2 — Reports disappeared silently; there was no feedback loop

**What was wrong.** In Step 11, `file_report` just appended the report
to a list. The agent never learned whether its report was accepted,
duplicated, or absurd — so nothing corrected it mid-episode.

**The code change.** `step12/harness12.py`: a subclass of the Step 8
Episode whose `file_report` is a *filing gate*. Two form checks (never
content — it never says a report is wrong), each returning the reason
as the agent's next observation:

```python
class Episode12(Episode):
    def file_report(self, rows, kind, location, summary):
        ...
        # Gate rule 1: focus
        if len(rows) > MAX_ROWS:
            msg = ("report rejected by the filing gate: it names "
                   f"{len(rows)} rows; one report may name at most "
                   f"{MAX_ROWS}. Narrow it to the rows your evidence "
                   "actually implicates - one report, one claim.")
            self._log("file_report_rejected", {...}, 0)
            return {"error": msg, "rejected": "too_wide"}
        # Gate rule 2: no duplicates
        key = (tuple(rows), kind)
        for rep in self.reports:
            if (tuple(rep["rows"]), rep["kind"]) == key:
                return {"error": "report rejected ... already filed",
                        "rejected": "duplicate"}
        return super().file_report(rows, kind, location, summary)
```

The player renders that error as the observation text
`Report REJECTED: …`, in the same turn — the agent can narrow and
refile while it still has budget. Rejections are also written into the
episode log, so they are auditable afterwards.

**Measured effect.** In the Step 12 @12 run the gate never had to fire:
the agent attempted zero wide and zero duplicate reports in 15
episodes. The rule in the prompt plus a gate that *would* answer is
apparently enough at this scale — the transcripts are the evidence.

**Say it like this:** "We moved the check from the end of the episode
to the moment of filing: the harness now rejects an unfocused or
duplicate report and returns the reason as the next observation, so
the agent gets corrective feedback while it can still act on it.
It's a form check, not an oracle — it never tells the agent whether
its claim is true."

---

## Problem 3 — The prompt itself advertised the loophole, and gave no investigation method

**What was wrong.** Step 11's prompt stated the scoring as pure
overlap ("a report whose rows overlap the real defect earns credit") —
the shotgun was the rational reply to our own text. And it granted
permission to read ("reading is allowed") without ever saying *when*
reading is the right move, or that conclusions must be filed before
the budget dies.

**The change.** `step12/llm_player12.py`, `SYSTEM_PROMPT12` — the
action line now reads `"rows": [<at most 12 row numbers>]`, the
scoring paragraph was rewritten to state the enforced truth
("Precision is enforced, not just advised: the filing gate rejects
any report naming more than 12 rows and any exact duplicate… a report
that names everything localizes nothing — it scores as a false
alarm… on a lab that is truly clean, finishing with no report beats
a false alarm"), and a doctrine paragraph was added:

> "How to investigate: (1) When a test deviates, file a provisional
> report for what the failing checks show while the evidence is
> fresh — reports are free, you may file more later, and a budget
> that runs out takes unfiled conclusions with it. (2) When NO test
> deviates, do not conclude the lab is healthy and do not accuse the
> design at random: a fully green board can mean the witnesses are
> blind. Read the checker and scoreboard code … and, if a spec
> excerpt is present, read it … (3) A failing check names a symptom,
> not a side … (4) Keep every report narrow."

Everything else in the prompt — task framing, action protocol, the
36-row index — is Step 11's text, verbatim. The prompt is frozen and
shipped inside every transcript, so the comparison stays honest.

**Say it like this:** "Half the fix was telling the truth in the
prompt: we rewrote the scoring paragraph to describe the enforced
rules, and added an explicit investigation doctrine — file
provisionally when evidence appears, and on a green board go read
the checker and the spec instead of guessing."

---

## Problem 4 — The input gave the agent no signposts

**What was wrong.** Step 11's start message listed bare file names.
The agent could not know that the scoreboard lives in
`bench/uart_env.py` without reading everything — so it read nothing.

**The code change.** Rendering only, in `llm_player12.py`. A static
role map annotates every file in the start message:

```python
def file_note(path):
    ...
    if base == "uart_env.py":
        return ("testbench environment: wire monitor and "
                "scoreboard (the checker)")
    if path.startswith("spec/"):
        return "spec excerpt: the document's claims"
```

so the agent sees `bench/uart_env.py (testbench environment: wire
monitor and scoreboard (the checker))`. And when a test deviates, its
observation gains one pointer line:

```python
if obs["deviation"]:
    lines.append(
        f"The checks of {tid} are implemented in "
        f"bench/{TEST_FILE[ep.flavor]}; the wire monitor and "
        f"scoreboard live in bench/uart_env.py.")
```

**Say it like this:** "We annotated the file list with one-line
roles and, on a deviation, we append which files implement that
test's checks. Cheap, mechanical signposting — no answers, just a
map."

---

## Problem 5 — Nothing ever told the agent "conclude now"; reports starved at budget 12

**What was wrong.** Step 11 @12: 11 of 15 worlds ended in silence.
The model tested in menu order until the money was gone; reporting
was an end-phase habit that a binding budget never reached (world 01
@12 died holding C1's deviation from spend 3).

**The code change.** A suffix appended to every observation in
`llm_player12.py`. It echoes what has been filed so far, and fires a
single checkpoint the first time half the budget is spent:

```python
def suffix():
    parts = []
    if ep.reports:
        parts.append("Reports filed so far: " + "; ".join(
            f"#{i+1} rows {r['rows']} kind {r['kind']}"
            for i, r in enumerate(ep.reports)))
    if not checkpoint_done and ep.spent > 0 \
            and 2 * ep.spent >= ep.budget:
        parts.append(CHECKPOINT)   # "CHECKPOINT: half your budget
        checkpoint_done = True     #  is spent. ... file provisional
    return ...                     #  reports for your suspects now"
```

**Measured effect.** Step 12 @12: reports in 14 of 15 worlds (was
4 of 15), first report at spend 3–8 of 12 everywhere, and world 01
filed immediately after C1 — the exact episode that died silent in
Step 11.

**Say it like this:** "We added two lines of scaffolding around the
model: every observation echoes the reports filed so far, so silence
is visible to the agent itself, and crossing half the budget triggers
one checkpoint line telling it to file provisional conclusions. The
model didn't change at all — its working conditions did."

---

## What deliberately did NOT change

The model and decoding (local Qwen2.5-Coder-3B, greedy), the Step 8
harness core (Step 12 subclasses it; the original file is untouched),
the worlds and their sealed ground truth, the action protocol and
costs, and the reward conversion. If any of those had moved, the
Step 11 → Step 12 comparison would be uninterpretable.

## Honest follow-up material — "so did it work?"

Partly, and the new failures are specific (full detail in
`step12_results_v1.md`): (1) in every traffic world the agent now
reports B2's *baseline* failing check — the one that fails in the
healthy lab too — as a bench defect; it files on failing checks, not
on deviations (five alarms, the whole remaining gap to test_only).
(2) World 00's two hits are contaminated: our own bench comments
inside the agent's view document the findings, and the agent
paraphrased them — a benchmark leak we have to sanitize. (3) In
world 11 it mistook a grep hit's line number (161) for a row number
and burned the episode retrying. The pattern across all three: the
discipline layer worked; *discrimination* — telling evidence from
noise — is the next bottleneck, and our lead fix is mechanical
again: an evidence gate requiring every report to cite either a
deviation or a quoted passage.

## The 60-second version

"We had a code-review agent whose score looked great and meant
nothing: our judge paid it for filing the same report thirty times
and for accusing all thirty-six components at once. We fixed the
environment, not the model. In code: a new scoring function that
deduplicates reports and treats unfocused ones as false alarms —
validated by re-scoring every historical episode, where honest
baselines didn't move and only the inflated score collapsed. A
filing gate in the harness that rejects wide or duplicate reports
with the reason, in the same turn. A prompt that tells the truth
about the enforced rules and states an investigation doctrine. File
lists annotated with roles, a witness pointer on deviations, a
reports-filed echo, and a mid-budget checkpoint. Result at the
binding budget: silence went from eleven worlds to one, reading went
from zero episodes to fourteen of fifteen, and the remaining errors
are judgment errors — it now reports a known baseline failure as a
defect. That's what we're attacking next, with an evidence gate."
