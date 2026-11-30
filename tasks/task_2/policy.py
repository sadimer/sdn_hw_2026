"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from common.models import BlockDecision, SourceRate
from ipaddress import IPv4Address
from math import isfinite

class PolicyEngine:
    def __init__(self, config: dict):
        self.rules = {}
        self.blocks = {}

        for rule in config["rules"]:
            ip = rule["src_ip"]
            max_pps = rule["max_pps"]
            seconds = rule["block_seconds"]

            if not isinstance(ip, str):
                raise ValueError("Invalid IPv4 address")

            IPv4Address(ip)

            if (
                type(max_pps) not in (int, float)
                or not isfinite(max_pps)
                or max_pps < 0
            ):
                raise ValueError("Invalid max_pps")

            if type(seconds) is not int or seconds <= 0:
                raise ValueError("Invalid block_seconds")

            if ip in self.rules:
                raise ValueError("Duplicate IP address")

            self.rules[ip] = (max_pps, seconds)

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:

        decisions = []
        blocks = self.blocks.setdefault(dpid, {})

        for ip, rate in rates.items():
            if ip not in self.rules:
                continue

            max_pps, seconds = self.rules[ip]

            if blocks.get(ip, float("-inf")) > timestamp:
                continue

            if rate.pps > max_pps:
                until = timestamp + seconds

                blocks[ip] = until

                decisions.append(
                    BlockDecision(
                        dpid=dpid,
                        src_ip=ip,
                        block_seconds=seconds
                    )
                )

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        blocks = self.blocks.get(dpid, {})

        return [
            {"src_ip": ip, "until": until}
            for ip, until in sorted(blocks.items())
            if until > timestamp
        ]

    def reset(self, dpid: int) -> None:
        self.blocks.pop(dpid, None)
