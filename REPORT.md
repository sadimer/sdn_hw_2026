# Отчёт по домашнему заданию SDN: мониторинг потоков и блокировка аномалий

Репозиторий: реализация в `tasks/task_1/` и `tasks/task_2/`, готовые модули
`common/` и тесты не изменялись.

## Что реализовано

**Задание 1 — мониторинг (`tasks/task_1/`)**

- `task.py`: цикл опроса с периодом `poll_interval` из `config/monitor.json`.
  Каждому коммутатору отправляется `OFPFlowStatsRequest` (только flow-записи
  с `cookie=FORWARD_COOKIE`, `table_id=OFPTT_ALL`). Запрос и ответ связываются
  по `xid`: ответ с чужим `xid` (протухший опрос) игнорируется. Ответы с
  флагом `OFPMPF_REPLY_MORE` собираются по частям до прихода последней части.
  Если ответ за `REQUEST_TIMEOUT=5` с не пришёл, запись о запросе удаляется
  и следующий опрос идёт без зависания. Интервалы считаются от
  `time.monotonic()`.
- `monitor.py`: `FlowRateTracker` хранит последний срез счётчиков отдельно для
  каждого `dpid`. Скорость источника — сумма положительных дельт счётчиков всех
  его flow, делённая на `dt`: `pps = sum(dPackets)/dt`,
  `bps = sum(dBytes)*8/dt`.

**Задание 2 — блокировка (`tasks/task_2/`)**

- `policy.py`: `PolicyEngine` проверяет `config/policies.json` (валидный IPv4,
  `max_pps >= 0`, `block_seconds` — положительное целое, без дублей IP).
  `evaluate()` возвращает новый `BlockDecision`, только если `pps` **строго
  больше** `max_pps`, и не повторяет блокировку, пока `block_seconds` не истёк.
  Состояние блокировок хранится раздельно по `dpid`.
- `task.py`: по решению детектора ставится `OFPFlowMod` с `priority=300`,
  match `eth_type=0x0800, ipv4_src=<ip>`, пустые instructions (drop) и
  `hard_timeout=block_seconds` — правило снимается коммутатором само. ARP и
  трафик других источников не затрагиваются.

## Граничные случаи расчёта скорости

- первый срез коммутатора — базовый (`pps=bps=0`);
- новый flow не даёт ложного всплеска (нет предыдущего значения);
- удалённый flow не даёт отрицательную скорость;
- сброс счётчика (уменьшение) считается нулевым приростом, далее замер идёт
  от нового базового значения; то же для flow с тем же match, но меньшим
  `duration` (правило переустановлено);
- неположительный `dt` не приводит к делению на ноль;
- переподключение коммутатора (`on_switch_reset`) очищает состояние `dpid`.

## Результаты unit-тестов

```text
$ python3 -m pytest -q
.......................                                                  [100%]
23 passed in 0.03s
```

До реализации шаблон отдавал 19 failed / 4 passed, после реализации все
23 теста проходят.

## Результаты integration-тестов (живой запуск)

Окружение: Ubuntu 22.04.5, OVS 2.17, Mininet 2.3.0, Python 3.10 venv
(`--system-site-packages`), os_ken 2.8.1. Контроллер запущен командой
`osken-manager --ofp-tcp-listen-port 6653 tasks/task_N/task.py`.

```text
$ sudo python3 tests/integration/check_live.py --task 1
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=201.96

$ sudo python3 tests/integration/check_live.py --task 2
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=196.63
PASS: temporary drop rule installed for anomalous source
```

## Пример `runtime/metrics.json` во время аномалии

Реальный файл, снятый при `h1 ping -i 0.005 -c 800 10.0.0.4` (~200 pps,
порог для `10.0.0.1` — 40 pps):

```json
{
  "generated_at": "2026-11-29T12:40:20.206855+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 712.938414629,
      "sources": {
        "10.0.0.1": {
          "packets": 208,
          "bytes": 20384,
          "pps": 201.978,
          "bps": 158350.487
        },
        "10.0.0.4": {
          "packets": 208,
          "bytes": 20384,
          "pps": 201.978,
          "bps": 158350.487
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.1",
          "pps": 201.978
        },
        {
          "src_ip": "10.0.0.4",
          "pps": 201.978
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 722.938414629
        }
      ]
    }
  }
}
```

`packets`/`bytes` — текущие накопительные счётчики активных flow, `pps`/`bps` —
скорость за последний интервал.

## `ovs-ofctl dump-flows s1` до и после блокировки

До превышения порога (обычная IPv4-пересылка, `priority=100`, cookie
forwarding, плюс table-miss на контроллер):

```text
 cookie=0x53444e2026, duration=6.086s, table=0, n_packets=4, n_bytes=392, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=6.085s, table=0, n_packets=4, n_bytes=392, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=8.098s, table=0, n_packets=30, n_bytes=2428, priority=0 actions=CONTROLLER:65535
```

При превышении порога источником `10.0.0.1` появляется drop-правило
(`priority=300` выше forwarding, `hard_timeout=10`):

```text
 cookie=0x0, duration=0.478s, table=0, n_packets=19, n_bytes=1862, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=7.639s, table=0, n_packets=197, n_bytes=19306, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=7.638s, table=0, n_packets=216, n_bytes=21168, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=9.651s, table=0, n_packets=30, n_bytes=2428, priority=0 actions=CONTROLLER:65535
```

Через 12 с после установки правила (hard_timeout=10) оно исчезло само,
forwarding-правила остались:

```text
 cookie=0x53444e2026, duration=19.679s, table=0, n_packets=197, n_bytes=19306, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=19.678s, table=0, n_packets=217, n_bytes=21266, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=21.691s, table=0, n_packets=34, n_bytes=2708, priority=0 actions=CONTROLLER:65535
```

## Как запускать

Окружение: Ubuntu 22.04, Python 3.10/3.11, OVS и Mininet из apt, права root для
Mininet. Команды выполняются из корня репозитория.

```bash
sudo apt-get install -y openvswitch-switch mininet iputils-ping python3-venv
sudo systemctl enable --now openvswitch-switch
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt

# unit-тесты (root не нужен)
python3 -m pytest -q
```

Контроллер задания 1, терминал 1:

```bash
source .venv/bin/activate
osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
```

Задание 2 — то же самое с `tasks/task_2/task.py` (не запускать оба сразу на порту 6653).

Mininet, терминал 2:

```bash
sudo "$(which python3)" tasks/task_1/mininet_cli.py   # для задания 2: tasks/task_2/mininet_cli.py
```

В CLI Mininet:

```text
mininet> pingall
mininet> h1 ping -i 0.01 -c 300 10.0.0.4        # небольшая интенсивность
mininet> h1 ping -i 0.005 -c 800 10.0.0.4       # ~200 pps, для задания 2 превысит порог 40 pps
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
```

Метрики, терминал 3:

```bash
watch -n 1 cat runtime/metrics.json
```

Сетевой smoke-test (контроллер уже должен быть запущен):

```bash
sudo "$(which python3)" tests/integration/check_live.py --task 1
sudo "$(which python3)" tests/integration/check_live.py --task 2
```

Ожидаемый результат: для задания 1 в `runtime/metrics.json` у активного
источника положительный `pps`; для задания 2 — `PASS: temporary drop rule
installed for anomalous source`, в `dump-flows` на время блокировки видна строка
`priority=300 ... nw_src=10.0.0.1 ... actions=drop`, после `hard_timeout` она
исчезает.

Очистка после прерванного запуска Mininet:

```bash
sudo mn -c
```
