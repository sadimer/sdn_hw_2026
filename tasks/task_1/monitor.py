"""Task 1 (6 points): compute per-source traffic rates from flow counters.

Pure Python: the tests exercise this module without Mininet or OSKen.
"""
from common.models import FlowCounter, SourceRate


class FlowRateTracker:
    def __init__(self):
        # Храним прошлое время и прошлые правила для каждого свича (dpid)
        self._last_time = {}
        self._last_flows = {}

    def reset(self, dpid: int) -> None:
        """Сброс истории при отключении свича."""
        self._last_time.pop(dpid, None)
        self._last_flows.pop(dpid, None)

    def update(
        self, dpid: int, timestamp: float, flows: list[FlowCounter]
    ) -> dict[str, SourceRate]:
        # Превращаем список правил в обычный словарь {id_правила: правило}
        current_flows = {}
        for flow in flows:
            current_flows[flow.flow_id] = flow

        # Если правил нет — сохраняем пустоту и выходим
        if len(flows) == 0:
            self._last_time[dpid] = timestamp
            self._last_flows[dpid] = {}
            return {}

        # Достаём прошлый замер (если его не было, вернётся None)
        prev_time = self._last_time.get(dpid)
        prev_flows = self._last_flows.get(dpid, {})

        # Вычисляем разницу времени (dt)
        dt = 0.0
        if prev_time is not None:
            dt = timestamp - prev_time

        # Считаем суммы пакетов, байт и прирост для каждого IP
        packets_sum = {}
        bytes_sum = {}
        delta_packets = {}
        delta_bytes = {}

        for flow in flows:
            ip = flow.src_ip
            # Обнуляем счётчики для нового IP, если встречаем его впервые в цикле
            if ip not in packets_sum:
                packets_sum[ip] = 0
                bytes_sum[ip] = 0
                delta_packets[ip] = 0
                delta_bytes[ip] = 0

            # Прибавляем текущие накопительные счётчики
            packets_sum[ip] += flow.packets
            bytes_sum[ip] += flow.bytes

            # Если есть прошлый замер и время выросло, считаем прирост
            if prev_time is not None and dt > 0 and flow.flow_id in prev_flows:
                old_flow = prev_flows[flow.flow_id]

                # Проверяем, что правило не пересоздавалось (duration не уменьшился)
                recreated = (
                    flow.duration is not None
                    and old_flow.duration is not None
                    and flow.duration < old_flow.duration
                )
                if not recreated:
                    dp = flow.packets - old_flow.packets
                    db = flow.bytes - old_flow.bytes
                    if dp >= 0 and db >= 0:
                        delta_packets[ip] += dp
                        delta_bytes[ip] += db

        # Запоминаем текущий замер на будущее (если время не пошло назад)
        if prev_time is None or dt > 0:
            self._last_time[dpid] = timestamp
            self._last_flows[dpid] = current_flows

        result = {}
        for ip in packets_sum:
            if dt > 0:
                pps = delta_packets[ip] / dt
                bps = (delta_bytes[ip] * 8) / dt
            else:
                pps = 0.0
                bps = 0.0

            result[ip] = SourceRate(
                packets=packets_sum[ip],
                bytes=bytes_sum[ip],
                pps=pps,
                bps=bps,
            )

        return result

