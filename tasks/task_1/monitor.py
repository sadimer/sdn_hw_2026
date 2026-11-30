"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


def counter_growth(before, now):
    if before is None:
        return 0, 0
    if now.packets < before.packets or now.bytes < before.bytes:
        return 0, 0
    if before.duration is not None and now.duration is not None and now.duration < before.duration:
        return 0, 0
    return now.packets - before.packets, now.bytes - before.bytes


class FlowRateTracker:
    def __init__(self):
        self.snapshots = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self.snapshots.pop(dpid, None)

    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        """Return per-source cumulative counters and latest pps/bps.

        Rules:
        * First snapshot is a baseline (pps=bps=0).
        * Rate = delta packets/time, delta bytes*8/time.
        * Sum traffic across multiple flows of the same src_ip.
        * A newly installed flow must NOT cause a false traffic spike.
        * Handle flow deletion, counter resets and non-increasing timestamps.
        * Do not mix different switch DPIDs.
        """
        previous = self.snapshots.get(dpid)
        self.snapshots[dpid] = {"time": timestamp, "flows": {f.flow_id: f for f in flows}}
        if previous is None:
            seconds = 0.0
            old_flows = {}
        else:
            seconds = timestamp - previous["time"]
            old_flows = previous["flows"]

        totals = {}
        growth = {}
        for flow in flows:
            packets, nbytes = totals.get(flow.src_ip, (0, 0))
            totals[flow.src_ip] = (packets + flow.packets, nbytes + flow.bytes)

            new_packets, new_bytes = counter_growth(old_flows.get(flow.flow_id), flow)
            packets, nbytes = growth.get(flow.src_ip, (0, 0))
            growth[flow.src_ip] = (packets + new_packets, nbytes + new_bytes)

        rates = {}
        for src_ip, (packets, nbytes) in totals.items():
            new_packets, new_bytes = growth[src_ip]
            if seconds > 0:
                rates[src_ip] = SourceRate(packets, nbytes, new_packets / seconds, new_bytes * 8 / seconds)
            else:
                rates[src_ip] = SourceRate(packets, nbytes, 0.0, 0.0)
        return rates
