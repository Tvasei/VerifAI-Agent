# ============================================================
# uart_env.py - Step 5 environment pieces for Tier B
# Belongs to: Step 3 document, Tier B introduction - the two
# tools the old testbench never had:
#   1) a wire monitor that samples the TX line and decodes frames
#   2) a scoreboard that compares sent bytes with received bytes
# Plus: the loopback connection (TX line fed back to RX line),
# the results recorder (same pattern as Step 4), and small
# helpers shared by the B tests.
# ============================================================
import json
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

REG_SETUP = 0
REG_FIFO = 1
REG_RX = 2
REG_TX = 3

RESULTS_PATH = os.environ.get("RESULTS_JSON", "tier_c_results.json")

# Shared environment state. The generation counter lets each new
# test retire the background tasks of the previous test.
STATE = {"gen": 0, "loopback": True}


def make_clock(dut):
    try:
        return Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        return Clock(dut.i_clk, 10, units="ns")


def record(test_id, name, expected, observed, passed, note=""):
    # Same recorder as Step 4: expected vs observed, always from
    # the DUT or the wire - never from the stimulus plan.
    entry = {
        "test": test_id,
        "check": name,
        "expected": expected,
        "observed": observed,
        "passed": bool(passed),
        "note": note,
    }
    data = []
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH) as f:
            data = json.load(f)
    data.append(entry)
    with open(RESULTS_PATH, "w") as f:
        json.dump(data, f, indent=2)
    status = "PASS" if passed else "FAIL"
    cocotb.log.info(f"[{test_id}] {name}: expected={expected} observed={observed} -> {status} {note}")


def fmt(v):
    return f"0x{v & 0xFFFFFFFF:08x}"


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


# ------------------------------------------------------------
# Wire monitor: samples the TX line once per clock cycle and
# decodes frames offline from the recorded samples.
# ------------------------------------------------------------
class WireMonitor:
    def __init__(self, dut):
        self.dut = dut
        self.samples = []

    async def run(self, gen):
        while STATE["gen"] == gen:
            await RisingEdge(self.dut.i_clk)
            try:
                self.samples.append(int(self.dut.o_uart_tx.value))
            except ValueError:
                self.samples.append(1)

    def clear(self):
        self.samples = []

    def frames(self, divisor, data_bits=8, has_parity=False, stop_bits=1):
        # Decode every complete frame in the sample record.
        s = self.samples
        n = len(s)
        span_bits = 1 + data_bits + (1 if has_parity else 0) + stop_bits
        span = span_bits * divisor
        out = []
        i = 1
        while i < n:
            if s[i - 1] == 1 and s[i] == 0:
                start = i
                if start + span > n:
                    break

                def bit_at(k):
                    return s[start + int((k + 0.5) * divisor)]

                bits = [bit_at(k) for k in range(span_bits)]
                data = 0
                for j in range(data_bits):
                    data |= bits[1 + j] << j
                out.append({
                    "start": start,
                    "bits": bits,
                    "data": data,
                    "parity": bits[1 + data_bits] if has_parity else None,
                    "span": span,
                })
                i = start + span - divisor // 2
            else:
                i += 1
        return out

    def transitions_after(self, cycle, count=64):
        # Cycle indices of the first `count` line transitions at/after `cycle`
        s = self.samples
        tr = []
        i = max(1, cycle)
        while i < len(s) and len(tr) < count:
            if s[i] != s[i - 1]:
                tr.append(i)
            i += 1
        return tr


async def _loopback(dut, gen):
    # Feed the TX line back into the RX line, half a cycle delayed.
    while STATE["gen"] == gen:
        await FallingEdge(dut.i_clk)
        if STATE["loopback"]:
            try:
                dut.i_uart_rx.value = int(dut.o_uart_tx.value)
            except ValueError:
                dut.i_uart_rx.value = 1


async def wait_tx_idle(dut, clk, timeout=400000):
    # The transmitter has NO reset (wbuart.v ties the txuart
    # reset input to 1'b0). A test that ends mid-frame leaves the
    # transmitter frozen in that frame; on the next test's clock
    # it resumes and finishes the stale frame on the wire, at the
    # old divisor. i_reset clears the FIFOs and the receiver but
    # not this state machine, so the bench must wait the
    # transmitter out before trusting the line. tx_busy is
    # observed hierarchically, like a waveform probe.
    quiet = 0
    for _ in range(timeout):
        await RisingEdge(clk)
        try:
            busy = int(dut.tx_busy.value)
        except Exception:
            busy = int(dut.o_uart_tx.value) == 0
        if busy == 0:
            quiet += 1
            if quiet >= 16:
                return True
        else:
            quiet = 0
    return False


async def start_env(dut, wb_master, loopback=True):
    # Shared startup for every Tier B test: clock, monitor,
    # loopback, pin idles, reset, and a transmitter-idle wait
    # (see wait_tx_idle). Returns (wb, monitor).
    STATE["gen"] += 1
    gen = STATE["gen"]
    STATE["loopback"] = loopback
    cocotb.start_soon(make_clock(dut).start())
    mon = WireMonitor(dut)
    cocotb.start_soon(mon.run(gen))
    cocotb.start_soon(_loopback(dut, gen))
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    dut.i_reset.value = 1
    wb = wb_master(dut, dut.i_clk)
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)
    await wait_tx_idle(dut, dut.i_clk)
    mon.clear()
    return wb, mon


def setup_word(divisor, even=0, fixed=0, parity_en=0, two_stop=0,
               data_code=0, ignore_fc=0):
    # Build a SETUP register word from named fields.
    # data_code: 0=8 bits, 1=7 bits, 2=6 bits, 3=5 bits
    return (divisor | (even << 24) | (fixed << 25) | (parity_en << 26)
            | (two_stop << 27) | (data_code << 28) | (ignore_fc << 30))


# ------------------------------------------------------------
# FIFO register field decoders (positions verified in Step 4)
# ------------------------------------------------------------
def rx_count(fifo):
    return (fifo >> 2) & 0xF


def rx_ready(fifo):
    return fifo & 0x1


def rx_half(fifo):
    return (fifo >> 1) & 0x1


def tx_free(fifo):
    return (fifo >> 18) & 0xF


def tx_space(fifo):
    return (fifo >> 16) & 0x1


def tx_half_fifo(fifo):
    return (fifo >> 17) & 0x1


# ------------------------------------------------------------
# Scoreboard: the comparing judge. Sent bytes are queued; each
# received byte must match the head of the queue, in order.
# ------------------------------------------------------------
class Scoreboard:
    def __init__(self):
        self.expected = []

    def push(self, byte):
        self.expected.append(byte & 0xFF)

    def check_next(self, got):
        exp = self.expected.pop(0)
        if exp != (got & 0xFF):
            raise AssertionError(
                f"scoreboard mismatch: expected 0x{exp:02x}, got 0x{got & 0xFF:02x}")
        return True

    def awake_probe(self):
        # Feed the judge a deliberately wrong expectation; a judge
        # that does not complain is itself broken (Step 3, test B1).
        self.push(0xA5)
        try:
            self.check_next(0x5A)
        except AssertionError:
            return True
        return False


async def sync_rx(clk, divisor):
    # Receiver synchronization (rxuart.v): the receiver holds
    # itself in a reset-idle state until the line has been
    # continuously idle-high for break_condition = divisor * 16
    # cycles. This wait is required after reset and after any
    # SETUP write (which resets the receiver) before the first
    # frame is sent, or the receiver sleeps through the frame.
    await wait_cycles(clk, 16 * divisor + 60)


async def wait_rx_count(wb, clk, target, timeout=400):
    # Poll the FIFO register until the RX count reaches `target`.
    for _ in range(timeout):
        fifo = await wb.read(REG_FIFO)
        if rx_count(fifo) >= target:
            return True
        await wait_cycles(clk, 20)
    return False


async def wait_tx_free_ge(wb, clk, target, timeout=2000):
    for _ in range(timeout):
        fifo = await wb.read(REG_FIFO)
        if tx_free(fifo) >= target:
            return True
        await wait_cycles(clk, 40)
    return False


# ------------------------------------------------------------
# Tier C additions (Step 6): a direct RX pin driver that can
# build good frames, broken frames, and break conditions, and
# a watcher for the momentary RX FIFO error signal.
# ------------------------------------------------------------
from cocotb.triggers import RisingEdge as _RE


class RxDriver:
    """Drives the DUT's RX pin directly, one bit-time at a time.

    Used with loopback OFF. The line idles high. All timings are
    in DUT clock cycles (the divisor IS the bit time).
    """

    def __init__(self, dut, clk):
        self.dut = dut
        self.clk = clk

    async def _hold(self, value, cycles):
        self.dut.i_uart_rx.value = value
        await wait_cycles(self.clk, cycles)

    async def send_frame(self, byte, divisor, data_bits=8, parity_bit=None,
                         stop_bits=1, stop_value=1):
        await self._hold(0, divisor)                       # start bit
        for j in range(data_bits):
            await self._hold((byte >> j) & 1, divisor)     # data, LSB first
        if parity_bit is not None:
            await self._hold(parity_bit, divisor)          # parity bit
        await self._hold(stop_value, divisor * stop_bits)  # stop bit(s)
        self.dut.i_uart_rx.value = 1                       # back to idle

    async def idle(self, cycles):
        await self._hold(1, cycles)

    async def break_start(self):
        self.dut.i_uart_rx.value = 0

    async def break_end(self):
        self.dut.i_uart_rx.value = 1


async def watch_rx_fifo_err(dut, clk, cycles, flag):
    # rx_fifo_err (wbuart.v) is a momentary pulse: it is only
    # visible while it happens, so it is watched cycle by cycle
    # like a waveform probe (Step 2, row 21 correction).
    for _ in range(cycles):
        await _RE(clk)
        try:
            if int(dut.rx_fifo_err.value) == 1:
                flag["seen"] = True
        except Exception:
            pass


def good_parity_bit(byte, bit24):
    # The RTL formula (Step 5 finding): parity = bit24 XOR data-parity
    return bit24 ^ (bin(byte).count("1") % 2)


async def watch_path(dut, path, cycles, flag):
    # Generic hierarchical pulse watcher: watches any signal by
    # dotted path (for example "rx.o_parity_err") cycle by cycle
    # and records whether it was ever 1 in the window. Used where
    # the honest witness is a waveform, not a bus read (Step 2).
    obj = dut
    for part in path.split("."):
        obj = getattr(obj, part)
    for _ in range(cycles):
        await _RE(dut.i_clk)
        try:
            if int(obj.value) == 1:
                flag["seen"] = True
        except Exception:
            pass


def rx_parity_bit(byte, bit24):
    # The parity bit the RECEIVER accepts - the inverse of the
    # transmitter's formula (Step 6 finding, test C1b): with
    # bit24=1 the receiver wants the data-parity itself, with
    # bit24=0 it wants its inverse.
    return 1 ^ (bit24 ^ (bin(byte).count("1") % 2))
