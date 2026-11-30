"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from common.models import BlockDecision, SourceRate
from ipaddress import IPv4Address

class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""
        # TODO: parse rules, validate limits, track active blocks by (dpid, IP)
        self.banned = dict()
        self.rules = dict()
        for rule in config['rules']:
            if type(rule["block_seconds"]) is not int or rule["block_seconds"] <= 0:
                raise ValueError("block_seconds must be positive integer")
            if rule["max_pps"] < 0:
                raise ValueError("max_pps must be positive or zero")
            IPv4Address(rule["src_ip"])
            self.rules[rule["src_ip"]] = {"max_pps": rule["max_pps"], "block_seconds": rule["block_seconds"]}
        if len(self.rules) != len(config["rules"]):
            raise ValueError("Ip must be unique")

    def evaluate(
            self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """
        # TODO
        res = []
        self.banned.setdefault(dpid, {})
        for ip, rate in rates.items():
            params = self.rules.get(ip)
            if params is None:
                continue
            if rate.pps > params["max_pps"]:
                info_last_ban = self.banned[dpid].get(ip)
                if info_last_ban is not None:
                    if info_last_ban > timestamp:
                        continue
                res.append(BlockDecision(dpid=dpid, src_ip=ip, block_seconds=params["block_seconds"]))
                self.banned[dpid][ip] = timestamp + params["block_seconds"]
        return res

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""
        if self.banned.get(dpid) is None:
            return []
        res = []
        for ip, time in self.banned[dpid].items():
            if time > timestamp:
                res.append({"src_ip": ip, "until": time})
        return res

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""
        # TODO
        self.banned.pop(dpid,None)