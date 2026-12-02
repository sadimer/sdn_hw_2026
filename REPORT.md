# Отчёт по SDN HW2

## Мониторинг трафика

Контроллер периодически запрашивает у Open vSwitch счётчики IPv4-пересылки. Если ответ приходит частями, контроллер собирает их по идентификатору запроса `xid` и обрабатывает данные после последней части. Если за три интервала опроса полный ответ так и не пришёл, контроллер отправляет новый запрос.

Для каждого коммутатора контроллер сравнивает счётчики с показаниями предыдущего опроса. Он считает прирост по каждому потоку и складывает значения по IP отправителя. Прирост пакетов делится на время между опросами, чтобы получить `pps`. Прирост байтов умножается на 8 и делится на то же время, чтобы получить `bps`. Первые показания нового потока служат базой. Контроллер записывает результат в `runtime/metrics.json`.

## Временная блокировка

Контроллер берёт пороги и время блокировки из `config/policies.json`. Если `pps` источника строго выше порога, контроллер устанавливает правило `drop` с приоритетом 300 для IPv4-пакетов от этого отправителя. Параметр `hard_timeout` задаёт срок, после которого OVS удаляет правило. Блокировка действует до первоначально установленного срока.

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

## Проверка блокировки в Mininet

Сначала `h1` отправил три запроса `ping` к `h4` и получил три ответа. Таблицу правил коммутатора `s1` проверил командой `ovs-ofctl -O OpenFlow13 dump-flows s1` до запуска частого `ping`, во время блокировки и после истечения таймаута.

### До блокировки

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=2.028s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=2.027s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=2.035s, table=0, n_packets=20, n_bytes=1696, priority=0 actions=CONTROLLER:65535
```

### Во время блокировки

После запуска частого `ping` в таблице появилось правило `drop` для `10.0.0.1`. У правила `priority=300` и `hard_timeout=10`. Поле `n_packets=261` показывает, сколько пакетов OVS отбросил к моменту проверки.

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x0, duration=3.005s, table=0, n_packets=261, n_bytes=25578, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=6.034s, table=0, n_packets=90, n_bytes=8820, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=6.033s, table=0, n_packets=92, n_bytes=9016, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=6.041s, table=0, n_packets=26, n_bytes=2060, priority=0 actions=CONTROLLER:65535
```

### После истечения таймаута

Через 11 секунд снова выполнил `ovs-ofctl`. К этому моменту OVS уже удалил временное правило по таймауту.

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=17.048s, table=0, n_packets=90, n_bytes=8820, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=17.047s, table=0, n_packets=92, n_bytes=9016, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=17.055s, table=0, n_packets=30, n_bytes=2340, priority=0 actions=CONTROLLER:65535
```

## Метрики во время блокировки

Пока правило `drop` действовало, выполнил `cat runtime/metrics.json`. В списке `blocked` указан `10.0.0.1`. Значения `pps` и `bps` равны нулю, потому что прирост счётчиков пересылки за последний интервал был нулевым.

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
