"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
import ipaddress

from common.models import BlockDecision, SourceRate


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        if not isinstance(config, dict) or not isinstance(config.get('rules'), list):
            raise ValueError('config must be a dict with a "rules" list')
        self._rules = {}  # src_ip -> (max_pps, block_seconds)
        for rule in config['rules']:
            if not isinstance(rule, dict):
                raise ValueError('each rule must be a dict')
            src_ip = self._validate_ip(rule.get('src_ip'))
            max_pps = rule.get('max_pps')
            if (
                isinstance(max_pps, bool)
                or not isinstance(max_pps, (int, float))
                or max_pps < 0
            ):
                raise ValueError('max_pps must be a non-negative number for ' + src_ip)
            block_seconds = rule.get('block_seconds')
            if (
                isinstance(block_seconds, bool)
                or not isinstance(block_seconds, int)
                or block_seconds <= 0
            ):
                raise ValueError(
                    'block_seconds must be a positive integer for ' + src_ip
                )
            if src_ip in self._rules:
                raise ValueError('duplicate rule for ' + src_ip)
            self._rules[src_ip] = (float(max_pps), block_seconds)
        self._blocks = {}  # dpid -> {src_ip: until_timestamp}

    @staticmethod
    def _validate_ip(value) -> str:
        if not isinstance(value, str):
            raise ValueError('src_ip must be a string')
        try:
            return str(ipaddress.IPv4Address(value))
        except ValueError as exc:
            raise ValueError('invalid IPv4 address: %r' % value) from exc

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        blocks = self._blocks.setdefault(dpid, {})
        self._prune(blocks, timestamp)
        decisions = []
        for src_ip, rate in rates.items():
            rule = self._rules.get(src_ip)
            if rule is None or src_ip in blocks:
                continue
            max_pps, block_seconds = rule
            if rate.pps > max_pps:
                blocks[src_ip] = timestamp + block_seconds
                decisions.append(BlockDecision(
                    dpid=dpid, src_ip=src_ip, block_seconds=block_seconds,
                ))
        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        blocks = self._blocks.get(dpid)
        if not blocks:
            return []
        self._prune(blocks, timestamp)
        return [
            {'src_ip': src_ip, 'until': until}
            for src_ip, until in sorted(blocks.items())
        ]

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocks.pop(dpid, None)

    @staticmethod
    def _prune(blocks: dict, timestamp: float) -> None:
        for src_ip in [ip for ip, until in blocks.items() if until <= timestamp]:
            del blocks[src_ip]
