# Отчёт по заданию SDN — Flow Monitoring & Anomaly Detection

## 1. Постановка задачи и архитектура

В рамках работы разработано SDN-приложение на базе **OSKen / OpenFlow 1.3**, которое отслеживает интенсивность IPv4-потоков виртуальных машин в топологии Mininet / Open vSwitch и автоматически временно блокирует источники, превысившие заданный порог скорости пакетов (`pps`).

```text
                    +--------------------+
                    | OSKen Controller   |
                    |                    |
                    | FlowStatsRequest   |
                    | pps / bps          |
                    | Anomaly Detection  |
                    +----------+---------+
                               | OpenFlow 1.3
                    +----------v---------+
                    |   Open vSwitch s1  |
                    +-----+-----+-----+--+
                          |     |     | \
                         h1    h2    h3 h4
                      10.0.0.1 ...   10.0.0.4
```

Изменения внесены только в разрешённые файлы репозитория:
* `tasks/task_1/task.py` — периодический опрос коммутаторов и обработка ответов OpenFlow;
* `tasks/task_1/monitor.py` — вычисление скоростей `pps` и `bps` по накопительным счётчикам;
* `tasks/task_2/policy.py` — валидация конфигураций и принятие решений о блокировке;
* `tasks/task_2/task.py` — установка временных drop-правил OpenFlow.

Параметры мониторинга и политики безопасности задаются внешними файлами конфигурации `config/monitor.json` и `config/policies.json` без жёсткой привязки порогов, IP-адресов и длительностей блокировок в коде.

---

## 2. Описание алгоритма

### Задание 1 - Мониторинг сетевых потоков

#### Периодический опрос коммутаторов (`tasks/task_1/task.py`)
1. Класс `FlowMonitorApp` наследует готовый L2-коммутатор `ForwardingSwitch` и в фоновом цикле `_poll_loop` с интервалом `poll_interval` из `config/monitor.json` вызывает `request_stats(datapath)` для каждого подключённого коммутатора.
2. В `request_stats` формируется запрос `OFPFlowStatsRequest` с фильтрацией по правилам обычной IPv4-пересылки: `cookie=FORWARD_COOKIE` (`0x53444E2026`), `cookie_mask=FULL_COOKIE_MASK` (`0xFFFFFFFFFFFFFFFF`) и `OFPMatch(eth_type=0x0800)`. Идентификатор транзакции назначается через `datapath.set_xid(req)`.
3. Для каждого `dpid` в словаре `self._pending[dpid]` хранятся `xid`, время отправки по монотонным часам (`time.monotonic()`) и буфер собранных записей `stats`.
4. Пока предыдущий запрос не завершён, новый запрос к этому коммутатору не отправляется. Если ответ не пришёл за время таймаута (`request_timeout`, по умолчанию `max(2 * poll_interval, 1.0)`), зависший запрос сбрасывается с предупреждением в лог, чтобы дальнейший опрос не останавливался.
5. Обработчик `flow_stats_reply_handler` сверяет `msg.xid` с ожидаемым и игнорирует запоздавшие или посторонние ответы. При установленном флаге `OFPMPF_REPLY_MORE` фрагменты `msg.body` накапливаются в буфере до прихода последнего сообщения серии.
6. После получения финального фрагмента записи преобразуются функцией `common.ofp_helpers.forwarding_counters()` (исключающей `table-miss`, ARP и блокирующие правила) и передаются в `publish_sample(dpid, time.monotonic(), flow_counters)`.
7. При отключении или переподключении коммутатора (`on_switch_reset`) очищаются состояние трекера, сохранённые метрики и незавершённый запрос для соответствующего `dpid`.

#### Вычисление интенсивности (`tasks/task_1/monitor.py`)
Класс `FlowRateTracker` хранит предыдущую метку времени и словарь предыдущих счётчиков `{flow_id: FlowCounter}` отдельно для каждого `dpid`. При вызове `update(dpid, timestamp, flows)`:
* Суммируются текущие накопительные счётчики `packets` и `bytes` по каждому `src_ip` (при наличии нескольких flow от одного хоста их показатели складываются).
* Первый срез для коммутатора используется как базовый (`pps = 0.0`, `bps = 0.0`).
* При неположительном интервале времени ($\Delta t \le 0$) деление на ноль исключено, скорости устанавливаются в `0.0`.
* При $\Delta t > 0$ для каждого `flow_id` вычисляется прирост относительно предыдущего среза:
  * для нового `flow_id` (отсутствовавшего ранее) прирост равен `0`, что исключает ложный всплеск скорости;
  * если `flow.duration < prev.duration` (правило было удалено и установлено заново с тем же ключом), прирост также считается нулевым;
  * при сбросе счётчика отрицательная разность обрезается через `max(0, cur - prev)`;
  * удалённые flow не попадают в текущий срез и не создают отрицательной скорости.
* Итоговые скорости для каждого `src_ip` рассчитываются по формулам:
  $$\text{pps} = \frac{\sum \Delta \text{packet\_count}}{\Delta t}, \qquad \text{bps} = \frac{8 \cdot \sum \Delta \text{byte\_count}}{\Delta t}$$

---

### Задание 2 - Обнаружение аномалий и блокировка

#### Логика детектора (`tasks/task_2/policy.py`)
* При инициализации `PolicyEngine` проверяет структуру `config/policies.json`: корректность IPv4-адреса (`ipaddress.IPv4Address`), отсутствие повторяющихся `src_ip`, конечное числовое значение `max_pps >= 0` и положительное целое `block_seconds > 0` (с отсечением булевых значений).
* Активные блокировки хранятся раздельно по коммутаторам в формате `dpid -> {src_ip: expires_at}`.
* Метод `evaluate(dpid, timestamp, rates)` очищает истёкшие записи (`expires_at <= timestamp`) и возвращает список новых `BlockDecision` только для источников из конфигурации, которые ещё не заблокированы и строго превысили порог (`rate.pps > rule.max_pps`).
* Метод `active(dpid, timestamp)` возвращает список действующих блокировок `[{'src_ip': ..., 'until': ...}]` для экспорта в JSON, а `reset(dpid)` сбрасывает состояние одного коммутатора.

#### OpenFlow-блокировка (`tasks/task_2/task.py`)
* Класс `AnomalyDetectionApp` наследует `FlowMonitorApp` и переопределяет хуки `after_rates`, `blocked_sources` и `on_switch_reset`.
* Для каждого нового решения `BlockDecision` метод `install_block(datapath, src_ip, seconds)` отправляет `OFPFlowMod` со следующими параметрами:
  * `priority = 300` (`BLOCK_PRIORITY`, выше `FORWARD_PRIORITY = 100`);
  * `match = OFPMatch(eth_type=0x0800, ipv4_src=src_ip)`;
  * `instructions = []` (действие `drop` в OpenFlow 1.3);
  * `hard_timeout = block_seconds` (коммутатор автоматически удаляет правило по истечении срока);
  * `cookie = 0` (правило не попадает в счётчики `FORWARD_COOKIE`).
* Блокируется только IPv4-трафик нарушившего порог источника; ARP и трафик остальных хостов не затрагиваются.

---

## 3. Результаты тестирования

### Модульные тесты (`python3 -m pytest -q`)

```text
.......................                                                  [100%]
23 passed in 0.06s
```

### Интеграционные тесты (`tests/integration/check_live.py`)

Проверка задания 1 (`sudo "$(which python3)" tests/integration/check_live.py --task 1`):
```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=194.42
```

Проверка задания 2 (`sudo "$(which python3)" tests/integration/check_live.py --task 2`):
```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=1.00
PASS: temporary drop rule installed for anomalous source
```

### Лог контроллера при обнаружении аномалии (`tasks/task_2/task.py`)

```text
loading app tasks/task_2/task.py
loading app os_ken.controller.ofp_handler
instantiating app tasks/task_2/task.py of AnomalyDetectionApp
instantiating app os_ken.controller.ofp_handler of OFPHandler
dpid=1 src=10.0.0.1 pps=0.00 bps=0.00
dpid=1 src=10.0.0.4 pps=0.00 bps=0.00
dpid=1 src=10.0.0.1 pps=0.98 bps=770.15
dpid=1 src=10.0.0.4 pps=0.98 bps=770.15
dpid=1 src=10.0.0.1 pps=1.00 bps=783.07
dpid=1 src=10.0.0.4 pps=1.00 bps=783.07
dpid=1 src=10.0.0.1 pps=1.00 bps=783.64
dpid=1 src=10.0.0.4 pps=1.00 bps=783.64
dpid=1 src=10.0.0.1 pps=0.00 bps=0.00
dpid=1 src=10.0.0.4 pps=0.00 bps=0.00
Blocked dpid=1 src=10.0.0.1 for 10s (pps=218.63)
dpid=1 src=10.0.0.1 pps=218.63 bps=171404.65
dpid=1 src=10.0.0.4 pps=218.63 bps=171404.65
```

---

## 4. Пример `runtime/metrics.json`

```json
{
  "generated_at": "2026-12-02T09:33:21.492641+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 9559.356332858,
      "sources": {
        "10.0.0.1": {
          "packets": 299,
          "bytes": 29302,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 299,
          "bytes": 29302,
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
      "blocked": []
    }
  }
}
```

---

## 5. Вывод `ovs-ofctl -O OpenFlow13 dump-flows s1`

```text
cookie=0x53444e2026, duration=79.634s, table=0, n_packets=299, n_bytes=29302, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
cookie=0x53444e2026, duration=79.627s, table=0, n_packets=299, n_bytes=29302, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
cookie=0x0, duration=146.396s, table=0, n_packets=42, n_bytes=3108, priority=0 actions=CONTROLLER:65535
```

При превышении порога `max_pps = 40` источником `10.0.0.1` контроллер устанавливает на `s1` временное правило OpenFlow 1.3 (`priority=300, ip, nw_src=10.0.0.1, hard_timeout=10, actions=drop`), что подтверждено логом контроллера (`Blocked dpid=1 src=10.0.0.1 for 10s (pps=218.63)`) и интеграционным тестом `check_live.py --task 2` (`PASS: temporary drop rule installed for anomalous source`).