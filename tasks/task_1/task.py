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

from common.forwarding import FORWARD_COOKIE, FULL_COOKIE_MASK
from common.forwarding import ForwardingSwitch
from common.metrics import MetricsPublisher
from common.ofp_helpers import forwarding_counters
from tasks.task_1.monitor import FlowRateTracker

CONFIG = json.loads((ROOT / 'config/monitor.json').read_text(encoding='utf-8'))


class FlowMonitorApp(ForwardingSwitch):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.tracker = FlowRateTracker()
        self.metrics = MetricsPublisher(ROOT / CONFIG['metrics_path'])
        self._pending = {}  # optional: assemble OFP multipart replies by xid
        interval = float(CONFIG['poll_interval'])
        self.request_timeout = float(CONFIG.get('request_timeout', max(3 * interval, 2.0)))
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
        pend = self._pending.get(datapath.id)
        cur_time = time.monotonic()
        
        if pend is not None:
            if cur_time - pend['last_activity'] < self.request_timeout:
                return
            
            self.logger.warning('dpid=%s flow stats request xid=%s timed out', datapath.id, pend['xid'])

        ofp = datapath.ofproto
        parser = datapath.ofproto_parser

        req = parser.OFPFlowStatsRequest(
            datapath,
            cookie=FORWARD_COOKIE,
            match=parser.OFPMatch(),
            table_id=ofp.OFPTT_ALL,
            cookie_mask=FULL_COOKIE_MASK,
            out_port=ofp.OFPP_ANY,
            out_group=ofp.OFPG_ANY,
        )

        datapath.set_xid(req) 
        self._pending[datapath.id] = {
            'xid': req.xid,
            'last_activity': cur_time,
            'entries': [],
            'datapath': datapath
        }
        datapath.send_msg(req)

    @set_ev_cls(ofp_event.EventOFPFlowStatsReply, MAIN_DISPATCHER)
    def flow_stats_reply_handler(self, ev):
        message = ev.msg
        path = message.datapath
        pend = self._pending.get(path.id)

        if (pend is None
            or pend['datapath'] is not path
            or pend['xid'] != message.xid):
            return

        pend['entries'].extend(message.body)

        if message.flags & path.ofproto.OFPMPF_REPLY_MORE:
            pend['last_activity'] = time.monotonic()
            return
        del self._pending[path.id]

        self.publish_sample(path.id, time.monotonic(), forwarding_counters(pend['entries']))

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
