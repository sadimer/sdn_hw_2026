# Отчёт по SDN HW2

## Мониторинг трафика

Контроллер периодически запрашивает OpenFlow-статистику правил IPv4-пересылки. Части ответа с одним `xid` объединяются в один срез. Просроченный запрос заменяется новым через три интервала опроса.

Для каждого коммутатора хранится предыдущий срез. Прирост счётчиков вычисляется для каждого потока отдельно и суммируется по IP отправителя. Деление на прошедшее время даёт `pps`, а прирост байтов умножается на 8 для расчёта `bps`. Первые показания нового потока служат базой. Метрики публикуются в `runtime/metrics.json`.

## Временная блокировка

Контроллер читает пороги из `config/policies.json`. При скорости строго выше порога он устанавливает на соответствующем коммутаторе правило `drop` с приоритетом 300 для IPv4-пакетов от этого источника. Коммутатор сам удаляет правило по `hard_timeout`. Повторные измерения до истечения срока сохраняют исходное время окончания блокировки.

## Результаты тестов в Ubuntu

`.venv/bin/python3 -m pytest -q`

```text
23 passed in 0.04s
```

`sudo .venv/bin/python3 tests/integration/check_live.py --task 1`

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=199.94
```

`sudo .venv/bin/python3 tests/integration/check_live.py --task 2`

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=80.91
PASS: temporary drop rule installed for anomalous source
```

## Таблица правил OVS

Во всех трёх снимках выполнена команда `ovs-ofctl -O OpenFlow13 dump-flows s1`. При первоначальной проверке `h1` получил три ответа из трёх от `h4`.

### До блокировки

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=2.028s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=2.027s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=2.035s, table=0, n_packets=20, n_bytes=1696, priority=0 actions=CONTROLLER:65535
```

### Во время блокировки

Правило с приоритетом 300 и `hard_timeout=10` отбросило 261 пакет от `10.0.0.1` к моменту снимка.

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x0, duration=3.005s, table=0, n_packets=261, n_bytes=25578, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=6.034s, table=0, n_packets=90, n_bytes=8820, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=6.033s, table=0, n_packets=92, n_bytes=9016, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=6.041s, table=0, n_packets=26, n_bytes=2060, priority=0 actions=CONTROLLER:65535
```

### После истечения таймаута

Через 11 секунд в таблице остались правила пересылки с приоритетом 100 и правило для пакетов без совпадения. Временное правило `drop` истекло.

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=17.048s, table=0, n_packets=90, n_bytes=8820, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=17.047s, table=0, n_packets=92, n_bytes=9016, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=17.055s, table=0, n_packets=30, n_bytes=2340, priority=0 actions=CONTROLLER:65535
```

## Пример `runtime/metrics.json`

Снимок снят во время блокировки. IP источника присутствует в `blocked`, а нулевые `pps` и `bps` показывают нулевой прирост счётчиков пересылки за последний интервал.

```json
{
  "generated_at": "2026-12-02T23:34:41.459429+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 4166.290592598,
      "sources": {
        "10.0.0.1": {
          "packets": 90,
          "bytes": 8820,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 92,
          "bytes": 9016,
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
          "src_ip": "10.0.0.4",
          "pps": 0.0
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 4173.288095729
        }
      ]
    }
  }
}
```
