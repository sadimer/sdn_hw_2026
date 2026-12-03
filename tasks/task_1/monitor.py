"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # dpid -> {'timestamp': float, 'flows': {flow_id: (src_ip, packets, bytes, duration)}}
        self._switches = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self._switches.pop(dpid, None)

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
        state = self._switches.get(dpid)
        if state is None:
            state = {'timestamp': timestamp, 'flows': {}}
            self._switches[dpid] = state
            previous = {}
            previous_ts = timestamp
        else:
            previous = state['flows']
            previous_ts = state['timestamp']

        dt = timestamp - previous_ts
        # src_ip -> [packets, bytes, delta_packets, delta_bytes]
        totals: dict[str, list[int]] = {}
        current: dict[str, tuple] = {}
        for flow in flows:
            entry = totals.setdefault(flow.src_ip, [0, 0, 0, 0])
            entry[0] += flow.packets
            entry[1] += flow.bytes
            current[flow.flow_id] = (flow.src_ip, flow.packets, flow.bytes, flow.duration)
            old = previous.get(flow.flow_id)
            if old is None:
                continue  # newly installed flow has no baseline yet
            if (
                flow.duration is not None
                and old[3] is not None
                and flow.duration < old[3]
            ):
                continue  # same match reinstalled, counters restarted from zero
            delta_packets = flow.packets - old[1]
            delta_bytes = flow.bytes - old[2]
            if delta_packets > 0:
                entry[2] += delta_packets
            if delta_bytes > 0:
                entry[3] += delta_bytes

        rates = {}
        for src_ip, (packets, nbytes, delta_packets, delta_bytes) in totals.items():
            if dt > 0:
                pps = delta_packets / dt
                bps = delta_bytes * 8 / dt
            else:
                pps = 0.0
                bps = 0.0
            rates[src_ip] = SourceRate(
                packets=packets, bytes=nbytes, pps=pps, bps=bps
            )

        state['flows'] = current
        state['timestamp'] = timestamp
        return rates
