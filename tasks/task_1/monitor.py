"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""

from collections import defaultdict

from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self._samples = {}

    def reset(self, dpid: int) -> None:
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
        previous_time, previous = self._samples.get(dpid, (timestamp, {}))
        elapsed = timestamp - previous_time
        current = {flow.flow_id: flow for flow in flows}

        packets = defaultdict(int)
        octets = defaultdict(int)
        packet_delta = defaultdict(int)
        byte_delta = defaultdict(int)

        for flow_id, flow in current.items():
            src_ip = flow.src_ip
            packets[src_ip] += flow.packets
            octets[src_ip] += flow.bytes

            old = previous.get(flow_id)
            if elapsed <= 0 or old is None or old.src_ip != src_ip:
                continue

            if (
                old.duration is not None
                and flow.duration is not None
                and flow.duration < old.duration
            ):
                continue

            packet_delta[src_ip] += max(0, flow.packets - old.packets)
            byte_delta[src_ip] += max(0, flow.bytes - old.bytes)

        if dpid not in self._samples or elapsed > 0:
            self._samples[dpid] = (timestamp, current)

        return {
            src_ip: SourceRate(
                packets=packets[src_ip],
                bytes=octets[src_ip],
                pps=packet_delta[src_ip] / elapsed if elapsed > 0 else 0.0,
                bps=byte_delta[src_ip] * 8 / elapsed if elapsed > 0 else 0.0,
            )
            for src_ip in packets
        }
