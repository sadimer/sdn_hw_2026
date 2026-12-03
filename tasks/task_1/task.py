"""Task 1 (6 points): monitor OpenFlow 1.3 forwarding rules.

Start from the repository root:
    osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
"""
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from os_ken.controller import ofp_event
from os_ken.controller.controller import Datapath
from os_ken.controller.handler import MAIN_DISPATCHER, set_ev_cls
from os_ken.lib import hub
from os_ken.lib.packet import ether_types
from os_ken.ofproto.ofproto_v1_3_parser import OFPFlowStats

from common.forwarding import FORWARD_COOKIE, FULL_COOKIE_MASK, ForwardingSwitch
from common.metrics import MetricsPublisher
from common.ofp_helpers import forwarding_counters
from tasks.task_1.monitor import FlowRateTracker

CONFIG = json.loads((ROOT / 'config/monitor.json').read_text(encoding='utf-8'))
POLL_INTERVAL = float(CONFIG['poll_interval'])
STATS_TIMEOUT = 3 * POLL_INTERVAL


@dataclass
class _PendingStats:
    datapath: Datapath
    xid: int
    sent_at: float
    entries: list[OFPFlowStats] = field(default_factory=list)


class FlowMonitorApp(ForwardingSwitch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tracker = FlowRateTracker()
        self.metrics = MetricsPublisher(ROOT / CONFIG['metrics_path'])
        self._pending: dict[int, _PendingStats] = {}
        self._poll_thread = hub.spawn(self._poll_loop)

    def on_switch_reset(self, dpid):
        if hasattr(self, 'tracker'):
            self.tracker.reset(dpid)
            self.metrics.reset(dpid)
            self._pending.pop(dpid, None)

    def _poll_loop(self):
        while True:
            for dp in list(self.datapaths.values()):
                self.request_stats(dp)
            hub.sleep(POLL_INTERVAL)

    def request_stats(self, datapath):
        """Poll IPv4 forwarding rules, with at most one live request per switch."""
        dpid = datapath.id
        if self.datapaths.get(dpid) is not datapath:
            return

        timestamp = time.monotonic()
        pending = self._pending.get(dpid)
        if pending is not None and timestamp - pending.sent_at < STATS_TIMEOUT:
            return

        parser = datapath.ofproto_parser
        request = parser.OFPFlowStatsRequest(
            datapath,
            cookie=FORWARD_COOKIE,
            cookie_mask=FULL_COOKIE_MASK,
            match=parser.OFPMatch(eth_type=ether_types.ETH_TYPE_IP),
        )
        xid = datapath.set_xid(request)
        self._pending[dpid] = _PendingStats(datapath, xid, timestamp)
        datapath.send_msg(request)

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        """Publish a snapshot once the matching multipart reply is complete."""
        reply = ev.msg
        datapath = reply.datapath
        dpid = datapath.id
        pending = self._pending.get(dpid)
        if pending is None or pending.datapath is not datapath or pending.xid != reply.xid:
            return

        timestamp = time.monotonic()
        if timestamp - pending.sent_at >= STATS_TIMEOUT:
            del self._pending[dpid]
            return

        pending.entries.extend(reply.body)
        if reply.flags & datapath.ofproto.OFPMPF_REPLY_MORE:
            return

        del self._pending[dpid]
        self.publish_sample(dpid, timestamp, forwarding_counters(pending.entries))

    def publish_sample(self, dpid, timestamp, flow_counters):
        rates = self.tracker.update(dpid, timestamp, flow_counters)
        self.after_rates(dpid, timestamp, rates)
        self.metrics.update(dpid, timestamp, rates, self.blocked_sources(dpid, timestamp))
        for ip, rate in sorted(rates.items()):
            self.logger.info('dpid=%s src=%s pps=%.2f bps=%.2f',
                             dpid, ip, rate.pps, rate.bps)

    def after_rates(self, dpid, timestamp, rates):
        """Task 2 uses this hook to react to anomalous activity."""

    def blocked_sources(self, dpid, timestamp):
        """Task 2 uses this hook to export currently blocked IPs."""
        return []
