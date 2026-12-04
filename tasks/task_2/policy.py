"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from common.models import BlockDecision, SourceRate

import ipaddress
import math


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        if not isinstance(config, dict) or not isinstance(config.get('rules'), list):
            raise ValueError("config must be a dict with 'rules' list")

        self._policies = {}
        self._blocked = {}

        for rule in config['rules']:
            try:
                block_seconds = rule['block_seconds']
                src_ip = rule['src_ip']
                max_pps = rule['max_pps']

            except (KeyError, TypeError) as error:
                raise ValueError(f'incomplete rule {rule!r}') from error

            if not isinstance(src_ip, str):
                raise ValueError(f'src_ip must be string {src_ip!r}')
            
            src_ip = str(ipaddress.IPv4Address(src_ip))

            if (isinstance(max_pps, bool) or not isinstance(max_pps, (int, float))
                    or max_pps < 0 or not math.isfinite(max_pps)):
                raise ValueError(f'max_pps must be non-negative {max_pps!r}')

            if (isinstance(block_seconds, bool) or not isinstance(block_seconds, int)
                    or not 0 < block_seconds <= 2**16 - 1):
                raise ValueError(f'block_seconds must be in [1, 2^16-1]: {block_seconds!r}')

            if src_ip in self._policies:
                raise ValueError(f'duplicate ip {src_ip}')
            
            self._policies[src_ip] = (max_pps, block_seconds)

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        block_decisions = []
        blocked = self._blocked.setdefault(dpid, {})
        
        for src_ip, rate in sorted(rates.items()):
            if src_ip not in self._policies:
                continue

            if src_ip in blocked and blocked[src_ip] > timestamp:
                continue

            max_pps, seconds = self._policies[src_ip]
            if max_pps < rate.pps:
                blocked[src_ip] = seconds + timestamp
                block_decisions.append(BlockDecision(dpid, src_ip, seconds))

        return block_decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        result = []

        for src_ip, until in sorted(self._blocked.get(dpid, {}).items()):
            if timestamp < until:
                result.append({'src_ip': src_ip, 'until': until})

        return result

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocked.pop(dpid, None)
