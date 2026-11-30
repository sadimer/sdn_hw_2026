# Отчёт по домашнему заданию №2

## Task 1. Мониторинг сетевого трафика

### Описание реализации

Когда я получал запрос на опрос метрик, я проверял, нет ли такого,
что я уже общаюсь с коммутатором, поддерживая текущие запросы для каждого
коммутатора по ID коммутатора и ID запроса (xid). Потом, если я понимал, что
текущего запроса нет или он завис (ответ дольше 5 секунд), то я делал новый запрос.

При обработке ответов я в первую очередь проверял корректность ответа и то, что он пришёл мне именно
по тому запросу, который отправил я. Также, если ответ даётся по частям, я собирал ответ в мапу,
пока он не закончился. Когда я понимал, что собрал весь ответ, я отправлял его в функцию `publish_sample`.

В `update` монитора я поддерживал последние обновления для каждого коммутатора
по нужным правилам (по каждому отдельно), потом аккумулировал результаты с каждого правила,
обрабатывая крайние случаи типа удаления правила или подсчёта статистики по правилу с нуля.

## Task 2. Обнаружение аномалий

### Описание реализации

Я принимал статистику, которую для меня собирал монитор по каждому IP.
Дальше я поддерживал уже заблокированные IP и, если находил аномалии и на данный момент IP не был заблокирован,
то отправлял его в блокировку, обновив состояние IP.

Блокировал я IP, создавая правило с приоритетом 300 на блокировку запросов с конкретного IP
по IPv4.

## Unit-тесты

```text
tests/unit/test_infrastructure.py::test_exporter_writes_and_sorts_top_talkers PASSED                                                [  4%]
tests/unit/test_task_1.py::test_first_sample_is_baseline PASSED                                                                     [  8%]
tests/unit/test_task_1.py::test_rate_uses_real_elapsed_time_and_bits PASSED                                                         [ 13%]
tests/unit/test_task_1.py::test_aggregate_multiple_flows_from_one_source PASSED                                                     [ 17%]
tests/unit/test_task_1.py::test_multiple_sources_remain_independent PASSED                                                          [ 21%]
tests/unit/test_task_1.py::test_dpid_counters_must_not_mix PASSED                                                                   [ 26%]
tests/unit/test_task_1.py::test_new_flow_is_not_counted_as_huge_spike PASSED                                                        [ 30%]
tests/unit/test_task_1.py::test_deleted_flow_does_not_create_negative_rate PASSED                                                   [ 34%]
tests/unit/test_task_1.py::test_reset_counters_does_not_create_invalid_rates PASSED                                                 [ 39%]
tests/unit/test_task_1.py::test_nonpositive_time_delta_ignored PASSED                                                               [ 43%]
tests/unit/test_task_1.py::test_empty_snapshot_removes_old_flows PASSED                                                             [ 47%]
tests/unit/test_task_1.py::test_explicit_reset_removes_history PASSED                                                               [ 52%]
tests/unit/test_task_1.py::test_recreated_flow_with_same_match_restarts_duration PASSED                                             [ 56%]
tests/unit/test_task_2.py::test_below_threshold_is_not_blocked PASSED                                                               [ 60%]
tests/unit/test_task_2.py::test_equal_to_threshold_is_not_blocked PASSED                                                            [ 65%]
tests/unit/test_task_2.py::test_strictly_above_threshold_blocks_for_configured_duration PASSED                                      [ 69%]
tests/unit/test_task_2.py::test_unlisted_source_does_not_get_blocked PASSED                                                         [ 73%]
tests/unit/test_task_2.py::test_active_block_is_not_reinstalled PASSED                                                              [ 78%]
tests/unit/test_task_2.py::test_block_expires_and_can_be_reestablished PASSED                                                       [ 82%]
tests/unit/test_task_2.py::test_sources_are_independent PASSED                                                                     [ 86%]
tests/unit/test_task_2.py::test_switches_are_independent PASSED                                                                    [ 91%]
tests/unit/test_task_2.py::test_reset_clears_only_requested_switch PASSED                                                          [ 95%]
tests/unit/test_task_2.py::test_invalid_configuration_rejected PASSED                                                             [100%]

=========================================================== 23 passed in 0.06s ============================================================
```

## Integration-тесты

### Task 1

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=84.98
```

### Task 2

```text
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=183.77
PASS: temporary drop rule installed for anomalous source
```

## Пример metrics.json

```json
{
  "generated_at": "2026-11-30T21:11:02.292498+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 21441.107297439,
      "sources": {
        "10.0.0.1": {
          "packets": 182,
          "bytes": 17836,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.2": {
          "packets": 232,
          "bytes": 22736,
          "pps": 42.977,
          "bps": 33694.236
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.2",
          "pps": 42.977
        },
        {
          "src_ip": "10.0.0.1",
          "pps": 0.0
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 21450.106770236
        }
      ]
    }
  }
}
```

## Таблица правил до и после блокировки

### До

```text
cookie=0x53444e2026, duration=7.579s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=9a:cb:46:f1:a2:34,nw_src=10.0.0.1 actions=output:"s1-eth2"
cookie=0x53444e2026, duration=7.571s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth2",dl_dst=ba:2a:af:66:ed:45,nw_src=10.0.0.2 actions=output:"s1-eth1"
cookie=0x0, duration=17.694s, table=0, n_packets=20, n_bytes=1496, priority=0 actions=CONTROLLER:65535
```

### После

```text
OFPST_FLOW reply (OF1.3) (xid=0x2):
cookie=0x0, duration=1.224s, table=0, n_packets=135, n_bytes=13230, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
cookie=0x53444e2026, duration=287.722s, table=0, n_packets=719, n_bytes=70462, priority=100,ip,in_port=1,dl_dst=9a:cb:46:f1:a2:34,nw_src=10.0.0.1 actions=output:2
cookie=0x53444e2026, duration=287.714s, table=0, n_packets=1200, n_bytes=117600, priority=100,ip,in_port=2,dl_dst=ba:2a:af:66:ed:45,nw_src=10.0.0.2 actions=output:1
cookie=0x0, duration=297.837s, table=0, n_packets=49, n_bytes=2910, priority=0 actions=CONTROLLER:65535
```
