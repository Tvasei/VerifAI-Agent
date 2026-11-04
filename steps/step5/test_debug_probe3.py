# Debug probe 3: (a) receiver sync wait, (b) strobe variants for exactly 1 push.
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

from wb import WishboneMaster
from uart_env import rx_count, tx_free

REG_SETUP, REG_FIFO, REG_RX, REG_TX = 0, 1, 2, 3


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


async def mirror(dut):
    while True:
        await FallingEdge(dut.i_clk)
        try:
            dut.i_uart_rx.value = int(dut.o_uart_tx.value)
        except ValueError:
            dut.i_uart_rx.value = 1


async def write_variant_a(dut, addr, data):
    # Set signals, exactly one sampling edge with stb high, drop stb,
    # keep cyc up, then wait a few cycles for the ack to pass.
    d = dut
    d.i_wb_addr.value = addr
    d.i_wb_data.value = data
    d.i_wb_sel.value = 0xF
    d.i_wb_we.value = 1
    d.i_wb_cyc.value = 1
    d.i_wb_stb.value = 1
    await RisingEdge(d.i_clk)
    d.i_wb_stb.value = 0
    await wait_cycles(d.i_clk, 6)
    d.i_wb_cyc.value = 0
    d.i_wb_we.value = 0
    await RisingEdge(d.i_clk)


@cocotb.test()
async def probe3(dut):
    try:
        clock = Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        clock = Clock(dut.i_clk, 10, units="ns")
    cocotb.start_soon(clock.start())
    cocotb.start_soon(mirror(dut))
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    wb = WishboneMaster(dut, dut.i_clk)
    dut.i_reset.value = 1
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    # Receiver synchronization: divisor 25 -> 16*25 = 400 idle-high cycles
    await wait_cycles(dut.i_clk, 450)

    # (a) standard write after sync: pushes? receptions?
    await wb.write(REG_TX, 0x55)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE3 free after standard write: {tx_free(fifo)} (15=0 pushes, 14=1, 13=2)")
    await wait_cycles(dut.i_clk, 700)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE3 rx_count after frames+sync: {rx_count(fifo)}")
    while rx_count(fifo) > 0:
        rx = await wb.read(REG_RX)
        cocotb.log.info(f"PROBE3 drained rx byte: 0x{rx & 0xFF:02x}")
        fifo = await wb.read(REG_FIFO)

    # (b) variant A write: pushes?
    fifo = await wb.read(REG_FIFO)
    free_before = tx_free(fifo)
    await write_variant_a(dut, REG_TX, 0xA5)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE3 variant A: free {free_before} -> {tx_free(fifo)} (delta = pushes)")
    await wait_cycles(dut.i_clk, 700)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE3 rx_count after variant A frame: {rx_count(fifo)}")
