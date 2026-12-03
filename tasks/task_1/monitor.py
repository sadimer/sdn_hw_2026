"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # TODO: store previous samples independently for each datapath.
        self._prev = {}


    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        # TODO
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
        # TODO: implement the algorithm. Returning {} is intentional.
        packets = {}
        bytes = {}
        for flow in flows:
            ip = flow.src_ip
            packets.setdefault(ip, 0)
            bytes.setdefault(ip, 0)
            packets[ip] += flow.packets
            bytes[ip] += flow.bytes

        inc_packets = dict.fromkeys(packets, 0)
        inc_bytes = dict.fromkeys(bytes, 0)

        prev = self._prev.get(dpid)
        dt = 0.0
        if prev is not None:
            dt = timestamp - prev['time']
            if dt > 0:
                for flow in flows:
                    old = prev['flows'].get(flow.flow_id)
                    if old is None:
                        continue  # new flow: 0
                    if (flow.duration is not None and old[2] is not None
                            and flow.duration < old[2]):
                        continue #new flow: 0
                    inc_packets[flow.src_ip] += max(0, flow.packets - old[0])
                    inc_bytes[flow.src_ip] += max(0, flow.bytes - old[1])

        if prev is None or dt > 0:    
            self._prev[dpid] = {}
            self._prev[dpid]['time'] = timestamp
            self._prev[dpid]['flows'] = {}
            for flow in flows:
                self._prev[dpid]['flows'].setdefault(
                    flow.flow_id, 
                    (flow.packets, flow.bytes, flow.duration)
                    )

        result = {}
        for ip in packets:
            if dt > 0:
                pps = inc_packets[ip] / dt
                bps = inc_bytes[ip] * 8 / dt
            else:
                pps = 0.0
                bps = 0.0
            result[ip] = SourceRate(
                packets=packets[ip],
                bytes=bytes[ip],
                pps=pps,
                bps=bps,
            )
        return result
