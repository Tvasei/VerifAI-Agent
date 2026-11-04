# Debug probe C: one bad-parity frame; watch receiver internals.
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_SETUP, RxDriver, good_parity_bit, setup_word,
                      start_env, sync_rx, wait_cycles)

DIV = 16


@cocotb.test()
async def cprobe(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=False)
    clk = dut.i_clk
    drv = RxDriver(dut, clk)
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=0))
    cocotb.log.info(f"CPROBE uart_setup internal = {int(dut.uart_setup.value):#x}")
    await sync_rx(clk, DIV)
    try:
        cocotb.log.info(f"CPROBE rx r_setup = {int(dut.rx.r_setup.value):#x} state = {int(dut.rx.state.value)}")
    except Exception as e:
        cocotb.log.info(f"CPROBE rx internals unreadable: {e}")

    events = []
    state = {"n": 0, "on": True}

    async def watcher():
        prev = (0, 0, 0)
        while state["on"]:
            await RisingEdge(clk)
            state["n"] += 1
            try:
                cur = (int(dut.rx.o_parity_err.value),
                       int(dut.rx.o_frame_err.value),
                       int(dut.rx.o_wr.value))
            except Exception:
                cur = (-1, -1, -1)
            if cur != prev:
                events.append((state["n"], cur))
                prev = cur

    cocotb.start_soon(watcher())
    byte = 0x37
    good = good_parity_bit(byte, bit24=0)
    cocotb.log.info(f"CPROBE sending 0x37 with WRONG parity bit {1 - good}")
    await drv.send_frame(byte, DIV, parity_bit=1 - good)
    await drv.idle(80)
    state["on"] = False
    await wait_cycles(clk, 2)
    cocotb.log.info(f"CPROBE (cycle, (perr, ferr, wr)) events: {events}")
    try:
        cocotb.log.info(f"CPROBE r_rx_perr = {int(dut.r_rx_perr.value)}")
    except Exception as e:
        cocotb.log.info(f"CPROBE r_rx_perr unreadable: {e}")
    rx = await wb.read(2)
    cocotb.log.info(f"CPROBE RX read = 0x{rx:08x}")
