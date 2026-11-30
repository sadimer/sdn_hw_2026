# SDN — Flow Monitoring & Anomaly Detection Report

## Flow Monitoring

### Периодический опрос

Контроллер периодически отправляет запросы `OFPFlowStatsRequest` каждому подключенному коммутатору. Интервал отправки запросов определяется конфигурацией `config/monitor.json`.

Для каждого запроса сохраняются идентификатор, время отправки и полученные части ответа. При потере ответа предусмотрен таймаут, после которого программа возобновляется.

### Вычисление интенсивности

Для каждого коммутатора сохраняются время предыдущего измерения и накопительные счетчики потоков. Интенсивность трафика вычисляется на основе разности счетчиков между последовательными измерениями. Скорости потоков одного IPv4-источника суммируются.

```text
pps = Σ max(0, Δpackets) / Δtime
bps = 8 Σ max(0, Δbytes) / Δtime
```

## Anomaly Detection

### Логика детектора

При инициализации проверяется корректность конфигурации `config/policies.json`. Для каждого источника измеренная интенсивность графика сравнивается с порогом `max_pps`. При превышении порога источник временно блокируется. Информация о блокировках хранится отдельно для каждого коммутатора и IP-адреса. 

### OpenFlow-блокировка

Для каждой новой блокировки контроллер формирует и отправляет коммутатору сообщение `OFPFlowMod`. По истечении `hard_timeout` коммутатор автоматически удаляет блокирующее правило. Информация о блокировках записывается в лог контроллера и экспортируется в поле `blocked` файла `runtime/metrics.json`.

## Unit Tests
```bash
python3 -m pytest -q
```
Вывод команды:
```text
23 passed
```
Все юнит тесты успешно прошли.

## Integration Tests

### Flow Monitoring

Терминал 1 - запуск контроллера:

```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
```

Терминал 2:

```bash
sudo "$(which python3)" tests/integration/check_live.py --task 1
```

Вывод команды:

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=204.88
```
Integration тесты для первого задания успешно прошли.

### Anomaly Detection

Терминал 1 - запуск контроллера:

```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_2/task.py
```

Терминал 2:

```bash
sudo "$(which python3)" tests/integration/check_live.py --task 2
```

Вывод команды:

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=199.79
PASS: temporary drop rule installed for anomalous source
```

Integration тесты для второго задания успешно прошли.

## JSON Metrics

Терминал 1 - запуск контроллера:

```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
```

Терминал 2 - запуск Mininet:

```bash
sudo "$(which python3)" tasks/task_1/mininet_cli.py
```

Mininet:

```bash
pingall
h1 ping -i 0.01 -c 2000 10.0.0.4
```

Терминал 3 - получение метрик: 

```bash
cat runtime/metrics.json
```

Полученные метрики:

```text
{
  "generated_at": "2026-11-30T11:03:15.297511+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 83223.976639532,
      "sources": {
        "10.0.0.1": {
          "packets": 1759,
          "bytes": 172382,
          "pps": 62.939,
          "bps": 49343.919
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
          "packets": 1759,
          "bytes": 172382,
          "pps": 62.939,
          "bps": 49343.919
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 62.939
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 62.939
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

## OpenFlow Rules

Терминал 1 - запуск контроллера:

```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_2/task.py
```

Терминал 2 - запуск Mininet:

```bash
sudo "$(which python3)" tasks/task_2/mininet_cli.py
```

### Before Blocking

Mininet:

```bash
pingall
```

Терминал 3:

```bash
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
```

Вывод:

```text
cookie=0x53444e2026, duration=13.950s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=13.940s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=13.935s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=13.934s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=13.929s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=13.928s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=13.921s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=13.920s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=13.915s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=13.914s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=13.904s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=13.904s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=24.717s, table=0, n_packets=64, n_bytes=4528, priority=0 actions=CONTROLLER:65535
```

В таблице присутствуют правила пересылки с приоритетом 100 и правило по умолчанию с приоритетом 0. Блокирующие правила отсутствуют.

### After Blocking

Mininet:

```bash
h1 ping -i 0.01 -c 1000 10.0.0.4
```

Терминал 3:

```bash
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
```

Вывод:

```text
cookie=0x0, duration=9.831s, table=0, n_packets=592, n_bytes=58016, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=45.942s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=45.932s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=45.927s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=45.926s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=45.921s, table=0, n_packets=105, n_bytes=10290, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=45.920s, table=0, n_packets=105, n_bytes=10290, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=45.913s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=45.912s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=45.907s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=45.906s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=45.896s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=45.896s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=56.709s, table=0, n_packets=70, n_bytes=4892, priority=0 actions=CONTROLLER:65535
```

В таблице появилось блокирующее правило для источника 10.0.0.1 с приоритетом 300 и временем действия 10 секунд. За время действия правила было отброшено 592 пакета.
