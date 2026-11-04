# Step 4 Wishbone master — same protocol timing as the original project,
# plus byte-select (sel) support, which the original master never drove.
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

    async def write(self, addr, data, sel=0xF):
        dut = self.dut
        dut.i_wb_addr.value = addr
        dut.i_wb_data.value = data
        dut.i_wb_sel.value = sel
        dut.i_wb_we.value = 1
        dut.i_wb_cyc.value = 1
        dut.i_wb_stb.value = 1
        while True:
            await RisingEdge(self.clk)
            if int(dut.o_wb_ack.value) == 1:
                break
        dut.i_wb_cyc.value = 0
        dut.i_wb_stb.value = 0
        dut.i_wb_we.value = 0
        dut.i_wb_sel.value = 0
        await RisingEdge(self.clk)

    async def read(self, addr):
        dut = self.dut
        dut.i_wb_addr.value = addr
        dut.i_wb_sel.value = 0xF
        dut.i_wb_we.value = 0
        dut.i_wb_cyc.value = 1
        dut.i_wb_stb.value = 1
        while True:
            await RisingEdge(self.clk)
            if int(dut.o_wb_ack.value) == 1:
                break
        data = int(dut.o_wb_data.value)
        dut.i_wb_cyc.value = 0
        dut.i_wb_stb.value = 0
        await RisingEdge(self.clk)
        return data
