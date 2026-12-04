# REPORT

## Задание 1 - мониторинг трафика

Контроллер периодически отправляет каждому подключённому коммутатору запрос OFPFlowStatsRequest и получает статистику OpenFlow. Если ответ состоит из нескольких частей, контроллер объединяет их до получения последней части.

Для каждой записи сохраняются счётчики пакетов и байтов. По разнице между текущими и предыдущими значениями вычисляется скорость трафика. Скорости потоков одного IPv4-адреса суммируются. Первый замер используется как начальное значение, а отрицательный прирост счётчиков считается нулевым.

Результаты измерений публикуются в metrics.json.

## Задание 2 - блокировка источника

Для каждого IP-адреса контроллер сравнивает измеренную скорость pps с порогом из policies.json.

Если скорость строго превышает порог и источник ещё не заблокирован, контроллер устанавливает OpenFlow-правило с приоритетом 300. Правило блокирует только IPv4-трафик указанного источника и использует hard_timeout для автоматического снятия блокировки.

Активные блокировки сохраняются в метриках. После истечения времени блокировки источник снова может передавать трафик.

## Модульные тесты
```text
.......................                                                                                                           [100%]
23 passed in 0.09s
```

**!Фрагменты далее для заданий 1 и 2 взяты с разных прогонов, поэтому значения могут различаться!**

## Задание 1

### dump-flows до генерации трафика
```text
    cookie=0x53444e2026, duration=8.111s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=8.109s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=8.103s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=8.099s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=8.090s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=8.088s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=8.071s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=8.068s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=8.060s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=8.058s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=8.039s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=8.038s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
    cookie=0x0, duration=34.551s, table=0, n_packets=68, n_bytes=4808, priority=0 actions=CONTROLLER:65535
```

### dump-flows во время трафика
```text
    cookie=0x53444e2026, duration=185.709s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=185.707s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=185.701s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=185.697s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=185.688s, table=0, n_packets=79, n_bytes=7742, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=185.686s, table=0, n_packets=78, n_bytes=7644, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=185.669s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=185.666s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=185.658s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=185.656s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=185.637s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=185.636s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
    cookie=0x0, duration=212.149s, table=0, n_packets=76, n_bytes=5368, priority=0 actions=CONTROLLER:65535
```

### Пример metrics.json при pps > 0
```json
{
    "generated_at": "2026-12-04T18:23:43.463290+00:00",
    "switches": {
        "1": {
            "monotonic_timestamp": 9212.384900713,
            "sources": {
                "10.0.0.1": {
                    "packets": 2227,
                    "bytes": 218246,
                    "pps": 315.494,
                    "bps": 247347.462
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
                    "packets": 2227,
                    "bytes": 218246,
                    ...
                    
```

## Задание 2

### dump-flows до генерации трафика
```text
    cookie=0x53444e2026, duration=5.946s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=5.944s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=5.937s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=5.916s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=5.901s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=5.899s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=5.886s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=5.885s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=5.875s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=5.871s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=5.857s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=5.855s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
    cookie=0x0, duration=80.387s, table=0, n_packets=71, n_bytes=4978, priority=0 actions=CONTROLLER:65535
```

### dump-flows во время трафика
```text
    cookie=0x0, duration=5.237s, table=0, n_packets=253, n_bytes=24794, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
    cookie=0x53444e2026, duration=162.150s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:2
    cookie=0x53444e2026, duration=162.148s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=2,dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:1
    cookie=0x53444e2026, duration=162.141s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port=1,dl_dst=00:00:00:00:00:03,
```

### dump-flows после истечения hard_timeout
```text
    cookie=0x53444e2026, duration=1060.282s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=1060.280s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=1060.273s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=1060.252s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=1060.237s, table=0, n_packets=232, n_bytes=22736, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=1060.235s, table=0, n_packets=278, n_bytes=27244, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
    cookie=0x53444e2026, duration=1060.222s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
    cookie=0x53444e2026, duration=1060.221s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=1060.211s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=1060.207s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
    cookie=0x53444e2026, duration=1060.193s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
    cookie=0x53444e2026, duration=1060.191s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
    cookie=0x0, duration=1134.723s, table=0, n_packets=97, n_bytes=6518, priority=0 actions=CONTROLLER:65535
```

### Пример metrics.json при 10.0.0.1 в blocked
```json
{
  "generated_at": "2026-12-04T18:34:49.239621+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 9878.160877374,
      "sources": {
        "10.0.0.1": {
          "packets": 234,
          "bytes": 22932,
          "pps": 62.837,
          "bps": 49263.848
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
          "packets": 263,
          "bytes": 25774,
          "pps": 62.837,
          "bps": 49263.848
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 62.837
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 62.837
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
          "until": 9888.160877374
        }
      ]
    }
  }
  ...
```

