Задание 1:
Прошло 16 тестов по pytest, остальное падало на задание 2. В monitor.update() просто складываем все разницы и в конце делим на dt. 
Задание 2:
В PolicyEngine реализовал autoclean(), который проходится по списку активных блокировок и чистит, что ненужно. Так записи хранятся только до тех пор, пока не придется к ним обращаться. Hard_timeout ставим, чтобы switch сам удалил block через нужное время.
{
  "generated_at": "2026-11-28T17:50:18.479028+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 17367.547187423,
      "sources": {
        "10.0.0.1": {
          "packets": 91,
          "bytes": 8918,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 95,
          "bytes": 9310,
          "pps": 3.996,
          "bps": 3132.923
        }
      },
      "top_talkers": [
        {
          "src_ip": "10.0.0.4",
          "pps": 3.996
        },
        {
          "src_ip": "10.0.0.1",
          "pps": 0.0
        }
      ],
      "blocked": [
        {
          "src_ip": "10.0.0.1",
          "until": 17376.546205273
        }
      ]
    }
  }
}
Пример metrics.json.

dump-flows до блокировки:
 cookie=0x53444e2026, duration=50.876s, table=0, n_packets=91, n_bytes=8918, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=50.876s, table=0, n_packets=95, n_bytes=9310, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=56.607s, table=0, n_packets=38, n_bytes=2988, priority=0 actions=CONTROLLER:65535

после:
cookie=0x0, duration=1.503s, table=0, n_packets=103, n_bytes=10094, hard_timeout=10, priority=300,ip,nw_src=10.0.0.1 actions=drop
 cookie=0x53444e2026, duration=86.615s, table=0, n_packets=155, n_bytes=15190, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=86.615s, table=0, n_packets=200, n_bytes=19600, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=92.346s, table=0, n_packets=42, n_bytes=3268, priority=0 actions=CONTROLLER:65535
Видно action=drop.

