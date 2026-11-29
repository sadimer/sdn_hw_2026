"""Task 1 (6 points): monitor OpenFlow 1.3 forwarding rules.

Start from the repository root:
    osken-manager --ofp-tcp-listen-port 6653 tasks/task_1/task.py
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from os_ken.controller import ofp_event
from os_ken.controller.handler import MAIN_DISPATCHER, set_ev_cls
from os_ken.lib import hub

from common.forwarding import ForwardingSwitch
from common.metrics import MetricsPublisher
from common.ofp_helpers import forwarding_counters
from tasks.task_1.monitor import FlowRateTracker

from common.forwarding import FORWARD_COOKIE, FULL_COOKIE_MASK

from dataclasses import dataclass

CONFIG = json.loads((ROOT / 'config/monitor.json').read_text(encoding='utf-8'))

PENDING_TIMEOUT = 5


@dataclass
class PendingSwitch:
    xid: int
    time_send: int
    msg: list


class FlowMonitorApp(ForwardingSwitch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tracker = FlowRateTracker()
        self.metrics = MetricsPublisher(ROOT / CONFIG['metrics_path'])
        self._pending = {}  # optional: assemble OFP multipart replies by xid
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
            hub.sleep(float(CONFIG['poll_interval']))

    def request_stats(self, datapath):
        ofproto = datapath.ofproto
        now = time.monotonic()

        if datapath.id in self._pending:
            if self._pending[datapath.id].time + PENDING_TIMEOUT > now:
                # wait timeout
                return

        msg = datapath.ofproto_parser.OFPFlowStatsRequest(
            datapath,
            0,
            ofproto.OFPTT_ALL,
            ofproto.OFPP_ANY,
            ofproto.OFPG_ANY,
            FORWARD_COOKIE,
            FULL_COOKIE_MASK,
            datapath.ofproto_parser.OFPMatch()
        )

        datapath.set_xid(msg)
        self._pending[datapath.id] = PendingSwitch(msg.xid, now, [])
        datapath.send_msg(msg)

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        pending = self._pending.get(ev.msg.datapath.id, None)
        if pending is None or pending.xid != ev.msg.xid:
            # unknow or old answer
            return

        pending.msg += ev.msg.body
        if ev.msg.flags & ev.msg.datapath.ofproto.OFPMPF_REPLY_MORE:
            # not all
            return

        ans = forwarding_counters(pending.msg)
        self._pending.pop(ev.msg.datapath.id)
        self.publish_sample(ev.msg.datapath.id, time.monotonic(), ans)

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
