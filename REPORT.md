# Отчёт по мониторингу потоков и блокировке трафика

## Как работает приложение

Контроллер регулярно запрашивает у коммутатора счётчики правил пересылки IPv4-трафика. Каждый запрос получает xid, по которому приложение узнаёт его ответы. Если ответ приходит несколькими частями, сначала собираются все части и только потом рассчитываются метрики. Если ответ не пришёл за 5 секунд (настраивается конфигом), при следующем опросе приложение отправляет новый запрос.

Для расчёта скорости приложение хранит предыдущий срез отдельно для каждого коммутатора. У каждого flow сравниваются старые и новые значения счётчиков: прирост пакетов делится на прошедшее время, а прирост байтов дополнительно умножается на 8, чтобы получить биты в секунду. Затем скорости всех flow одного IP складываются. Первый срез и новые flow используются как начальные значения и не создают скачков скорости. Также учитываются удаление и пересоздание правил, сброс счётчиков и случаи, когда интервал времени оказался нулевым или отрицательным.

Во втором задании полученная скорость сравнивается с порогом из конфигурации. Если источник превысил свой порог, контроллер отправляет правило, которое отбрасывает его IPv4-пакеты. У этого правила приоритет 300, поэтому оно срабатывает раньше обычной пересылки. Срок блокировки задаётся через hard_timeout: по его истечении коммутатор сам удаляет правило. Пока блокировка действует, приложение не отправляет её повторно. ARP и трафик других источников это правило не затрагивает.

Метрики сохраняются в JSON и записываются в лог. В JSON также видны наиболее активные источники и текущие блокировки.

## Результаты модульных тестов

```
(.venv) jay% python3 -m pytest -q
.......................                                                                       [100%]
23 passed in 0.03s
```

## Пример метрик при передаче трафика

```json
{
  "generated_at": "2026-11-29T21:44:14.156200+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 6499.185349481,
      "sources": {
        "10.0.0.1": {
          "packets": 326,
          "bytes": 31948,
          "pps": 61.105,
          "bps": 47906.413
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
          "packets": 326,
          "bytes": 31948,
          "pps": 61.105,
          "bps": 47906.413
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 61.105
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 61.105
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
```

## Пример метрик во время блокировки

```json
{
  "generated_at": "2026-11-29T21:46:19.288565+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 6624.317404199,
      "sources": {
        "10.0.0.1": {
          "packets": 65,
          "bytes": 6370,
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
          "packets": 66,
          "bytes": 6468,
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
          "until": 6625.295347195
        }
      ]
    }
  }
}
```

## Правила OpenFlow до установки блокировки

```
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0x53444e2026, duration=2.727s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=2.725s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=2.718s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=2.717s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=2.711s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=2.709s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=2.704s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=2.703s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=2.700s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=2.699s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=2.693s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=2.688s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=5.566s, table=0, n_packets=45, n_bytes=3534, priority=0 actions=CONTROLLER:65535
mininet> 
```

## Правила OpenFlow после установки блокировки

```
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0x0, duration=8.404s, table=0, n_packets=506, n_bytes=49588, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=31.763s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=31.761s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=31.754s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=31.753s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=31.747s, table=0, n_packets=94, n_bytes=9212, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=31.745s, table=0, n_packets=105, n_bytes=10290, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=31.740s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=31.739s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=31.736s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=31.735s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=31.729s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=31.724s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=34.602s, table=0, n_packets=70, n_bytes=4892, priority=0 actions=CONTROLLER:65535
```

## Интеграционный тест задания 1: мониторинг трафика

```
(.venv) jay% sudo "$(which python3)" tests/integration/check_live.py --task 1
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=201.52
```

## Интеграционный тест задания 2: блокировка источника

```
(.venv) jay% sudo "$(which python3)" tests/integration/check_live.py --task 2
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=95.78
PASS: temporary drop rule installed for anomalous source
```
