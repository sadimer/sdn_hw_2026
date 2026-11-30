# REPORT.md

Мониторинг сетевого трафика и автоматическая временная блокировка аномальных IPv4-источников с использованием OSKen и OpenFlow 1.3.

## Unit Тесты

```bash
python3 -m pytest -q
```

Результат: 
```text
23 passed
```

## Task 1

Контроллер периодически отправляет OFPFlowStatsRequest. Ответы сопоставляются по xid, multipart-ответы объединяются. Тайм-аут составляет три интервала опроса.
Скорости вычисляются по формулам: 

```text
PPS = max(0, Δpackets) / Δt
BPS = 8 * max(0, Δbytes) / Δt
```

Для новых и пересозданных потоков скорость равна нулю. Удалённые потоки не учитываются. Статистика агрегируется по IP-адресам источников независимо для каждого коммутатора. Результаты экспортируются в runtime/metrics.json.

### Интеграционный тест

Терминал 1:
```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
```
Терминал 2:
```bash
sudo mn -c
sudo "$(which python3)" tests/integration/check_live.py --task 1
```
Результат:
```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=210.89
```

### Пример метрик

Терминал 2:
```bash
sudo "$(which python3)" tasks/task_1/mininet_cli.py
```

Mininet:
```bash
pingall
h1 ping -i 0.01 -c 2000 10.0.0.4
```

Терминал 3:
```bash
watch -n 0.5 cat runtime/metrics.json
```

Результат:
```text
{
  "generated_at": "2026-11-28T16:36:34.621367+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 20568.150207621,
      "sources": {
        "10.0.0.1": {
          "packets": 3638,
          "bytes": 356524,
          "pps": 63.118,
          "bps": 49484.177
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
          "packets": 3638,
          "bytes": 356524,
          "pps": 63.118,
          "bps": 49484.177
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 63.118
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 63.118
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
```

## Task 2

PolicyEngine проверяет корректность конфигурации и принимает решение при pps > max_pps. Блокировки хранятся независимо для каждого коммутатора и IP-адреса. Повторная блокировка до истечения срока не производится.

Для блокировки устанавливается OFPFlowMod:

| Параметр | Значение |
|---|---|
| priority | 300 |
| eth_type | 0x0800 |
| ipv4_src | IP источника |
| instructions | [] |
| hard_timeout | block_seconds |

Правило автоматически удаляется по истечении hard_timeout. ARP и другие IPv4-источники не блокируются. Активные блокировки экспортируются в поле blocked.

### Интеграционный тест

Терминал 1:
```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_2/task.py
```
Терминал 2:
```bash
sudo mn -c
sudo "$(which python3)" tests/integration/check_live.py --task 2
```
Результат:
```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=202.87
PASS: temporary drop rule installed for anomalous source
```

### Проверка автоматической временной блокировки

Терминал 1:

```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_2/task.py
```

Терминал 2:

```bash
sudo "$(which python3)" tasks/task_2/mininet_cli.py
```

Mininet:

```bash
pingall
```

Терминал 3 - таблица правил до блокировки:

```bash
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
```

Вывод команды:

```text
 cookie=0x53444e2026, duration=856.582s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=856.572s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=856.567s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=856.566s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=856.561s, table=0, n_packets=201, n_bytes=19698, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=856.560s, table=0, n_packets=232, n_bytes=22736, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=856.553s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=856.552s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=856.547s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=856.546s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=856.536s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=856.536s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=31.235s, table=0, n_packets=148, n_bytes=10248, priority=0 actions=CONTROLLER:65535
```

Mininet:

```bash
h1 ping -i 0.01 -c 1000 10.0.0.4
```

Терминал 3 - таблица правил во время блокировки:

```bash
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
```

Вывод команды:

```text
 cookie=0x0, duration=4.616s, table=0, n_packets=282, n_bytes=27636, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=871.126s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=871.116s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=871.111s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=871.110s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=871.105s, table=0, n_packets=286, n_bytes=28028, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=871.104s, table=0, n_packets=318, n_bytes=31164, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=871.097s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=871.096s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=871.091s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=871.090s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=871.080s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=871.080s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=45.779s, table=0, n_packets=151, n_bytes=10458, priority=0 actions=CONTROLLER:65535
```


Результат передачи пакетов:

```text
1000 packets transmitted, 235 received, 76.5% packet loss
```

После истечения времени блокировки:

Mininet:

```bash
sh sleep 11
sh ovs-ofctl -O OpenFlow13 dump-flows s1
```

Вывод команды:

```text
 cookie=0x53444e2026, duration=900.614s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=900.604s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=900.599s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=900.598s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=900.593s, table=0, n_packets=380, n_bytes=37240, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=900.592s, table=0, n_packets=443, n_bytes=43414, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=900.585s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=900.584s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=900.579s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=900.578s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=900.568s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=900.568s, table=0, n_packets=3, n_bytes=294, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=75.267s, table=0, n_packets=155, n_bytes=10738, priority=0 actions=CONTROLLER:65535
```


Mininet:

```bash
h1 ping -c 5 10.0.0.4
```

Результат:

```text
5 packets transmitted, 5 received, 0% packet loss
```
