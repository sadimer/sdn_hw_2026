"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""

from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # TODO: store previous samples independently for each datapath.
        self.state = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self.state.pop(dpid, None)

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

        old = self.state.get(dpid)
        old_flow = old["flows"] if old else {}
        old_ts = old["ts"] if old else 0

        sums = {}
        deltas = {}
        for i in flows:
            s = sums.setdefault(i.src_ip, [0, 0])

            s[0] += i.packets
            s[1] += i.bytes
            if old is None:
                continue
            prev = old_flow.get(i.flow_id)
            if prev is None:
                continue

            dur, pack, byte = prev
            d = deltas.setdefault(i.src_ip, [0, 0])
            if dur is not None and i.duration is not None and dur > i.duration:
                continue
            if (
                pack is not None
                and pack <= i.packets
                and byte is not None
                and byte <= i.bytes
            ):
                d[0] += i.packets - pack
                d[1] += i.bytes - byte

        self.state[dpid] = {
            "ts": timestamp,
            "flows": {f.flow_id: (f.duration, f.packets, f.bytes) for f in flows},
        }
        if old is None or timestamp - old_ts <= 0:
            return {ip: SourceRate(i[0], i[1], 0, 0) for ip, i in sums.items()}
        ts = timestamp - old_ts
        res = {}
        for ip, (p, b) in sums.items():
            d = deltas.get(ip, (0, 0))
            res[ip] = SourceRate(p, b, d[0] / ts, d[1] * 8 / ts)

        return res
