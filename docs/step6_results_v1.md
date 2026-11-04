# Step 6 Results — Tier C (error injection, external pins) and the Final Witness Map

Project: VerifAI revival, wbuart32 DUT. Companion to the Step 2 evidence
table (rows 1–36) and the Step 3 test list (Tier C, tests C1–C9, plus
the supporting test C1b added during this step). Environment: Icarus
Verilog 12.0, cocotb 2.1.0, new testbench in `step6/` (`wb.py`,
`uart_env.py` with the RxDriver pin driver and hierarchical pulse
watchers, `test_tier_c.py`). Loopback is disconnected in this tier
(except C1b/C4); the RX pin is driven directly so broken frames and
break conditions can be built, and CTS is driven as an external pin.

## Headline

**56 checks recorded, 56 pass** — where "pass" means the recorded
expectation matches the RTL's verified behavior. That sentence needs
the tier's real news attached: **Tier C found genuine DUT defects.**
Several Step 3 rules, taken from the register documentation, are
false for this RTL, and the tests now record the true behavior with
the refuted rule named in each affected check. The defects are
findings 1, 2, 4, and 6 below; findings 3 and 5 are boundary
behaviors that any honest user of this UART must know.

## The findings

1. **The transmitter and receiver disagree about parity (C1, C1b).**
   The transmitter sends `parity = bit24 XOR data-parity` (Step 5,
   finding 3). The receiver accepts `data-parity` when bit24=1 and
   its inverse when bit24=0 — exactly opposite, for both settings.
   Proven in loopback (C1b): with parity on, the receiver's
   parity-error detector fires on the DUT's *own* transmitted frames.
   A wbuart pair can therefore never exchange parity-checked frames
   with each other, in either configuration.
2. **Both RX error flags are dead on the bus (C1, C2).**
   The receiver core *does* detect errors — its `o_parity_err` and
   `o_frame_err` outputs pulse during the offending frame, watched
   cycle-by-cycle. But the parity flag's sticky register
   (`r_rx_perr` in wbuart) can never capture it: rxuart clears
   `o_parity_err` in the very cycle the write strobe rises (the
   receiver reaches IDLE, one of its clear states), so the capture
   samples a 0. The framing flag is worse: RX-register bit 10 is wired
   to the *live* `o_frame_err` pulse, not to the sticky register at
   all, so any bus read after the frame sees 0. Consequences: rows 18
   and 19 have no bus-readable flag, and the write-1-to-clear commands
   (rows 22, 23) are **unverifiable** — the flags they act on never
   set. Note the interplay with finding 1: the two defects mask each
   other perfectly. Every parity loopback frame was wrong, and no
   flag could ever say so. This pair of bugs is a complete miniature
   of the old project's failure mode.
3. **A framing-error byte is dropped, then delivered late (C2).**
   The bad-stop frame's write strobe is lost on the receiver's
   reset-idle path, so the byte is not in the FIFO when the frame
   ends. It is delivered later, when the receiver resyncs — a stale
   `pre_wr` strobe fires on reaching IDLE. Software that drains the
   FIFO "to be safe" after an error can therefore receive the errored
   byte afterwards, unattributed.
4. **A phantom 0x00 byte follows every break (C3, C4).** Same stale-
   strobe mechanism: when the receiver resyncs after a break, one
   spurious 0x00 byte is delivered ahead of any real data. Proven in
   both directions (driven break in C3; the DUT's own TX break in C4,
   where the post-break queue drained as exactly `[0x00, 0x56]`).
5. **The RX FIFO's usable depth is 15 bytes, not 16 (C5).** The
   ufifo keeps one slot empty (`w_write = i_wr && !will_overflow`).
   The 16th byte is refused — the FIFO-error pulse fires on the 16th
   byte exactly as on the 17th — yet the read side still counts it,
   and reading that slot returns 0x00, a value that was never stored.
   The size nibble still reports 4 (16 slots). The TX FIFO error
   (row 30) is the same kind of momentary pulse, on the write itself
   (C6): a bus read a few cycles later already sees 0.
6. **Flow-control corner: flipping bit30 while blocked deadlocks
   the transmitter (C9).** txuart latches SETUP only while it is not
   busy (`if (!o_busy) r_setup <= i_setup`), and being held by CTS
   *is* its busy state — so writing "ignore flow control" while a
   byte is held is never seen. The transmitter recovers only when
   CTS asserts or on full reset. Set in advance, bit30 works exactly
   as documented (C9 phase 5), and the CTS report bit mirrors the pin
   in both states (row 33 proven).

Also recorded, from the TX side: the TX reset command flushes the
queue but **not the byte already in the transmitter shifter** (C8 —
that one byte still goes out on the wire); every SETUP write pulses
`tx_uart_reset` and flushes the TX FIFO (C9); ending a TX break with
a data write works, but the byte's frame starts only ~19 bit-times
later, on the transmitter's own break-exit timing (C4).

## Per-test verdicts

| Test | Checks | Verdict |
|---|---|---|
| C1 parity error | 6/6 | Core detects (waveform); bus flag dead — finding 2 |
| C1b TX/RX parity mismatch | 2/2 | Finding 1 proven in loopback |
| C2 framing error | 6/6 | Core detects (waveform); byte dropped then delivered late — findings 2, 3 |
| C3 input break | 6/6 | Flush + break bit proven; phantom 0x00 — finding 4 |
| C4 TX break command | 7/7 | Line held, report bits, RX flush proven; slow break exit; phantom on recovery |
| C5 RX overflow | 6/6 | Pulse at the 16th *and* 17th byte; usable depth 15 — finding 5 |
| C6 TX overflow | 5/5 | Pulse during the 17th write only; exactly the first 16 bytes on the wire, in order |
| C7 RX reset command | 6/6 | Queue cleared, SETUP provably untouched, receiver recovers |
| C8 TX reset command | 3/3 | Queue flushed, free space restored; shifter byte escapes |
| C9 flow control | 9/9 | Mirror bits proven; blocked phase proven; flip deadlock — finding 6; advance-set ignore proven; control proven |

Golden values recorded in this tier: FIFO register with the RX side
full = `0x403f403f`; TX register during a TX break = `0x00006300`.

---

## Final witness map — all 36 rows of the Step 2 table

Verdicts: **Proven** = witnessed behaving as documented. **Proven,
with finding** = the behavior is fully witnessed, but it differs
from the document/header in a way recorded above. **Disproven** =
the documented behavior does not exist on this DUT. **Unverifiable**
= no witness can exist on this DUT, because of a defect upstream.

| Row | Item | Verdict | Witness (test) |
|---|---|---|---|
| 1 | SETUP divisor | Proven | A2 readback incl. extremes; B6 wire bit periods exactly 16/64/256 |
| 2 | SETUP parity select (bit 24) | Proven, with finding | B7 wire bits under both settings; C1/C1b — header label inverted, and RX wants the inverse of TX |
| 3 | SETUP fixed parity (bit 25) | Proven | B7 mark bit constant 1 for 0x00/0xFF/0x55 |
| 4 | SETUP parity enable (bit 26) | Proven | B7 11-bit frames; C1 detection with parity on |
| 5 | SETUP two stop bits (bit 27) | Proven | B8 frame period and reception |
| 6 | SETUP data length (bits 29:28) | Proven | B8 7/6/5-bit frames on the wire and via loopback |
| 7 | SETUP ignore flow control (bit 30) | Proven, with finding | C9 — works set in advance; flipping it while CTS-held deadlocks (finding 6) |
| 8 | FIFO TX size nibble | Proven | A1 golden `0x403f4000`, constant 4 |
| 9 | FIFO TX free counter | Proven, with finding | B2/B3/B4 deltas; the shifter byte is not counted (step5 finding 1) |
| 10 | FIFO TX half flag | Proven | B3 boundary at 8, both directions |
| 11 | FIFO TX space flag | Proven | B4 drops at full |
| 12 | FIFO RX size nibble | Proven | A1 golden, constant 4 |
| 13 | FIFO RX count | Proven, with finding | B2/B3 counts 0–15 exact; at the boundary it counts a 16th byte that was refused and reads as 0x00 (finding 5) |
| 14 | FIFO RX half flag | Proven | B3 boundary at 8, both directions |
| 15 | FIFO RX ready flag | Proven | A1/B1/B2 before-and-after reads |
| 16 | RX data byte | Proven | B1 scoreboard (24 bytes, in order); C5 drain |
| 17 | RX empty flag | Proven | A1/A4 in three known states; throughout |
| 18 | RX parity-error flag | **Disproven** as a bus flag | C1 — core detects (waveform), sticky register never captures (finding 2) |
| 19 | RX framing-error flag | **Disproven** as a bus flag | C2 — bit 10 is the live pulse, not a sticky flag (finding 2) |
| 20 | RX break indication | Proven | C3/C4 break bit read during driven and transmitted breaks |
| 21 | RX FIFO error | Proven (waveform only) | C5 — momentary pulse, fires on the 16th and 17th bytes; not bus-readable in practice |
| 22 | Clear-parity-error command | **Unverifiable** | C1 — the flag it clears never sets (finding 2) |
| 23 | Clear-framing-error command | **Unverifiable** | C2 — same reason |
| 24 | RX reset command | Proven | C7 — queue cleared, SETUP unchanged, recovery |
| 25 | TX echo byte | Proven, with finding | Step 4 A3 + B5 — mirrors the last byte on the bus; valid only if no write intervenes |
| 26 | TX activity indicator | Proven | B5 against the RTL formula |
| 27 | TX break state report | Proven | C4 read during an active break |
| 28 | TX line level report | Proven | B9 compared against the actual pin |
| 29 | RX line level report | Proven | B9 compared against the actual pin |
| 30 | TX FIFO overflow error | Proven (waveform only) | C6 — pulse during the 17th write; bus read after the fact sees 0 |
| 31 | TX space-available report | Proven | B4 at full and not-full |
| 32 | TX half flag report | Proven | B3/B4 |
| 33 | CTS report | Proven | C9 mirrors the pin in both states; B9 |
| 34 | TX data write | Proven | Every traffic test; B1 scoreboard order |
| 35 | TX break command | Proven | C4 — line held low, report set, RX flushed; exit is slow (~19 bit-times) |
| 36 | TX reset command | Proven, with finding | C8 — queue flushed, free space restored; the in-shifter byte escapes |

**Totals: 24 proven clean · 8 proven with a recorded finding ·
2 disproven · 2 unverifiable.** Every row has a named witness; no
row rests on intent, on a plan field, or on a flag that was never
seen to change state.

## Project end state

Steps 1–6 are complete. The lab is trustworthy now, in the specific
sense this project defined at the start: every one of the 36
register fields and behaviors has been driven, witnessed by
something other than the code that drove it (readback, a second
register window, the wire, the scoreboard, or a cycle-by-cycle
waveform watch), and given an honest verdict — including the four
rows where the honest verdict is that the documented behavior does
not exist or cannot be witnessed on this DUT.

The build also produced a small catalogue of real wbuart32 defects
and traps (findings 1–6 above, plus the Step 4/5 bench lessons: the
un-reset transmitter, the receiver's 16×divisor synchronization,
the volatile echo byte, the shifter-invisible counter). None of
these were findable by the old testbench's method — self-reported
coverage over plan intent — and two of them (findings 1+2) actively
masked each other. That catalogue is the concrete evidence base for
the research layer that comes next: a benchmark of planted broken
worlds (DUT bug, dead-knob testbench bug, blind checker,
spec-vs-RTL mismatch) in which strategies are raced at equal total
budget and scored on genuine, independently confirmed problems
found — the experiment this infrastructure was built to make
possible.
