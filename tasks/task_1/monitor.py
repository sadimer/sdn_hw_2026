from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        self._state: dict[int, tuple[float, dict[str, tuple[int, int, float | None]]]] = {}

    def reset(self, dpid: int) -> None:
        self._state.pop(dpid, None)
    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        prev = self._state.get(dpid)
        current_flows = {f.flow_id: (f.packets, f.bytes, f.duration) for f in flows}

        agg: dict[str, list[int]] = {}
        for f in flows:
            if f.src_ip not in agg:
                agg[f.src_ip] = [0, 0, 0, 0]
            agg[f.src_ip][0] += f.packets
            agg[f.src_ip][1] += f.bytes

        if prev is None:
            self._state[dpid] = (timestamp, current_flows)
            return {
                ip: SourceRate(packets=vals[0], bytes=vals[1], pps=0.0, bps=0.0)
                for ip, vals in agg.items()
            }
        prev_ts, prev_flows = prev
        dt = timestamp - prev_ts

        if dt <= 0:
            self._state[dpid] = (timestamp, current_flows)
            return {
                ip: SourceRate(packets=vals[0], bytes=vals[1], pps=0.0, bps=0.0)
                for ip, vals in agg.items()
            }

        for f in flows:
            if f.flow_id in prev_flows:
                prev_p, prev_b, prev_dur = prev_flows[f.flow_id]
                restarted = (f.duration is not None and prev_dur is not None and f.duration < prev_dur)
                if not restarted:
                    agg[f.src_ip][2] += max(0, f.packets - prev_p)
                    agg[f.src_ip][3] += max(0, f.bytes - prev_b)

        self._state[dpid] = (timestamp, current_flows)

        return {
            ip: SourceRate(
                packets=tot_p,
                bytes=tot_b,
                pps=d_p / dt,
                bps=(d_b * 8.0) / dt,
            )
            for ip, (tot_p, tot_b, d_p, d_b) in agg.items()
        }
