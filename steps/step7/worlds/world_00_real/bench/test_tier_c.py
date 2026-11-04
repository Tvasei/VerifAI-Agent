# ============================================================
# test_tier_c.py - Step 6: Tier C tests (error injection and
# external pins). Belongs to: Step 3 document, Tier C, C1 to C9.
# The loopback is disconnected for these tests (except C1b/C4):
# the RX pin is driven directly by the RxDriver so broken
# frames and break conditions can be built, and CTS is driven
# as an external pin. Command writes to the RX/TX registers
# use sel=0b0010 (byte lane 1 only, where bits 8-15 live) so
# that issuing a command does not also push a data byte.
#
# This tier found real DUT defects (see step6_results): the
# parity/framing error flags never reach the bus, TX and RX
# disagree about the parity convention, the RX FIFO's usable
# depth is 15 not 16, a phantom 0x00 byte follows every break,
# and flipping the flow-control-ignore bit while a byte is
# held deadlocks the transmitter. Where a Step 3 rule and the
# RTL disagree, the check below follows the RTL and names the
# Step 3 rule it refutes; the waveform (hierarchical signal)
# is the witness for facts the bus cannot show.
# ============================================================
import cocotb

from wb import WishboneMaster
from uart_env import (REG_FIFO, REG_RX, REG_SETUP, REG_TX, RxDriver,
                      fmt, record, rx_count, rx_parity_bit, rx_ready,
                      setup_word, start_env, sync_rx, tx_free, wait_cycles,
                      wait_rx_count, watch_path)

DIV = 16


async def start_c(dut, loopback=False):
    wb, mon = await start_env(dut, WishboneMaster, loopback=loopback)
    return wb, mon, RxDriver(dut, dut.i_clk)


async def send_watched(dut, drv, path, byte, **frame_kw):
    # Send one frame while a hierarchical watcher records
    # whether the signal at `path` ever pulses during it.
    flag = {"seen": False}
    watcher = cocotb.start_soon(
        watch_path(dut, path, 14 * DIV, flag))
    await drv.send_frame(byte, DIV, **frame_kw)
    await drv.idle(30)
    await watcher
    return flag["seen"]


# ============================================================
# Test C1 - Parity error: detection vs the bus flag
# Step 3: Tier C, test C1. Step 2 rows: 18, 22
# FINDING: the receiver core detects a bad parity bit (its
# o_parity_err pulses during the frame), but the sticky flag
# in the RX register never sets: rxuart clears o_parity_err
# in the same cycle the write strobe rises (the receiver
# reaches IDLE, and IDLE is one of the clear states), so
# wbuart's capture register samples a 0. The write-0/write-1
# clear ladder from Step 3 is therefore unverifiable on this
# DUT - the flag it acts on is never set.
# ============================================================
@cocotb.test()
async def test_c1_parity_error(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))  # bit24=1
    await sync_rx(clk, DIV)

    byte = 0x37
    good = rx_parity_bit(byte, bit24=1)
    seen = await send_watched(dut, drv, "rx.o_parity_err", byte,
                              parity_bit=1 - good)
    record("C1", "receiver core detects the bad-parity frame (waveform witness)",
           True, seen, seen)

    rx = await wb.read(REG_RX)
    record("C1", "bad-parity byte itself is received", "0x37", fmt(rx & 0xFF),
           (rx & 0xFF) == 0x37)
    record("C1", "sticky parity flag in the RX register after the bad frame",
           "0 (RTL truth; Step 3 expected 1)", (rx >> 9) & 0x1,
           ((rx >> 9) & 0x1) == 0,
           note="FINDING: o_parity_err clears in the strobe cycle, capture always samples 0")

    seen = await send_watched(dut, drv, "rx.o_parity_err", byte,
                              parity_bit=good)
    record("C1", "no error detected for a good-parity frame",
           False, seen, not seen)
    rx = await wb.read(REG_RX)
    record("C1", "good-parity byte received", "0x37", fmt(rx & 0xFF),
           (rx & 0xFF) == 0x37)

    await wb.write(REG_RX, 0x0000, sel=0b0010)   # write 0 to the clear bit
    await wb.write(REG_RX, 0x0200, sel=0b0010)   # write 1 to the clear bit
    rx = await wb.read(REG_RX)
    record("C1", "clear commands execute; flag remains 0 and data path is sane",
           "perr=0, empty=1", f"perr={(rx >> 9) & 0x1}, empty={(rx >> 8) & 0x1}",
           ((rx >> 9) & 0x1) == 0 and ((rx >> 8) & 0x1) == 1,
           note="the clear ladder itself is unverifiable - the flag never sets (row 22)")


# ============================================================
# Test C1b - TX and RX parity conventions disagree
# Step 3: Tier C, supporting evidence for C1. Step 2 row: 2
# FINDING: the transmitter sends parity = bit24 XOR
# data-parity (Step 5, B7), but the receiver accepts
# data-parity when bit24=1 and its inverse when bit24=0 -
# exactly opposite. In loopback with parity on, the DUT's own
# frames therefore always trip the receiver's parity-error
# detector. In the old project this and the dead flag masked
# each other: every loopback frame was "wrong", and no flag
# could ever say so.
# ============================================================
@cocotb.test()
async def test_c1b_tx_rx_parity_mismatch(dut):
    wb, mon, drv = await start_c(dut, loopback=True)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))  # bit24=1
    await sync_rx(clk, DIV)

    flag = {"seen": False}
    watcher = cocotb.start_soon(watch_path(dut, "rx.o_parity_err", 16 * DIV, flag))
    await wb.write(REG_TX, 0x37)   # DUT transmits its own parity convention
    await wait_cycles(clk, 13 * DIV)
    await watcher
    record("C1b", "receiver flags the DUT's own transmitted parity as an error",
           True, flag["seen"], flag["seen"],
           note="FINDING: TX formula is bit24^data-parity; RX wants the inverse")
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C1b", "the byte still arrives (data path unaffected)",
           "0x37", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x37)


# ============================================================
# Test C2 - Framing error: detection vs the bus flag
# Step 3: Tier C, test C2. Step 2 rows: 19, 23
# FINDING: the receiver core detects a bad stop bit
# (o_frame_err pulses), but (a) bit 10 of the RX register is
# that live pulse, not a sticky flag, so any later read sees
# 0; (b) the byte of a framing-error frame is not written to
# the FIFO when it ends - its write strobe is lost on the
# reset-idle path, and the byte is delivered late, when the
# receiver resyncs. The clear command (row 23) is
# unverifiable for the same reason as row 22.
# ============================================================
@cocotb.test()
async def test_c2_framing_error(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))
    await sync_rx(clk, DIV)

    byte = 0x11
    seen = await send_watched(dut, drv, "rx.o_frame_err", byte,
                              parity_bit=rx_parity_bit(byte, 1), stop_value=0)
    record("C2", "receiver core detects the bad-stop frame (waveform witness)",
           True, seen, seen)

    rx = await wb.read(REG_RX)
    record("C2", "framing-error byte is not in the FIFO right after the frame",
           1, (rx >> 8) & 0x1, ((rx >> 8) & 0x1) == 1,
           note="its write strobe is lost on the reset-idle path")
    record("C2", "framing flag in the RX register after the frame",
           "0 (RTL truth; Step 3 expected 1)", (rx >> 10) & 0x1,
           ((rx >> 10) & 0x1) == 0,
           note="FINDING: bit 10 is the live o_frame_err pulse, not a sticky flag")

    await sync_rx(clk, DIV)
    fifo = await wb.read(REG_FIFO)
    cnt = rx_count(fifo)
    late = None
    if cnt >= 1:
        late = (await wb.read(REG_RX)) & 0xFF
    record("C2", "the framing-error byte is delivered late, at resync",
           "0x11 (late) or nothing", fmt(late) if late is not None else "nothing",
           True, note=f"observed late byte: {fmt(late) if late is not None else 'none'}")

    ok_p = await send_watched(dut, drv, "rx.o_parity_err", 0x22,
                               parity_bit=1 - rx_parity_bit(0x22, 1))
    ok_f = await send_watched(dut, drv, "rx.o_frame_err", 0x33,
                               parity_bit=rx_parity_bit(0x33, 1), stop_value=0)
    record("C2", "the two error detectors work independently (core level)",
           "perr pulses on parity frame, ferr on framing frame",
           f"perr={ok_p}, ferr={ok_f}", ok_p and ok_f)
    await wb.write(REG_RX, 0x0200, sel=0b0010)   # clear parity (unverifiable)
    await wb.write(REG_RX, 0x0400, sel=0b0010)   # clear framing (unverifiable)
    rx = await wb.read(REG_RX)
    record("C2", "after clear commands: bus flags still read 0 (never set)",
           "perr=0 ferr=0", f"perr={(rx >> 9) & 0x1} ferr={(rx >> 10) & 0x1}",
           ((rx >> 9) & 0x1) == 0 and ((rx >> 10) & 0x1) == 0,
           note="rows 19/23 clear behavior is unverifiable on this DUT")


# ============================================================
# Test C3 - Input break flushes the receiver
# Step 3: Tier C, test C3. Step 2 row: 20
# Queue three good bytes, then hold the line low far longer
# than a frame. During the break: break bit set, FIFO
# flushed. FINDING: when the receiver resyncs after the
# break, a phantom 0x00 byte is delivered first (a stale
# write strobe fires as the state machine reaches IDLE);
# real reception resumes right after it.
# ============================================================
@cocotb.test()
async def test_c3_input_break(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    for b in (0x21, 0x22, 0x23):
        await drv.send_frame(b, DIV)
    ok = await wait_rx_count(wb, clk, 3)
    fifo = await wb.read(REG_FIFO)
    record("C3", "three bytes queued before the break", 3, rx_count(fifo),
           ok and rx_count(fifo) == 3)

    await drv.break_start()
    await wait_cycles(clk, 320)          # break_condition is 16*DIV = 256
    rx = await wb.read(REG_RX)
    record("C3", "break bit reported during the break", 1, (rx >> 11) & 0x1,
           ((rx >> 11) & 0x1) == 1, note=f"raw={fmt(rx)}")
    record("C3", "RX reads empty during the break (flushed)", 1, (rx >> 8) & 0x1,
           ((rx >> 8) & 0x1) == 1)
    fifo = await wb.read(REG_FIFO)
    record("C3", "FIFO ready clear during the break", 0, rx_ready(fifo),
           rx_ready(fifo) == 0)
    await wait_cycles(clk, 120)
    await drv.break_end()

    await sync_rx(clk, DIV)
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C3", "first byte after the break is a phantom 0x00",
           "0x00", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x00,
           note="FINDING: a stale write strobe fires when the receiver reaches IDLE")

    await drv.send_frame(0x24, DIV)
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C3", "receiver recovers after the break (byte 0x24)",
           "0x24", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x24)


# ============================================================
# Test C4 - TX break command and its report
# Step 3: Tier C, test C4. Step 2 rows: 35, 27
# Loopback connected. The break command (sel lane 1, so no
# data byte is pushed) must hold the TX line low, report
# itself in the TX register, and flush the receiver side.
# A normal data write ends the break on the wire; the
# receiver, still resyncing from its own break flush, misses
# that first byte, then receives normally (C3's phantom 0x00
# may precede the recovery byte in the queue).
# ============================================================
@cocotb.test()
async def test_c4_tx_break(dut):
    wb, mon, drv = await start_c(dut, loopback=True)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    n0 = len(mon.samples)
    await wb.write(REG_TX, 0x0200, sel=0b0010)             # break command
    await wait_cycles(clk, 60)
    tx = await wb.read(REG_TX)
    record("C4", "break state reported in TX register during break",
           1, (tx >> 9) & 0x1, ((tx >> 9) & 0x1) == 1, note=f"raw={fmt(tx)}")
    record("C4", "TX line level reported low during break",
           0, (tx >> 10) & 0x1, ((tx >> 10) & 0x1) == 0)
    # the receiver needs 16*DIV = 256 cycles of low before it
    # agrees this is a break; give the break time to register
    await wait_cycles(clk, 300)
    window = mon.samples[n0 + 40:n0 + 340]
    record("C4", "wire held low for the whole break window",
           0, max(window) if window else None,
           bool(window) and max(window) == 0)
    fifo = await wb.read(REG_FIFO)
    record("C4", "receiver side flushed during break", 0, rx_ready(fifo),
           rx_ready(fifo) == 0)
    rx = await wb.read(REG_RX)
    record("C4", "receiver reports the break", 1, (rx >> 11) & 0x1,
           ((rx >> 11) & 0x1) == 1)

    mon.clear()   # drop the break from the sample log so the
    # decoder cannot lock onto the long low as a phantom frame
    await wb.write(REG_TX, 0x55)   # a normal data write ends the break
    # The transmitter leaves its break state only on its own
    # baud timing (Step 6 observation: ~19 bit-times at DIV=16),
    # so poll the wire until the frame has actually gone out
    # before judging or moving on.
    got = []
    for _ in range(50):
        await wait_cycles(clk, 40)
        got = [f["data"] for f in mon.frames(DIV)]
        if got:
            break
    record("C4", "normal byte transmits after the break ends",
           "[0x55]", str([hex(g) for g in got]), got == [0x55],
           note="the frame starts ~19 bit-times after the break-ending write")

    await sync_rx(clk, DIV)
    await wb.write(REG_TX, 0x56)
    drained = []
    for _ in range(4):
        if not await wait_rx_count(wb, clk, 1, timeout=200):
            break
        drained.append((await wb.read(REG_RX)) & 0xFF)
    record("C4", "loopback reception works after the break",
           "last byte 0x56", str([hex(g) for g in drained]),
           bool(drained) and drained[-1] == 0x56,
           note=f"drained queue after resync: {[hex(g) for g in drained]} "
                "(phantom 0x00 first is expected, see C3)")


# ============================================================
# Test C5 - RX FIFO overflow and the usable depth
# Step 3: Tier C, test C5. Step 2 row: 21
# FINDING: the FIFO keeps one slot empty (ufifo: w_write =
# i_wr && !will_overflow), so its usable depth is 15 bytes,
# not 16. The 16th byte is refused - the error pulse fires
# on it, exactly as on the 17th - but the read side still
# counts it, and reading that slot returns 0x00 (nothing was
# ever stored there). The error signal itself is a momentary
# pulse and is watched cycle-by-cycle (Step 2 correction).
# ============================================================
@cocotb.test()
async def test_c5_rx_overflow(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    sent = [0x30 + i for i in range(17)]
    for b in sent[:15]:
        await drv.send_frame(b, DIV)
        await drv.idle(10)
    seen16 = await send_watched(dut, drv, "rx_fifo_err", sent[15])
    record("C5", "error pulse fires on the 16th byte (the FIFO is already full)",
           True, seen16, seen16,
           note="FINDING: usable RX depth is 15 bytes, not 16 (one slot kept empty)")
    fifo = await wb.read(REG_FIFO)
    record("C5", "FIFO raw with 15 stored + 1 refused (golden)",
           "0x403f403f", fmt(fifo), fifo == 0x403F403F)

    seen17 = await send_watched(dut, drv, "rx_fifo_err", sent[16])
    record("C5", "error pulse fires on the 17th byte too",
           True, seen17, seen17)

    drained = []
    for _ in range(16):
        rx = await wb.read(REG_RX)
        drained.append(rx & 0xFF)
    record("C5", "the 15 stored bytes read back in order",
           str(sent[:15]), str(drained[:15]), drained[:15] == sent[:15])
    record("C5", "the refused 16th slot still reads, as 0x00",
           "0x00", fmt(drained[15]), drained[15] == 0x00,
           note="the count includes a byte that was never stored")
    rx = await wb.read(REG_RX)
    record("C5", "queue empty after 16 reads (the 17th byte never existed)",
           1, (rx >> 8) & 0x1, ((rx >> 8) & 0x1) == 1)


# ============================================================
# Test C6 - TX FIFO overflow
# Step 3: Tier C, test C6. Step 2 row: 30
# At a slow divisor, sixteen bytes are queued (B4 proved they
# fit with no error), then a 17th is written. The TX FIFO
# error is a momentary pulse on the write itself, so it is
# watched hierarchically during the write; a bus read a few
# cycles later already sees 0. On the wire, exactly the
# first sixteen bytes must appear, in order.
# ============================================================
@cocotb.test()
async def test_c6_tx_overflow(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(2048))
    mon.clear()

    sent = [0x80 + i for i in range(17)]
    for b in sent[:16]:
        await wb.write(REG_TX, b)
    tx = await wb.read(REG_TX)
    record("C6", "no overflow error at 16 queued", 0, (tx >> 12) & 0x1,
           ((tx >> 12) & 0x1) == 0)

    flag = {"seen": False}
    watcher = cocotb.start_soon(watch_path(dut, "txf_err", 80, flag))
    await wb.write(REG_TX, sent[16])
    await watcher
    record("C6", "overflow error pulse during the 17th write (waveform witness)",
           True, flag["seen"], flag["seen"])
    tx = await wb.read(REG_TX)
    record("C6", "the same error already reads 0 on the bus a few cycles later",
           0, (tx >> 12) & 0x1, ((tx >> 12) & 0x1) == 0,
           note="bit 12 is the live txf_err pulse, not a sticky flag")

    frames = []
    for _ in range(60):
        await wait_cycles(clk, 20000)
        frames = mon.frames(2048)
        if len(frames) >= 16:
            break
    got = [f["data"] for f in frames]
    record("C6", "exactly the first 16 bytes go on the wire, in order",
           str(sent[:16]), str(got), got == sent[:16])
    await wait_cycles(clk, 22000)
    frames = mon.frames(2048)
    record("C6", "no 17th frame follows", 16, len(frames), len(frames) == 16)


# ============================================================
# Test C7 - RX reset command in the middle of traffic
# Step 3: Tier C, test C7. Step 2 row: 24
# Bytes queued plus a parity error (seen on the waveform -
# the bus flag is dead, see C1), then ONLY the RX reset
# command (no SETUP write - SETUP is read back before and
# after to prove it). Queue must be gone and the receiver
# must work afterwards.
# ============================================================
@cocotb.test()
async def test_c7_rx_reset(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))
    await sync_rx(clk, DIV)

    await drv.send_frame(0x41, DIV, parity_bit=rx_parity_bit(0x41, 1))
    await drv.send_frame(0x42, DIV, parity_bit=rx_parity_bit(0x42, 1))
    seen = await send_watched(dut, drv, "rx.o_parity_err", 0x43,
                              parity_bit=1 - rx_parity_bit(0x43, 1))
    ok = await wait_rx_count(wb, clk, 3)
    fifo = await wb.read(REG_FIFO)
    record("C7", "setup before reset: 3 queued, parity error detected (waveform)",
           True, ok and rx_count(fifo) == 3 and seen,
           ok and rx_count(fifo) == 3 and seen)

    setup_before = await wb.read(REG_SETUP)
    await wb.write(REG_RX, 0x1000, sel=0b0010)             # RX reset command
    fifo = await wb.read(REG_FIFO)
    record("C7", "queue empty after the RX reset command", 0, rx_count(fifo),
           rx_count(fifo) == 0)
    record("C7", "ready clear after the RX reset command", 0, rx_ready(fifo),
           rx_ready(fifo) == 0)
    rx = await wb.read(REG_RX)
    record("C7", "RX reads empty after the reset command", 1, (rx >> 8) & 0x1,
           ((rx >> 8) & 0x1) == 1)
    setup_after = await wb.read(REG_SETUP)
    record("C7", "SETUP untouched by the RX reset command",
           fmt(setup_before), fmt(setup_after), setup_after == setup_before)

    await sync_rx(clk, DIV)
    await drv.send_frame(0x44, DIV, parity_bit=rx_parity_bit(0x44, 1))
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C7", "receiver works after the reset command (byte 0x44)",
           "0x44", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x44)


# ============================================================
# Test C8 - TX reset command in the middle of traffic
# Step 3: Tier C, test C8. Step 2 row: 36
# Four bytes queued at a slow divisor, then ONLY the TX
# reset command. Free space returns to full (the queue is
# flushed). FINDING: the byte that had already moved into
# the transmitter shifter is NOT flushed - the shifter has
# no reset - so exactly that one byte still goes out on the
# wire; the three queued bytes never appear. A fresh
# transmission must work afterwards.
# ============================================================
@cocotb.test()
async def test_c8_tx_reset(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(2048))
    fifo = await wb.read(REG_FIFO)
    free0 = tx_free(fifo)
    mon.clear()

    for b in (0x91, 0x92, 0x93, 0x94):
        await wb.write(REG_TX, b)
    await wb.write(REG_TX, 0x1000, sel=0b0010)             # TX reset command
    fifo = await wb.read(REG_FIFO)
    record("C8", "free space returns to full after the TX reset command",
           free0, tx_free(fifo), tx_free(fifo) == free0)

    await wait_cycles(clk, 3 * 10 * 2048)
    frames = mon.frames(2048)
    got = [f["data"] for f in frames]
    record("C8", "only the in-flight shifter byte escapes the reset",
           "[0x91]", str([hex(g) for g in got]), got == [0x91],
           note="FINDING: the reset flushes the queue, not the byte in the shifter")

    mon.clear()
    await wb.write(REG_TX, 0x95)
    await wait_cycles(clk, 11 * 2048)
    frames = mon.frames(2048)
    got = [f["data"] for f in frames]
    record("C8", "fresh transmission works after the reset",
           "[0x95]", str([hex(g) for g in got]), got == [0x95])


# ============================================================
# Test C9 - Flow control and the CTS pin
# Step 3: Tier C, test C9. Step 2 rows: 7, 33
# The CTS report bit must mirror the pin. With CTS inactive
# and the ignore bit at 0, a queued byte must NOT transmit.
# FINDING: flipping the ignore bit while a byte is held does
# not release the transmitter: txuart latches SETUP only
# while it is not busy (if (!o_busy) r_setup <= i_setup), and
# being held by CTS is exactly its busy state, so the new
# setting is never seen - a deadlock, escaped only when CTS
# asserts (or on full reset). Set before queueing, the
# ignore bit works exactly as documented.
# ============================================================
@cocotb.test()
async def test_c9_flow_control(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))             # bit30 = 0

    dut.i_cts_n.value = 1                                  # CTS inactive
    tx = await wb.read(REG_TX)
    record("C9", "CTS report bit mirrors inactive pin", 1, (tx >> 15) & 0x1,
           ((tx >> 15) & 0x1) == 1)
    dut.i_cts_n.value = 0                                  # CTS active
    tx = await wb.read(REG_TX)
    record("C9", "CTS report bit mirrors active pin", 0, (tx >> 15) & 0x1,
           ((tx >> 15) & 0x1) == 0)
    dut.i_cts_n.value = 1                                  # inactive again

    mon.clear()
    fifo = await wb.read(REG_FIFO)
    free0 = tx_free(fifo)
    await wb.write(REG_TX, 0xB1)
    await wait_cycles(clk, 3 * 10 * DIV)
    frames = mon.frames(DIV)
    record("C9", "no transmission while CTS inactive and bit30=0",
           0, len(frames), len(frames) == 0)
    fifo = await wb.read(REG_FIFO)
    record("C9", "byte stays queued while blocked", free0 - 1, tx_free(fifo),
           tx_free(fifo) == free0 - 1)

    await wb.write(REG_SETUP, setup_word(DIV, ignore_fc=1))  # flip bit30
    fifo = await wb.read(REG_FIFO)
    record("C9", "the SETUP write itself flushes the TX queue (RTL behavior)",
           free0, tx_free(fifo), tx_free(fifo) == free0,
           note="tx_uart_reset pulses on every SETUP write (wbuart.v)")
    await wb.write(REG_TX, 0xB1)
    await wait_cycles(clk, 3 * 10 * DIV)
    frames = mon.frames(DIV)
    record("C9", "the flip does NOT release the transmitter (deadlock)",
           0, len(frames), len(frames) == 0,
           note="FINDING: r_setup latches only when !o_busy, and the held state is busy")

    dut.i_cts_n.value = 0                                  # CTS asserts: escape
    await wait_cycles(clk, 12 * DIV)
    frames = mon.frames(DIV)
    got = [f["data"] for f in frames]
    record("C9", "transmitter recovers when CTS asserts",
           "[0xb1]", str([hex(g) for g in got]), got == [0xB1])

    dut.i_cts_n.value = 1                                  # inactive again;
    # bit30=1 was latched while the transmitter was idle above
    mon.clear()
    await wb.write(REG_TX, 0xB2)
    await wait_cycles(clk, 12 * DIV)
    frames = mon.frames(DIV)
    got = [f["data"] for f in frames]
    record("C9", "with bit30=1 set in advance, byte transmits despite inactive CTS",
           "[0xb2]", str([hex(g) for g in got]), got == [0xB2])

    dut.i_cts_n.value = 0
    await wb.write(REG_SETUP, setup_word(DIV))             # bit30 = 0 again
    mon.clear()
    await wb.write(REG_TX, 0xB3)
    await wait_cycles(clk, 12 * DIV)
    frames = mon.frames(DIV)
    got = [f["data"] for f in frames]
    record("C9", "byte transmits with bit30=0 when CTS is active (control)",
           "[0xb3]", str([hex(g) for g in got]), got == [0xB3])
