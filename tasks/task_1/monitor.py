"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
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

        if prev is None:
            elapsed = 0.0
            prev_flows = {}
        else:
            elapsed, prev_flows = timestamp - prev[0], prev[1]

        snapshot: dict[str, list[int]] = {}

        for flow in flows:
            acc = snapshot.setdefault(flow.src_ip, [0, 0, 0, 0])
            
            acc[0] += flow.packets
            acc[1] += flow.bytes

            prior = prev_flows.get(flow.flow_id)

            if elapsed <= 0 or prior is None:
                continue

            if flow.packets < prior.packets or flow.bytes < prior.bytes:
                continue

            if (prior.duration is not None
                    and flow.duration is not None
                    and flow.duration < prior.duration):
                continue

            acc[2] += flow.packets - prior.packets
            acc[3] += flow.bytes - prior.bytes

        if prev is None or elapsed > 0:
            self._samples[dpid] = (
                timestamp,
                {flow.flow_id: flow for flow in flows},
            )

        return {
            src_ip: SourceRate(
                packets=pkts,
                bytes=nbytes,
                pps=dpkts / elapsed if elapsed > 0 else 0.0,
                bps=db * 8 / elapsed if elapsed > 0 else 0.0,
            )
            for src_ip, (pkts, nbytes, dpkts, db) in snapshot.items()
        }
