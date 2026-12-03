# Отчёт по Flow Monitoring & Anomaly Detection

ФИО: Юлов Павел Дмитриевич

## Алгоритм задания 1

1. Контроллер раз в секунду запрашивает у каждого коммутатора счётчики пакетов и байтов для правил IPv4-пересылки. Эти правила он выбирает по метке `FORWARD_COOKIE`.
2. Каждый запрос получает номер `xid`. По нему контроллер собирает все части одного ответа и пропускает ответы на устаревшие запросы.
3. Для каждого потока `FlowRateTracker` сравнивает счётчики с предыдущим замером на том же коммутаторе. Затем он складывает приросты потоков с одинаковым IP-адресом источника.
4. Чтобы получить `pps` (пакеты в секунду), трекер делит прирост числа пакетов на время между замерами. Для `bps` (биты в секунду) он умножает прирост числа байтов на 8 и делит на то же время.

Первый замер нового потока служит точкой отсчёта. Если правило переустановили, отсчёт начинается заново. Удалённые потоки в следующий замер не входят.

## Алгоритм задания 2

1. Для каждого IP-адреса из `config/policies.json` контроллер сравнивает измеренную скорость с порогом `max_pps`.
2. Если скорость выше порога, контроллер временно блокирует IPv4-пакеты от этого адреса на конкретном коммутаторе. Например, для `10.0.0.1` блокировка включается при скорости выше 40 пакетов в секунду и длится 10 секунд.
3. Правило блокировки имеет приоритет 300, а правило пересылки — 100. Поэтому коммутатор отбрасывает пакеты заблокированного источника. Пока блокировка действует, контроллер не продлевает её при каждом замере.
4. По истечении `hard_timeout` коммутатор сам удаляет правило, и обычная пересылка возобновляется.

## Результаты pytest

Проверка на Debian 12
`.venv/bin/python -m pytest -q`.

```text
.......................                                                  [100%]
23 passed in 0.02s
```

## Пример metrics.json
```json
{
  "generated_at": "2026-12-03T18:43:33.895381+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 16051.438060595,
      "sources": {
        "10.0.0.1": {
          "packets": 193,
          "bytes": 18914,
          "pps": 189.867,
          "bps": 148855.664
        },
        "10.0.0.4": {
          "packets": 193,
          "bytes": 18914,
          "pps": 189.867,
          "bps": 148855.664
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 189.867
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 189.867
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 16061.438060595
        }
      ]
    }
  }
}
```

## dump-flows до блокировки
```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x53444e2026, duration=0.033s, table=0, n_packets=0, n_bytes=0, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=0.032s, table=0, n_packets=0, n_bytes=0, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=2.040s, table=0, n_packets=22, n_bytes=1884, priority=0 actions=CONTROLLER:65535
```

## dump-flows после блокировки
```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
 cookie=0x0, duration=0.026s, table=0, n_packets=66, n_bytes=6468, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=5.363s, table=0, n_packets=193, n_bytes=18914, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:4
 cookie=0x53444e2026, duration=5.362s, table=0, n_packets=259, n_bytes=25382, priority=100,ip,in_port=4,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:1
 cookie=0x0, duration=7.370s, table=0, n_packets=30, n_bytes=2428, priority=0 actions=CONTROLLER:65535
```

## Интеграционные тесты

`sudo .venv/bin/python tests/integration/check_live.py --task 1`

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=200.84
```

`sudo .venv/bin/python tests/integration/check_live.py --task 2`

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=189.87
PASS: temporary drop rule installed for anomalous source
```