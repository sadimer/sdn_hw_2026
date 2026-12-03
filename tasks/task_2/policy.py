"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from ipaddress import IPv4Address
from math import isfinite

from common.models import BlockDecision, SourceRate


MAX_HARD_TIMEOUT = 0xFFFF


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        if not isinstance(config, dict) or not isinstance(config.get('rules'), list):
            raise ValueError("Policy config must contain a 'rules' list")

        self._rules: dict[str, tuple[int | float, int]] = {}
        self._blocked_until: dict[int, dict[str, float]] = {}
        for rule in config['rules']:
            if not isinstance(rule, dict):
                raise ValueError('Each policy rule must be an object')

            src_ip = rule.get('src_ip')
            max_pps = rule.get('max_pps')
            seconds = rule.get('block_seconds')
            if not isinstance(src_ip, str):
                raise ValueError('src_ip must be an IPv4 address')
            IPv4Address(src_ip)
            if src_ip in self._rules:
                raise ValueError(f'Duplicate policy rule for {src_ip}')
            if (
                type(max_pps) not in (int, float)
                or max_pps < 0
                or (isinstance(max_pps, float) and not isfinite(max_pps))
            ):
                raise ValueError('max_pps must be a finite non-negative number')
            if type(seconds) is not int or not 1 <= seconds <= MAX_HARD_TIMEOUT:
                raise ValueError(f'block_seconds must be an integer from 1 to {MAX_HARD_TIMEOUT}')
            self._rules[src_ip] = max_pps, seconds

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        blocked_until = self._blocked_until.setdefault(dpid, {})
        decisions = []
        for src_ip, rate in rates.items():
            rule = self._rules.get(src_ip)
            if rule is None:
                continue
            max_pps, seconds = rule
            if rate.pps > max_pps and timestamp >= blocked_until.get(src_ip, timestamp):
                blocked_until[src_ip] = timestamp + seconds
                decisions.append(BlockDecision(dpid, src_ip, seconds))
        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        return [
            {'src_ip': src_ip, 'until': until}
            for src_ip, until in self._blocked_until.get(dpid, {}).items()
            if timestamp < until
        ]

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocked_until.pop(dpid, None)
