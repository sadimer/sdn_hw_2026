# Отчет по выполнению ДЗ (Flow Monitoring & Anomaly Detection)

## 1. Описание алгоритма
**Задание 1:** 
Контроллер с периодичностью отправляет `OFPFlowStatsRequest`. Мы используем `cookie=FORWARD_COOKIE` и `match=eth_type=0x0800`, чтобы получать статистику только по IPv4 forwarding flow entries. Ответы собираются с учетом `OFPMPF_REPLY_MORE`. Связь запрос-ответ отслеживается по `xid`. 
Вычисление скорости в `FlowRateTracker` основано на дельте накопительных счетчиков `packet_count`/`byte_count`. Если счетчик уменьшился или `duration` правила сбросилась, правило считается новым, и скорость равна 0. Используется `time.monotonic()` во избежание проблем с системными часами.

**Задание 2:** 
`PolicyEngine` валидирует конфигурацию и хранит активные блокировки в словаре. Если `pps` источника превышает `max_pps`, возвращается `BlockDecision`. В `task.py` на основе этого решения отправляется `OFPFlowMod` с `priority=300`, матчем по `ipv4_src` и пустыми инструкциями (drop). Обязательно задается `hard_timeout`, чтобы коммутатор сам удалил правило.

## 2. Результаты pytest
============================= test session starts ==============================
platform linux -- Python 3.14.0, pytest-9.2.0, pluggy-1.7.0
rootdir: /home/silence3/sdn_hw_my
configfile: pytest.ini
testpaths: tests/unit
plugins: anyio-4.8.0
collected 23 items

tests/unit/test_infrastructure.py .                                      [  4%]
tests/unit/test_task_1.py ............                                   [ 56%]
tests/unit/test_task_2.py ..........                                     [100%]

============================== 23 passed in 0.03s ==============================

## 3. Пример metrics.json
{
    "generated_at": "2026-12-03T10:21:40.636520+00:00",
    "switches": {
        "1": {
            "monotonic_timestamp": 2898.826648747,
            "sources": {
                "10.0.0.1": {
                    "packets": 2,
                    "bytes": 196,
                    "pps": 0.998,
                    "bps": 782.499
                },
                "10.0.0.4": {
                    "packets": 2,
                    "bytes": 196,
                    "pps": 0.998,
                    "bps": 782.499
                }
            },
            "top_talkers": [
                {
                    "src_ip": "10.0.0.1",
                    "pps": 0.998
                },
                {
                    "src_ip": "10.0.0.4",
                    "pps": 0.998
                }
            ],
            "blocked": []
        }
    }
}
## 4. Вывод ovs-ofctl dump-flows
Вывод до:
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x0, duration=74.472s, table=0, n_packets=36, n_bytes=2904, priority=0 actions=CONTROLLER:65535

Running "h1 ping -i 0.005 -c 800 10.0.0.4" in mininet...

Вывод после:
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=27.371s, table=0, n_packets=202, n_bytes=19796, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=27.368s, table=0, n_packets=254, n_bytes=24892, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=243.891s, table=0, n_packets=47, n_bytes=3618, priority=0 actions=CONTROLLER:65535
