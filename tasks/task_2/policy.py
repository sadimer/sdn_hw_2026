from ipaddress import IPv4Address
from math import isfinite
from typing import Any

from common.models import BlockDecision, SourceRate
from tasks.task_2.models import ActiveBlock, PolicyRule


class PolicyEngine:
    def __init__(self, config: dict[str, Any]) -> None:
        self._rules: dict[str, PolicyRule] = {}
        self._blocks: dict[int, dict[str, float]] = {}

        if not isinstance(config, dict) or not isinstance(config.get('rules'), list):
            raise ValueError('rules must be a list')

        for entry in config['rules']:
            if not isinstance(entry, dict):
                raise ValueError('Each rule must be an object')

            src_ip = entry.get('src_ip')
            max_pps = entry.get('max_pps')
            block_seconds = entry.get('block_seconds')

            if not isinstance(src_ip, str):
                raise ValueError('src_ip must be an IPv4 address string')
            src_ip = str(IPv4Address(src_ip))
            if src_ip in self._rules:
                raise ValueError(f'Duplicate rule for {src_ip}')
            if (
                isinstance(max_pps, bool)
                or not isinstance(max_pps, (int, float))
                or not isfinite(max_pps)
                or max_pps < 0
            ):
                raise ValueError('max_pps must be a finite nonnegative number')
            if type(block_seconds) is not int or block_seconds <= 0:
                raise ValueError('block_seconds must be a positive integer')

            self._rules[src_ip] = PolicyRule(src_ip, float(max_pps), block_seconds)

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        self._expire(dpid, timestamp)
        blocks = self._blocks.setdefault(dpid, {})
        decisions: list[BlockDecision] = []

        for src_ip, rate in rates.items():
            rule = self._rules.get(src_ip)
            if rule is None or src_ip in blocks:
                continue
            if rate.pps > rule.max_pps:
                blocks[src_ip] = timestamp + rule.block_seconds
                decisions.append(BlockDecision(dpid, src_ip, rule.block_seconds))

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[ActiveBlock]:
        self._expire(dpid, timestamp)
        return [
            ActiveBlock(src_ip=src_ip, until=until)
            for src_ip, until in sorted(self._blocks.get(dpid, {}).items())
        ]

    def reset(self, dpid: int) -> None:
        self._blocks.pop(dpid, None)

    def _expire(self, dpid: int, timestamp: float) -> None:
        blocks = self._blocks.get(dpid)
        if blocks is None:
            return
        expired = [src_ip for src_ip, until in blocks.items() if timestamp >= until]
        for src_ip in expired:
            del blocks[src_ip]
        if not blocks:
            self._blocks.pop(dpid, None)
