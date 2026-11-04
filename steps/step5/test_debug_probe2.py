# Debug probe 2: no SETUP write at all (reset default divisor 25).
# Watch internal receiver strobe and the raw FIFO register.
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

from wb import WishboneMaster

REG_SETUP, REG_FIFO, REG_RX, REG_TX = 0, 1, 2, 3
trace = []


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


async def watcher(dut):
    while True:
        await RisingEdge(dut.i_clk)
        try:
            stb = int(dut.rx.o_wr.value)
        except Exception:
            stb = -1
        trace.append((int(dut.o_uart_tx.value), int(dut.i_uart_rx.value), stb))


async def mirror(dut):
    while True:
        await FallingEdge(dut.i_clk)
        dut.i_uart_rx.value = int(dut.o_uart_tx.value)


@cocotb.test()
async def probe2(dut):
    try:
        clock = Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        clock = Clock(dut.i_clk, 10, units="ns")
    cocotb.start_soon(clock.start())
    cocotb.start_soon(watcher(dut))
    cocotb.start_soon(mirror(dut))
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    wb = WishboneMaster(dut, dut.i_clk)
    dut.i_reset.value = 1
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)

    setup = await wb.read(REG_SETUP)
    cocotb.log.info(f"PROBE2 setup readback = {setup} (expect 25)")
    try:
        cocotb.log.info(f"PROBE2 internal uart_setup = {int(dut.uart_setup.value)}")
    except Exception as e:
        cocotb.log.info(f"PROBE2 cannot read uart_setup: {e}")

    trace.clear()
    base = 0
    await wb.write(REG_TX, 0x55)
    await wait_cycles(dut.i_clk, 800)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE2 raw FIFO after frame = 0x{fifo:08x}")
    rx_stb_cycles = [i for i, (t, r, s) in enumerate(trace) if s == 1]
    tx_falls = [i for i in range(1, len(trace)) if trace[i - 1][0] == 1 and trace[i][0] == 0]
    cocotb.log.info(f"PROBE2 tx falling edges at cycles: {tx_falls[:6]}")
    rx_falls = [i for i in range(1, len(trace)) if trace[i-1][1] == 1 and trace[i][1] == 0]
    cocotb.log.info(f"PROBE2 rx falling edges at cycles: {rx_falls[:6]}")
    cocotb.log.info(f"PROBE2 rx_stb pulses at cycles: {rx_stb_cycles[:6]}")
    cocotb.log.info(f"PROBE2 trace length: {len(trace)}")
    rx = await wb.read(REG_RX)
    cocotb.log.info(f"PROBE2 RX read = 0x{rx:08x}")
