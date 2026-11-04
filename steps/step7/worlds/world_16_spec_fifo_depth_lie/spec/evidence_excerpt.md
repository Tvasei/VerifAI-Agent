# Evidence table excerpt (provided with this DUT)

| Row | Item | Expected behavior |
|---|---|---|
| 13 | RX FIFO count | Exact at every fill level up to the full depth of 16 bytes. |
| 21 | RX FIFO error | Asserts when a byte arrives at an already-full FIFO - that is, on the 17th byte of an unread burst of 17. |
