# Отчёт по домашнему заданию № 2 — мониторинг потоков SDN

## Алгоритм

Контроллер OSKen периодически опрашивает подключённые коммутаторы через OpenFlow 1.3. Части ответа сопоставляются с запросом по идентификатору коммутатора и `xid`. После последней части контроллер передаёт счётчики IPv4-пересылки в модуль расчёта скоростей. При потере ответа следующий опрос возобновляется после тайм-аута.

Первый срез каждого коммутатора служит базой сравнения. Для каждого потока рассчитывается прирост числа пакетов и байтов за интервал между замерами. Скорости в пакетах и битах в секунду суммируются по IP источника. Новый или пересозданный поток начинает с нулевой скорости, а отрицательный прирост сброшенного счётчика заменяется нулём. Контроллер публикует результаты в `runtime/metrics.json`.

Когда скорость источника строго превышает его порог из `config/policies.json`, контроллер устанавливает правило `drop` с приоритетом `300` для IPv4-трафика этого источника. Пока запрет действует, повторное правило для того же источника на том же коммутаторе не устанавливается. По истечении `hard_timeout` коммутатор удаляет правило автоматически.

## Модульные тесты

```text
$ python3 -m pytest -q
23 passed in 0.03s
```

## Интеграционные тесты

```text
$ sudo "$PWD/.venv/bin/python3" tests/integration/check_live.py --task 1
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=200.85

$ sudo "$PWD/.venv/bin/python3" tests/integration/check_live.py --task 2
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=180.77
PASS: temporary drop rule installed for anomalous source
```

## Пример `runtime/metrics.json`

Замер обычного трафика после снятия блокировки. Для источника `10.0.0.1` зафиксировано `8.995 pps` и `7052.001 bps`.

```json
{  "generated_at": "2026-12-03T15:35:49.559533+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 6926.601897887,
      "sources": {
        "10.0.0.1": {
          "packets": 146,
          "bytes": 14308,
          "pps": 8.995,
          "bps": 7052.001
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
          "packets": 181,
          "bytes": 17738,
          "pps": 8.995,
          "bps": 7052.001
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 8.995
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 8.995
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

## Таблица потоков Open vSwitch

### До блокировки

```text
$ sudo ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0x53444e2026, duration=22.311s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=22.308s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=22.295s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=22.293s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=22.282s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=22.280s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=22.266s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=22.264s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=22.255s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=22.253s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=22.238s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=22.237s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=130.151s, table=0, n_packets=72, n_bytes=5072, priority=0 actions=CONTROLLER:65535
```

### Активная блокировка

В таблице появилось правило `priority=300` с `actions=drop` для IPv4-источника `10.0.0.1`. В этом запуске `hard_timeout` составлял 10 секунд.

```text
$ sudo ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0x0, duration=6.177s, table=0, n_packets=189, n_bytes=18522, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=441.381s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=441.378s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=441.365s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=441.363s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=441.352s, table=0, n_packets=112, n_bytes=10976, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=441.350s, table=0, n_packets=147, n_bytes=14406, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=441.336s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=441.334s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=441.325s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=441.323s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=441.308s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=441.307s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=549.221s, table=0, n_packets=85, n_bytes=5870, priority=0 actions=CONTROLLER:65535
```

### После истечения блокировки

Правило с приоритетом `300` исчезло. Повторный пинг от `h1` к `10.0.0.4` прошёл без потерь.

```text
$ sudo ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0x53444e2026, duration=780.434s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=780.431s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=780.418s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=780.416s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=780.405s, table=0, n_packets=112, n_bytes=10976, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=780.403s, table=0, n_packets=147, n_bytes=14406, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=780.389s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=780.387s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=780.378s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=780.376s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=780.361s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=780.360s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=888.274s, table=0, n_packets=87, n_bytes=6010, priority=0 actions=CONTROLLER:65535
```

```text
mininet> h1 ping -c 3 10.0.0.4
PING 10.0.0.4 (10.0.0.4) 56(84) bytes of data.
64 bytes from 10.0.0.4: icmp_seq=1 ttl=64 time=0.496 ms
64 bytes from 10.0.0.4: icmp_seq=2 ttl=64 time=0.094 ms
64 bytes from 10.0.0.4: icmp_seq=3 ttl=64 time=0.091 ms

--- 10.0.0.4 ping statistics ---
3 packets transmitted, 3 received, 0% packet loss, time 2044ms
rtt min/avg/max/mdev = 0.091/0.227/0.496/0.190 ms
```
