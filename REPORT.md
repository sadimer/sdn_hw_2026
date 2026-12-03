# SDN Flow Monitoring & Anomaly Detection — Report

## 1. Implementation Overview

### Task 1: Flow Monitoring
* **Polling & Reply Assembly (`tasks/task_1/task.py`):** `FlowMonitorApp` periodically sends `OFPFlowStatsRequest` filtered by `FORWARD_COOKIE` to each connected datapath. Requests are tracked per switch (`dpid`) by `xid` with a timeout guard to prevent duplicate requests while avoiding stalls on lost replies. Multi-part replies (`OFPMPF_REPLY_MORE`) are buffered per switch until the final fragment arrives, converted via `forwarding_counters()`, and passed to `publish_sample()`.
* **Rate Calculation (`tasks/task_1/monitor.py`):** `FlowRateTracker` stores independent per-switch snapshots (`_last_time` and `_last_flows`). Cumulative `packets` and `bytes` are summed per `src_ip`, while `pps` and `bps` are calculated from non-negative counter deltas divided by elapsed time `dt`. The initial snapshot is treated as a baseline (`pps=0, bps=0`). Newly installed flows, removed flows, counter resets, recreated flows (detected via decreasing `duration`), and non-positive time deltas are handled without producing false spikes or negative rates.

### Task 2: Anomaly Detection & Mitigation
* **Policy Engine (`tasks/task_2/policy.py`):** `PolicyEngine` validates rule definitions on initialization (valid IPv4 address, unique `src_ip`, `max_pps >= 0`, positive integer `block_seconds`). On `evaluate()`, expired blocks are removed and a `BlockDecision` is returned only when `rate.pps > max_pps` and the source is not already blocked on that datapath.
* **OpenFlow Drop Flow (`tasks/task_2/task.py`):** `AnomalyDetectionApp` installs a temporary drop rule (`priority=300`, `eth_type=0x0800`, `ipv4_src=<src_ip>`, `instructions=[]`, `hard_timeout=block_seconds`) via `OFPFlowMod`. ARP and other IPv4 sources remain unaffected, and OVS removes the drop flow automatically when `hard_timeout` expires.

---

## 2. Unit Tests (`pytest`)

```text
$ python3 -m pytest -q
23 passed in 0.55s
```

---

## 3. Integration Smoke Tests (`check_live.py`)

```text
$ sudo "$(which python3)" tests/integration/check_live.py --task 1
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=216.10

$ sudo "$(which python3)" tests/integration/check_live.py --task 2
PASS: basic IPv4 connectivity
PASS: measured traffic, max observed pps=1.00
PASS: temporary drop rule installed for anomalous source
```

---

## 4. Sample `runtime/metrics.json`

```json
{
  "generated_at": "2026-12-03T17:05:39.548937+00:00",
  "switches": {
    "1": {
      "monotonic_timestamp": 3659.944162075,
      "sources": {
        "10.0.0.1": {
          "packets": 753,
          "bytes": 73794,
          "pps": 0.0,
          "bps": 0.0
        },
        "10.0.0.4": {
          "packets": 760,
          "bytes": 74480,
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

## 5. `ovs-ofctl -O OpenFlow13 dump-flows s1` Output

**After initial IPv4 traffic (`h1 ping -c 2 10.0.0.4`):**
```text
 cookie=0x53444e2026, duration=133.931s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=133.925s, table=0, n_packets=1, n_bytes=98, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=186.217s, table=0, n_packets=46, n_bytes=3548, priority=0 actions=CONTROLLER:65535
```

**After burst traffic & timeout expiration (`hard_timeout` expired, only forwarding rules remain):**
```text
 cookie=0x53444e2026, duration=725.184s, table=0, n_packets=753, n_bytes=73794, priority=100,ip,in_port="s1-eth1",dl_dst=00:00:00:00:00:04,nw_src=10.0.0.1 actions=output:"s1-eth4"
 cookie=0x53444e2026, duration=725.178s, table=0, n_packets=760, n_bytes=74480, priority=100,ip,in_port="s1-eth4",dl_dst=00:00:00:00:00:01,nw_src=10.0.0.4 actions=output:"s1-eth1"
 cookie=0x0, duration=777.470s, table=0, n_packets=66, n_bytes=4612, priority=0 actions=CONTROLLER:65535
```
