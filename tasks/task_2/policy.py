"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
import ipaddress
from common.models import BlockDecision, SourceRate

class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        # TODO: parse rules, validate limits, track active blocks by (dpid, IP)
        self._rules = {}
        self._blocks = {}

        rules = config.get('rules')
        values = [rule["src_ip"] for rule in rules]
        has_duplicates = (len(values) != len(set(values)))
        if has_duplicates:
            return

        for rule in rules:
            src_ip = rule['src_ip']
            max_pps = float(rule['max_pps'])
            block_seconds = rule['block_seconds']
            try:
                src_ip = str(ipaddress.IPv4Address(src_ip))
            except:
                raise ValueError()
            if max_pps < 0:
                raise ValueError()
            if not (isinstance(block_seconds, int) and block_seconds > 0):
                raise ValueError()
            self._rules[src_ip] = (max_pps, block_seconds) 

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        # TODO
        decisions = []
        for ip, rate in rates.items():
            rule = self._rules.get(ip)
            if rule is None:
                continue
            max_pps, block_seconds = rule
            if rate.pps <= max_pps: #shouldn't be blocked
                continue
            until = self._blocks.get((dpid, ip))
            if (until is not None) and (until > timestamp): #already blocked
                continue 

            until = timestamp + block_seconds
            self._blocks[(dpid, ip)] = until
            decisions.append(BlockDecision(
                dpid=dpid,
                src_ip=ip,
                block_seconds=block_seconds
            ))


        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        active = []
        blocks = self._blocks
        for (cur_dpid, ip) in blocks.keys():
            if cur_dpid == dpid:
                tmp = {'src_ip': ip, 'until': blocks.get((dpid, ip))}
                if tmp['until'] > timestamp:
                    active.append(tmp)
        return active

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        # TODO
        blocks = self._blocks
        rm_keys = []
        for (cur_dpid, ip) in blocks.keys():
            if cur_dpid == dpid:
                rm_keys.append((dpid, ip))

        for key in rm_keys:
            del self._blocks[key]