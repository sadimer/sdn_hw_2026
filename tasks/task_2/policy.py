"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from common.models import BlockDecision, SourceRate
import ipaddress
import math

from common.models import BlockDecision, SourceRate
class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        if not isinstance(config, dict) or not isinstance(config.get('rules'), list):
            raise ValueError("Config must be a dict containing a 'rules' list")
        self._rules: dict[str, tuple[float, int]] = {}
        self._blocks: dict[int, dict[str, float]] = {}
        for rule in config['rules']:
            if not isinstance(rule, dict):
                raise ValueError('Each policy rule must be a dict')
            src_ip = rule.get('src_ip')
            if not isinstance(src_ip, str):
                raise ValueError(f'Invalid src_ip: {src_ip!r}')
            try:
                ip_obj = ipaddress.IPv4Address(src_ip)
            except ipaddress.AddressValueError as exc:
                raise ValueError(f'Invalid IPv4 address: {src_ip!r}') from exc
            normalized_ip = str(ip_obj)
            if normalized_ip in self._rules:
                raise ValueError(f'Duplicate rule for src_ip={normalized_ip}')
            max_pps = rule.get('max_pps')
            if (
                isinstance(max_pps, bool)
                or not isinstance(max_pps, (int, float))
                or not math.isfinite(max_pps)
                or max_pps < 0
            ):
                raise ValueError(f'Invalid max_pps for {normalized_ip}: {max_pps!r}')
            block_seconds = rule.get('block_seconds')
            if (
                isinstance(block_seconds, bool)
                or not isinstance(block_seconds, int)
                or block_seconds <= 0
            ):
                raise ValueError(
                    f'Invalid block_seconds for {normalized_ip}: {block_seconds!r}'
                )

            self._rules[normalized_ip] = (float(max_pps), block_seconds)
    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        switch_blocks = self._blocks.setdefault(dpid, {})
        expired = [ip for ip, until in switch_blocks.items() if until <= timestamp]
        for ip in expired:
            del switch_blocks[ip]
        decisions: list[BlockDecision] = []
        for src_ip, rate in sorted(rates.items()):
            rule = self._rules.get(src_ip)
            if rule is None:
                continue
            max_pps, block_seconds = rule
            if rate.pps <= max_pps:
                continue
            if src_ip in switch_blocks:
                continue
            switch_blocks[src_ip] = timestamp + block_seconds
            decisions.append(
                BlockDecision(
                    dpid=dpid,
                    src_ip=src_ip,
                    block_seconds=block_seconds,
                )
            )
        return decisions
    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        switch_blocks = self._blocks.get(dpid)
        if not switch_blocks:
            return []
        return [
            {'src_ip': src_ip, 'until': until}
            for src_ip, until in sorted(switch_blocks.items())
            if until > timestamp
        ]
    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocks.pop(dpid, None)
