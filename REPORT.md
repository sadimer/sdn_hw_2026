# Отчёт: Flow Monitoring & Anomaly Detection

ФИО: Торопецкий Александр Андреевич

## Алгоритм Задания 1

**Опрос (`tasks/task_1/task.py`).** Каждые `poll_interval` секунд (из `config/monitor.json`) для каждого datapath отправляется `OFPFlowStatsRequest` с фильтром `cookie = FORWARD_COOKIE` и `eth_type = 0x0800`. Идентификатор `xid` запроса и время отправки хранятся в `_pending[dpid]`. Новый запрос не отправляется, пока предыдущий не получил ответ, но не дольше `3 × poll_interval` (таймаут зависшего запроса). Фрагменты ответа накапливаются, пока выставлен `OFPMPF_REPLY_MORE`; ответы с чужим или устаревшим `xid` игнорируются. По последнему фрагменту `forwarding_counters` строит `FlowCounter`, и вызывается `publish_sample(dpid, time.monotonic(), counters)`.

**Расчёт (`tasks/task_1/monitor.py`).** Для каждого dpid хранится предыдущий срез `{flow_id: (packets, bytes, duration)}` и его время. Дельты считаются по каждому flow отдельно и затем суммируются по `src_ip`:
`pps = Σ max(0, Δpackets) / Δt`, `bps = Σ max(0, Δbytes) · 8 / Δt`.
- первый срез коммутатора — база (скорости 0);
- новый flow (нет в прошлом срезе) пропускается, ложного скачка нет;
- удалённый flow просто отсутствует, отрицательной скорости нет;
- сброс счётчика даёт нулевой прирост, новая база берётся из текущего значения;
- если `duration` flow с тем же id уменьшилась, flow считается переустановленным;
- при `Δt <= 0` скорости равны 0, старая база сохраняется;
- состояние разных dpid раздельное, `reset(dpid)` его стирает.

## Алгоритм Задания 2

**`PolicyEngine` (`tasks/task_2/policy.py`).** Конфигурация проверяется при создании (корректный IPv4, `max_pps >= 0`, `block_seconds` — положительное целое, без дублей), иначе `ValueError`. Блоки хранятся как `(dpid, src_ip) -> until`. `evaluate` возвращает только новые `BlockDecision` для источников с `pps > max_pps` (строго больше), пока блок действует — повторов нет. `active` возвращает действующие блоки и удаляет истёкшие, `reset` очищает один коммутатор.

**Блокировка (`tasks/task_2/task.py`).** `after_rates` передаёт скорости в `PolicyEngine` и для каждого решения вызывает `install_block`: `OFPFlowMod` с `priority = 300`, match `eth_type = 0x0800, ipv4_src = <ip>`, пустыми инструкциями (drop) и `hard_timeout = block_seconds`. Коммутатор сам удаляет правило. ARP и другие источники не затрагиваются, cookie блока отличается от `FORWARD_COOKIE`. Активные блоки попадают в поле `blocked` метрик.

## Результаты pytest

```text
mkdir -p ~/report_out
.venv/bin/python -m pytest -q 2>&1 | tee ~/report_out/pytest.txt
.......................                                                  [100%]
23 passed in 0.06s

```

## Пример metrics.json
```text
cat runtime/metrics.json | tee ~/report_out/metrics_task1.json
{
  "generated_at": "2026-12-01T21:46:07.893079+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 4581.665464947,
      "sources": {
        "10.0.0.1": {
          "packets": 238,
          "bytes": 23324,
          "pps": 85.094,
          "bps": 66713.979
        },
        "10.0.0.2": {
          "packets": 9,
          "bytes": 882,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.3": {
          "packets": 9,
          "bytes": 882,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 238,
          "bytes": 23324,
          "pps": 85.094,
          "bps": 66713.979
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 85.094
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 85.094
        },
        {
          "src_ip": "10.0.0.2",
          "pps": 0.0
        },
        {
          "src_ip": "10.0.0.3",
          "pps": 0.0
        }
      ],
      "blocked": []
    }
  }
}

{
  "generated_at": "2026-12-01T22:28:49.063041+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 7142.834865714,
      "sources": {
        "10.0.0.1": {
          "packets": 804,
          "bytes": 78792,
          "pps": 79.938,
          "bps": 62671.555
        },
        "10.0.0.2": {
          "packets": 15,
          "bytes": 1470,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.3": {
          "packets": 15,
          "bytes": 1470,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 1032,
          "bytes": 101136,
          "pps": 79.938,
          "bps": 62671.555
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 79.938
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 79.938
        },
        {
          "src_ip": "10.0.0.2",
          "pps": 0.0
        },
        {
          "src_ip": "10.0.0.3",
          "pps": 0.0
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 7152.834865714
        }
      ]
    }
  }
}
```

## dump-flows до блокировки
```text
sudo ovs-ofctl -O OpenFlow13 dump-flows s1 | tee ~/report_out/dump_before.txt
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=11.491s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:2
 cookie=0x53444e2026, duration=11.486s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:1
 cookie=0x53444e2026, duration=11.477s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:3
 cookie=0x53444e2026, duration=11.472s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=3,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:1
 cookie=0x53444e2026, duration=11.463s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=11.461s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x53444e2026, duration=11.374s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:3
 cookie=0x53444e2026, duration=11.359s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=3,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:2
 cookie=0x53444e2026, duration=11.328s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:4
 cookie=0x53444e2026, duration=11.323s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:2
 cookie=0x53444e2026, duration=11.293s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=3,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:4
 cookie=0x53444e2026, duration=11.291s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:3
 cookie=0x0, duration=20.346s, table=0, n_packets=60, n_bytes=4160, priority=0 actions=CONTROLLER:65535
```

## dump-flows после блокировки

```text
sleep 4; sudo ovs-ofctl -O OpenFlow13 dump-flows s1 | tee ~/report_out/dump_after.txt
cat runtime/metrics.json | tee ~/report_out/metrics_task2_blocked.json
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0xb10c, duration=2.952s, table=0, n_packets=208, n_bytes=20384, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=184.173s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:2
 cookie=0x53444e2026, duration=184.168s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:1
 cookie=0x53444e2026, duration=184.159s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:3
 cookie=0x53444e2026, duration=184.154s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=3,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:1
 cookie=0x53444e2026, duration=184.145s, table=0, n_packets=105, n_bytes=10290, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=184.143s, table=0, n_packets=143, n_bytes=14014, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x53444e2026, duration=184.056s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:3
 cookie=0x53444e2026, duration=184.041s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=3,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:2
 cookie=0x53444e2026, duration=184.010s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:4
 cookie=0x53444e2026, duration=184.005s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:2
 cookie=0x53444e2026, duration=183.975s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=3,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:4
 cookie=0x53444e2026, duration=183.973s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:3
 cookie=0x0, duration=193.028s, table=0, n_packets=72, n_bytes=5000, priority=0 actions=CONTROLLER:65535
{
  "generated_at": "2026-12-01T22:12:04.155181+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 6137.927575347,
      "sources": {
        "10.0.0.1": {
          "packets": 107,
          "bytes": 10486,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.2": {
          "packets": 3,
          "bytes": 294,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.3": {
          "packets": 3,
          "bytes": 294,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 145,
          "bytes": 14210,
          "pps": 0.0,
          "bps": 0.0
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 0.0
        },
        {
          "src_ip": "10.0.0.2",
          "pps": 0.0
        },
        {
          "src_ip": "10.0.0.3",
          "pps": 0.0
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 0.0
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 6145.915375588
        }
      ]
    }
  }
}
```
Если через 10+ секунд выполнить строку:
```text
sudo ovs-ofctl -O OpenFlow13 dump-flows s1 | grep priority=300
``` 
то терминал ничего не выведет, потому что произойдёт автоматическое снятие
## Integration-тест

```text
sudo /usr/bin/python3 tests/integration/check_live.py --task 1 2>&1 | tee ~/report_out/check_live_1.txt
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=308.37

sudo /usr/bin/python3 tests/integration/check_live.py --task 2 2>&1 | tee ~/report_out/check_live_2.txt
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=1.00
PASS: temporary drop rule installed for anomalous source
```

## Замечания
1. Блок в контроллере отсчитывается с момента решения, а `hard_timeout` в OVS — с момента получения Flow-Mod, поэтому реальное удаление правила может немного отличаться по времени. В метриках `until` равно `monotonic_timestamp + 10` (до этого момента контроллер считает блок активным).
2. В прогоне `check_live.py --task 2` значение `max observed pps = 1.00`, по-видимому, относится к предварительному `ping -c 5` (1 пакет/с): тест прерывает цикл сразу после появления drop-правила и не успевает перечитать метрики. Скорость быстрого пинга (около 300 pps) показана в прогоне `--task 1`, а превышение порога и блокировка подтверждены метриками (`pps = 79.938`, `blocked = 10.0.0.1`) и правилом `priority=300 ... actions=drop` в `dump-flows`.