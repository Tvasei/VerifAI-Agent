# Legacy probe 2: with the ORIGINAL master (sel never driven), write a byte
# to the TX register exactly like the old tx_byte() did, then watch the
# TX wire and the FIFO status to see whether anything was ever transmitted.
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer

REG_FIFO = 1
REG_TX = 3


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


async def old_write(dut, addr, data):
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
async def legacy_tx_probe(dut):
    cocotb.start_soon(Clock(dut.i_clk, 10, unit="ns").start())
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    dut.i_wb_cyc.value = 0
    dut.i_wb_stb.value = 0
    dut.i_wb_we.value = 0
    dut.i_wb_addr.value = 0
    dut.i_wb_data.value = 0
    dut.i_reset.value = 1
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)

    fifo_before = await old_read(dut, REG_FIFO)
    cocotb.log.info(f"LEGACY TX: FIFO before TX write = 0x{fifo_before:08x}")

    await old_write(dut, REG_TX, 0x55)  # exactly what the old tx_byte() wrote

    fifo_after = await old_read(dut, REG_FIFO)
    cocotb.log.info(f"LEGACY TX: FIFO right after TX write = 0x{fifo_after:08x}")

    # Watch the TX wire for 4000 cycles (a frame at divisor 25 is ~250 cycles)
    low_cycles = 0
    for _ in range(4000):
        await RisingEdge(dut.i_clk)
        if int(dut.o_uart_tx.value) == 0:
            low_cycles += 1
    cocotb.log.info(f"LEGACY TX: TX wire low cycles in 4000 cycles after write = {low_cycles}")
    cocotb.log.info(f"LEGACY TX VERDICT: any transmission happened = {low_cycles > 0}")
