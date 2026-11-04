                                                              
                                                   
                                                                 
 
                                                              
                                                               
                                                              
                                                                
                                                               
                                                        
                                                               
                                                               
 
                                                                 
                                                              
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
        await RisingEdge(self.clk)                             
        dut.i_wb_stb.value = 0
        await self._settle()                                                   
        dut.i_wb_cyc.value = 0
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
        await RisingEdge(self.clk)                       
        dut.i_wb_stb.value = 0
        await RisingEdge(self.clk)                                    
        await RisingEdge(self.clk)                                  
        data = int(dut.o_wb_data.value)
        await self._settle(1)
        dut.i_wb_cyc.value = 0
        await RisingEdge(self.clk)
        return data
