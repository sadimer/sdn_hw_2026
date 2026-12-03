"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
import ipaddress

from common.models import BlockDecision, SourceRate


class PolicyEngine:
    def __init__(self, config: dict):
        if not isinstance(config, dict) or 'rules' not in config:
            raise ValueError('Неверный формат конфигурации')

        self._max_pps = {}
        self._block_seconds = {}

        for rule in config['rules']:
            raw_ip = rule.get('src_ip')
            max_pps = rule.get('max_pps')
            block_seconds = rule.get('block_seconds')

            if not isinstance(raw_ip, str):
                raise ValueError('IP должен быть строкой')
            try:
                ip = str(ipaddress.IPv4Address(raw_ip))
            except Exception:
                raise ValueError(f'Некорректный IPv4: {raw_ip}')

            if ip in self._max_pps:
                raise ValueError(f'Дубликат IP в правилах: {ip}')

            if isinstance(max_pps, bool) or not isinstance(max_pps, (int, float)) or max_pps < 0:
                raise ValueError(f'Неверный порог max_pps: {max_pps}')

            if isinstance(block_seconds, bool) or not isinstance(block_seconds, int) or block_seconds <= 0:
                raise ValueError(f'Неверное время блокировки: {block_seconds}')

            self._max_pps[ip] = float(max_pps)
            self._block_seconds[ip] = block_seconds

        self._blocks = {}

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        if dpid not in self._blocks:
            self._blocks[dpid] = {}

        # Оставляем только те блокировки, у которых срок ещё не истёк
        active_now = {}
        for ip, until in self._blocks[dpid].items():
            if timestamp < until:
                active_now[ip] = until
        self._blocks[dpid] = active_now

        decisions = []
        for ip, rate in rates.items():
            if ip not in self._max_pps:
                continue
            if ip in self._blocks[dpid]:
                continue
            if rate.pps > self._max_pps[ip]:
                seconds = self._block_seconds[ip]
                self._blocks[dpid][ip] = timestamp + seconds
                decisions.append(BlockDecision(dpid=dpid, src_ip=ip, block_seconds=seconds))

        return decisions

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        if dpid not in self._blocks:
            return []

        active_now = {}
        result = []
        for ip, until in self._blocks[dpid].items():
            if timestamp < until:
                active_now[ip] = until
                result.append({'src_ip': ip, 'until': until})
        self._blocks[dpid] = active_now
        return result

    def reset(self, dpid: int) -> None:
        self._blocks.pop(dpid, None)
