# Debug probe 8: replicate B1's first loop iteration and B6's first
# iteration exactly, with raw dumps.
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_FIFO, REG_RX, REG_SETUP, REG_TX, rx_count,
                      setup_word, start_env, sync_rx, wait_cycles,
                      wait_rx_count)


@cocotb.test()
async def probe8_b1_replica(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(16))
    await sync_rx(clk, 16)

    for b in (0x00, 0xFF, 0x55):
        await wb.write(REG_TX, b)
        ok = await wait_rx_count(wb, clk, 1)
        fifo = await wb.read(REG_FIFO)
        rx = await wb.read(REG_RX)
        cocotb.log.info(f"PROBE8 sent 0x{b:02x}: arrived={ok} fifo=0x{fifo:08x} "
                        f"rx_read=0x{rx:08x} count_now={rx_count(fifo)}")


@cocotb.test()
async def probe9_b6_replica(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    div = 16
    await wb.write(REG_SETUP, setup_word(div))
    mon.clear()
    await wait_cycles(clk, 10)
    base = len(mon.samples)
    await wb.write(REG_TX, 0x55)
    await wait_cycles(clk, 12 * div)
    tr = mon.transitions_after(base)
    cocotb.log.info(f"PROBE9 base={base} samples={len(mon.samples)} "
                    f"transitions={len(tr)} first={tr[:4]}")
    seg = mon.samples[base:base + 200]
    cocotb.log.info(f"PROBE9 first 60 samples after base: {seg[:60]}")
