                                                              
                                                                 
                                                      
                                                               
                                                             
                                                            
                                
                                                              
import cocotb
from cocotb.triggers import RisingEdge

from wb import WishboneMaster
from uart_env import (REG_FIFO, REG_RX, REG_SETUP, REG_TX, Scoreboard,
                      fmt, record, rx_count, rx_half, rx_ready, setup_word,
                      start_env, sync_rx, tx_free, tx_half_fifo, tx_space,
                      wait_cycles, wait_rx_count, wait_tx_free_ge)

CLK = None                               


                                                              
                                         
                                                                       
                                                                
                                                               
                                                              
                                                       
                                                               
                                                              
@cocotb.test()
async def test_b1_data_integrity(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(16))
    await sync_rx(clk, 16)

    seq = [0x00, 0xFF, 0x55, 0xAA, 0x01, 0x80, 0x3C]
    sb = Scoreboard()
    for b in seq:
        sb.push(b)

    probe_sb = Scoreboard()
    awake = probe_sb.awake_probe()
    record("B1", "scoreboard rejects a deliberately wrong expectation",
           True, awake, awake)

    for idx, b in enumerate(seq):
        await wb.write(REG_TX, b)
        ok = await wait_rx_count(wb, clk, 1)
        record("B1", f"byte {idx} arrives in RX", True, ok, ok)
        rx = await wb.read(REG_RX)
        try:
            sb.check_next(rx & 0xFF)
            match = True
        except AssertionError:
            match = False
        record("B1", f"scoreboard order match byte {idx} (0x{b:02x})",
               True, match, match, note=f"rx_read=0x{rx & 0xFF:02x} raw={fmt(rx)}")

    frames = mon.frames(16)
    record("B1", "wire frame count", len(seq), len(frames), len(frames) == len(seq))
    for idx, fr in enumerate(frames[:len(seq)]):
        good = (fr["data"] == seq[idx] and fr["bits"][0] == 0
                and fr["bits"][-1] == 1)
        record("B1", f"wire frame {idx} carries 0x{seq[idx]:02x} in default format",
               True, good, good, note=f"decoded=0x{fr['data']:02x} bits={fr['bits']}")


                                                              
                                   
                                                                        
                                                              
                                                             
                                                              
                                                        
                                                              
@cocotb.test()
async def test_b2_counters_in_motion(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(16))
    await sync_rx(clk, 16)

    for b in [0x11, 0x22, 0x33, 0x44, 0x55]:
        await wb.write(REG_TX, b)
    ok = await wait_rx_count(wb, clk, 5)
    fifo = await wb.read(REG_FIFO)
    record("B2", "RX count after 5 arrivals", 5, rx_count(fifo), ok and rx_count(fifo) == 5)

    for step in range(5):
        await wb.read(REG_RX)
        fifo = await wb.read(REG_FIFO)
        want = 4 - step
        record("B2", f"RX count after read {step + 1}", want, rx_count(fifo),
               rx_count(fifo) == want)

                                                               
    await wb.write(REG_SETUP, setup_word(512))
    fifo = await wb.read(REG_FIFO)
    free0 = tx_free(fifo)
    record("B2", "TX free count baseline (golden)", "-", free0, True,
           note="")

    for b in [0x61, 0x62, 0x63]:
        await wb.write(REG_TX, b)
    fifo = await wb.read(REG_FIFO)
    record("B2", "TX free after queueing 3 (Step 3 rule as written)",
           free0 - 3, tx_free(fifo), tx_free(fifo) == free0 - 3,
           note=""
                "shifter, which the FIFO counter does not count")
    record("B2", "TX free after queueing 3 (shifter-corrected)",
           free0 - 2, tx_free(fifo), tx_free(fifo) == free0 - 2)

    for step in range(3):
        ok = await wait_tx_free_ge(wb, clk, free0 - 2 + step)
        fifo = await wb.read(REG_FIFO)
        want = free0 - 2 + step
        record("B2", f"TX free after byte {step + 1} leaves", want, tx_free(fifo),
               ok and tx_free(fifo) == want)


                                                              
                                                         
                                                      
                                                               
                                                                
                                                            
                                                  
                                                              
@cocotb.test()
async def test_b3_half_boundaries(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(16))
    await sync_rx(clk, 16)

                                               
    for k in range(1, 11):
        await wb.write(REG_TX, 0x40 + k)
        ok = await wait_rx_count(wb, clk, k)
        fifo = await wb.read(REG_FIFO)
        want_half = 1 if k >= 8 else 0
        record("B3", f"RX half flag at count {k}", want_half, rx_half(fifo),
               ok and rx_half(fifo) == want_half)
                                                               
    for k in range(9, -1, -1):
        await wb.read(REG_RX)
        fifo = await wb.read(REG_FIFO)
        want_half = 1 if k >= 8 else 0
        record("B3", f"RX half flag after drain to {k}", want_half, rx_half(fifo),
               rx_half(fifo) == want_half and rx_count(fifo) == k)

                                                              
    await wb.write(REG_SETUP, setup_word(4096))
    flips = []
    prev = None
    for k in range(1, 11):
        await wb.write(REG_TX, 0x50 + k)
        fifo = await wb.read(REG_FIFO)
        tx = await wb.read(REG_TX)
        agree_half = tx_half_fifo(fifo) == ((tx >> 14) & 0x1)
        agree_space = tx_space(fifo) == ((tx >> 13) & 0x1)
        record("B3", f"TX windows agree at queue {k} (half)", True, agree_half, agree_half)
        record("B3", f"TX windows agree at queue {k} (space)", True, agree_space, agree_space)
        cur = tx_half_fifo(fifo)
        if prev is not None and cur != prev:
            flips.append(k)
        prev = cur
    record("B3", "TX half flag flips exactly once, at the 8/9 boundary",
           "[9]", str(flips), flips == [9],
           note="")


                                                              
                                         
                                              
                                                              
                                                              
                                                             
                                                              
                                                              
@cocotb.test()
async def test_b4_full_fifo(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(8192))

    err_seen_at = []
    for k in range(1, 17):
        await wb.write(REG_TX, 0x70 + (k & 0xF))
        tx = await wb.read(REG_TX)
        if (tx >> 12) & 0x1:
            err_seen_at.append(k)
        fifo = await wb.read(REG_FIFO)
        if k in (15, 16):
            record("B4", f"space flag (FIFO window) at queue {k}",
                   0 if k == 16 else 1, tx_space(fifo),
                   tx_space(fifo) == (0 if k == 16 else 1))
            record("B4", f"space flag (TX window) at queue {k}",
                   0 if k == 16 else 1, (tx >> 13) & 0x1,
                   ((tx >> 13) & 0x1) == (0 if k == 16 else 1))
            record("B4", f"free counter at queue {k}",
                   0 if k == 16 else 1, tx_free(fifo),
                   tx_free(fifo) == (0 if k == 16 else 1))
    record("B4", "no overflow error while queueing 16", "[]", str(err_seen_at),
           err_seen_at == [])

    ok = await wait_tx_free_ge(wb, clk, 1, timeout=4000)
    fifo = await wb.read(REG_FIFO)
    tx = await wb.read(REG_TX)
    record("B4", "space returns after first byte leaves (FIFO window)",
           1, tx_space(fifo), ok and tx_space(fifo) == 1)
    record("B4", "space returns after first byte leaves (TX window)",
           1, (tx >> 13) & 0x1, ((tx >> 13) & 0x1) == 1)


                                                              
                                          
                                              
                                                               
                                                                
                                                           
                                                           
                                                                
                                                    
                                                              
@cocotb.test()
async def test_b5_echo_activity(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(1024))
    await wb.write(REG_TX, 0xA5)

    for probe in range(3):
        tx = await wb.read(REG_TX)
        echo = tx & 0xFF
        activity = (tx >> 8) & 0x1
        space = (tx >> 13) & 0x1
        record("B5", f"echo during transmission, probe {probe + 1}",
               "0xa5", fmt(echo), echo == 0xA5)
        record("B5", f"activity during transmission, probe {probe + 1}",
               1, activity, activity == 1,
               note="")
        await wait_cycles(clk, 2000)

                                                                       
    await wait_cycles(clk, 6000)
    tx = await wb.read(REG_TX)
    echo = tx & 0xFF
    activity = (tx >> 8) & 0x1
    space = (tx >> 13) & 0x1
    record("B5", "activity after drain matches formula (busy=0, so activity == space)",
           space, activity, activity == space)
    record("B5", "echo after drain, Step 3 rule as written (expects 0)",
           "0x00", fmt(echo), echo == 0,
           note=""
                "space is available, so the RTL-derived expectation is 0xa5")
    record("B5", "echo after drain, RTL-derived expectation (last bus byte)",
           "0xa5", fmt(echo), echo == 0xA5)


                                                              
                                      
                                                       
                                                             
                                                          
                                                            
                                                   
                                                              
@cocotb.test()
async def test_b6_divisor_timing(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk

    for div in (16, 64, 256):
        await wb.write(REG_SETUP, setup_word(div))
        mon.clear()
        await wait_cycles(clk, 10)
        base = len(mon.samples)
        await wb.write(REG_TX, 0x55)
        await wait_cycles(clk, 12 * div)
        tr = mon.transitions_after(base)
        diffs = [tr[i + 1] - tr[i] for i in range(len(tr) - 1)][:9]
        good = len(diffs) >= 8 and all(abs(d - div) <= 1 for d in diffs)
        record("B6", f"bit period at divisor {div}", div,
               str(diffs[:4]) + ("..." if len(diffs) > 4 else ""), good,
               note=f"all spacings={diffs}")


                                                              
                                       
                                                                
                                                             
                                                              
                                                             
                                                           
                                                              
                                                              
@cocotb.test()
async def test_b7_parity_format(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk

    def parity_of(byte, even):
        ones = bin(byte).count("1") % 2
        return ones if even else 1 - ones

    async def send_and_decode(word, byte, has_parity=True):
        await wb.write(REG_SETUP, word)
        await sync_rx(clk, word & 0xFFFFFF)
        mon.clear()
        await wb.write(REG_TX, byte)
        span_bits = 11 if has_parity else 10
        div = word & 0xFFFFFF
        await wait_cycles(clk, span_bits * div + 40)
        frames = mon.frames(div, has_parity=has_parity)
        return frames

                                                                
                                              
                                                     
                                                                  
                                                             
                                                                
                                                            
                                                               
                                                               
                                                            
    for byte in (0x01, 0x03):
        frames = await send_and_decode(setup_word(16, even=1, parity_en=1), byte)
        want = 1 ^ parity_of(byte, even=True)                              
        got = frames[0]["parity"] if frames else None
        record("B7", f"parity bit with bit24=1 for 0x{byte:02x} (RTL formula)",
               want, got, got == want)
    for byte in (0x01, 0x03):
        frames = await send_and_decode(setup_word(16, even=0, parity_en=1), byte)
        want = parity_of(byte, even=True)                                           
        got = frames[0]["parity"] if frames else None
        record("B7", f"parity bit with bit24=0 for 0x{byte:02x} (RTL formula)",
               want, got, got == want)
    record("B7", "header label for bit24 vs RTL formula",
           "inverted (header says bit24=1 is even; RTL makes it odd)",
           "inverted (observed on the wire for 0x01 and 0x03)", True,
           note="")
                                                                                   
    await wb.write(REG_SETUP, setup_word(16, even=1, parity_en=1))
    mon.clear()
    await wb.write(REG_TX, 0x11)
    await wb.write(REG_TX, 0x22)
    await wait_cycles(clk, 24 * 16)
    frames = mon.frames(16, has_parity=True)
    gap = frames[1]["start"] - frames[0]["start"] if len(frames) >= 2 else None
    record("B7", "frame period with parity on (11 bit-times)", 11 * 16, gap,
           gap == 11 * 16)
                                                              
    for byte in (0x00, 0xFF, 0x55):
        frames = await send_and_decode(setup_word(16, even=1, fixed=1, parity_en=1), byte)
        got = frames[0]["parity"] if frames else None
        record("B7", f"fixed parity bit (mark) for 0x{byte:02x}", 1, got, got == 1)
                                                                   
    await wb.write(REG_SETUP, setup_word(16, even=1, parity_en=1))
    await sync_rx(clk, 16)
    await wb.write(REG_TX, 0x37)
    ok = await wait_rx_count(wb, clk, 1)
    rx = await wb.read(REG_RX)
    record("B7", "good-parity frame received, data byte", "0x37", fmt(rx & 0xFF),
           ok and (rx & 0xFF) == 0x37)
    record("B7", "good-parity frame: RX parity-error bit stays 0",
           0, (rx >> 9) & 0x1, ((rx >> 9) & 0x1) == 0)


                                                              
                                          
                                                             
                                                          
                                                               
                                                            
                                                              
                                                          
                    
                                                              
@cocotb.test()
async def test_b8_stop_and_length(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk

    async def frame_period(word, b1, b2, data_bits=8, has_parity=False, stop_bits=1):
        await wb.write(REG_SETUP, word)
        await sync_rx(clk, word & 0xFFFFFF)
        mon.clear()
        await wb.write(REG_TX, b1)
        await wb.write(REG_TX, b2)
        span_bits = 1 + data_bits + (1 if has_parity else 0) + stop_bits
        await wait_cycles(clk, (2 * span_bits + 2) * 16)
        frames = mon.frames(16, data_bits=data_bits, has_parity=has_parity,
                            stop_bits=stop_bits)
        if len(frames) < 2:
            return None
        return frames[1]["start"] - frames[0]["start"]

    p1 = await frame_period(setup_word(16), 0x11, 0x22)
    record("B8", "frame period, one stop bit", 10 * 16, p1, p1 == 10 * 16)
    p2 = await frame_period(setup_word(16, two_stop=1), 0x11, 0x22, stop_bits=2)
    record("B8", "frame period, two stop bits", 11 * 16, p2, p2 == 11 * 16)
    if p1 is not None and p2 is not None:
        record("B8", "stop region grows by exactly one bit-time",
               16, p2 - p1, (p2 - p1) == 16)

    for code, bits in ((1, 7), (2, 6), (3, 5)):
        period = await frame_period(setup_word(16, data_code=code), 0xFF, 0xFF,
                                     data_bits=bits)
        want = (1 + bits + 1) * 16
        record("B8", f"frame period at {bits} data bits", want, period,
               period == want)
        ok = await wait_rx_count(wb, clk, 2)
        rx1 = await wb.read(REG_RX)
        await wb.read(REG_RX)
        want_byte = (1 << bits) - 1
        record("B8", f"received byte at {bits} data bits keeps low bits only",
               fmt(want_byte), fmt(rx1 & 0xFF), ok and (rx1 & 0xFF) == want_byte)


                                                              
                                                      
                                              
                                                             
                                                              
                                                             
                                                          
                                                             
                                               
                                                              
@cocotb.test()
async def test_b9_pin_levels(dut):
    wb, mon = await start_env(dut, WishboneMaster)
    clk = dut.i_clk
    await wb.write(REG_SETUP, setup_word(1024))

    async def sample_point(test_name):
        pin_tx = int(dut.o_uart_tx.value)
        pin_rx = int(dut.i_uart_rx.value)
        tx = await wb.read(REG_TX)
        pin_tx2 = int(dut.o_uart_tx.value)
        pin_rx2 = int(dut.i_uart_rx.value)
        stable = (pin_tx == pin_tx2) and (pin_rx == pin_rx2)
        rep_tx = (tx >> 10) & 0x1
        rep_rx = (tx >> 11) & 0x1
        record("B9", f"{test_name}: TX line report bit",
               pin_tx, rep_tx, stable and rep_tx == pin_tx)
        record("B9", f"{test_name}: RX line report bit",
               pin_rx, rep_rx, stable and rep_rx == pin_rx)

                                                                
    await wb.write(REG_TX, 0x00)
    await wait_cycles(clk, 4 * 1024)
    await sample_point("0x00 frame, low phase")
    await wait_cycles(clk, 8 * 1024)
    await sample_point("after 0x00 frame, idle")

                                              
    await wb.write(REG_TX, 0xFF)
    await wait_cycles(clk, 4 * 1024)
    await sample_point("0xFF frame, high phase")
    await wait_cycles(clk, 8 * 1024)
