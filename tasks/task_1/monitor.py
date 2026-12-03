"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self._previous: dict[int, tuple[float, dict[str, FlowCounter]]] = {}

    def reset(self, dpid: int) -> None:
        self._previous.pop(dpid, None)

    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        previous_time, previous_flows = self._previous.get(dpid, (timestamp, {}))
        elapsed = timestamp - previous_time
        rates: dict[str, SourceRate] = {}

        for flow in flows:
            old_flow = previous_flows.get(flow.flow_id)
            pps = 0.0
            bps = 0.0

            if elapsed > 0 and old_flow is not None:
                restarted = (
                    flow.duration is not None
                    and old_flow.duration is not None
                    and flow.duration < old_flow.duration
                )
                if not restarted:
                    packet_delta = max(0, flow.packets - old_flow.packets)
                    byte_delta = max(0, flow.bytes - old_flow.bytes)
                    pps = packet_delta / elapsed
                    bps = byte_delta * 8 / elapsed

            total = rates.get(flow.src_ip, SourceRate(0, 0, 0.0, 0.0))
            rates[flow.src_ip] = SourceRate(
                packets=total.packets + flow.packets,
                bytes=total.bytes + flow.bytes,
                pps=total.pps + pps,
                bps=total.bps + bps,
            )

        if dpid not in self._previous or elapsed > 0:
            self._previous[dpid] = (
                timestamp,
                {flow.flow_id: flow for flow in flows},
            )

        return rates
