"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self.previous = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self.previous.pop(dpid, None)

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
        last_time, last_flows = self.previous.get(dpid, (timestamp, {}))
        passed = timestamp - last_time
        rates = {}
        for flow in flows:
            pps = bps = 0.0
            old = last_flows.get(flow.flow_id)
            if old is not None and passed > 0:
                restarted = (flow.duration is not None and old.duration is not None
                             and flow.duration < old.duration)
                if not restarted:
                    pps = max(0, flow.packets - old.packets) / passed
                    bps = 8 * max(0, flow.bytes - old.bytes) / passed

            total = rates.get(flow.src_ip, SourceRate(0, 0, 0, 0))
            rates[flow.src_ip] = SourceRate(total.packets + flow.packets, 
                                            total.bytes + flow.bytes, total.pps + pps, total.bps + bps)
        if dpid not in self.previous or passed > 0:
            self.previous[dpid] = timestamp, {flow.flow_id: flow for flow in flows}
        return rates
