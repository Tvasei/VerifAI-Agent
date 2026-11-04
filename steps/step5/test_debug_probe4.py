# Debug probe 4: raw register dumps with the Step 5 (single-edge)
# master vs the Step 4 (hold-until-ack) master, same sequence.
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

import wb as wb_new
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("wb_old", "../step4/wb.py")
wb_old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wb_old)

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


async def run_sequence(dut, master_cls, tag):
    wb = master_cls(dut, dut.i_clk)
    dut.i_reset.value = 1
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)
    await wb.write(REG_SETUP, 16)
    back = await wb.read(REG_SETUP)
    cocotb.log.info(f"PROBE4 [{tag}] SETUP readback after write 16: 0x{back:08x}")
    await wait_cycles(dut.i_clk, 320)  # receiver sync (16*16 + margin)
    fifo0 = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE4 [{tag}] FIFO before traffic: 0x{fifo0:08x}")
    await wb.write(REG_TX, 0x55)
    # poll FIFO a few times while the frame flies
    for i in range(6):
        await wait_cycles(dut.i_clk, 40)
        f = await wb.read(REG_FIFO)
        cocotb.log.info(f"PROBE4 [{tag}] FIFO poll {i}: 0x{f:08x}")
    rx = await wb.read(REG_RX)
    cocotb.log.info(f"PROBE4 [{tag}] RX read: 0x{rx:08x}")
    f = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE4 [{tag}] FIFO after RX read: 0x{f:08x}")


@cocotb.test()
async def probe4(dut):
    try:
        clock = Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        clock = Clock(dut.i_clk, 10, units="ns")
    cocotb.start_soon(clock.start())
    cocotb.start_soon(mirror(dut))
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    dut.i_reset.value = 1
    await wait_cycles(dut.i_clk, 3)
    dut.i_reset.value = 0
    await run_sequence(dut, wb_new.WishboneMaster, "new")
    await run_sequence(dut, wb_old.WishboneMaster, "old")
