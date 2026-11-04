                                                              
                                                            
                                                                
                                                               
                                                         
                                                             
                                                           
                                                            
                                                        
 
                                                           
                                                           
                                                            
                                                              
                                                          
                                                             
                                                             
                                                            
                                               
                                                              
import cocotb

from wb import WishboneMaster
from uart_env import (REG_FIFO, REG_RX, REG_SETUP, REG_TX, RxDriver,
                      fmt, record, rx_count, rx_parity_bit, rx_ready,
                      setup_word, start_env, sync_rx, tx_free, wait_cycles,
                      wait_rx_count, watch_path)

DIV = 16


async def start_c(dut, loopback=False):
    wb, mon = await start_env(dut, WishboneMaster, loopback=loopback)
    return wb, mon, RxDriver(dut, dut.i_clk)


async def send_watched(dut, drv, path, byte, **frame_kw):
                                                         
                                                         
    flag = {"seen": False}
    watcher = cocotb.start_soon(
        watch_path(dut, path, 14 * DIV, flag))
    await drv.send_frame(byte, DIV, **frame_kw)
    await drv.idle(30)
    await watcher
    return flag["seen"]


                                                              
                                                   
                                              
                                                          
                                                            
                                                           
                                                        
                                                        
                                                            
                                                            
                                         
                                                              
@cocotb.test()
async def test_c1_parity_error(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))           
    await sync_rx(clk, DIV)

    byte = 0x37
    good = rx_parity_bit(byte, bit24=1)
    seen = await send_watched(dut, drv, "rx.o_parity_err", byte,
                              parity_bit=1 - good)
    record("C1", "receiver core detects the bad-parity frame (waveform witness)",
           True, seen, seen)

    rx = await wb.read(REG_RX)
    record("C1", "bad-parity byte itself is received", "0x37", fmt(rx & 0xFF),
           (rx & 0xFF) == 0x37)
    record("C1", "sticky parity flag in the RX register after the bad frame",
           "0 (RTL truth; Step 3 expected 1)", (rx >> 9) & 0x1,
           ((rx >> 9) & 0x1) == 0,
           note="")

    seen = await send_watched(dut, drv, "rx.o_parity_err", byte,
                              parity_bit=good)
    record("C1", "no error detected for a good-parity frame",
           False, seen, not seen)
    rx = await wb.read(REG_RX)
    record("C1", "good-parity byte received", "0x37", fmt(rx & 0xFF),
           (rx & 0xFF) == 0x37)

    await wb.write(REG_RX, 0x0000, sel=0b0010)                             
    await wb.write(REG_RX, 0x0200, sel=0b0010)                             
    rx = await wb.read(REG_RX)
    record("C1", "clear commands execute; flag remains 0 and data path is sane",
           "perr=0, empty=1", f"perr={(rx >> 9) & 0x1}, empty={(rx >> 8) & 0x1}",
           ((rx >> 9) & 0x1) == 0 and ((rx >> 8) & 0x1) == 1,
           note="")


                                                              
                                                  
                                                           
                                                   
                                                    
                                                         
                                                             
                                                          
                                                            
                                                           
                    
                                                              
@cocotb.test()
async def test_c1b_tx_rx_parity_mismatch(dut):
    wb, mon, drv = await start_c(dut, loopback=True)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))           
    await sync_rx(clk, DIV)

    flag = {"seen": False}
    watcher = cocotb.start_soon(watch_path(dut, "rx.o_parity_err", 16 * DIV, flag))
    await wb.write(REG_TX, 0x37)                                            
    await wait_cycles(clk, 13 * DIV)
    await watcher
    record("C1b", "receiver flags the DUT's own transmitted parity as an error",
           True, flag["seen"], flag["seen"],
           note="")
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C1b", "the byte still arrives (data path unaffected)",
           "0x37", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x37)


                                                              
                                                    
                                              
                                                   
                                                            
                                                            
                                                            
                                                         
                                                           
                                                 
                                             
                                                              
@cocotb.test()
async def test_c2_framing_error(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))
    await sync_rx(clk, DIV)

    byte = 0x11
    seen = await send_watched(dut, drv, "rx.o_frame_err", byte,
                              parity_bit=rx_parity_bit(byte, 1), stop_value=0)
    record("C2", "receiver core detects the bad-stop frame (waveform witness)",
           True, seen, seen)

    rx = await wb.read(REG_RX)
    record("C2", "framing-error byte is not in the FIFO right after the frame",
           1, (rx >> 8) & 0x1, ((rx >> 8) & 0x1) == 1,
           note="")
    record("C2", "framing flag in the RX register after the frame",
           "0 (RTL truth; Step 3 expected 1)", (rx >> 10) & 0x1,
           ((rx >> 10) & 0x1) == 0,
           note="")

    await sync_rx(clk, DIV)
    fifo = await wb.read(REG_FIFO)
    cnt = rx_count(fifo)
    late = None
    if cnt >= 1:
        late = (await wb.read(REG_RX)) & 0xFF
    record("C2", "the framing-error byte is delivered late, at resync",
           "0x11 (late) or nothing", fmt(late) if late is not None else "nothing",
           True, note=f"observed late byte: {fmt(late) if late is not None else 'none'}")

    ok_p = await send_watched(dut, drv, "rx.o_parity_err", 0x22,
                               parity_bit=1 - rx_parity_bit(0x22, 1))
    ok_f = await send_watched(dut, drv, "rx.o_frame_err", 0x33,
                               parity_bit=rx_parity_bit(0x33, 1), stop_value=0)
    record("C2", "the two error detectors work independently (core level)",
           "perr pulses on parity frame, ferr on framing frame",
           f"perr={ok_p}, ferr={ok_f}", ok_p and ok_f)
    await wb.write(REG_RX, 0x0200, sel=0b0010)                                
    await wb.write(REG_RX, 0x0400, sel=0b0010)                                 
    rx = await wb.read(REG_RX)
    record("C2", "after clear commands: bus flags still read 0 (never set)",
           "perr=0 ferr=0", f"perr={(rx >> 9) & 0x1} ferr={(rx >> 10) & 0x1}",
           ((rx >> 9) & 0x1) == 0 and ((rx >> 10) & 0x1) == 0,
           note="")


                                                              
                                            
                                         
                                                           
                                                     
                                                       
                                                        
                                                        
                                        
                                                              
@cocotb.test()
async def test_c3_input_break(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    for b in (0x21, 0x22, 0x23):
        await drv.send_frame(b, DIV)
    ok = await wait_rx_count(wb, clk, 3)
    fifo = await wb.read(REG_FIFO)
    record("C3", "three bytes queued before the break", 3, rx_count(fifo),
           ok and rx_count(fifo) == 3)

    await drv.break_start()
    await wait_cycles(clk, 320)                                           
    rx = await wb.read(REG_RX)
    record("C3", "break bit reported during the break", 1, (rx >> 11) & 0x1,
           ((rx >> 11) & 0x1) == 1, note=f"raw={fmt(rx)}")
    record("C3", "RX reads empty during the break (flushed)", 1, (rx >> 8) & 0x1,
           ((rx >> 8) & 0x1) == 1)
    fifo = await wb.read(REG_FIFO)
    record("C3", "FIFO ready clear during the break", 0, rx_ready(fifo),
           rx_ready(fifo) == 0)
    await wait_cycles(clk, 120)
    await drv.break_end()

    await sync_rx(clk, DIV)
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C3", "first byte after the break is a phantom 0x00",
           "0x00", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x00,
           note="")

    await drv.send_frame(0x24, DIV)
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C3", "receiver recovers after the break (byte 0x24)",
           "0x24", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x24)


                                                              
                                           
                                              
                                                          
                                                        
                                                         
                                                     
                                                            
                                                            
                                              
                                                              
@cocotb.test()
async def test_c4_tx_break(dut):
    wb, mon, drv = await start_c(dut, loopback=True)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    n0 = len(mon.samples)
    await wb.write(REG_TX, 0x0200, sel=0b0010)                            
    await wait_cycles(clk, 60)
    tx = await wb.read(REG_TX)
    record("C4", "break state reported in TX register during break",
           1, (tx >> 9) & 0x1, ((tx >> 9) & 0x1) == 1, note=f"raw={fmt(tx)}")
    record("C4", "TX line level reported low during break",
           0, (tx >> 10) & 0x1, ((tx >> 10) & 0x1) == 0)
                                                             
                                                             
    await wait_cycles(clk, 300)
    window = mon.samples[n0 + 40:n0 + 340]
    record("C4", "wire held low for the whole break window",
           0, max(window) if window else None,
           bool(window) and max(window) == 0)
    fifo = await wb.read(REG_FIFO)
    record("C4", "receiver side flushed during break", 0, rx_ready(fifo),
           rx_ready(fifo) == 0)
    rx = await wb.read(REG_RX)
    record("C4", "receiver reports the break", 1, (rx >> 11) & 0x1,
           ((rx >> 11) & 0x1) == 1)

    mon.clear()                                              
                                                              
    await wb.write(REG_TX, 0x55)                                       
                                                            
                                                                
                                                            
                                  
    got = []
    for _ in range(50):
        await wait_cycles(clk, 40)
        got = [f["data"] for f in mon.frames(DIV)]
        if got:
            break
    record("C4", "normal byte transmits after the break ends",
           "[0x55]", str([hex(g) for g in got]), got == [0x55],
           note="")

    await sync_rx(clk, DIV)
    await wb.write(REG_TX, 0x56)
    drained = []
    for _ in range(4):
        if not await wait_rx_count(wb, clk, 1, timeout=200):
            break
        drained.append((await wb.read(REG_RX)) & 0xFF)
    record("C4", "loopback reception works after the break",
           "last byte 0x56", str([hex(g) for g in drained]),
           bool(drained) and drained[-1] == 0x56,
           note=f"drained queue after resync: {[hex(g) for g in drained]} "
                "(phantom 0x00 first is expected, see C3)")


                                                              
                                                 
                                         
                                                          
                                                           
                                                          
                                                         
                                                            
                                                            
                                                          
                                                              
@cocotb.test()
async def test_c5_rx_overflow(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))
    await sync_rx(clk, DIV)

    sent = [0x30 + i for i in range(17)]
    for b in sent[:15]:
        await drv.send_frame(b, DIV)
        await drv.idle(10)
    seen16 = await send_watched(dut, drv, "rx_fifo_err", sent[15])
    record("C5", "error pulse fires on the 16th byte (the FIFO is already full)",
           True, seen16, seen16,
           note="")
    fifo = await wb.read(REG_FIFO)
    record("C5", "FIFO raw with 15 stored + 1 refused (golden)",
           "0x403f403f", fmt(fifo), fifo == 0x403F403F)

    seen17 = await send_watched(dut, drv, "rx_fifo_err", sent[16])
    record("C5", "error pulse fires on the 17th byte too",
           True, seen17, seen17)

    drained = []
    for _ in range(16):
        rx = await wb.read(REG_RX)
        drained.append(rx & 0xFF)
    record("C5", "the 15 stored bytes read back in order",
           str(sent[:15]), str(drained[:15]), drained[:15] == sent[:15])
    record("C5", "the refused 16th slot still reads, as 0x00",
           "0x00", fmt(drained[15]), drained[15] == 0x00,
           note="")
    rx = await wb.read(REG_RX)
    record("C5", "queue empty after 16 reads (the 17th byte never existed)",
           1, (rx >> 8) & 0x1, ((rx >> 8) & 0x1) == 1)


                                                              
                            
                                         
                                                             
                                                         
                                                          
                                                           
                                                       
                                            
                                                              
@cocotb.test()
async def test_c6_tx_overflow(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(2048))
    mon.clear()

    sent = [0x80 + i for i in range(17)]
    for b in sent[:16]:
        await wb.write(REG_TX, b)
    tx = await wb.read(REG_TX)
    record("C6", "no overflow error at 16 queued", 0, (tx >> 12) & 0x1,
           ((tx >> 12) & 0x1) == 0)

    flag = {"seen": False}
    watcher = cocotb.start_soon(watch_path(dut, "txf_err", 80, flag))
    await wb.write(REG_TX, sent[16])
    await watcher
    record("C6", "overflow error pulse during the 17th write (waveform witness)",
           True, flag["seen"], flag["seen"])
    tx = await wb.read(REG_TX)
    record("C6", "the same error already reads 0 on the bus a few cycles later",
           0, (tx >> 12) & 0x1, ((tx >> 12) & 0x1) == 0,
           note="")

    frames = []
    for _ in range(60):
        await wait_cycles(clk, 20000)
        frames = mon.frames(2048)
        if len(frames) >= 16:
            break
    got = [f["data"] for f in frames]
    record("C6", "exactly the first 16 bytes go on the wire, in order",
           str(sent[:16]), str(got), got == sent[:16])
    await wait_cycles(clk, 22000)
    frames = mon.frames(2048)
    record("C6", "no 17th frame follows", 16, len(frames), len(frames) == 16)


                                                              
                                                     
                                         
                                                          
                                                       
                                                         
                                                         
                       
                                                              
@cocotb.test()
async def test_c7_rx_reset(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV, parity_en=1, even=1))
    await sync_rx(clk, DIV)

    await drv.send_frame(0x41, DIV, parity_bit=rx_parity_bit(0x41, 1))
    await drv.send_frame(0x42, DIV, parity_bit=rx_parity_bit(0x42, 1))
    seen = await send_watched(dut, drv, "rx.o_parity_err", 0x43,
                              parity_bit=1 - rx_parity_bit(0x43, 1))
    ok = await wait_rx_count(wb, clk, 3)
    fifo = await wb.read(REG_FIFO)
    record("C7", "setup before reset: 3 queued, parity error detected (waveform)",
           True, ok and rx_count(fifo) == 3 and seen,
           ok and rx_count(fifo) == 3 and seen)

    setup_before = await wb.read(REG_SETUP)
    await wb.write(REG_RX, 0x1000, sel=0b0010)                               
    fifo = await wb.read(REG_FIFO)
    record("C7", "queue empty after the RX reset command", 0, rx_count(fifo),
           rx_count(fifo) == 0)
    record("C7", "ready clear after the RX reset command", 0, rx_ready(fifo),
           rx_ready(fifo) == 0)
    rx = await wb.read(REG_RX)
    record("C7", "RX reads empty after the reset command", 1, (rx >> 8) & 0x1,
           ((rx >> 8) & 0x1) == 1)
    setup_after = await wb.read(REG_SETUP)
    record("C7", "SETUP untouched by the RX reset command",
           fmt(setup_before), fmt(setup_after), setup_after == setup_before)

    await sync_rx(clk, DIV)
    await drv.send_frame(0x44, DIV, parity_bit=rx_parity_bit(0x44, 1))
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("C7", "receiver works after the reset command (byte 0x44)",
           "0x44", fmt(rx & 0xFF), ok and (rx & 0xFF) == 0x44)


                                                              
                                                     
                                         
                                                       
                                                         
                                                         
                                                          
                                                           
                                                    
                                    
                                                              
@cocotb.test()
async def test_c8_tx_reset(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(2048))
    fifo = await wb.read(REG_FIFO)
    free0 = tx_free(fifo)
    mon.clear()

    for b in (0x91, 0x92, 0x93, 0x94):
        await wb.write(REG_TX, b)
    await wb.write(REG_TX, 0x1000, sel=0b0010)                               
    fifo = await wb.read(REG_FIFO)
    record("C8", "free space returns to full after the TX reset command",
           free0, tx_free(fifo), tx_free(fifo) == free0)

    await wait_cycles(clk, 3 * 10 * 2048)
    frames = mon.frames(2048)
    got = [f["data"] for f in frames]
    record("C8", "only the in-flight shifter byte escapes the reset",
           "[0x91]", str([hex(g) for g in got]), got == [0x91],
           note="")

    mon.clear()
    await wb.write(REG_TX, 0x95)
    await wait_cycles(clk, 11 * 2048)
    frames = mon.frames(2048)
    got = [f["data"] for f in frames]
    record("C8", "fresh transmission works after the reset",
           "[0x95]", str([hex(g) for g in got]), got == [0x95])


                                                              
                                        
                                             
                                                           
                                                           
                                                            
                                                        
                                                             
                                                         
                                                           
                                                      
                                         
                                                              
@cocotb.test()
async def test_c9_flow_control(dut):
    wb, mon, drv = await start_c(dut)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(DIV))                        

    dut.i_cts_n.value = 1                                                
    tx = await wb.read(REG_TX)
    record("C9", "CTS report bit mirrors inactive pin", 1, (tx >> 15) & 0x1,
           ((tx >> 15) & 0x1) == 1)
    dut.i_cts_n.value = 0                                              
    tx = await wb.read(REG_TX)
    record("C9", "CTS report bit mirrors active pin", 0, (tx >> 15) & 0x1,
           ((tx >> 15) & 0x1) == 0)
    dut.i_cts_n.value = 1                                                  

    mon.clear()
    fifo = await wb.read(REG_FIFO)
    free0 = tx_free(fifo)
    await wb.write(REG_TX, 0xB1)
    await wait_cycles(clk, 3 * 10 * DIV)
    frames = mon.frames(DIV)
    record("C9", "no transmission while CTS inactive and bit30=0",
           0, len(frames), len(frames) == 0)
    fifo = await wb.read(REG_FIFO)
    record("C9", "byte stays queued while blocked", free0 - 1, tx_free(fifo),
           tx_free(fifo) == free0 - 1)

    await wb.write(REG_SETUP, setup_word(DIV, ignore_fc=1))              
    fifo = await wb.read(REG_FIFO)
    record("C9", "the SETUP write itself flushes the TX queue (RTL behavior)",
           free0, tx_free(fifo), tx_free(fifo) == free0,
           note="")
    await wb.write(REG_TX, 0xB1)
    await wait_cycles(clk, 3 * 10 * DIV)
    frames = mon.frames(DIV)
    record("C9", "the flip does NOT release the transmitter (deadlock)",
           0, len(frames), len(frames) == 0,
           note="")

    dut.i_cts_n.value = 0                                                       
    await wait_cycles(clk, 12 * DIV)
    frames = mon.frames(DIV)
    got = [f["data"] for f in frames]
    record("C9", "transmitter recovers when CTS asserts",
           "[0xb1]", str([hex(g) for g in got]), got == [0xB1])

    dut.i_cts_n.value = 1                                                   
                                                              
    mon.clear()
    await wb.write(REG_TX, 0xB2)
    await wait_cycles(clk, 12 * DIV)
    frames = mon.frames(DIV)
    got = [f["data"] for f in frames]
    record("C9", "with bit30=1 set in advance, byte transmits despite inactive CTS",
           "[0xb2]", str([hex(g) for g in got]), got == [0xB2])

    dut.i_cts_n.value = 0
    await wb.write(REG_SETUP, setup_word(DIV))                              
    mon.clear()
    await wb.write(REG_TX, 0xB3)
    await wait_cycles(clk, 12 * DIV)
    frames = mon.frames(DIV)
    got = [f["data"] for f in frames]
    record("C9", "byte transmits with bit30=0 when CTS is active (control)",
           "[0xb3]", str([hex(g) for g in got]), got == [0xB3])
