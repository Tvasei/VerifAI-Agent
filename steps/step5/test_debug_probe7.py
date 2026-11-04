# Debug probe 7: verify read v3 (strobe 1 edge, capture after 2 more
# edges) against known states, including back-to-back reads of
# different registers (the lag test) and a 2-byte RX queue (pop test).
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

from wb import WishboneMaster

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


async def read_v3(dut, addr):
    d = dut
    d.i_wb_addr.value = addr
    d.i_wb_sel.value = 0xF
    d.i_wb_we.value = 0
    d.i_wb_cyc.value = 1
    d.i_wb_stb.value = 1
    await RisingEdge(d.i_clk)   # E1: strobe sampled
    d.i_wb_stb.value = 0
    await RisingEdge(d.i_clk)   # E2: mux registers, RX pop lands
    await RisingEdge(d.i_clk)   # E3: registered value now readable
    data = int(d.o_wb_data.value)
    await RisingEdge(d.i_clk)
    d.i_wb_cyc.value = 0
    await RisingEdge(d.i_clk)
    return data


@cocotb.test()
async def probe7(dut):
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
    await wait_cycles(dut.i_clk, 5)

    f = await read_v3(dut, REG_FIFO)
    cocotb.log.info(f"PROBE7 FIFO at reset via v3: 0x{f:08x} (expect 0x403f4000)")
    await wb.write(REG_SETUP, 16)
    s = await read_v3(dut, REG_SETUP)
    cocotb.log.info(f"PROBE7 SETUP via v3 after write 16: 0x{s:08x} (expect 0x10)")
    f = await read_v3(dut, REG_FIFO)
    cocotb.log.info(f"PROBE7 FIFO right after SETUP read (lag test): 0x{f:08x} (expect 0x403f4000-ish)")

    await wait_cycles(dut.i_clk, 320)  # rx sync at divisor 16
    await wb.write(REG_TX, 0x55)
    await wb.write(REG_TX, 0xAA)
    await wait_cycles(dut.i_clk, 400)
    f = await read_v3(dut, REG_FIFO)
    cocotb.log.info(f"PROBE7 FIFO count after 2 arrivals: 0x{f:08x} (rx count field expect 2)")
    r1 = await read_v3(dut, REG_RX)
    cocotb.log.info(f"PROBE7 RX read 1 via v3: 0x{r1:08x} (expect data 0x55, empty bit 0)")
    r2 = await read_v3(dut, REG_RX)
    cocotb.log.info(f"PROBE7 RX read 2 via v3: 0x{r2:08x} (expect data 0xaa, empty bit 0)")
    f = await read_v3(dut, REG_FIFO)
    cocotb.log.info(f"PROBE7 FIFO after 2 pops: 0x{f:08x} (rx count expect 0)")
