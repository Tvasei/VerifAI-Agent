# ============================================================
# wb.py - Wishbone master for Step 5 (Tier B and C)
# Belongs to: infrastructure for the Step 3 Tier B / Tier C tests
#
# Strobe discipline (Step 5 debug finding, verified by probe):
# this DUT registers its write strobe from i_wb_stb, so holding
# stb high for N sampled clock edges pushes N copies of a byte
# into the TX FIFO (and pops N bytes on an RX read). The classic
# "hold stb until ack" pattern therefore corrupts FIFO traffic.
# This master holds stb for exactly ONE sampled edge per
# transaction, then lets the acknowledge complete with stb low.
# Register writes are unaffected: they sample stb at that edge.
#
# The byte-select lines (sel) are always driven (Step 4 finding).
# ============================================================
import cocotb
from cocotb.triggers import RisingEdge


class WishboneMaster:
    def __init__(self, dut, clk):
        self.dut = dut
        self.clk = clk

    async def reset_bus(self):
        self.dut.i_wb_cyc.value = 0
        self.dut.i_wb_stb.value = 0
        self.dut.i_wb_we.value = 0
        self.dut.i_wb_addr.value = 0
        self.dut.i_wb_data.value = 0
        self.dut.i_wb_sel.value = 0
        await RisingEdge(self.clk)

    async def _settle(self, n=5):
        for _ in range(n):
            await RisingEdge(self.clk)

    async def write(self, addr, data, sel=0xF):
        dut = self.dut
        dut.i_wb_addr.value = addr
        dut.i_wb_data.value = data
        dut.i_wb_sel.value = sel
        dut.i_wb_we.value = 1
        dut.i_wb_cyc.value = 1
        dut.i_wb_stb.value = 1
        await RisingEdge(self.clk)   # the single sampling edge
        dut.i_wb_stb.value = 0
        await self._settle()          # let the delayed strobe and ack complete
        dut.i_wb_cyc.value = 0
        dut.i_wb_we.value = 0
        dut.i_wb_sel.value = 0
        await RisingEdge(self.clk)

    async def read(self, addr):
        # Read data path (Step 5 debug finding, verified by probe):
        # o_wb_data is a REGISTERED mux in this DUT. It registers
        # the addressed register's value one edge after the strobe
        # is sampled, and the registered value only becomes visible
        # to the testbench one edge after that (NBA update timing).
        # Capturing earlier returns the PREVIOUS transaction's
        # register value. The strobe is still held for exactly one
        # sampled edge, so an RX read pops exactly one byte; the
        # value registered at the second edge is the pre-pop head.
        dut = self.dut
        dut.i_wb_addr.value = addr
        dut.i_wb_sel.value = 0xF
        dut.i_wb_we.value = 0
        dut.i_wb_cyc.value = 1
        dut.i_wb_stb.value = 1
        await RisingEdge(self.clk)   # E1: strobe sampled
        dut.i_wb_stb.value = 0
        await RisingEdge(self.clk)   # E2: mux registers, RX pop lands
        await RisingEdge(self.clk)   # E3: registered value readable
        data = int(dut.o_wb_data.value)
        await self._settle(1)
        dut.i_wb_cyc.value = 0
        await RisingEdge(self.clk)
        return data
