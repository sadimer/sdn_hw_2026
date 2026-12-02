import ipaddress
from common.models import BlockDecision, SourceRate


class PolicyEngine:
    def __init__(self, config: dict):
        if not isinstance(config, dict) or 'rules' not in config or not isinstance(config['rules'], list):
            raise ValueError('Invalid policy configuration')

        self._rules: dict[str, tuple[float, int]] = {}
        self._active: dict[int, dict[str, float]] = {}

        for rule in config['rules']:
            if not isinstance(rule, dict):
                raise ValueError('Invalid rule entry')
            src_ip = rule.get('src_ip')
            max_pps = rule.get('max_pps')
            block_seconds = rule.get('block_seconds')
            try:
                ipaddress.IPv4Address(src_ip)
            except Exception as exc:
                raise ValueError(f'Invalid src_ip: {src_ip}') from exc

            if isinstance(max_pps, bool) or not isinstance(max_pps, (int, float)) or max_pps < 0:
                raise ValueError('Invalid max_pps')
            if isinstance(block_seconds, bool) or not isinstance(block_seconds, int) or block_seconds <= 0:
                raise ValueError('Invalid block_seconds')

            self._rules[src_ip] = (float(max_pps), int(block_seconds))
    def _cleanup(self, dpid: int, timestamp: float) -> dict[str, float]:
        switch_blocks = self._active.get(dpid)
        if not switch_blocks:
            return {}
        expired = [ip for ip, until in switch_blocks.items() if timestamp >= until]
        for ip in expired:
            del switch_blocks[ip]
        return switch_blocks

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        switch_blocks = self._cleanup(dpid, timestamp)
        decisions: list[BlockDecision] = []
        for ip, rate in sorted(rates.items()):
            rule = self._rules.get(ip)
            if rule is None:
                continue
            max_pps, block_seconds = rule
            if rate.pps > max_pps and ip not in switch_blocks:
                self._active.setdefault(dpid, {})[ip] = timestamp + block_seconds
                decisions.append(BlockDecision(dpid=dpid, src_ip=ip, block_seconds=block_seconds))

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        switch_blocks = self._cleanup(dpid, timestamp)
        return [
            {'src_ip': ip, 'until': until}
            for ip, until in sorted(switch_blocks.items())
        ]

    def reset(self, dpid: int) -> None:
        self._active.pop(dpid, None)
