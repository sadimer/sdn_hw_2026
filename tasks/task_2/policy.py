"""Task 2: threshold detector and temporary-block state."""
import ipaddress
import math

from common.models import BlockDecision


class PolicyEngine:
    def __init__(self, config):
        if not isinstance(config, dict) or not isinstance(config.get('rules'), list):
            raise ValueError('config must contain a list "rules"') # ! validate config
        self._rules = {}
        for rule in config['rules']: # ! validate rules
            if not isinstance(rule, dict):
                raise ValueError('rule must be an object')
            ip = rule.get('src_ip') 
            max_pps = rule.get('max_pps')
            secs = rule.get('block_seconds')
            if not isinstance(ip, str):
                raise ValueError('src_ip must be a string')
            try:
                ip = str(ipaddress.IPv4Address(ip))
            except ValueError as exc:
                raise ValueError(f'invalid IPv4: {ip}') from exc
            if (isinstance(max_pps, bool) or not isinstance(max_pps, (int, float)) or not math.isfinite(max_pps) or max_pps < 0):
                raise ValueError('max_pps must be a number >= 0')
            if isinstance(secs, bool) or not isinstance(secs, int) or secs <= 0:
                raise ValueError('block_seconds must be a positive integer')
            if ip in self._rules:
                raise ValueError(f'duplicate rule for {ip}')
            self._rules[ip] = (max_pps, secs)
        self._blocks = {}  # ? dpid -> {ip: until}


    def _expire(self, dpid, timestamp):
        # ! cleans expired blocks
        blocks = self._blocks.get(dpid)
        if not blocks:
            return {}
        for ip in [ip for ip, until in blocks.items() if until <= timestamp]:
            del blocks[ip]
        return blocks

    def evaluate(self, dpid, timestamp, rates):
        # ! applies ot not applies the block according to rules
        blocks = self._blocks.get(dpid)
        if blocks is None:
            blocks = self._blocks[dpid] = {}
        self._expire(dpid, timestamp)

        decisions = []
        for ip in sorted(rates):
            rule = self._rules.get(ip)
            if rule is None or ip in blocks:
                continue
            max_pps, secs = rule
            if rates[ip].pps > max_pps:
                blocks[ip] = timestamp + secs
                decisions.append(BlockDecision(dpid, ip, secs))
        return decisions

    def active(self, dpid, timestamp):
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        # ! returns current blocks
        blocks = self._expire(dpid, timestamp)
        return [
            {
                'src_ip': ip, 
                'until': until
            } 
            for ip, until in sorted(blocks.items())
        ]

    def reset(self, dpid):
        """Forget blocks after disconnect/reconnect of this switch."""
        self._blocks.pop(dpid, None)
    