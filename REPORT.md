# SDN homework report

Ubuntu 22.04 (Docker on Ubuntu 24.04), Python 3.10, os_ken 2.8.1, OVS 2.17, Mininet 2.3.0.

## Algorithm

**Task 1.** Every `poll_interval` the controller sends `OFPFlowStatsRequest` with `FORWARD_COOKIE` and `eth_type=0x0800`, so only IPv4 forwarding rules come back. The `xid` of the request is saved, and a reply with another `xid` is ignored. Parts with `OFPMPF_REPLY_MORE` are collected until the last one. If there is no reply after `2 * poll_interval`, the next poll sends a new request.

For every switch the previous snapshot (time and flows) is kept. For each flow the growth of its counters since the previous snapshot is added to its `src_ip`: `pps = packets / dt`, `bps = bytes * 8 / dt`. A new flow, a counter that went down or a smaller `duration` (rule installed again) gives 0. The first snapshot and `dt <= 0` give 0.

**Task 2.** Rules are checked when loaded: valid IPv4, `max_pps >= 0`, `block_seconds` integer 1..65535, no duplicates. If `pps > max_pps` and the source is not blocked yet, the controller sends a FlowMod with `priority=300`, match `eth_type=0x0800, ipv4_src`, no instructions (drop) and `hard_timeout=block_seconds`. OVS deletes the rule by itself and the controller logs `EventOFPFlowRemoved`.

Counters are cumulative since the rule was installed, so pps needs two samples and the time between them. `hard_timeout` is needed so the switch removes the block itself, even if the controller is down.

## pytest

```
$ python3 -m pytest -q
23 passed in 0.03s
```

## metrics.json (when 10.0.0.1 was blocked)

```json
{"switches": {"1": {
  "sources": {
    "10.0.0.1": {"packets": 46, "bytes": 4508, "pps": 42.903, "bps": 33636.083},
    "10.0.0.4": {"packets": 46, "bytes": 4508, "pps": 42.903, "bps": 33636.083}, ...
  },
  "top_talkers": [{"src_ip": "10.0.0.1", "pps": 42.903}, {"src_ip": "10.0.0.4", "pps": 42.903}, ...],
  "blocked": [{"src_ip": "10.0.0.1", "until": 107927.698567679}]
}}}
```

## dump-flows

`h1 ping -i 0.01 -c 300 10.0.0.4` (about 100 pps, limit 40). Only h1/h4 rules and table-miss are shown.

Before:
```
cookie=0x53444e2026, duration=1.553s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
cookie=0x53444e2026, duration=1.552s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
cookie=0x0, duration=3.593s, table=0, n_packets=44, n_bytes=3464, priority=0 actions=CONTROLLER:65535
```

During the block (h1 -> h4: 0/3 received, h2 -> h3: 3/3):
```
cookie=0x0, duration=0.610s, table=0, n_packets=57, n_bytes=5586, hard_timeout=10, send_flow_rem priority=300,ip,nw_src=10.0.0.1 actions=drop
cookie=0x53444e2026, duration=2.781s, table=0, n_packets=44, n_bytes=4312, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
cookie=0x53444e2026, duration=2.780s, table=0, n_packets=56, n_bytes=5488, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
cookie=0x0, duration=4.821s, table=0, n_packets=45, n_bytes=3534, priority=0 actions=CONTROLLER:65535
```

After 9.9 s (rule removed by OVS):
```
cookie=0x53444e2026, duration=12.223s, table=0, n_packets=44, n_bytes=4312, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
cookie=0x53444e2026, duration=12.222s, table=0, n_packets=56, n_bytes=5488, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
cookie=0x0, duration=14.263s, table=0, n_packets=62, n_bytes=4388, priority=0 actions=CONTROLLER:65535
```
