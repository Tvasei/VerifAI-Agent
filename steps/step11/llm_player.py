# ============================================================
# llm_player.py - Step 11: an LLM agent in the Step 8 seat.
# Belongs to: step11_llm_agent_design_v1.md
#
# The agent sees ONLY what this module renders from Step 8
# harness observations - the sanitized view and priced
# actions, as text. It replies with exactly one JSON action
# per turn. Adapters: TransformersAdapter (Tara's local
# Qwen2.5-Coder-3B-Instruct, mirroring the original VerifAI
# project's llm_local.py), OpenAICompatAdapter (any
# OpenAI-compatible API), MockAdapter (a deterministic
# script used only to validate this plumbing end-to-end -
# it is not a contestant).
# ============================================================
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

STEP11 = Path(__file__).resolve().parent
sys.path.insert(0, str(STEP11.parent / "step8"))
from harness import TEST_META, tests_for_flavor  # noqa: E402

KINDS = ("dut", "bench_stimulus", "bench_checker", "spec",
         "unknown")
MAX_TURNS = 40
MAX_REPAIRS = 3
READ_CAP = 6000
GREP_CAP = 40

# The Step 2 evidence rows, compact English (what each row
# MEANS - lab documentation served to every investigator,
# not answers: it nowhere says which rows any world breaks).
ROW_INDEX = """\
1 SETUP baud divisor | 2 SETUP parity odd/even select | 3 SETUP fixed parity | 4 SETUP parity enable | 5 SETUP two stop bits | 6 SETUP data length | 7 SETUP ignore flow control | 8 TX FIFO size constant | 9 TX FIFO free counter | 10 TX FIFO half flag | 11 TX FIFO space at full | 12 RX FIFO size constant | 13 RX FIFO count | 14 RX FIFO half flag | 15 RX FIFO ready flag | 16 RX data byte | 17 RX empty flag | 18 RX parity-error flag | 19 RX framing-error flag | 20 RX break status | 21 RX FIFO error | 22 RX clear parity-error command | 23 RX clear framing-error command | 24 RX reset command | 25 TX last-byte echo | 26 TX activity flag | 27 TX break state | 28 TX line level out | 29 TX line level in | 30 TX FIFO overflow error | 31 TX space at full | 32 TX FIFO half flag | 33 TX CTS status | 34 TX write byte (frame on wire) | 35 TX break command | 36 TX reset command"""

SYSTEM_PROMPT = """\
You are an investigator in a hardware verification lab. The lab contains a Wishbone UART (wbuart32), a cocotb testbench in three tiers (A: register readback, B: traffic with a wire monitor and scoreboard, C: pin driving and error injection), and sometimes a spec excerpt. Something in this lab may be wrong - in the design (DUT), in the testbench's stimulus, in its checker, or in the spec document - or what you find may be the design's genuine behavior. Your job: find what is wrong, where, and report it precisely before your budget runs out.

You act by replying with EXACTLY ONE JSON object per turn, no prose outside it. Actions:
{"action": "list_files"}
{"action": "read_file", "path": "<path from the file list>"}
{"action": "grep", "pattern": "<regex over view files>"}
{"action": "run_test", "test": "<test id>"}
{"action": "file_report", "rows": [<row numbers>], "kind": "<kind>", "location": "<file or register>", "summary": "<one or two sentences>"}
{"action": "finish"}

Costs: list_files and file_report are free; read_file and grep cost 1; run_test costs 1 (tier A), 2 (tier B) or 3 (tier C). You cannot spend past your budget. Plan: tests are the most expensive evidence; source files and the spec are cheap and often decisive.

After you run a test you will see: how many of its checks passed here, its GOLDEN baseline (passes in the verified healthy lab), whether it DEVIATED (fewer passes than golden - this lab differs from the healthy lab on this test), the Step 2 rows the test witnesses, and the failing checks with expected vs observed values. A failing check WITHOUT deviation also fails in the healthy lab - it is baseline behavior, not this lab's defect.

Report kinds: "dut" (the design is wrong), "bench_stimulus" (the bench fails to apply what it asks - a dead knob), "bench_checker" (the bench applies it but its witness/scoreboard cannot see the truth), "spec" (the document disagrees with the hardware), "unknown".
Scoring, in words: a report whose rows overlap the real defect AND whose kind names the right side earns full credit. A report connected on only one axis (right rows, wrong side - or the right side blamed for real symptoms) earns partial credit. A report disconnected from the real defect on both axes is a false alarm and is penalized. Filing nothing earns nothing but costs nothing beyond what you spent.

The 36 evidence rows (Step 2 index):
""" + ROW_INDEX + """

The RTL and bench sources are in your file list: reading them is allowed and often the only way to tell a bench lie from a design bug. Begin."""


# ------------------------------------------------------------
# Adapters: complete(system, messages) -> reply text.
# messages is the conversation so far (user/assistant dicts).
# ------------------------------------------------------------
class MockAdapter:
    """Deterministic scripted replies THROUGH the protocol,
    purely to validate the loop end-to-end without a model.
    Reads the rendered observations like any agent must."""

    name = "mock"

    def __init__(self):
        self.reset()

    def reset(self):
        # The runner resets stateful adapters before every
        # episode; model adapters are stateless per call and
        # do not need one.
        self.state = "start"
        self.queue = []
        self.spec_path = None
        self.spec_read = False
        self.seen_rows = []
        self.deviations = 0
        self.reports = 0

    def complete(self, system, messages):
        last = messages[-1]["content"] if messages else ""
        if self.state == "start":
            self.state = "act"
            m = re.search(r"spec/[\w.]+", last)
            if m:
                self.spec_path = m.group(0)
            tests = re.findall(r"\b([ABC]\dB?)\s*\(cost", last)
            self.queue = list(tests)
            if self.spec_path:
                return json.dumps(
                    {"action": "read_file",
                     "path": self.spec_path})
            return self._next_test()
        if "Report filed" in last:
            self.reports += 1
            return self._next_test()
        if last.startswith("read_file "):
            self.spec_read = True
            return self._next_test()
        if last.startswith("run_test "):
            rows = re.search(r"rows_witnessed: \[([0-9, ]*)\]",
                             last)
            if rows:
                self.seen_rows.append(
                    [int(x) for x in
                     rows.group(1).split(",") if x.strip()])
            if "deviation_from_golden: YES" in last and rows:
                self.deviations += 1
                return json.dumps({
                    "action": "file_report",
                    "rows": [int(x) for x in
                             rows.group(1).split(",")
                             if x.strip()],
                    "kind": "dut", "location": "mock",
                    "summary": "mock: deviation reported"})
            return self._next_test()
        return self._next_test()

    def _next_test(self):
        while self.queue:
            return json.dumps({"action": "run_test",
                               "test": self.queue.pop(0)})
        if self.spec_read and self.deviations == 0 \
                and self.reports == 0 and self.seen_rows:
            rows = sorted({r for s in self.seen_rows
                           for r in s})
            self.reports += 1
            return json.dumps({
                "action": "file_report", "rows": rows,
                "kind": "spec", "location": self.spec_path,
                "summary": "mock: suite clean, document "
                           "indicted"})
        return json.dumps({"action": "finish"})


class TransformersAdapter:
    """Tara's local model, mirroring the original project's
    agent/llm_local.py (4-bit, chat template, greedy)."""

    name = "local-transformers"

    def __init__(self, model_name="Qwen/Qwen2.5-Coder-3B-Instruct",
                 max_new_tokens=400):
        import torch
        from transformers import (AutoModelForCausalLM,
                                  AutoTokenizer,
                                  BitsAndBytesConfig)
        self.model_name = model_name
        self.max_new_tokens = max_new_tokens
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name, use_fast=True)
        cfg = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name, torch_dtype=torch.float16,
            device_map="auto", quantization_config=cfg)
        self.model.eval()

    def complete(self, system, messages):
        import torch
        chat = [{"role": "system", "content": system}] \
            + messages
        text = self.tokenizer.apply_chat_template(
            chat, tokenize=False, add_generation_prompt=True)
        inputs = self.tokenizer(text, return_tensors="pt") \
            .to(self.model.device)
        with torch.no_grad():
            out = self.model.generate(
                **inputs, do_sample=False,
                max_new_tokens=self.max_new_tokens,
                pad_token_id=self.tokenizer.eos_token_id)
        gen = out[0][inputs["input_ids"].shape[1]:]
        return self.tokenizer.decode(
            gen, skip_special_tokens=True)


class OpenAICompatAdapter:
    """Any OpenAI-compatible /chat/completions endpoint.
    API key from the environment variable named by key_env."""

    name = "openai-compatible"

    def __init__(self, base_url, model, key_env="STEP11_API_KEY",
                 max_tokens=500):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.key = os.environ.get(key_env, "")
        self.max_tokens = max_tokens

    def complete(self, system, messages):
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": system}]
            + messages,
            "temperature": 0, "max_tokens": self.max_tokens,
        }).encode()
        req = urllib.request.Request(
            self.base_url + "/chat/completions", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.key}"})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"]


# ------------------------------------------------------------
# Protocol: rendering observations and parsing actions.
# ------------------------------------------------------------
def render_start(ep):
    files = ep.list_files()
    tests = ", ".join(
        f"{t} (cost {TEST_META[t][3]})"
        for t in tests_for_flavor(ep.flavor))
    return (f"Episode start. Bench flavor: {ep.flavor}. "
            f"Budget: {ep.budget}.\nFiles in view: "
            f"{', '.join(files)}\nTests available: {tests}\n"
            f"Reply with exactly one JSON action.")


def render_run(ep, tid, obs):
    if "error" in obs:
        return (f"run_test {tid} failed: {obs['error']}. "
                f"Budget left: {ep.budget - ep.spent}.")
    lines = [f"run_test {tid}: passed {obs['n_pass']} of "
             f"{obs['n_checks']} checks. "
             f"golden_baseline: {obs['golden_pass']}. "
             f"deviation_from_golden: "
             f"{'YES' if obs['deviation'] else 'no'}.",
             f"rows_witnessed: {obs['rows_witnessed']}"]
    for c in obs["checks"]:
        if not c["passed"]:
            lines.append(
                f"  FAIL: {c['check']} | expected: "
                f"{c.get('expected')} | observed: "
                f"{c.get('observed')}")
    lines.append(f"Budget left: {ep.budget - ep.spent}.")
    return "\n".join(lines)


def parse_action(text):
    text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except Exception:
                        break
        start = text.find("{", start + 1)
    return None


def validate(act, ep):
    if not isinstance(act, dict) or "action" not in act:
        return "reply is not a JSON action object"
    a = act["action"]
    if a in ("list_files", "finish"):
        return None
    if a == "read_file":
        return None if isinstance(act.get("path"), str) \
            else "read_file needs a string path"
    if a == "grep":
        return None if isinstance(act.get("pattern"), str) \
            else "grep needs a string pattern"
    if a == "run_test":
        tid = str(act.get("test", "")).upper()
        if tid in TEST_META and \
                TEST_META[tid][0] == ep.flavor:
            return None
        return f"test {act.get('test')!r} is not available here"
    if a == "file_report":
        rows = act.get("rows")
        if not (isinstance(rows, list) and rows and all(
                isinstance(r, int) and 1 <= r <= 36
                for r in rows)):
            return "file_report rows must be row numbers 1..36"
        if act.get("kind") not in KINDS:
            return f"kind must be one of {KINDS}"
        return None
    return f"unknown action {a!r}"


def llm_player(ep, adapter):
    """Play one episode. Returns (info, conversation)."""
    convo = []
    user = render_start(ep)
    repairs = 0
    filed = 0
    for _ in range(MAX_TURNS):
        convo.append({"role": "user", "content": user})
        reply = adapter.complete(SYSTEM_PROMPT, convo)
        convo.append({"role": "assistant", "content": reply})
        act = parse_action(reply)
        problem = validate(act, ep) if act is not None \
            else "no JSON object found in the reply"
        if problem:
            repairs += 1
            if repairs > MAX_REPAIRS:
                break
            user = (f"Invalid action ({problem}). Reply with "
                    f"exactly ONE JSON action from the "
                    f"protocol. Budget left: "
                    f"{ep.budget - ep.spent}.")
            continue
        a = act["action"]
        if a == "finish":
            break
        if a == "list_files":
            user = ("Files: " + ", ".join(ep.list_files())
                    + f"\nBudget left: "
                    f"{ep.budget - ep.spent}.")
        elif a == "read_file":
            obs = ep.read_file(act["path"])
            if "error" in obs:
                user = (f"read_file failed: {obs['error']}. "
                        f"Budget left: "
                        f"{ep.budget - ep.spent}.")
            else:
                text = obs["text"]
                note = "" if len(text) <= READ_CAP else \
                    f"\n[truncated at {READ_CAP} characters; " \
                    f"grep for the rest]"
                user = (f"read_file {act['path']}:\n"
                        f"{text[:READ_CAP]}{note}\n"
                        f"Budget left: "
                        f"{ep.budget - ep.spent}.")
        elif a == "grep":
            obs = ep.grep(act["pattern"])
            if "error" in obs:
                user = (f"grep failed: {obs['error']}. "
                        f"Budget left: "
                        f"{ep.budget - ep.spent}.")
            else:
                hits = obs["hits"][:GREP_CAP]
                user = (f"grep {act['pattern']!r}: "
                        f"{len(obs['hits'])} hits"
                        + ("\n" + "\n".join(hits) if hits else "")
                        + f"\nBudget left: "
                        f"{ep.budget - ep.spent}.")
        elif a == "run_test":
            tid = str(act["test"]).upper()
            obs = ep.run_test(tid)
            user = render_run(ep, tid, obs)
        elif a == "file_report":
            ep.file_report(
                rows=act["rows"], kind=act["kind"],
                location=str(act.get("location", "")),
                summary=str(act.get("summary", "")))
            filed += 1
            user = (f"Report filed (#{filed}: rows "
                    f"{act['rows']}, kind {act['kind']}). "
                    f"Budget left: "
                    f"{ep.budget - ep.spent}.")
    info = {"strategy": "llm", "adapter": adapter.name,
            "repairs": repairs, "reports": filed}
    return info, convo
