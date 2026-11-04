# Debug probe 6: ground truth via hierarchical reads.
# Q1: does the single-edge SETUP write actually land? (check dut.uart_setup)
# Q2: does capturing read data after the SECOND edge fix the lag?
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

from wb import WishboneMaster

REG_SETUP, REG_FIFO, REG_RX, REG_TX = 0, 1, 2, 3


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


async def read_two_edge(wb_dut, clk, addr):
    d = wb_dut
    d.i_wb_addr.value = addr
    d.i_wb_sel.value = 0xF
    d.i_wb_we.value = 0
    d.i_wb_cyc.value = 1
    d.i_wb_stb.value = 1
    await RisingEdge(clk)      # E1: strobe sampled
    d.i_wb_stb.value = 0
    await RisingEdge(clk)      # E2: registered mux settles / RX pop lands
    data = int(d.o_wb_data.value)
    for _ in range(3):
        await RisingEdge(clk)
    d.i_wb_cyc.value = 0
    await RisingEdge(clk)
    return data


@cocotb.test()
async def probe6(dut):
    try:
        clock = Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        clock = Clock(dut.i_clk, 10, units="ns")
    cocotb.start_soon(clock.start())
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    wb = WishboneMaster(dut, dut.i_clk)
    dut.i_reset.value = 1
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)

    cocotb.log.info(f"PROBE6 uart_setup internal after reset: {int(dut.uart_setup.value)}")
    await wb.write(REG_SETUP, 16)
    await wait_cycles(dut.i_clk, 3)
    cocotb.log.info(f"PROBE6 uart_setup internal after new-master write 16: {int(dut.uart_setup.value)}")

    v1 = await wb.read(REG_FIFO)
    v2 = await read_two_edge(dut, dut.i_clk, REG_FIFO)
    cocotb.log.info(f"PROBE6 FIFO via new read: 0x{v1:08x} | via two-edge read: 0x{v2:08x}")
    v3 = await read_two_edge(dut, dut.i_clk, REG_SETUP)
    cocotb.log.info(f"PROBE6 SETUP via two-edge read: 0x{v3:08x}")
