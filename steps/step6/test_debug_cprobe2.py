# Debug probe C2: under bit24=1, send parity=dataparity and
# parity=~dataparity frames; watch o_parity_err / o_wr /
# r_rx_perr cycle by cycle around each frame's end.
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_SETUP, RxDriver, setup_word, start_env,
                      sync_rx, wait_cycles)

DIV = 16


async def run_frame(dut, wb, drv, clk, byte, parity_bit, tag):
    events = []
    st = {"n": 0, "on": True}

    async def watcher():
        prev = None
        while st["on"]:
            await RisingEdge(clk)
            st["n"] += 1
            try:
                cur = (int(dut.rx.o_parity_err.value), int(dut.rx.o_wr.value),
                       int(dut.r_rx_perr.value), int(dut.rx.state.value))
            except Exception:
                cur = (-1, -1, -1, -1)
            if cur != prev:
                events.append((st["n"], cur))
                prev = cur

    cocotb.start_soon(watcher())
    await drv.send_frame(byte, DIV, parity_bit=parity_bit)
    await drv.idle(60)
    st["on"] = False
    await wait_cycles(clk, 2)
    cocotb.log.info(f"CPROBE2 {tag}: (cycle, (perr_out, wr, r_rx_perr, rx_state)) tail: {events[-8:]}")
    rx = await wb.read(2)
    cocotb.log.info(f"CPROBE2 {tag}: RX read = 0x{rx:08x}")


@cocotb.test()
async def cprobe2(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=False)
    clk = dut.i_clk
    drv = RxDriver(dut, clk)
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))  # bit24=1
    await sync_rx(clk, DIV)
    byte = 0x37
    dp = bin(byte).count("1") % 2  # data parity = 1
    await run_frame(dut, wb, drv, clk, byte, dp, f"bit24=1 parity=dataparity({dp})")
    await sync_rx(clk, DIV)
    await run_frame(dut, wb, drv, clk, byte, 1 - dp, f"bit24=1 parity=~dataparity({1 - dp})")
