from ipaddress import IPv4Address
from math import isfinite

from common.models import BlockDecision, SourceRate


class PolicyEngine:
    def __init__(self, config: dict):
        if not isinstance(config, dict) or not isinstance(config.get("rules"), list):
            raise ValueError("config must contain a list of rules")

        self._rules: dict[str, tuple[int | float, int]] = {}
        self._blocked_until: dict[int, dict[str, float]] = {}

        for rule in config["rules"]:
            if not isinstance(rule, dict):
                raise ValueError("each rule must be an object")

            src_ip = rule.get("src_ip")
            max_pps = rule.get("max_pps")
            block_seconds = rule.get("block_seconds")

            if not isinstance(src_ip, str):
                raise ValueError("src_ip must be an IPv4 address")
            src_ip = str(IPv4Address(src_ip))

            if type(max_pps) not in (int, float) or max_pps < 0:
                raise ValueError("max_pps must be a non-negative number")
            if isinstance(max_pps, float) and not isfinite(max_pps):
                raise ValueError("max_pps must be finite")

            if type(block_seconds) is not int or block_seconds <= 0:
                raise ValueError("block_seconds must be a positive integer")

            if src_ip in self._rules:
                raise ValueError(f"duplicate rule for {src_ip}")

            self._rules[src_ip] = (max_pps, block_seconds)

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        blocked = self._blocked_until.setdefault(dpid, {})
        decisions = []

        for src_ip, rate in rates.items():
            rule = self._rules.get(src_ip)
            if rule is None:
                continue

            max_pps, block_seconds = rule
            until = blocked.get(src_ip)
            if until is not None and timestamp < until:
                continue

            if rate.pps > max_pps:
                blocked[src_ip] = timestamp + block_seconds
                decisions.append(
                    BlockDecision(
                        dpid=dpid,
                        src_ip=src_ip,
                        block_seconds=block_seconds,
                    )
                )

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        return [
            {"src_ip": src_ip, "until": until}
            for src_ip, until in self._blocked_until.get(dpid, {}).items()
            if timestamp < until
        ]

    def reset(self, dpid: int) -> None:
        self._blocked_until.pop(dpid, None)
