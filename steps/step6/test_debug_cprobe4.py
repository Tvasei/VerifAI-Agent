# Debug probe C4: fill exactly 16, drain - is byte 16 intact?
# Then (second test) fill 16, send a 17th, drain again.
import cocotb

from wb import WishboneMaster
from uart_env import (REG_FIFO, REG_RX, REG_SETUP, RxDriver, fmt, rx_count,
                      setup_word, start_env, sync_rx)

DIV = 16


async def fill_and_drain(dut, wb, drv, clk, n_frames, tag):
    sent = [0x30 + i for i in range(n_frames)]
    for b in sent:
        await drv.send_frame(b, DIV)
        await drv.idle(10)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"CP4 {tag}: FIFO raw after {n_frames} frames = {fmt(fifo)} count_field = {rx_count(fifo)}")
    drained = []
    for _ in range(16):
        rx = await wb.read(REG_RX)
        drained.append(rx & 0xFF)
    cocotb.log.info(f"CP4 {tag}: drained = {drained}")


@cocotb.test()
async def cprobe4a(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=False)
    clk = dut.i_clk
    drv = RxDriver(dut, clk)
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)
    await fill_and_drain(dut, wb, drv, clk, 16, "16-frames-no-overflow")


@cocotb.test()
async def cprobe4b(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=False)
    clk = dut.i_clk
    drv = RxDriver(dut, clk)
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)
    await fill_and_drain(dut, wb, drv, clk, 17, "17-frames-with-overflow")
