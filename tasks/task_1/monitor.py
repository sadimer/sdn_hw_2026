"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""

from collections import defaultdict
from common.models import FlowCounter, SourceRate
from collections import defaultdict


class FlowRateTracker:
    def __init__(self):
        # TODO: store previous samples independently for each datapath.
        self.previous = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        # TODO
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
        # TODO: implement the algorithm. Returning {} is intentional.

        previous = self.previous.get(dpid)
        prev_flows = {}
        delta = 0

        if previous is not None:
            prev_flows = previous["flows"]
            delta = timestamp - previous["timestamp"]

        ip_states = defaultdict(lambda: [0, 0, 0, 0])

        for flow in flows:
            states = ip_states[flow.src_ip]
            states[0] += flow.packets
            states[1] += flow.bytes

            prev_flow = prev_flows.get(flow.flow_id)
            if (
                prev_flow is not None
                and delta > 0
                and (
                    flow.duration is None
                    or prev_flow.duration is None
                    or flow.duration >= prev_flow.duration
                )
            ):
                states[2] += max(0, flow.packets - prev_flow.packets)
                states[3] += max(0, flow.bytes - prev_flow.bytes)

        self.previous[dpid] = {
            "flows": {flow.flow_id: flow for flow in flows},
            "timestamp": timestamp,
        }

        result = {}

        for ip, (packets, bytes_count, delta_packets, delta_bytes) in ip_states.items():
            result[ip] = SourceRate(
                packets=packets,
                bytes=bytes_count,
                pps=delta_packets / delta if delta > 0 else 0.0,
                bps=delta_bytes * 8 / delta if delta > 0 else 0.0,
            )

        return result
