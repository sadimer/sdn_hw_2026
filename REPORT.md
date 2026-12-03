# Отчёт о выполнении задания
## Описание алгоритма
1. Каждый poll_interval контроллер опрашивает коммутаторы, чтобы узнавать метрики потоков. Запрос с ответом связываются по xid, составные ответы собираются, прежде чем публиковаться. Задана константа TIMEOUT, чтобы проверять актуальность запросов - если возраст запроса превышает эту константу, ответ не ожидается, запись удаляется.
2. Для каждого ip по всем потокам вычисляются pps и bps. Скорость считается по разности двух срезов делённой на интервал.
3. policy.py проверяет корректность конфига и сохраняет правила блокировок. Если pps превышает заданный порог max_pps - источник блокируется на заданный интервал block_seconds. Контроллер устанавливает правило блокировки с высоким приоритетом с пустыми инструкциям - сбрасывать пакеты.

## Результаты pytest и smoke-тестов
```
bash
python3 -m pytest -q
.......................                                                        [100%]
23 passed in 0.02s
```

```
bash
sudo "$(which python3)" tests/integration/check_live.py --task 1
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=200.79
```

```
bash
sudo "$(which python3)" tests/integration/check_live.py --task 2
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=89.01
PASS: temporary drop rule installed for anomalous source
```

## Пример metrics.json
```
{
  "generated_at": "2026-12-03T12:36:47.576769+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 8393.684520494,
      "sources": {
        "10.0.0.1": {
          "packets": 2,
          "bytes": 196,
          "pps": 0.999,
          "bps": 782.963
        },
        "10.0.0.4": {
          "packets": 2,
          "bytes": 196,
          "pps": 0.999,
          "bps": 782.963
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 0.999
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 0.999
        }
      ],
      "blocked": []
    }
  }
}
```

## ovs-ofctl
До блокировок:
```
sudo ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0x53444e2026, duration=3.271s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=3.270s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=3.265s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=3.264s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=3.262s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=3.261s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=3.257s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=3.257s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=3.254s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=3.254s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=3.249s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=3.244s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=7.349s, table=0, n_packets=45, n_bytes=3438, priority=0 actions=CONTROLLER:65535
```
 После блокировок:
 ```
 mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
 cookie=0xb10c0001, duration=5.006s, table=0, n_packets=245, n_bytes=24010, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=185.175s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.1 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=185.174s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.2 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=185.169s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.1 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=185.168s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.3 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=185.166s, table=0, n_packets=56, n_bytes=5488, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=185.165s, table=0, n_packets=87, n_bytes=8526, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x53444e2026, duration=185.161s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.2 actions=output:"s1-eth3"
 cookie=0x53444e2026, duration=185.161s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.3 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=185.158s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.2 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=185.158s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:02,nw_src=10.0.0.4 actions=output:"s1-eth2"
 cookie=0x53444e2026, duration=185.153s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth3",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.3 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=185.148s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:03,nw_src=10.0.0.4 actions=output:"s1-eth3"
 cookie=0x0, duration=189.253s, table=0, n_packets=77, n_bytes=5230, priority=0 actions=CONTROLLER:65535
 ```