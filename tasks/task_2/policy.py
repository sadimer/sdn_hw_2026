"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""

from common.models import BlockDecision, SourceRate
from ipaddress import IPv4Address
from math import isfinite


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        # TODO: parse rules, validate limits, track active blocks by (dpid, IP)
        self.rules = {}
        self.blocked = {}

        for rule in config["rules"]:
            src_ip = str(IPv4Address(rule["src_ip"]))
            max_pps = rule["max_pps"]
            block_seconds = rule["block_seconds"]

            if not isinstance(max_pps, (int, float)) or isinstance(max_pps, bool):
                raise ValueError("Invalid max_pps")

            if not isfinite(max_pps) or max_pps < 0:
                raise ValueError("Invalid max_pps")

            if type(block_seconds) != int or block_seconds <= 0:
                raise ValueError("Invalid block_seconds")

            if src_ip in self.rules:
                raise ValueError("Duplicate IP")

            self.rules[src_ip] = rule

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        # TODO
        self.active(dpid, timestamp)
        blocked = self.blocked.setdefault(dpid, {})
        new_blocks = []

        for src_ip, rate in rates.items():
            if src_ip in self.rules and src_ip not in blocked:
                rule = self.rules[src_ip]

                if rate.pps > rule["max_pps"]:
                    block_seconds = rule["block_seconds"]
                    blocked[src_ip] = timestamp + block_seconds

                    new_blocks.append(
                        BlockDecision(
                            dpid=dpid,
                            src_ip=src_ip,
                            block_seconds=block_seconds,
                        )
                    )

        return new_blocks

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        # TODO
        blocked = self.blocked.get(dpid, {})

        for src_ip in list(blocked):
            if blocked[src_ip] <= timestamp:
                del blocked[src_ip]

        return [
            {"src_ip": src_ip, "until": blocked[src_ip]} for src_ip in sorted(blocked)
        ]

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        # TODO
        self.blocked.pop(dpid, None)
