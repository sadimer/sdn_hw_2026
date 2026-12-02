"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate
class FlowRateTracker:
    def __init__(self):
        # dpid -> (prev_timestamp, {flow_id: FlowCounter})
        self._samples: dict[int, tuple[float, dict[str, FlowCounter]]] = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self._samples.pop(dpid, None)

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
        prev = self._samples.get(dpid)
        curr_flows = {flow.flow_id: flow for flow in flows}
        if prev is None:
            dt = 0.0
            prev_flows: dict[str, FlowCounter] = {}
        else:
            prev_ts, prev_flows = prev
            dt = timestamp - prev_ts
        totals: dict[str, list[int]] = {}
        for flow in flows:
            entry = totals.get(flow.src_ip)
            if entry is None:
                entry = [0, 0, 0, 0]
                totals[flow.src_ip] = entry
            entry[0] += flow.packets
            entry[1] += flow.bytes
            if dt > 0 and flow.flow_id in prev_flows:
                old = prev_flows[flow.flow_id]
                restarted = (
                    old.duration is not None
                    and flow.duration is not None
                    and flow.duration < old.duration
                )
                if (
                    not restarted
                    and flow.packets >= old.packets
                    and flow.bytes >= old.bytes
                ):
                    entry[2] += flow.packets - old.packets
                    entry[3] += flow.bytes - old.bytes
        if prev is None or timestamp >= prev[0]:
            self._samples[dpid] = (timestamp, curr_flows)
        rates: dict[str, SourceRate] = {}
        for src_ip, (packets, nbytes, d_packets, d_bytes) in totals.items():
            if dt > 0:
                pps = d_packets / dt
                bps = (d_bytes * 8) / dt
            else:
                pps = 0.0
                bps = 0.0

            rates[src_ip] = SourceRate(
                packets=packets,
                bytes=nbytes,
                pps=pps,
                bps=bps,
            )
        return rates
