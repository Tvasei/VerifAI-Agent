# Debug probe: one byte, old-style multi-cycle strobe vs single-cycle
# strobe; watch TX pushes (free count), the wire, the RX pin, RX count.
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

from wb import WishboneMaster
from uart_env import rx_count, tx_free

REG_SETUP, REG_FIFO, REG_RX, REG_TX = 0, 1, 2, 3
samples = []


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


async def monitor(dut):
    while True:
        await RisingEdge(dut.i_clk)
        samples.append((int(dut.o_uart_tx.value), int(dut.i_uart_rx.value)))


async def mirror(dut):
    while True:
        await FallingEdge(dut.i_clk)
        dut.i_uart_rx.value = int(dut.o_uart_tx.value)


async def write_one_cycle_stb(wb_dut, clk, addr, data, sel=0xF):
    d = wb_dut
    d.i_wb_addr.value = addr
    d.i_wb_data.value = data
    d.i_wb_sel.value = sel
    d.i_wb_we.value = 1
    d.i_wb_cyc.value = 1
    d.i_wb_stb.value = 1
    await RisingEdge(clk)          # exactly one sampling edge with stb high
    d.i_wb_stb.value = 0
    d.i_wb_we.value = 0
    d.i_wb_cyc.value = 0
    await wait_cycles(clk, 4)


@cocotb.test()
async def probe(dut):
    try:
        clock = Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        clock = Clock(dut.i_clk, 10, units="ns")
    cocotb.start_soon(clock.start())
    cocotb.start_soon(monitor(dut))
    cocotb.start_soon(mirror(dut))
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    wb = WishboneMaster(dut, dut.i_clk)
    dut.i_reset.value = 1
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)

    await wb.write(REG_SETUP, 16)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE free before TX write: {tx_free(fifo)}")

    # --- one byte with the standard master (multi-cycle stb) ---
    await wb.write(REG_TX, 0x55)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE free after 1 standard write (expect -1): {tx_free(fifo)}")
    await wait_cycles(dut.i_clk, 600)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE rx_count after standard write frame: {rx_count(fifo)}")

    # --- one byte with a single-cycle strobe ---
    samples.clear()
    await write_one_cycle_stb(dut, dut.i_clk, REG_TX, 0x55)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE free after 1 one-cycle write (expect -1): {tx_free(fifo)}")
    await wait_cycles(dut.i_clk, 600)
    fifo = await wb.read(REG_FIFO)
    cocotb.log.info(f"PROBE rx_count after one-cycle write frame: {rx_count(fifo)}")
    both_low = sum(1 for txv, rxv in samples if txv == 0 and rxv == 0)
    tx_low = sum(1 for txv, rxv in samples if txv == 0)
    cocotb.log.info(f"PROBE samples: tx_low={tx_low} both_low={both_low} total={len(samples)}")
    if rx_count(fifo) > 0:
        rx = await wb.read(REG_RX)
        cocotb.log.info(f"PROBE rx byte = 0x{rx & 0xFF:02x}")
