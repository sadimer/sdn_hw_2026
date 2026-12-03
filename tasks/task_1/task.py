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

from common.forwarding import FORWARD_COOKIE, FULL_COOKIE_MASK, ForwardingSwitch
from common.metrics import MetricsPublisher
from common.ofp_helpers import forwarding_counters
from tasks.task_1.monitor import FlowRateTracker

CONFIG = json.loads((ROOT / 'config/monitor.json').read_text(encoding='utf-8'))

REQUEST_TIMEOUT = 5.0  # seconds; a lost reply must not stall the next polls


class FlowMonitorApp(ForwardingSwitch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tracker = FlowRateTracker()
        self.metrics = MetricsPublisher(ROOT / CONFIG['metrics_path'])
        self._pending = {}  # dpid -> {'xid', 'parts', 'deadline'} for multipart replies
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
        """Send OFPFlowStatsRequest unless the previous one is still alive."""
        dpid = datapath.id
        now = time.monotonic()
        pending = self._pending.get(dpid)
        if pending is not None:
            if now < pending['deadline']:
                return  # previous request is still outstanding
            self.logger.warning(
                'dpid=%s stats request xid=%s timed out, re-polling',
                dpid, pending['xid'],
            )
            self._pending.pop(dpid, None)

        ofp = datapath.ofproto
        parser = datapath.ofproto_parser
        msg = parser.OFPFlowStatsRequest(
            datapath=datapath,
            flags=0,
            table_id=ofp.OFPTT_ALL,
            out_port=ofp.OFPP_ANY,
            out_group=ofp.OFPG_ANY,
            cookie=FORWARD_COOKIE,
            cookie_mask=FULL_COOKIE_MASK,
            match=parser.OFPMatch(),
        )
        xid = datapath.set_xid(msg)
        datapath.send_msg(msg)
        self._pending[dpid] = {
            'xid': xid,
            'parts': [],
            'deadline': now + REQUEST_TIMEOUT,
        }

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        """Assemble multipart replies by xid and publish one sample."""
        msg = ev.msg
        dpid = msg.datapath.id
        pending = self._pending.get(dpid)
        if pending is None or msg.xid != pending['xid']:
            return  # late reply to an obsolete or timed-out request
        pending['parts'].append(msg.body)
        if msg.flags & msg.datapath.ofproto.OFPMPF_REPLY_MORE:
            return  # more fragments of this reply are still coming
        self._pending.pop(dpid, None)
        stats = [flow for part in pending['parts'] for flow in part]
        self.publish_sample(dpid, time.monotonic(), forwarding_counters(stats))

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
