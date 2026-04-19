from dataclasses import dataclass, field
from typing import Dict, Any

@dataclass
class Coverage:
    bins: Dict[str, int] = field(default_factory=dict)

    def hit(self, name: str):
        self.bins[name] = 1

    def score(self) -> float:
        if not self.bins:
            return 0.0
        return sum(self.bins.values()) / len(self.bins)

    def report(self) -> Dict[str, Any]:
        total = len(self.bins)
        hit = sum(self.bins.values())
        missed = sorted([k for k,v in self.bins.items() if v == 0])
        return {
            "total_bins": total,
            "hit_bins": hit,
            "missed_bins": missed,
            "coverage": (hit / total) if total else 0.0,
        }

def make_uart_coverage_template():
    c = Coverage()
    # Setup bins
    for d in ["div16", "div64", "div256"]:
        c.bins[f"setup:{d}"] = 0
    for p in ["none"]:
        c.bins[f"setup:parity:{p}"] = 0

    # Stimulus bins
    for b in ["00", "ff", "55", "aa"]:
        c.bins[f"txbyte:{b}"] = 0
        c.bins[f"rxbyte:{b}"] = 0

    c.bins["tx:random_sent"] = 0
    c.bins["rx:random_received"] = 0
    c.bins["status:tx_busy_seen"] = 0
    c.bins["status:rx_valid_seen"] = 0
    c.bins["loopback:works"] = 0
    return c
