"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # dpid -> (timestamp, {flow_id: (packets, bytes, duration)}) 
        self._prev = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self._prev.pop(dpid, None)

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
        totals: dict[str, list[int]] = {}
        for f in flows:
            t = totals.setdefault(f.src_ip, [0, 0])
            t[0] += f.packets
            t[1] += f.bytes

        deltas: dict[str, list[int]] = {ip: [0, 0] for ip in totals}

        prev = self._prev.get(dpid)
        dt = 0.0
        if prev is not None:
            dt = timestamp - prev[0]

        if prev is not None and dt > 0:
            prev_flows = prev[1]
            for f in flows:
                old = prev_flows.get(f.flow_id)
                if old is None:
                    continue
                old_packets, old_bytes, old_duration = old
                if (f.duration is not None and old_duration is not None
                        and f.duration < old_duration):
                    continue
                deltas[f.src_ip][0] += max(0, f.packets - old_packets)
                deltas[f.src_ip][1] += max(0, f.bytes - old_bytes)

        if prev is None or dt > 0:
            self._prev[dpid] = (
                timestamp,
                {f.flow_id: (f.packets, f.bytes, f.duration) for f in flows},
            )

        rates: dict[str, SourceRate] = {}
        for ip, (packets, nbytes) in totals.items():
            if dt > 0:
                pps = deltas[ip][0] / dt
                bps = deltas[ip][1] * 8 / dt
            else:
                pps = bps = 0.0
            rates[ip] = SourceRate(packets=packets, bytes=nbytes, pps=pps, bps=bps)
        return rates
