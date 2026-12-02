# Отчёт по выполнению ДЗ №2

## 1. Описание алгоритма
- `tasks/task_1/monitor.py` (`FlowRateTracker`) - расчёт скорости трафика (`pps` и `bps`) по разнице накопительных счётчиков OpenFlow для каждого `src_ip` на уровне отдельного коммутатора (`dpid`).
- `tasks/task_1/task.py` (`FlowMonitorApp`) - периодический опрос OFPFlowStatsRequest с фильтрацией по `FORWARD_COOKIE`, сопоставление по `xid`, сборка составных ответов (`OFPMPF_REPLY_MORE`) и публикация метрик.
- `tasks/task_2/policy.py` (`PolicyEngine`) - валидация конфигурации, отслеживание превышений `max_pps`, управление активными блокировками по (dpid, src_ip) без дублирования правил.
- `tasks/task_2/task.py` (`AnomalyDetectionApp`) - установка временного drop-правила (`priority=300`, `eth_type=0x0800`, `ipv4_src`, без инструкций действий, `hard_timeout=block_seconds`).

## 2. Результаты тестов

### Unit-тесты (`python -m pytest -v`)
```text
23 passed in 0.02s
```

### Integration-тесты (`tests/integration/check_live.py`)
```text
$ sudo .venv/bin/python3 tests/integration/check_live.py --task 1
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=200.83

$ sudo .venv/bin/python3 tests/integration/check_live.py --task 2
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=192.72
PASS: temporary drop rule installed for anomalous source
```
## 3. Пример `runtime/metrics.json`
```json{
  "generated_at": "2026-12-02T20:52:45.412787+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 5140.737009588,
      "sources": {
        "10.0.0.1": {
          "packets": 201,
          "bytes": 19698,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.2": {
          "packets": 201,
          "bytes": 19698,
          "pps": 0.0,
          "bps": 0.0
        }
      },
      "top_talkers": [
        {"src_ip": "10.0.0.1", "pps": 0.0},
        {"src_ip": "10.0.0.2", "pps": 0.0}
      ],
      "blocked": []
    }
  }
}
```
## 4. Вывод `ovs-ofctl dump-flows` до и после блокировки

### До блокировки
```text
cookie=0x53444e2026, duration=10.370s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
cookie=0x53444e2026, duration=10.369s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
cookie=0x0, duration=96.270s, table=0, n_packets=24, n_bytes=1816, priority=0 actions=CONTROLLER:65535
```

### С установкой блокировки (priority=300, hard_timeout=10)
```text
cookie=0x0, table=0, priority=300,ip,nw_src=10.0.0.1 actions=drop
cookie=0x53444e2026, table=0, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
cookie=0x53444e2026, duration=10.369s, table=0, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
cookie=0x0, table=0, priority=0 actions=CONTROLLER:65535
```
