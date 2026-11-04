                                                              
                                                    
                                                            
                                    
                                                                 
                                                                
                                                              
                                                          
                                
                                                              
import json
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

REG_SETUP = 0
REG_FIFO = 1
REG_RX = 2
REG_TX = 3

RESULTS_PATH = os.environ.get("RESULTS_JSON", "tier_c_results.json")

                                                                
                                                        
STATE = {"gen": 0, "loopback": True}


def make_clock(dut):
    try:
        return Clock(dut.i_clk, 10, unit="ns")
    except TypeError:
        return Clock(dut.i_clk, 10, units="ns")


def record(test_id, name, expected, observed, passed, note=""):
                                                                
                                                         
    entry = {
        "test": test_id,
        "check": name,
        "expected": expected,
        "observed": observed,
        "passed": bool(passed),
        "note": note,
    }
    data = []
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH) as f:
            data = json.load(f)
    data.append(entry)
    with open(RESULTS_PATH, "w") as f:
        json.dump(data, f, indent=2)
    status = "PASS" if passed else "FAIL"
    cocotb.log.info(f"[{test_id}] {name}: expected={expected} observed={observed} -> {status} {note}")


def fmt(v):
    return f"0x{v & 0xFFFFFFFF:08x}"


async def wait_cycles(clk, n):
    for _ in range(n):
        await RisingEdge(clk)


                                                              
                                                            
                                                   
                                                              
class WireMonitor:
    def __init__(self, dut):
        self.dut = dut
        self.samples = []

    async def run(self, gen):
        while STATE["gen"] == gen:
            await RisingEdge(self.dut.i_clk)
            try:
                self.samples.append(int(self.dut.o_uart_tx.value))
            except ValueError:
                self.samples.append(1)

    def clear(self):
        self.samples = []

    def frames(self, divisor, data_bits=8, has_parity=False, stop_bits=1):
                                                           
        s = self.samples
        n = len(s)
        span_bits = 1 + data_bits + (1 if has_parity else 0) + stop_bits
        span = span_bits * divisor
        out = []
        i = 1
        while i < n:
            if s[i - 1] == 1 and s[i] == 0:
                start = i
                if start + span > n:
                    break

                def bit_at(k):
                    return s[start + int((k + 0.5) * divisor)]

                bits = [bit_at(k) for k in range(span_bits)]
                data = 0
                for j in range(data_bits):
                    data |= bits[1 + j] << j
                out.append({
                    "start": start,
                    "bits": bits,
                    "data": data,
                    "parity": bits[1 + data_bits] if has_parity else None,
                    "span": span,
                })
                i = start + span - divisor // 2
            else:
                i += 1
        return out

    def transitions_after(self, cycle, count=64):
                                                                              
        s = self.samples
        tr = []
        i = max(1, cycle)
        while i < len(s) and len(tr) < count:
            if s[i] != s[i - 1]:
                tr.append(i)
            i += 1
        return tr


async def _loopback(dut, gen):
                                                                   
    while STATE["gen"] == gen:
        await FallingEdge(dut.i_clk)
        if STATE["loopback"]:
            try:
                dut.i_uart_rx.value = int(dut.o_uart_tx.value)
            except ValueError:
                dut.i_uart_rx.value = 1


async def wait_tx_idle(dut, clk, timeout=400000):
                                                            
                                                                 
                                                                
                                                                 
                                                                
                                                        
                                                          
                                                     
    quiet = 0
    for _ in range(timeout):
        await RisingEdge(clk)
        try:
            busy = int(dut.tx_busy.value)
        except Exception:
            busy = int(dut.o_uart_tx.value) == 0
        if busy == 0:
            quiet += 1
            if quiet >= 16:
                return True
        else:
            quiet = 0
    return False


async def start_env(dut, wb_master, loopback=True):
                                                           
                                                             
                                                
    STATE["gen"] += 1
    gen = STATE["gen"]
    STATE["loopback"] = loopback
    cocotb.start_soon(make_clock(dut).start())
    mon = WireMonitor(dut)
    cocotb.start_soon(mon.run(gen))
    cocotb.start_soon(_loopback(dut, gen))
    dut.i_uart_rx.value = 1
    dut.i_cts_n.value = 0
    dut.i_reset.value = 1
    wb = wb_master(dut, dut.i_clk)
    await wb.reset_bus()
    await wait_cycles(dut.i_clk, 5)
    dut.i_reset.value = 0
    await wait_cycles(dut.i_clk, 5)
    await wait_tx_idle(dut, dut.i_clk)
    mon.clear()
    return wb, mon


def setup_word(divisor, even=0, fixed=0, parity_en=0, two_stop=0,
               data_code=0, ignore_fc=0):
                                                    
                                                       
    return (divisor | (even << 24) | (fixed << 25) | (parity_en << 26)
            | (two_stop << 27) | (data_code << 28) | (ignore_fc << 30))


                                                              
                                                             
                                                              
def rx_count(fifo):
    return (fifo >> 2) & 0xF


def rx_ready(fifo):
    return fifo & 0x1


def rx_half(fifo):
    return (fifo >> 1) & 0x1


def tx_free(fifo):
    return (fifo >> 18) & 0xF


def tx_space(fifo):
    return (fifo >> 16) & 0x1


def tx_half_fifo(fifo):
    return (fifo >> 17) & 0x1


                                                              
                                                              
                                                           
                                                              
class Scoreboard:
    def __init__(self):
        self.expected = []

    def push(self, byte):
        self.expected.append(byte & 0xFF)

    def check_next(self, got):
        exp = self.expected.pop(0)
        if exp != (got & 0xFF):
            raise AssertionError(
                f"scoreboard mismatch: expected 0x{exp:02x}, got 0x{got & 0xFF:02x}")
        return True

    def awake_probe(self):
                                                                  
                                                                    
        self.push(0xA5)
        try:
            self.check_next(0x5A)
        except AssertionError:
            return True
        return False


async def sync_rx(clk, divisor):
                                                             
                                                          
                                                               
                                                             
                                                              
                                                              
    await wait_cycles(clk, 16 * divisor + 60)


async def wait_rx_count(wb, clk, target, timeout=400):
                                                                 
    for _ in range(timeout):
        fifo = await wb.read(REG_FIFO)
        if rx_count(fifo) >= target:
            return True
        await wait_cycles(clk, 20)
    return False


async def wait_tx_free_ge(wb, clk, target, timeout=2000):
    for _ in range(timeout):
        fifo = await wb.read(REG_FIFO)
        if tx_free(fifo) >= target:
            return True
        await wait_cycles(clk, 40)
    return False


                                                              
                                                            
                                                             
                                                   
                                                              
from cocotb.triggers import RisingEdge as _RE


class RxDriver:
    """Drives the DUT's RX pin directly, one bit-time at a time.

    Used with loopback OFF. The line idles high. All timings are
    in DUT clock cycles (the divisor IS the bit time).
    """

    def __init__(self, dut, clk):
        self.dut = dut
        self.clk = clk

    async def _hold(self, value, cycles):
        self.dut.i_uart_rx.value = value
        await wait_cycles(self.clk, cycles)

    async def send_frame(self, byte, divisor, data_bits=8, parity_bit=None,
                         stop_bits=1, stop_value=1):
        await self._hold(0, divisor)                                  
        for j in range(data_bits):
            await self._hold((byte >> j) & 1, divisor)                      
        if parity_bit is not None:
            await self._hold(parity_bit, divisor)                      
        await self._hold(stop_value, divisor * stop_bits)               
        self.dut.i_uart_rx.value = 1                                     

    async def idle(self, cycles):
        await self._hold(1, cycles)

    async def break_start(self):
        self.dut.i_uart_rx.value = 0

    async def break_end(self):
        self.dut.i_uart_rx.value = 1


async def watch_rx_fifo_err(dut, clk, cycles, flag):
                                                             
                                                               
                                                        
    for _ in range(cycles):
        await _RE(clk)
        try:
            if int(dut.rx_fifo_err.value) == 1:
                flag["seen"] = True
        except Exception:
            pass


def good_parity_bit(byte, bit24):
                                                                      
    return bit24 ^ (bin(byte).count("1") % 2)


async def watch_path(dut, path, cycles, flag):
                                                               
                                                                
                                                                 
                                                                
    obj = dut
    for part in path.split("."):
        obj = getattr(obj, part)
    for _ in range(cycles):
        await _RE(dut.i_clk)
        try:
            if int(obj.value) == 1:
                flag["seen"] = True
        except Exception:
            pass


def rx_parity_bit(byte, bit24):
                                                              
                                                            
                                                             
                                   
    return 1 ^ (bit24 ^ (bin(byte).count("1") % 2))
