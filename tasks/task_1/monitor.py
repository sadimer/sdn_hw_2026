"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate
from tasks.task_1.models import DatapathStatisticStorage


class FlowRateTracker:
    def __init__(self):
        self._snapshots: dict[int, DatapathStatisticStorage] = {}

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
        previous = self._snapshots.get(dpid)
        current = DatapathStatisticStorage(
            timestamp=timestamp,
            flows={flow.flow_id: flow for flow in flows},
        )
        elapsed = timestamp - previous.timestamp if previous is not None else 0.0
        rates: dict[str, SourceRate] = {}

        for flow_id, flow in current.flows.items():
            delta_packets = 0
            delta_bytes = 0
            old = previous.flows.get(flow_id) if previous is not None else None
            if old is not None and old.src_ip == flow.src_ip and elapsed > 0:
                restarted = (
                    old.duration is not None
                    and flow.duration is not None
                    and flow.duration < old.duration
                )
                if not restarted:
                    delta_packets = max(0, flow.packets - old.packets)
                    delta_bytes = max(0, flow.bytes - old.bytes)

            total = rates.get(flow.src_ip, SourceRate(0, 0, 0.0, 0.0))
            rates[flow.src_ip] = SourceRate(
                packets=total.packets + flow.packets,
                bytes=total.bytes + flow.bytes,
                pps=total.pps + (delta_packets / elapsed if elapsed > 0 else 0.0),
                bps=total.bps + (delta_bytes * 8 / elapsed if elapsed > 0 else 0.0),
            )

        self._snapshots[dpid] = current
        return rates
