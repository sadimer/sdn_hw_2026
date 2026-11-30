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

from common.forwarding import ForwardingSwitch, FORWARD_COOKIE
from common.metrics import MetricsPublisher
from common.ofp_helpers import forwarding_counters
from tasks.task_1.monitor import FlowRateTracker

CONFIG = json.loads((ROOT / 'config/monitor.json').read_text(encoding='utf-8'))


class FlowMonitorApp(ForwardingSwitch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tracker = FlowRateTracker()
        self.metrics = MetricsPublisher(ROOT / CONFIG['metrics_path'])
        # dpid -> {"xid": int, "sent": float, "flows": list}
        self._pending = {}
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
        """Send OFPFlowStatsRequest limited to IPv4 forwarding rules.

        Skip if the previous request for this switch is still outstanding,
        unless it has already timed out.
        """
        now = time.monotonic()
        timeout = float(CONFIG.get('request_timeout', 5.0))
        dpid = datapath.id

        prev = self._pending.get(dpid)
        if prev is not None:
            if now - prev['sent'] < timeout:
                return  # previous request still outstanding
            del self._pending[dpid]  # timed out -> retry

        parser = datapath.ofproto_parser
        ofp = datapath.ofproto
        req = parser.OFPFlowStatsRequest(
            datapath,
            cookie=FORWARD_COOKIE,
            cookie_mask=0xFFFFFFFFFFFFFFFF,
            match=parser.OFPMatch(eth_type=0x0800),
            table_id=ofp.OFPTT_ALL,
            out_port=ofp.OFPP_ANY,
            out_group=ofp.OFPG_ANY,
        )
        datapath.send_msg(req)
        self._pending[dpid] = {'xid': req.xid, 'sent': now, 'flows': []}

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        """Accumulate fragments of a multipart reply; ignore stale xids."""
        msg = ev.msg
        datapath = msg.datapath
        dpid = datapath.id

        state = self._pending.get(dpid)
        if state is None or state['xid'] != msg.xid:
            return  # late reply for an obsolete request

        # ИСПРАВЛЕНИЕ: используем extend вместо append, 
        # так как msg.body — это уже список правил
        state['flows'].extend(msg.body)

        if msg.flags & datapath.ofproto.OFPMPF_REPLY_MORE:
            return  # wait for the rest

        flows = state['flows']
        del self._pending[dpid]

        counters = forwarding_counters(flows)
        self.publish_sample(dpid, time.monotonic(), counters)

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
