"""Task 1 (6 points): compute per-source traffic rates from flow counters."""

from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # dpid -> {"ts": float, "flows": {flow_id: (packets, bytes, duration)}}
        self._prev: dict[int, dict] = {}

    def reset(self, dpid: int) -> None:
        """Discard old measurements when a switch disconnects/reconnects."""
        self._prev.pop(dpid, None)

    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        # Snapshot of this tick
        current_flows: dict[str, tuple[int, int, float | None]] = {}
        src_of_flow: dict[str, str] = {}
        for f in flows:
            current_flows[f.flow_id] = (f.packets, f.bytes, f.duration)
            src_of_flow[f.flow_id] = f.src_ip

        # Aggregate current cumulative counters per src_ip
        current_sums: dict[str, list[int]] = {}
        for fid, (p, b, _) in current_flows.items():
            src = src_of_flow[fid]
            agg = current_sums.setdefault(src, [0, 0])
            agg[0] += p
            agg[1] += b

        prev = self._prev.get(dpid)

        # First snapshot -> baseline, zero rates
        if prev is None:
            self._prev[dpid] = {
                "ts": timestamp,
                "flows": current_flows,
                "src_of_flow": src_of_flow,
            }
            return {
                src: SourceRate(packets=p, bytes=b, pps=0.0, bps=0.0)
                for src, (p, b) in current_sums.items()
            }

        dt = timestamp - prev["ts"]
        prev_flows: dict[str, tuple[int, int, float | None]] = prev["flows"]

        # Non-increasing timestamps -> no rate this tick
        if dt <= 0:
            return {
                src: SourceRate(packets=p, bytes=b, pps=0.0, bps=0.0)
                for src, (p, b) in current_sums.items()
            }

        # Per-flow deltas -> sum per src_ip.
        deltas: dict[str, list[float]] = {}
        for fid, (p, b, c_dur) in current_flows.items():
            if fid not in prev_flows:
                continue
            
            pp, pb, p_dur = prev_flows[fid]
            dp, db = p - pp, b - pb
            
            # Flow was reset if counters went down OR duration went down
            restarted = (dp < 0 or db < 0)
            if not restarted and p_dur is not None and c_dur is not None:
                if c_dur < p_dur:
                    restarted = True

            if restarted:
                continue  # Contribute 0 to this interval's rate

            src = src_of_flow[fid]
            agg = deltas.setdefault(src, [0, 0])
            agg[0] += dp
            agg[1] += db

        result: dict[str, SourceRate] = {}
        for src, (p, b) in current_sums.items():
            dp, db = deltas.get(src, [0.0, 0.0])
            result[src] = SourceRate(
                packets=p,
                bytes=b,
                pps=dp / dt,
                bps=(db * 8) / dt,
            )

        self._prev[dpid] = {
            "ts": timestamp,
            "flows": current_flows,
            "src_of_flow": src_of_flow,
        }
        return result
