# Step 5 Results — Tier B (traffic, wire monitor, scoreboard)

Project: VerifAI revival, wbuart32 DUT. Companion to the Step 2 evidence
table (rows 1–36) and the Step 3 test list (Tier B, tests B1–B9).
Environment: Icarus Verilog 12.0, cocotb 2.1.0, new testbench in
`step5/` (`wb.py`, `uart_env.py`, `test_tier_b.py`). Nothing of the old
project was used or modified.

## Headline

**123 checks recorded, 121 pass.** The 2 non-passing checks are Step 3
rules *as written* that the RTL refutes; in both cases the test also
records the RTL-derived expectation, which passes. No DUT data-path
defect was found in Tier B: bytes, counters, flags, timing and frame
formats all behave as the RTL says. One documentation defect was found
(finding 3), and it matters again in Step 6.

## Testbench lessons (each cost a debugging round; all verified by probes)

1. **Strobe discipline.** The DUT registers its write strobe from
   `i_wb_stb`; holding stb high until ack pushes each TX byte twice.
   The master now drives exactly one sampling edge per write (and per
   RX read = exactly one pop).
2. **Read lag.** `o_wb_data` is a registered mux: capturing too early
   returns the *previous* transaction's register. Reads now strobe one
   edge, wait two, then capture. Verified against known register states
   and back-to-back reads of different registers.
3. **Receiver synchronization.** The receiver holds itself in
   reset-idle until the line has been continuously idle-high for
   divisor × 16 cycles (rxuart.v `break_condition`). Required after
   reset and after every SETUP write, or the receiver sleeps through
   the first frame.
4. **The transmitter has no reset** (`wbuart.v` ties the txuart reset
   input to `1'b0`). A test ending mid-frame leaves the transmitter
   frozen; the next test's clock resumes the stale frame and poisons
   early observations. The environment now waits for the transmitter
   to go idle between tests. A genuine DUT property: benches must
   drain or wait out the transmitter.
5. One bug was the bench's own: B1's scoreboard self-test (the
   checker-awake probe) consumed a real queued byte and shifted every
   later comparison by one. Fixed by using a separate scoreboard for
   the probe — a small in-vivo proof of why actor, scorer, and checker
   must not be the same code.

## Per-test verdicts

| Test | Checks | Verdict |
|---|---|---|
| B1 data integrity + scoreboard awake-probe | 23/23 | 24 bytes loop back in order; the judge provably complains when fed a wrong expectation |
| B2 FIFO counters in motion | 11/12 | Counters track by deltas; see finding 1 |
| B3 half-flag boundaries | 41/41 | Half flags set/clear at exactly 8 in both directions; the FIFO-register and TX/RX-register windows always agree |
| B4 full TX FIFO | 9/9 | At 16 queued: space flag 0, free field 0, no error |
| B5 TX echo / activity | 8/9 | Activity follows the RTL formula; see finding 2 |
| B6 divisor timing | 3/3 | Bit periods measured on the wire: exactly 16, 64, 256 cycles for divisors 16, 64, 256 |
| B7 frame format with parity | 11/11 | 11-bit frames, frame period exactly 176 cycles at divisor 16; fixed (mark) parity constant 1; see finding 3 |
| B8 stop bits + data lengths | 9/9 | Two stop bits measured; 7/6/5-bit frames carry the truncated values on the wire and through loopback |
| B9 pin levels | 6/6 | TX-register line-level bits match the actual pins at every sampled moment |

## Findings

1. **The free counter does not count the byte in the transmitter
   shifter (B2).** After queueing 3 bytes at a slow divisor, free space
   drops by 2, not 3: the first byte moves straight into the shifter,
   which the FIFO counter does not count. Step 3's rule as written
   fails (expected 12, observed 13); the shifter-corrected expectation
   passes. Rule for all later work: judge counters by the RTL's
   counting domain, not by the number of writes.
2. **The TX echo byte does not clear after drain (B5).** Step 3
   expected 0 after the queue drained; observed the last transmitted
   byte (0xa5). This is the Step 4 echo-volatility finding from the
   other side: the echo mirrors the last byte that crossed the bus
   (RTL latches `i_wb_data[7:0]` every clock), so it can only ever be
   judged against "last bus write," never against a fixed value.
3. **The SETUP bit-24 label is inverted in the RTL's own header
   (B7).** The header comment says bit24=1 selects even parity. The
   transmitter's arithmetic is `parity = bit24 XOR (XOR of data bits)`
   (txuart.v `calc_parity`, seeded by the wire literally named
   `parity_odd`), which by the standard definitions makes bit24=0 the
   *even* selection and bit24=1 the *odd* one. Measured on the wire
   for 0x01 and 0x03 under both settings. The implementation is
   self-consistent within the transmitter; the documentation is the
   guilty document. (Step 6 shows the receiver disagrees with the
   transmitter — see step6_results, findings 1–2.)

## A note on B7's last checks

B7 closed with "a good-parity frame is received and the RX
parity-error bit stays 0." Step 6 proved that the parity-error bit
**cannot** be set on the bus at all (step6_results, finding 2), so
that check was vacuous — it passed no matter what the receiver
thought of the frame. B7's wire-format evidence stands; its
parity-acceptance conclusion is superseded by Step 6 tests C1/C1b.
This is recorded here rather than quietly left in place, because it
is exactly the failure mode this project exists to catch: a check
that passes because the witness is dead, not because the behavior
is right.
