# Debug probe 5: wire monitor behavior across clear() and multiple frames.
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_SETUP, REG_TX, setup_word, start_env, sync_rx,
                      wait_cycles, wait_rx_count)


@cocotb.test()
async def probe5(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(16))
    await sync_rx(clk, 16)

    for b in (0x00, 0xFF, 0x55):
        await wb.write(REG_TX, b)
        await wait_rx_count(wb, clk, 1)
        await wb.read(2)
    cocotb.log.info(f"PROBE5 samples after 3 frames: {len(mon.samples)}")
    cocotb.log.info(f"PROBE5 transitions total: "
                    f"{sum(1 for i in range(1, len(mon.samples)) if mon.samples[i] != mon.samples[i-1])}")
    fr = mon.frames(16)
    cocotb.log.info(f"PROBE5 decoded: {[hex(f['data']) for f in fr]}")

    mon.clear()
    cocotb.log.info(f"PROBE5 samples right after clear: {len(mon.samples)}")
    await wb.write(REG_TX, 0xAA)
    await wait_cycles(clk, 300)
    cocotb.log.info(f"PROBE5 samples after clear + 1 frame + wait: {len(mon.samples)}")
    tr = mon.transitions_after(0)
    cocotb.log.info(f"PROBE5 transitions after clear: {len(tr)} first: {tr[:5]}")
    fr = mon.frames(16)
    cocotb.log.info(f"PROBE5 decoded after clear: {[hex(f['data']) for f in fr]}")
