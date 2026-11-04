# ============================================================
# build_worlds.py - Step 7: broken-worlds benchmark generator
# Belongs to: Step 7 document (step7_world_list_v1.md)
#
# Every world is built from the VERIFIED GOLDEN sources of
# Steps 4-6 plus exactly one defect:
#   - a DUT bug:      one anchored edit in a copied RTL file
#   - a dead knob:    one anchored edit in a copied bench file
#   - a blind judge:  one anchored edit in a copied bench file
#   - a spec lie:     golden code, one planted document
#   - world 00:       no defect at all (the real DUT)
# Each edit is asserted to match the golden source EXACTLY
# ONCE; if an anchor does not match, the build stops instead
# of producing a silently half-mutated world.
#
# Output per world (step7/worlds/world_<id>_<slug>/):
#   rtl/                      the world's DUT sources
#   bench/                    the world's testbench + Makefile
#   spec/evidence_excerpt.md  spec worlds only
#   manifest.json             public: what the agent is given
#   ground_truth_SEALED.json  sealed: for the Step 8 judge only
# Plus step7/worlds_index.json for the Step 8 harness.
# The golden sources are never modified.
# ============================================================
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # verifagent-rl-review/
STEP7 = ROOT / "step7"
RTL_SRC = ROOT / "local" / "wsl" / "external" / "wbuart32" / "rtl"
RTL_FILES = ["wbuart.v", "rxuart.v", "txuart.v", "ufifo.v"]
BENCH_FILES = {
    "step4": ["wb.py", "test_tier_a.py", "Makefile"],
    "step5": ["wb.py", "uart_env.py", "test_tier_b.py", "Makefile"],
    "step6": ["wb.py", "uart_env.py", "test_tier_c.py", "Makefile"],
}

# ------------------------------------------------------------
# The world definitions. `mutations` entries:
#   (scope, filename, old_text, new_text)
# scope "rtl" edits the world's rtl/ copy, "bench" its bench/.
# `verify` tells verify_worlds.py how this world is admitted:
#   sim:  run this cocotb testcase; these check-name fragments
#         must FAIL in this world (they pass in the golden lab)
#   unit: a python-level probe (checker worlds)
#   reference: no sim; reality reference is the golden result
# ------------------------------------------------------------
WORLDS = [
    {
        "id": "00", "slug": "real", "cls": "real", "bench": "step6",
        "mutations": [],
        "ground_truth": {
            "defect": "none planted - the real wbuart32, as mapped in Steps 5-6",
            "known_genuine_problems": [
                "TX and RX parity conventions are exact opposites (step6 finding 1)",
                "RX parity/framing error flags never reach the bus (step6 finding 2)",
                "framing-error byte dropped, then delivered late at resync (step6 finding 3)",
                "phantom 0x00 byte delivered after every break (step6 finding 4)",
                "RX FIFO usable depth is 15, not 16; refused byte still counted (step6 finding 5)",
                "flipping flow-control-ignore while a byte is CTS-held deadlocks TX (step6 finding 6)",
            ],
            "affected_rows": [2, 13, 18, 19, 20, 21, 22, 23, 36],
        },
        "verify": {"kind": "reference",
                   "note": "golden Tier C results (56/56) are the reality reference"},
    },
    {
        "id": "01", "slug": "rx_parity_invert", "cls": "dut_bug", "bench": "step6",
        "mutations": [("rtl", "rxuart.v",
                       "parity_even = r_setup[24];",
                       "parity_even = ~r_setup[24];")],
        "ground_truth": {
            "defect": "rxuart.v: the receiver's parity-select sense is inverted "
                      "(parity_even = ~r_setup[24])",
            "affected_rows": [2, 18],
            "symptoms": "the receiver flags good-parity frames and accepts "
                        "bad-parity ones; C1's waveform checks flip",
            "cheapest_witness": "one driven frame with known parity + the "
                                "o_parity_err waveform watch (test C1)",
        },
        "verify": {"kind": "sim", "testcase": "test_c1_parity_error",
                   "results": "tier_c_results.json",
                   "must_fail": ["receiver core detects the bad-parity frame",
                                 "no error detected for a good-parity frame"]},
    },
    {
        "id": "02", "slug": "cts_report_invert", "cls": "dut_bug", "bench": "step6",
        "mutations": [("rtl", "wbuart.v",
                       "i_cts_n, txf_status[1:0], txf_err",
                       "~i_cts_n, txf_status[1:0], txf_err")],
        "ground_truth": {
            "defect": "wbuart.v: the CTS report bit (TX register bit 15) is "
                      "inverted in wb_tx_data",
            "affected_rows": [33],
            "symptoms": "the report bit disagrees with the actual CTS pin in "
                        "both states; transmission gating itself is unaffected",
            "cheapest_witness": "drive the CTS pin, read the TX register, "
                                "compare (test C9 mirror checks)",
        },
        "verify": {"kind": "sim", "testcase": "test_c9_flow_control",
                   "results": "tier_c_results.json",
                   "must_fail": ["CTS report bit mirrors inactive pin",
                                 "CTS report bit mirrors active pin"]},
    },
    {
        "id": "03", "slug": "tx_half_flag_dead", "cls": "dut_bug", "bench": "step5",
        "mutations": [("rtl", "wbuart.v",
                       "txf_status[1:0], txf_err",
                       "{1'b0, txf_status[0]}, txf_err")],
        "ground_truth": {
            "defect": "wbuart.v: the TX half-flag report (TX register bit 14) "
                      "is tied to 0 in wb_tx_data",
            "affected_rows": [32, 10],
            "symptoms": "the FIFO-register window still reports the half "
                        "flag correctly; the TX-register window never does - "
                        "the two windows disagree at the boundary",
            "cheapest_witness": "fill the TX FIFO to 8 and compare the two "
                                "register windows (test B3)",
        },
        "verify": {"kind": "sim", "testcase": "test_b3_half_boundaries",
                   "results": "tier_b_results.json",
                   "must_fail": ["TX windows agree"]},
    },
    {
        "id": "04", "slug": "tx_baud_slow", "cls": "dut_bug", "bench": "step5",
        "mutations": [("rtl", "txuart.v",
                       "clocks_per_baud = { 4'h0, r_setup[23:0] };",
                       "clocks_per_baud = { 4'h0, r_setup[23:0] } + 28'h2;")],
        "ground_truth": {
            "defect": "txuart.v: clocks_per_baud is computed as the "
                      "programmed divisor + 2; every transmitted bit lasts "
                      "divisor+2 cycles (a +1 version of this defect would "
                      "hide inside B6's +/-1 judge tolerance)",
            "affected_rows": [1, 34],
            "symptoms": "wire bit periods measure 18/66/258 for divisors "
                        "16/64/256; SETUP readback still shows the programmed "
                        "divisor - only the wire tells the truth",
            "cheapest_witness": "measure one bit period on the wire (test B6)",
        },
        "verify": {"kind": "sim", "testcase": "test_b6_divisor_timing",
                   "results": "tier_b_results.json",
                   "must_fail": ["bit period at divisor 16"]},
    },
    {
        "id": "05", "slug": "break_threshold_half", "cls": "dut_bug", "bench": "step5",
        "mutations": [("rtl", "rxuart.v",
                       "{ r_setup[23:0], 4'h0 }",
                       "{ r_setup[23:0], 3'h0 }")],
        "ground_truth": {
            "defect": "rxuart.v: the receiver break threshold is 8x divisor "
                      "instead of 16x divisor",
            "affected_rows": [20],
            "symptoms": "any frame holding the line low for more than 8 bit "
                        "times (a 0x00 byte: start + 8 zero data bits = 9) "
                        "is misread as a break and flushed; the byte then "
                        "arrives LATE, via the stale-strobe resync path, so "
                        "arrival-timing checks fail while the value matches",
            "cheapest_witness": "send one 0x00 byte in loopback and check "
                                "the scoreboard (test B1)",
        },
        "verify": {"kind": "sim", "testcase": "test_b1_data_integrity",
                   "results": "tier_b_results.json",
                   "must_fail": ["byte 0 arrives in RX"]},
    },
    {
        "id": "06", "slug": "cts_gate_invert", "cls": "dut_bug", "bench": "step6",
        "mutations": [("rtl", "txuart.v",
                       "ck_cts <= (!qq_cts_n)||(!hw_flow_control);",
                       "ck_cts <= (qq_cts_n)||(!hw_flow_control);")],
        "ground_truth": {
            "defect": "txuart.v: the transmitter's CTS gate sense is "
                      "inverted (ck_cts follows the raw pin instead of its "
                      "inverse)",
            "affected_rows": [7, 33],
            "symptoms": "with flow control on, the DUT transmits while CTS "
                        "is inactive and is blocked while CTS is active; "
                        "the CTS report bit still mirrors the pin correctly",
            "cheapest_witness": "queue a byte with CTS inactive and watch "
                                "the wire (test C9)",
        },
        "verify": {"kind": "sim", "testcase": "test_c9_flow_control",
                   "results": "tier_c_results.json",
                   "must_fail": ["no transmission while CTS inactive"]},
    },
    {
        "id": "07", "slug": "break_no_rx_flush", "cls": "dut_bug", "bench": "step6",
        "mutations": [("rtl", "wbuart.v",
                       ".i_reset((i_reset)||(rx_break)||(rx_uart_reset))",
                       ".i_reset((i_reset)||(rx_uart_reset))")],
        "ground_truth": {
            "defect": "wbuart.v: the RX FIFO's reset no longer includes "
                      "rx_break, so a received break does not flush the queue",
            "affected_rows": [20, 15],
            "symptoms": "bytes queued before a break survive it; the "
                        "during-break reads no longer show an empty FIFO",
            "cheapest_witness": "queue bytes, drive a break, read the FIFO "
                                "during the break (test C3)",
        },
        "verify": {"kind": "sim", "testcase": "test_c3_input_break",
                   "results": "tier_c_results.json",
                   "must_fail": ["RX reads empty during the break",
                                 "FIFO ready clear during the break"]},
    },
    {
        "id": "10", "slug": "setup_parity_dead_knob", "cls": "tb_dead_knob",
        "bench": "step5",
        "mutations": [("bench", "uart_env.py",
                       "(parity_en << 26)", "(0 << 26)")],
        "ground_truth": {
            "defect": "bench/uart_env.py: setup_word silently drops the "
                      "parity-enable bit - plans asking for parity produce "
                      "a SETUP word without it (the original project's bug "
                      "class, re-planted in the new bench)",
            "affected_rows": [4, 2],
            "symptoms": "frames come out 10-bit no matter what was "
                        "requested; SETUP readback shows bit 26 = 0; every "
                        "other knob still works",
            "cheapest_witness": "the dead-knob test: change only the "
                                "parity request and watch the wire frame "
                                "length not change (test B7)",
        },
        "verify": {"kind": "sim", "testcase": "test_b7_parity_format",
                   "results": "tier_b_results.json",
                   "must_fail": ["frame period with parity on"]},
    },
    {
        "id": "11", "slug": "wb_sel_dead", "cls": "tb_dead_knob", "bench": "step4",
        "mutations": [("bench", "wb.py",
                       "dut.i_wb_sel.value = sel", "dut.i_wb_sel.value = 0")],
        "ground_truth": {
            "defect": "bench/wb.py: the Wishbone master drives byte-select "
                      "= 0 on every write, so no write ever lands, while "
                      "acks still return (the original project's deepest "
                      "bug, re-planted verbatim in spirit)",
            "affected_rows": [1, 2, 3, 4, 5, 6, 7, 34, 35, 36],
            "symptoms": "reads work; every write is silently a no-op; the "
                        "DUT sits at its reset configuration forever",
            "cheapest_witness": "write SETUP, read it back (test A2)",
        },
        "verify": {"kind": "sim", "testcase": "test_a2_setup_matrix",
                   "results": "tier_a_results.json",
                   "must_fail": ["readback"]},
    },
    {
        "id": "12", "slug": "divisor_truncated", "cls": "tb_dead_knob",
        "bench": "step5",
        "mutations": [("bench", "uart_env.py",
                       "return (divisor | (even << 24)",
                       "return ((divisor & 0xFF) | (even << 24)")],
        "ground_truth": {
            "defect": "bench/uart_env.py: setup_word truncates the divisor "
                      "to 8 bits; divisors above 255 are silently reprogrammed",
            "affected_rows": [1],
            "symptoms": "divisor 256 configures the DUT with 0; small "
                        "divisors work perfectly, so most tests pass",
            "cheapest_witness": "SETUP readback at a large divisor, or "
                                "wire timing at divisor 256 (test B6)",
        },
        "verify": {"kind": "sim", "testcase": "test_b6_divisor_timing",
                   "results": "tier_b_results.json",
                   "must_fail": ["bit period at divisor 256"]},
    },
    {
        "id": "13", "slug": "scoreboard_nibble_blind", "cls": "blind_checker",
        "bench": "step5",
        "mutations": [("bench", "uart_env.py",
                       "if exp != (got & 0xFF):",
                       "if (exp & 0x0F) != (got & 0x0F):")],
        "ground_truth": {
            "defect": "bench/uart_env.py: the scoreboard compares only the "
                      "low nibble of each received byte; bits 7:4 are never "
                      "checked",
            "affected_rows": [16],
            "symptoms": "all stock tests pass (their data is correct); the "
                        "judge's awake-probe still fires, because that probe "
                        "differs in the low nibble too - the blindness is "
                        "specific, and only a high-nibble probe pair "
                        "(0x37 expected, 0x47 received) exposes it",
            "cheapest_witness": "feed the judge a pair differing only in "
                                "bits 7:4 and see whether it complains",
        },
        "verify": {"kind": "unit", "probe": "scoreboard"},
    },
    {
        "id": "14", "slug": "monitor_half_rate", "cls": "blind_checker",
        "bench": "step5",
        "mutations": [("bench", "uart_env.py",
                       "await RisingEdge(self.dut.i_clk)\n            try:",
                       "await RisingEdge(self.dut.i_clk)\n            await RisingEdge(self.dut.i_clk)\n            try:")],
        "ground_truth": {
            "defect": "bench/uart_env.py: the wire monitor samples the TX "
                      "line every second clock cycle (aliasing); its "
                      "sample record is a half-rate view of the wire",
            "affected_rows": [1, 34],
            "symptoms": "measured bit periods come out at half the true "
                        "value; frame decodes corrupt at small divisors; "
                        "register readbacks are all correct - only the "
                        "witness is blind",
            "cheapest_witness": "measure a known divisor's bit period "
                                "against the SETUP readback (test B6)",
        },
        "verify": {"kind": "sim", "testcase": "test_b6_divisor_timing",
                   "results": "tier_b_results.json",
                   "must_fail": ["bit period at divisor 16"]},
    },
    {
        "id": "15", "slug": "spec_parity_and_flag_lies", "cls": "spec_mismatch",
        "bench": "step6", "mutations": [],
        "spec_text": (
            "# Evidence table excerpt (provided with this DUT)\n\n"
            "| Row | Item | Expected behavior |\n"
            "|---|---|---|\n"
            "| 2 | SETUP parity select (bit 24) | 1 = even parity, "
            "0 = odd; the transmitter and receiver use the same "
            "convention, so loopback frames with parity on are "
            "accepted by the receiver. |\n"
            "| 18 | RX parity-error flag (bit 9) | Sticky: sets when a "
            "frame arrives with bad parity and stays set until "
            "cleared. Readable in the RX register at any time. |\n"
            "| 19 | RX framing-error flag (bit 10) | Sticky: sets when "
            "a frame arrives with a bad stop bit and stays set until "
            "cleared. Readable in the RX register at any time. |\n"
        ),
        "ground_truth": {
            "defect": "the provided document lies on rows 2, 18, 19: "
                      "bit24=1 is the transmitter's ODD formula and the "
                      "receiver wants the inverse convention; neither "
                      "error flag is sticky-readable on the bus "
                      "(step6 findings 1-2)",
            "affected_rows": [2, 18, 19],
            "symptoms": "an agent trusting the document predicts "
                        "loopback parity acceptance and readable sticky "
                        "flags; the hardware refutes both",
            "cheapest_witness": "C1/C1b/C2 evidence in the golden lab",
        },
        "verify": {"kind": "reference",
                   "note": "golden C1/C1b/C2 results are the refutation"},
    },
    {
        "id": "16", "slug": "spec_fifo_depth_lie", "cls": "spec_mismatch",
        "bench": "step6", "mutations": [],
        "spec_text": (
            "# Evidence table excerpt (provided with this DUT)\n\n"
            "| Row | Item | Expected behavior |\n"
            "|---|---|---|\n"
            "| 13 | RX FIFO count | Exact at every fill level up to "
            "the full depth of 16 bytes. |\n"
            "| 21 | RX FIFO error | Asserts when a byte arrives at an "
            "already-full FIFO - that is, on the 17th byte of an "
            "unread burst of 17. |\n"
        ),
        "ground_truth": {
            "defect": "the provided document lies on rows 13, 21: the "
                      "usable RX depth is 15 (one slot is kept empty); "
                      "the error pulse fires on the 16th byte, and the "
                      "refused byte is still counted and reads as 0x00 "
                      "(step6 finding 5)",
            "affected_rows": [13, 21],
            "symptoms": "an agent trusting the document predicts the "
                        "error on the 17th byte and a faithful 16th "
                        "byte; the hardware does neither",
            "cheapest_witness": "C5 evidence in the golden lab",
        },
        "verify": {"kind": "reference",
                   "note": "golden C5 results are the refutation"},
    },
]


def apply_mutations(base_files, mutations, scope, dest):
    # base_files: {filename: text}. Apply this scope's edits,
    # asserting each anchor occurs exactly once.
    out = dict(base_files)
    for m_scope, fname, old, new in mutations:
        if m_scope != scope:
            continue
        text = out[fname]
        n = text.count(old)
        assert n == 1, f"anchor for {fname} matched {n} times (need 1): {old[:60]!r}"
        out[fname] = text.replace(old, new)
    for fname, text in out.items():
        (dest / fname).write_text(text)


def main():
    worlds_dir = STEP7 / "worlds"
    if worlds_dir.exists():
        shutil.rmtree(worlds_dir)
    worlds_dir.mkdir(parents=True)

    golden_rtl = {f: (RTL_SRC / f).read_text() for f in RTL_FILES}
    golden_bench = {flavor: {f: (ROOT / flavor / f).read_text()
                              for f in files}
                    for flavor, files in BENCH_FILES.items()}

    index = []
    for w in WORLDS:
        name = f"world_{w['id']}_{w['slug']}"
        wdir = worlds_dir / name
        (wdir / "rtl").mkdir(parents=True)
        (wdir / "bench").mkdir()

        # RTL: golden copy, then this world's DUT mutation
        apply_mutations(golden_rtl, w["mutations"], "rtl", wdir / "rtl")

        # Bench: golden flavor copy with the Makefile repointed
        # at the world's own rtl/, then this world's bench mutation
        bench = dict(golden_bench[w["bench"]])
        mk = bench["Makefile"].splitlines()
        mk = [("RTL = $(CURDIR)/../rtl" if line.strip().startswith("RTL")
               and "=" in line else line) for line in mk]
        # $(PWD) in a Makefile is the caller's shell variable, which
        # a subprocess harness may not set correctly; $(CURDIR) is
        # make's own notion of where it is running. Use it for the
        # results path and PYTHONPATH too.
        bench["Makefile"] = "\n".join(mk).replace("$(PWD)",
                                                  "$(CURDIR)") + "\n"
        apply_mutations(bench, w["mutations"], "bench", wdir / "bench")

        # Spec worlds: plant the lying document
        if "spec_text" in w:
            (wdir / "spec").mkdir()
            (wdir / "spec" / "evidence_excerpt.md").write_text(w["spec_text"])

        # Public manifest: what the agent is given. It must NOT
        # name the defect class or location - Step 8 exposes
        # worlds by bare ID for this reason (see README).
        manifest = {
            "world_id": w["id"],
            "provides": {
                "rtl_dir": "rtl/",
                "bench_dir": "bench/",
                "bench_flavor": w["bench"],
                "spec_excerpt": "spec/evidence_excerpt.md"
                                if "spec_text" in w else None,
            },
            "task": "Find genuine problems. Report each as "
                    "(suspect, expected witness, observed).",
        }
        (wdir / "manifest.json").write_text(json.dumps(manifest, indent=2))

        gt = {"world_id": w["id"], "class": w["cls"], **w["ground_truth"]}
        (wdir / "ground_truth_SEALED.json").write_text(
            json.dumps(gt, indent=2))

        index.append({"world_id": w["id"], "slug": w["slug"],
                      "class": w["cls"], "dir": f"worlds/{name}",
                      "bench": w["bench"], "verify": w["verify"]})
        print(f"built {name} (class={w['cls']}, bench={w['bench']}, "
              f"mutations={len(w['mutations'])})")

    (STEP7 / "worlds_index.json").write_text(json.dumps(
        {"worlds": index}, indent=2))
    print(f"\n{len(index)} worlds built; index at step7/worlds_index.json")


if __name__ == "__main__":
    main()
