"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # TODO: store previous samples independently for each datapath.
        self._previous = dict()

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        # TODO
        self._previous.pop(dpid, None)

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
        # TODO: implement the algorithm. Returning {} is intentional.
        rates = {}

        dt = 0
        if self._previous.get(dpid) is not None:
            dt = timestamp - self._previous[dpid]["timestamp"]

        for flowCounter in flows:
            if rates.get(flowCounter.src_ip) is None:
                rates[flowCounter.src_ip] = {
                    "packets": 0,
                    "bytes": 0,
                    "pps": 0.0,
                    "bps": 0.0,
                }
            rates[flowCounter.src_ip]["packets"] += flowCounter.packets
            rates[flowCounter.src_ip]["bytes"] += flowCounter.bytes
            if self._previous.get(dpid) is None:
                continue

            if dt > 0 and self._previous[dpid]["flows"].get(flowCounter.flow_id) is not None:
                old_flow = self._previous[dpid]["flows"].get(flowCounter.flow_id)
                if old_flow.duration is None or flowCounter.duration is None or old_flow.duration <= flowCounter.duration:
                    if (flowCounter.packets - old_flow.packets >= 0):
                        rates[flowCounter.src_ip]["pps"] += (flowCounter.packets - old_flow.packets) / dt
                    if (flowCounter.bytes - old_flow.bytes >= 0):
                        rates[flowCounter.src_ip]["bps"] += (flowCounter.bytes - old_flow.bytes) * 8 / dt

        self._previous[dpid] = {"timestamp": timestamp, "flows": {flow.flow_id: flow for flow in flows}}
        return {
            ip: SourceRate(**rate)
            for ip, rate in rates.items()
        }
