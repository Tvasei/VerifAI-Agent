# Debug probe 11: clock persistence and spacing in a later test,
# WITHOUT starting a new clock there.
import cocotb
from cocotb.triggers import RisingEdge, Timer
from cocotb.utils import get_sim_time

from wb import WishboneMaster
from uart_env import start_env, wait_cycles


@cocotb.test()
async def dummy1(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    await wait_cycles(dut.i_clk, 30)


@cocotb.test()
async def dummy2(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    await wait_cycles(dut.i_clk, 30)


@cocotb.test()
async def dummy3(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    await wait_cycles(dut.i_clk, 30)


@cocotb.test()
async def measure_no_new_clock(dut):
    # No start_env here: if an old clock persists, edges keep coming.
    times = []
    try:
        for _ in range(20):
            await RisingEdge(dut.i_clk)
            times.append(get_sim_time(unit="ns"))
    except Exception as e:
        cocotb.log.info(f"PROBE11 edge wait raised: {e}")
    if len(times) >= 2:
        diffs = [round(times[i + 1] - times[i], 3) for i in range(len(times) - 1)]
        cocotb.log.info(f"PROBE11 edges seen without new clock: {len(times)}, spacings: {diffs[:12]}")
    else:
        cocotb.log.info(f"PROBE11 edges seen without new clock: {len(times)} (clock died with its test)")
