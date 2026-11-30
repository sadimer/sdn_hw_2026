# SDN — Flow Monitoring & Anomaly Detection

SDN-приложение, разработанное в рамках курса "Современные облачные технологии". Проект реализует мониторинг сетевых потоков, обнаружение аномальной интенсивности трафика и автоматическую временную блокировку IPv4-источников с использованием OSKen и OpenFlow 1.3.

## Архитектура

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

## Основные компоненты

- **Flow Monitoring** — периодический сбор статистики OpenFlow, вычисление интенсивности трафика (pps и bps), экспорт метрик в JSON.
- **Anomaly Detection** — обнаружение превышения заданных порогов интенсивности трафика и временная блокировка IPv4-источников с автоматическим снятием ограничений.

## Структура репозитория

```text
.
├── README.md
├── requirements.txt
├── pytest.ini
├── config/
│   ├── monitor.json             
│   └── policies.json            
├── common/
│   ├── forwarding.py   
│   ├── ofp_helpers.py    
│   ├── models.py        
│   └── metrics.py               
├── tasks/
│   ├── task_1/
│   │   ├── task.py              
│   │   ├── monitor.py            
│   │   └── mininet_cli.py
│   └── task_2/
│       ├── task.py               
│       ├── policy.py             
│       └── mininet_cli.py
└── tests/
    ├── unit/                    
    └── integration/check_live.py
```

## Подготовка окружения

Рекомендуется **Ubuntu 22.04 / Python 3.10 или 3.11** или аналогичная Linux-машина с Python 3.10 или 3.11, OVS и Mininet. Для сетевой эмуляции нужны Linux namespaces и права root; запуск на Windows/macOS без Linux VM не предусмотрен.

```bash
sudo apt-get update
sudo apt-get install -y openvswitch-switch mininet iputils-ping python3-venv
sudo systemctl enable --now openvswitch-switch
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

`--system-site-packages` нужен, чтобы Python из venv видел системный модуль Mininet. Не требуется устанавливать пакет Mininet через pip. Если вы используете другой дистрибутив Linux, установите Mininet и OVS из его пакетного менеджера.

## Запуск и проверка

### Шаг 1. Проверка Python-логики

Тесты не требуют root, OVS и OSKen:

```bash
python3 -m pytest -q
```

### Шаг 2. Запуск контроллера

**Терминал 1 — контроллер (задача 1):**

```bash
source .venv/bin/activate
osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
```

Для задания 2 вместо этого запускайте только:

```bash
osken-manager --ofp-tcp-listen-port 6653 tasks/task_2/task.py
```

Не запускайте оба контроллера одновременно на одном TCP-порту.

**Терминал 2 — Mininet:**

```bash
sudo "$(which python3)" tasks/task_1/mininet_cli.py
# Для задания 2: sudo "$(which python3)" tasks/task_2/mininet_cli.py
```

Пример команд в CLI Mininet:

```text
mininet> pingall
mininet> h1 ping -c 5 10.0.0.4
mininet> h1 ping -i 0.01 -c 300 10.0.0.4
mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
```

Для задания 1 ожидается положительная скорость `pps` у активного источника в `runtime/metrics.json`. Для задания 2 после превышения порога должен появиться `priority=300` с `actions=drop`, который автоматически исчезнет после `hard_timeout`. На включение блокировки требуется хотя бы два корректных среза счётчиков.

**Терминал 3 — просмотр метрик:**

```bash
watch -n 1 cat runtime/metrics.json
```

Очистка Mininet после прерванного запуска:

```bash
sudo mn -c
```

### Шаг 3. Cетевой smoke-test

Сначала запустите соответствующий контроллер из шага 2, а затем в отдельном терминале:

```bash
sudo "$(which python3)" tests/integration/check_live.py --task 1
# или --task 2
```

Проверяет доступность VM, появление ненулевой метрики и (для задачи 2) факт установки drop-правила. Требует работающий OVS, Mininet, IPv4 ping и Linux root. **Этот тест не заменяет модульные тесты и не является исчерпывающим.**
