# Debug probe C5: TX break release internals.
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_SETUP, REG_TX, setup_word, start_env, sync_rx,
                      wait_cycles)

DIV = 16


@cocotb.test()
async def cprobe5(dut):
    wb, mon = await start_env(dut, WishboneMaster, loopback=True)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    def snap(tag):
        try:
            cocotb.log.info(
                f"CP5 {tag}: r_tx_break={int(dut.r_tx_break.value)} "
                f"tx.state={int(dut.tx.state.value)} tx_busy={int(dut.tx_busy.value)} "
                f"tx_empty_n={int(dut.tx_empty_n.value)} line={int(dut.o_uart_tx.value)}")
        except Exception as e:
            cocotb.log.info(f"CP5 {tag}: read failed {e}")

    await wb.write(REG_TX, 0x0200, sel=0b0010)
    await wait_cycles(clk, 400)
    snap("during break (400cyc)")
    await wb.write(REG_TX, 0x55)
    snap("right after write#1 0x55")
    await wait_cycles(clk, 20)
    snap("+20cyc")
    await wb.write(REG_TX, 0x55)
    snap("right after write#2 0x55")
    for i in range(6):
        await wait_cycles(clk, 40)
        snap(f"+{(i + 1) * 40}cyc after write#2")
    frames = mon.frames(DIV)
    cocotb.log.info(f"CP5 frames in full log: {[hex(f['data']) for f in frames]}")
