# Debug probe C3: (a) post-break reception internals,
# (b) C9 phase-2: CTS ignore flip internals.
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_FIFO, REG_RX, REG_SETUP, REG_TX, RxDriver,
                      rx_count, setup_word, start_env, sync_rx, tx_free,
                      wait_cycles)

DIV = 16


@cocotb.test()
async def cprobe3a_break_rx(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=False)
    clk = dut.i_clk
    drv = RxDriver(dut, clk)
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)
    await drv.send_frame(0x21, DIV)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"CP3A pre-break count = {rx_count(fifo)}")
    await drv.break_start()
    await wait_cycles(clk, 320)
    try:
        cocotb.log.info(f"CP3A during break: rx.state = {int(dut.rx.state.value)} o_break = {int(dut.rx.o_break.value)}")
    except Exception as e:
        cocotb.log.info(f"CP3A state read failed: {e}")
    await drv.break_end()
    await wait_cycles(clk, 40)
    try:
        cocotb.log.info(f"CP3A 40cyc after break end: rx.state = {int(dut.rx.state.value)}")
    except Exception as e:
        cocotb.log.info(f"CP3A state read failed: {e}")
    await sync_rx(clk, DIV)
    events = []
    st = {"n": 0, "on": True}

    async def watcher():
        prev = None
        while st["on"]:
            await RisingEdge(clk)
            st["n"] += 1
            try:
                cur = (int(dut.rx.state.value), int(dut.rx.o_wr.value))
            except Exception:
                cur = (-1, -1)
            if cur != prev:
                events.append((st["n"], cur))
                prev = cur

    cocotb.start_soon(watcher())
    await drv.send_frame(0x24, DIV)
    await drv.idle(60)
    st["on"] = False
    await wait_cycles(clk, 2)
    cocotb.log.info(f"CP3A post-break frame (state, wr) events: {events}")
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"CP3A post-break count = {rx_count(fifo)}")
    rx = await wb.read(REG_RX)
    cocotb.log.info(f"CP3A RX read = 0x{rx:08x}")


@cocotb.test()
async def cprobe3b_cts_flip(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=False)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    dut.i_cts_n.value = 1
    await wait_cycles(clk, 10)
    await wb.write(REG_TX, 0xB1)
    await wait_cycles(clk, 100)
    try:
        cocotb.log.info(f"CP3B blocked phase: tx.ck_cts = {int(dut.tx.ck_cts.value)} tx.state = {int(dut.tx.state.value)} o_uart_tx = {int(dut.o_uart_tx.value)}")
    except Exception as e:
        cocotb.log.info(f"CP3B read failed: {e}")
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"CP3B blocked phase: tx_free = {tx_free(fifo)}")
    await wb.write(REG_SETUP, setup_word(DIV, ignore_fc=1))
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"CP3B after flip: tx_free = {tx_free(fifo)} uart_setup = {int(dut.uart_setup.value):#x}")
    mon.clear()
    await wb.write(REG_TX, 0xB1)
    for i in range(14):
        await wait_cycles(clk, 40)
        try:
            cocotb.log.info(f"CP3B +{(i + 1) * 40}cyc: ck_cts = {int(dut.tx.ck_cts.value)} tx.state = {int(dut.tx.state.value)} o_busy = {int(dut.tx.o_busy.value)} line = {int(dut.o_uart_tx.value)}")
        except Exception as e:
            cocotb.log.info(f"CP3B read failed: {e}")
            break
    frames = mon.frames(DIV)
    cocotb.log.info(f"CP3B frames decoded: {[hex(f['data']) for f in frames]}")
