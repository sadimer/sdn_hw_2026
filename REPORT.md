# Описание алгоритма

## Задание 1

Для расчётов храним старые значения, но если для конкретного switch не пришла информация от правила, то перестаём его хранить. При расчёте используем номер правила лишь для получения информации

## Задание 2

При загрузке храним правила, используя специальный класс `Policy`. Храним лишь факт блокировки и когда она закончится, тем самым определяем её активность динамически

# Результаты `pytest`

	$ python3 -m pytest -q
	.......................                                                  [100%]
	23 passed in 0.05s

# Пример `metrics.json`

	$ cat runtime/metrics.json 
	{
	  "generated_at": "2026-11-29T14:45:37.560751+00:00",
	  "switches": {
	    "1": {
	      "monotonic_timestamp": 2613.67008518,
	      "sources": {
	        "10.0.0.1": {
	          "packets": 193,
	          "bytes": 18914,
	          "pps": 42.923,
	          "bps": 33651.339
	        },
	        "10.0.0.4": {
	          "packets": 193,
	          "bytes": 18914,
	          "pps": 42.923,
	          "bps": 33651.339
	        }
	      },
	      "top_talkers": [
	        {
	          "src_ip": "10.0.0.1",
	          "pps": 42.923
	        },
	        {
	          "src_ip": "10.0.0.4",
	          "pps": 42.923
	        }
	      ],
	      "blocked": [
	        {
	          "src_ip": "10.0.0.1",
	          "until": 2623.67008518
	        }
	      ]
	    }
	  }
	}

# Вывод `ovs-ofctl dump-flows`

## До

	mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
	 cookie=0x0, duration=32.108s, table=0, n_packets=32, n_bytes=2624, priority=0 actions=CONTROLLER:65535

## После

	mininet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
	 cookie=0x0, duration=54.620s, table=0, n_packets=36, n_bytes=2904, priority=0 actions=CONTROLLER:65535
	 cookie=0x0, duration=3.020s, table=0, n_packets=192, n_bytes=18816, hard_timeout=10, priority=300 actions=drop
	 cookie=0x53444e2026, duration=4.837s, table=0, n_packets=135, n_bytes=13230, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
	 cookie=0x53444e2026, duration=4.831s, table=0, n_packets=135, n_bytes=13230, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
