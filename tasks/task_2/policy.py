"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""

from common.models import BlockDecision, SourceRate
from ipaddress import ip_address


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        # TODO: parse rules, validate limits, track active blocks by (dpid, IP)

        self.rules = dict()
        self.blocks = dict()

        for rule in config.get("rules", []):
            src_ip = None
            max_pps = None
            block_seconds = None
            try:
                src_ip = rule["src_ip"]
                max_pps = rule["max_pps"]
                block_seconds = rule["block_seconds"]
            except (ValueError, TypeError) as ex:
                raise ValueError(f"bad rule: {rule}") from ex

            try:
                addr = ip_address(src_ip)
            except ValueError as ex:
                raise ValueError(f"src_ip is not ipv4: {src_ip}")
            if not isinstance(max_pps, int) or max_pps < 0:
                raise ValueError(f"incorrect max_pps: {max_pps}")
            if not isinstance(block_seconds, int) or block_seconds <= 0:
                raise ValueError(f"incorrect block_seconds: {block_seconds}")
            if src_ip in self.rules:
                raise ValueError(f"duplicate scr_ip: {src_ip}")
            self.rules[src_ip] = (max_pps, block_seconds)

    def autoclean(self, dpid: int, timestamp: float):
        blocks = self.blocks.get(dpid)
        if blocks is None:
            return
        ips = [ip for ip, until in blocks.items() if until <= timestamp]
        for ip in ips:
            del blocks[ip]

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        self.autoclean(dpid, timestamp)

        blocks = self.blocks.setdefault(dpid, {})
        decisions = []

        for src_ip in rates:
            if self.rules.get(src_ip) is None or blocks.get(src_ip) is not None:
                continue
            max_pps, block_seconds = self.rules[src_ip]
            if rates[src_ip].pps > max_pps:
                blocks[src_ip] = timestamp + block_seconds
                decisions.append(BlockDecision(dpid, src_ip, block_seconds))

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""

        self.autoclean(dpid, timestamp)

        return [
            {"src_ip": src_ip, "until": until}
            for src_ip, until in self.blocks.get(dpid, {}).items()
        ]

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self.blocks.pop(dpid, None)
