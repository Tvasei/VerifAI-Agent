# Legacy probe: replicate the ORIGINAL project's Wishbone master exactly
# (it never drives i_wb_sel) and check whether its SETUP writes ever landed.
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

REG_SETUP = 0


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


async def old_write(dut, addr, data):
    """Verbatim copy of the original project's write (no sel anywhere)."""
    dut.i_wb_addr.value = addr
    dut.i_wb_data.value = data
    dut.i_wb_we.value = 1
    dut.i_wb_cyc.value = 1
    dut.i_wb_stb.value = 1
    while True:
        await RisingEdge(dut.i_clk)
        if int(dut.o_wb_ack.value) == 1:
            break
    dut.i_wb_cyc.value = 0
    dut.i_wb_stb.value = 0
    dut.i_wb_we.value = 0
    await RisingEdge(dut.i_clk)


async def old_read(dut, addr):
    """Verbatim copy of the original project's read."""
    dut.i_wb_addr.value = addr
    dut.i_wb_we.value = 0
    dut.i_wb_cyc.value = 1
    dut.i_wb_stb.value = 1
    while True:
        await RisingEdge(dut.i_clk)
        if int(dut.o_wb_ack.value) == 1:
            break
    data = int(dut.o_wb_data.value)
    dut.i_wb_cyc.value = 0
    dut.i_wb_stb.value = 0
    await RisingEdge(dut.i_clk)
    return data


@cocotb.test()
async def legacy_setup_write_probe(dut):
    cocotb.start_soon(Clock(dut.i_clk, 10, unit="ns").start())
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    # NOTE: i_wb_sel is never driven in this whole test, like the original.
    dut.i_wb_cyc.value = 0
    dut.i_wb_stb.value = 0
    dut.i_wb_we.value = 0
    dut.i_wb_addr.value = 0
    dut.i_wb_data.value = 0
    dut.i_reset.value = 1
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)

    before = await old_read(dut, REG_SETUP)
    cocotb.log.info(f"LEGACY PROBE: SETUP before write = 0x{before:08x}")

    await old_write(dut, REG_SETUP, 64)  # exactly what configure_uart wrote for div64
    after = await old_read(dut, REG_SETUP)
    cocotb.log.info(f"LEGACY PROBE: SETUP after old-style write of 64 = 0x{after:08x}")

    await old_write(dut, REG_SETUP, 0x04000040)  # even a full word, old style
    after2 = await old_read(dut, REG_SETUP)
    cocotb.log.info(f"LEGACY PROBE: SETUP after old-style write of 0x04000040 = 0x{after2:08x}")
    cocotb.log.info(f"LEGACY PROBE VERDICT: writes landed = {after != before or after2 != before}")
