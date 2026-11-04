# Debug probe 10: does the clock stay clean across many tests?
# Three dummy tests run start_env only; the fourth measures how
# many i_clk rising edges occur in a fixed 1000 ns window
# (a single clean 10 ns clock gives exactly 100).
import cocotb
from cocotb.triggers import RisingEdge, Timer

from wb import WishboneMaster
from uart_env import start_env, wait_cycles

count = {"n": 0, "on": False}


async def counter(dut):
    while True:
        await RisingEdge(dut.i_clk)
        if count["on"]:
            count["n"] += 1


@cocotb.test()
async def dummy1(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    cocotb.start_soon(counter(dut))
    await wait_cycles(dut.i_clk, 50)


@cocotb.test()
async def dummy2(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    await wait_cycles(dut.i_clk, 50)


@cocotb.test()
async def dummy3(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    await wait_cycles(dut.i_clk, 50)


@cocotb.test()
async def measure(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    count["n"] = 0
    count["on"] = True
    await Timer(1000, unit="ns")
    count["on"] = False
    cocotb.log.info(f"PROBE10 rising edges in 1000ns: {count['n']} (100 = one clean clock)")
