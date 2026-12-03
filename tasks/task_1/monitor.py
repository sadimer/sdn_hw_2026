"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from collections import defaultdict

from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self._snapshots: dict[int, tuple[float, dict[str, FlowCounter]]] = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self._snapshots.pop(dpid, None)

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
        current_flows = {flow.flow_id: flow for flow in flows}
        previous_time, previous_flows = self._snapshots.get(dpid, (timestamp, {}))
        elapsed = timestamp - previous_time
        if dpid not in self._snapshots or elapsed > 0:
            self._snapshots[dpid] = timestamp, current_flows

        packet_totals = defaultdict(int)
        byte_totals = defaultdict(int)
        packet_deltas = defaultdict(int)
        byte_deltas = defaultdict(int)

        for flow in current_flows.values():
            ip = flow.src_ip
            packet_totals[ip] += flow.packets
            byte_totals[ip] += flow.bytes

            old = previous_flows.get(flow.flow_id)
            if elapsed <= 0 or old is None or old.src_ip != ip:
                continue
            if flow.duration is not None and old.duration is not None and flow.duration < old.duration:
                continue

            packet_deltas[ip] += max(0, flow.packets - old.packets)
            byte_deltas[ip] += max(0, flow.bytes - old.bytes)

        return {
            ip: SourceRate(
                packets=packet_totals[ip],
                bytes=byte_totals[ip],
                pps=packet_deltas[ip] / elapsed if elapsed > 0 else 0.0,
                bps=byte_deltas[ip] * 8 / elapsed if elapsed > 0 else 0.0,
            )
            for ip in packet_totals
        }
