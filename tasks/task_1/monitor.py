"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate

from dataclasses import dataclass


@dataclass
class OldData:
    packets: int # for calc
    bytes: int # for calc
    timestamp: float # for calc
    duration: None | float # test reset flow


@dataclass
class SourceRate_:
    packets: int
    bytes: int
    pps: float
    bps: float


class FlowRateTracker:
    def __init__(self):
        # old_data[dpid][src_ip, flow]
        self._old_data: dict[int, dict[tuple(str, str), OldData]] = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        if dpid in self._old_data:
            self._old_data.pop(dpid)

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

        if not dpid in self._old_data:
            self._old_data[dpid] = {}

        ans: dict[str, SourceRate_] = {}
        for i in flows:
            if not i.src_ip in ans:
                ans[i.src_ip] = SourceRate_(0, 0, 0, 0)
            ans[i.src_ip].packets += i.packets
            ans[i.src_ip].bytes += i.bytes

            if not (i.src_ip, i.flow_id) in self._old_data[dpid]:
                self._old_data[dpid][(i.src_ip, i.flow_id)] = OldData(i.packets, i.bytes, timestamp, i.duration)

            now = self._old_data[dpid][(i.src_ip, i.flow_id)]
            if now.timestamp < timestamp and now.packets <= i.packets and now.bytes <= i.bytes and (now.duration is None or i.duration is None or now.duration <= i.duration):
                delta_time = timestamp - now.timestamp
                ans[i.src_ip].pps += (i.packets - now.packets) / delta_time
                ans[i.src_ip].bps += (i.bytes - now.bytes) * 8 / delta_time

            self._old_data[dpid][(i.src_ip, i.flow_id)] = OldData(i.packets, i.bytes, timestamp, i.duration)

        keys = list(self._old_data[dpid].keys())
        for i in keys:
            if self._old_data[dpid][i].timestamp != timestamp:
                # flow is off
                self._old_data[dpid].pop(i)

        real_ans: dict[str, SourceRate] = {}
        for i in ans:
            real_ans[i] = SourceRate(ans[i].packets, ans[i].bytes, ans[i].pps, ans[i].bps)

        return real_ans
