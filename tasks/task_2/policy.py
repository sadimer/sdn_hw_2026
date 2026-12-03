"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
import ipaddress
from common.models import BlockDecision, SourceRate


class PolicyEngine:
    def __init__(self, config: dict):
        self.rules: dict[str, tuple[float, int]] = {}
        
        # 1. Проверка самого словаря конфигурации
        if not isinstance(config, dict) or "rules" not in config:
            raise ValueError("Config must be a dict with a 'rules' key")
            
        rules_list = config["rules"]
        if not isinstance(rules_list, list):
            raise ValueError("'rules' must be a list")
            
        for rule in rules_list:
            if not isinstance(rule, dict):
                raise ValueError(f"Rule must be a dict, got {type(rule)}")
                
            # 2. Проверка наличия всех ключей
            for key in ("src_ip", "max_pps", "block_seconds"):
                if key not in rule:
                    raise ValueError(f"Rule missing '{key}': {rule}")
                    
            src_ip = rule["src_ip"]
            max_pps = rule["max_pps"]
            block_seconds = rule["block_seconds"]
            
            # 3. Проверка, что src_ip является валидным IP-адресом
            try:
                ipaddress.ip_address(src_ip)
            except ValueError:
                raise ValueError(f"Invalid IP address: {src_ip}")
                
            # 4. Проверка типов и значений
            if not isinstance(max_pps, (int, float)) or isinstance(max_pps, bool) or max_pps <= 0:
                raise ValueError(f"max_pps must be a positive number: {rule}")
                
            if not isinstance(block_seconds, int) or isinstance(block_seconds, bool) or block_seconds <= 0:
                raise ValueError(f"block_seconds must be a positive integer: {rule}")
                
            self.rules[src_ip] = (float(max_pps), int(block_seconds))

        # (dpid, src_ip) -> until (absolute timestamp)
        self._active: dict[tuple[int, str], float] = {}

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        decisions: list[BlockDecision] = []
        for src_ip, rate in rates.items():
            rule = self.rules.get(src_ip)
            if rule is None:
                continue
            max_pps, block_seconds = rule
            if rate.pps <= max_pps:
                continue

            key = (dpid, src_ip)
            until = self._active.get(key)
            if until is not None and until > timestamp:
                continue

            self._active[key] = timestamp + block_seconds
            decisions.append(
                BlockDecision(dpid=dpid, src_ip=src_ip, block_seconds=block_seconds)
            )
        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        result: list[dict] = []
        for (d, src), until in list(self._active.items()):
            if d != dpid:
                continue
            if until <= timestamp:
                del self._active[(d, src)]
                continue
            result.append({"src_ip": src, "until": until})
        return result

    def reset(self, dpid: int) -> None:
        for key in [k for k in self._active if k[0] == dpid]:
            del self._active[key]
