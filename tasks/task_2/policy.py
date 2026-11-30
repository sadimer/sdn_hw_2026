"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
import ipaddress

from common.models import BlockDecision, SourceRate


def read_rule(rule):
    src_ip = rule.get("src_ip")
    max_pps = rule.get("max_pps")
    block_seconds = rule.get("block_seconds")

    ipaddress.IPv4Address(src_ip)
    if not isinstance(max_pps, (int, float)) or max_pps < 0:
        raise ValueError(f"bad max_pps for {src_ip}: {max_pps}")
    if not isinstance(block_seconds, int) or not 1 <= block_seconds <= 65535:
        raise ValueError(f"bad block_seconds for {src_ip}: {block_seconds}")
    return src_ip, max_pps, block_seconds


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        self.limits = {}
        for rule in config["rules"]:
            src_ip, max_pps, block_seconds = read_rule(rule)
            if src_ip in self.limits:
                raise ValueError(f"duplicate rule for {src_ip}")
            self.limits[src_ip] = (max_pps, block_seconds)
        self.blocked = {}

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        blocked_here = self.blocked.setdefault(dpid, {})
        decisions = []
        for src_ip, (max_pps, block_seconds) in self.limits.items():
            rate = rates.get(src_ip)
            if rate is None or rate.pps <= max_pps:
                continue
            until = blocked_here.get(src_ip)
            if until is not None and timestamp < until:
                continue
            blocked_here[src_ip] = timestamp + block_seconds
            decisions.append(BlockDecision(dpid, src_ip, block_seconds))
        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        result = []
        for src_ip, until in self.blocked.get(dpid, {}).items():
            if timestamp < until:
                result.append({"src_ip": src_ip, "until": until})
        return result

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self.blocked.pop(dpid, None)
