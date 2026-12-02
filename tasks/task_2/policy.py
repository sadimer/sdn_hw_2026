"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from dataclasses import dataclass
import ipaddress
import math

from common.models import BlockDecision, SourceRate

@dataclass(frozen=True)
class _PolicyRule:
    src_ip: str
    max_pps: float
    block_seconds: int

class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        if not isinstance(config, dict) or 'rules' not in config:
            raise ValueError("Policy config must be a dict containing a 'rules' list")

        raw_rules = config['rules']
        if not isinstance(raw_rules, list):
            raise ValueError("'rules' must be a list")

        self._rules: dict[str, _PolicyRule] = {}
        self._blocked: dict[int, dict[str, float]] = {}

        for item in raw_rules:
            if not isinstance(item, dict):
                raise ValueError('Each policy rule must be a dict')

            for field in ('src_ip', 'max_pps', 'block_seconds'):
                if field not in item:
                    raise ValueError(f"Missing required field '{field}' in rule")

            src_ip = item['src_ip']
            if not isinstance(src_ip, str):
                raise ValueError(f'Invalid IPv4 address: {src_ip!r}')
            try:
                parsed_ip = ipaddress.IPv4Address(src_ip)
            except ipaddress.AddressValueError as exc:
                raise ValueError(f'Invalid IPv4 address: {src_ip!r}') from exc
            normalized_ip = str(parsed_ip)
            if normalized_ip in self._rules:
                raise ValueError(f'Duplicate policy rule for src_ip={normalized_ip}')

            max_pps = item['max_pps']
            if (
                isinstance(max_pps, bool)
                or not isinstance(max_pps, (int, float))
                or not math.isfinite(max_pps)
                or max_pps < 0
            ):
                raise ValueError(f'max_pps must be a finite number >= 0, got {max_pps!r}')

            block_seconds = item['block_seconds']
            if (
                isinstance(block_seconds, bool)
                or not isinstance(block_seconds, int)
                or block_seconds <= 0
            ):
                raise ValueError(
                    f'block_seconds must be a positive integer, got {block_seconds!r}'
                )

            self._rules[normalized_ip] = _PolicyRule(
                src_ip=normalized_ip,
                max_pps=float(max_pps),
                block_seconds=block_seconds,
            )

    def _prune_expired(self, dpid: int, timestamp: float) -> dict[str, float]:
        active_map = self._blocked.get(dpid)
        if not active_map:
            return {}
        expired = [ip for ip, until in active_map.items() if until <= timestamp]
        for ip in expired:
            del active_map[ip]
        if not active_map:
            self._blocked.pop(dpid, None)
            return {}
        return active_map

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        active_map = self._prune_expired(dpid, timestamp)
        decisions: list[BlockDecision] = []

        for src_ip, rate in sorted(rates.items()):
            rule = self._rules.get(src_ip)
            if rule is None:
                continue
            if src_ip in active_map:
                continue
            if rate.pps > rule.max_pps:
                if dpid not in self._blocked:
                    self._blocked[dpid] = {}
                    active_map = self._blocked[dpid]
                active_map[src_ip] = timestamp + rule.block_seconds
                decisions.append(
                    BlockDecision(
                        dpid=dpid,
                        src_ip=src_ip,
                        block_seconds=rule.block_seconds,
                    )
                )

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        active_map = self._blocked.get(dpid)
        if not active_map:
            return []
        return [
            {'src_ip': src_ip, 'until': until}
            for src_ip, until in sorted(active_map.items())
            if until > timestamp
        ]

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocked.pop(dpid, None)
