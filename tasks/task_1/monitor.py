"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self._state: dict[int, tuple[float, dict[str, FlowCounter]]] = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self._state.pop(dpid, None)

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
        previous = self._state.get(dpid)
        prev_flows: dict[str, FlowCounter] | None = None
        dt = 0.0
        if previous is not None:
            prev_timestamp, prev_flows = previous
            dt = timestamp - prev_timestamp

        total_packets: dict[str, int] = {}
        total_bytes: dict[str, int] = {}
        delta_packets: dict[str, int] = {}
        delta_bytes: dict[str, int] = {}
        current_flows: dict[str, FlowCounter] = {}

        for flow in flows:
            current_flows[flow.flow_id] = flow
            src_ip = flow.src_ip
            total_packets[src_ip] = total_packets.get(src_ip, 0) + flow.packets
            total_bytes[src_ip] = total_bytes.get(src_ip, 0) + flow.bytes
            delta_packets.setdefault(src_ip, 0)
            delta_bytes.setdefault(src_ip, 0)

            if prev_flows is None or dt <= 0:
                continue

            prev = prev_flows.get(flow.flow_id)
            if prev is None:
                continue

            if (prev.duration is not None and flow.duration is not None and flow.duration < prev.duration):
                continue

            delta_packets[src_ip] += max(0, flow.packets - prev.packets)
            delta_bytes[src_ip] += max(0, flow.bytes - prev.bytes)

        self._state[dpid] = (timestamp, current_flows)

        rates: dict[str, SourceRate] = {}
        for src_ip in total_packets:
            if prev_flows is not None and dt > 0:
                pps = delta_packets[src_ip] / dt
                bps = (delta_bytes[src_ip] * 8.0) / dt
            else:
                pps = 0.0
                bps = 0.0
            rates[src_ip] = SourceRate(packets=total_packets[src_ip],bytes=total_bytes[src_ip],pps=pps,bps=bps)
        return rates
