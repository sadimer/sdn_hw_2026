"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self.timestamps = {}
        self.counters = {}

    def reset(self, dpid: int) -> None:
        self.timestamps.pop(dpid, None)
        self.counters.pop(dpid, None)

    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        dt = timestamp - self.timestamps.get(dpid, timestamp)
        previous = self.counters.get(dpid, {})

        result = {}

        for flow in flows:
            pps, bps = 0.0, 0.0

            old = previous.get(flow.flow_id)

            if dt > 0 and old is not None:
                if flow.duration is None or old.duration is None or flow.duration >= old.duration:
                    pps = max(0, flow.packets - old.packets) / dt
                    bps = max(0, flow.bytes - old.bytes) * 8 / dt

            ip = flow.src_ip

            if ip not in result:
                result[ip] = SourceRate(
                    packets=flow.packets,
                    bytes=flow.bytes,
                    pps=pps,
                    bps=bps,
                )
            else:
                rate = result[ip]

                result[ip] = SourceRate(
                    packets=rate.packets + flow.packets,
                    bytes=rate.bytes + flow.bytes,
                    pps=rate.pps + pps,
                    bps=rate.bps + bps,
                )

        self.timestamps[dpid] = timestamp
        self.counters[dpid] = {
            flow.flow_id: flow for flow in flows
        }
        return result
