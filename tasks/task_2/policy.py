"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from common.models import BlockDecision, SourceRate
from ipaddress import IPv4Address

class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        self._rules = {}
        self._blocks = {}
        
        for rule in config["rules"]:
            ip = str(IPv4Address(rule['src_ip']))
            limit = rule['max_pps']
            seconds = rule['block_seconds']
            if ip in self._rules:
                raise ValueError(f'Error PolicyEngine.__init__ ip {ip} exists')
            if limit < 0:
                raise ValueError(f'Error PolicyEngine.__init__ limit {limit} < 0')
            if not 1 <= seconds <= 65535:
                raise ValueError(f'Error PolicyEngine.__init__ invalid timeout {ip}')
            self._rules[ip] = limit, seconds

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        if dpid not in self._blocks:
            self._blocks[dpid] = {}

        blocks = self._blocks[dpid]
        new = []

        for ip, (limit, seconds) in self._rules.items():
            rate = rates.get(ip)
            if rate is None or rate.pps <= limit:
                continue

            until = blocks.get(ip)
            if until is not None and timestamp < until:
                continue

            blocks[ip] = timestamp + seconds
            new.append(BlockDecision(dpid, ip, seconds))

        return new

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        blocks = self._blocks.get(dpid, {})
        active_blocks = []

        for ip, until in sorted(blocks.items()):
            if timestamp < until:
                active_blocks.append({"src_ip": ip, "until": until})

        return active_blocks

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocks.pop(dpid, None)
