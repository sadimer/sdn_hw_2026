"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
import ipaddress

from common.models import BlockDecision, SourceRate


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        self._rules = {}
        self._blocks = {}

        for rule in config.get('rules', []):
            raw_ip = rule['src_ip']
            if not isinstance(raw_ip, str):
                raise ValueError(f'src_ip must be a string: {raw_ip!r}')
            ip = str(ipaddress.IPv4Address(raw_ip))

            max_pps = rule['max_pps']
            if isinstance(max_pps, bool) or not isinstance(max_pps, (int, float)) or max_pps < 0:
                raise ValueError(f'max_pps must be a number >= 0 for {ip}')

            seconds = rule['block_seconds']
            if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds <= 0:
                raise ValueError(f'block_seconds must be a positive integer for {ip}')

            if ip in self._rules:
                raise ValueError(f'duplicate rule for {ip}')
            self._rules[ip] = (max_pps, seconds)

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        decisions = []
        for ip in sorted(rates):
            rule = self._rules.get(ip)
            if rule is None:
                continue
            max_pps, seconds = rule

            until = self._blocks.get((dpid, ip))
            if until is not None:
                if timestamp < until:
                    continue
                del self._blocks[(dpid, ip)]

            if rates[ip].pps > max_pps:
                self._blocks[(dpid, ip)] = timestamp + seconds
                decisions.append(BlockDecision(dpid=dpid, src_ip=ip, block_seconds=seconds))
        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        for key in [k for k, until in self._blocks.items() if k[0] == dpid and until <= timestamp]:
            del self._blocks[key]
        return [
            {'src_ip': ip, 'until': until}
            for (d, ip), until in sorted(self._blocks.items())
            if d == dpid
        ]

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        for key in [k for k in self._blocks if k[0] == dpid]:
            del self._blocks[key]
