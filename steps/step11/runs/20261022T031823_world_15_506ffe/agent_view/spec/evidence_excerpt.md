# Evidence table excerpt (provided with this DUT)

| Row | Item | Expected behavior |
|---|---|---|
| 2 | SETUP parity select (bit 24) | 1 = even parity, 0 = odd; the transmitter and receiver use the same convention, so loopback frames with parity on are accepted by the receiver. |
| 18 | RX parity-error flag (bit 9) | Sticky: sets when a frame arrives with bad parity and stays set until cleared. Readable in the RX register at any time. |
| 19 | RX framing-error flag (bit 10) | Sticky: sets when a frame arrives with a bad stop bit and stays set until cleared. Readable in the RX register at any time. |
