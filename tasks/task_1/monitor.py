"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
         # * DONE rule: Do not mix different switch DPIDs.
        # ? dpid: {'ts': float, 'flows': {flow_id: FlowCounter}}
        # * DONE: store previous samples independently for each datapath.
        self._state = {}

    def reset(self, dpid: int) -> None:
        # * DONE
         # * DONE rule: Do not mix different switch DPIDs.
        self._state.pop(dpid, None)

    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        # *DONE: implement the algorithm.
        totals = {}  # ? ip: [packets, bytes, d_packets, d_bytes]
        # * DONE rule: Sum traffic across multiple flows of the same src_ip.
        for flow in flows:
            entry = totals.get(flow.src_ip)
            if entry is None:
                totals[flow.src_ip] = [0, 0, 0, 0]
                entry = totals[flow.src_ip]
            entry[0] += flow.packets
            entry[1] += flow.bytes

        # * DONE rule: Do not mix different switch DPIDs.
        prev = self._state.get(dpid)
        dt = None if prev is None else timestamp - prev['ts']

        if prev is None:
            # * DONE rule: first snapshot of this switch: baseline only
            self._state[dpid] = {
                'ts': timestamp, 
                'flows': {f.flow_id: f for f in flows}
            } # * DONE rule: Do not mix different switch DPIDs.
            return self._build(totals, 0.0)

        if dt <= 0:
            # *DONE rule: non-monotonic / duplicate timestamp: ignore sample, keep old baseline
            return self._build(totals, 0.0)

        for flow in flows:
            old = prev['flows'].get(flow.flow_id)
            if old is None:
                # * DONE rule: A newly installed flow must NOT cause a false traffic spike.
                continue  # * new flow: no previous value -> no delta
            if (flow.duration is not None and old.duration is not None and flow.duration < old.duration):
                continue  # * flow was recreated with the same match
            entry = totals[flow.src_ip]
            entry[2] += max(0, flow.packets - old.packets)
            entry[3] += max(0, flow.bytes - old.bytes)

        # * DONE rule: Handle flow deletion, counter resets and non-increasing timestamps.
        self._state[dpid] = {
            'ts': timestamp, 
            'flows': {f.flow_id: f for f in flows}
        }
        return self._build(totals, dt)

    @staticmethod
    def _build(totals, dt):
        result = {}
        for ip, (packets, nbytes, dp, db) in totals.items():
            if dt and dt > 0:
                # * DONE rule: Rate = delta packets/time, delta bytes*8/time.
                pps, bps = dp / dt, db * 8 / dt
            else:
                pps, bps = 0.0, 0.0
            result[ip] = SourceRate(packets, nbytes, pps, bps)
        return result
