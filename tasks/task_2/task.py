"""Task 2 (4 points): add temporary drop rules on traffic-rate anomalies.

Start from the repository root:
    osken-manager --ofp-tcp-listen-port 6653 tasks/task_2/task.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from os_ken.controller import ofp_event
from os_ken.controller.handler import MAIN_DISPATCHER, set_ev_cls
from os_ken.lib.packet import ether_types

from common.forwarding import BLOCK_PRIORITY
from tasks.task_1.task import FlowMonitorApp
from tasks.task_2.policy import PolicyEngine

POLICY = json.loads((ROOT / 'config/policies.json').read_text(encoding='utf-8'))


class AnomalyDetectionApp(FlowMonitorApp):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.policy = PolicyEngine(POLICY)

    def on_switch_reset(self, dpid):
        super().on_switch_reset(dpid)
        if hasattr(self, 'policy'):
            self.policy.reset(dpid)

    def after_rates(self, dpid, timestamp, rates):
        datapath = self.datapaths.get(dpid)
        if datapath is None:
            return
        for decision in self.policy.evaluate(dpid, timestamp, rates):
            max_pps = self.policy.limits[decision.src_ip][0]
            self.logger.warning("dpid=%s block %s: %.1f pps > %s pps, drop for %s s", dpid,
                                decision.src_ip, rates[decision.src_ip].pps, max_pps, decision.block_seconds)
            self.install_block(datapath, decision.src_ip, decision.block_seconds)

    def install_block(self, datapath, src_ip, seconds):
        ofp = datapath.ofproto
        parser = datapath.ofproto_parser
        datapath.send_msg(parser.OFPFlowMod(
            datapath=datapath,
            priority=BLOCK_PRIORITY,
            match=parser.OFPMatch(eth_type=ether_types.ETH_TYPE_IP, ipv4_src=src_ip),
            instructions=[],
            hard_timeout=seconds,
            flags=ofp.OFPFF_SEND_FLOW_REM,
        ))

    @set_ev_cls(ofp_event.EventOFPFlowRemoved, MAIN_DISPATCHER)
    def flow_removed_handler(self, ev):
        msg = ev.msg
        if msg.priority != BLOCK_PRIORITY:
            return
        if msg.reason == msg.datapath.ofproto.OFPRR_HARD_TIMEOUT:
            why = "hard_timeout"
        else:
            why = f"reason {msg.reason}"
        self.logger.warning("dpid=%s unblock %s: switch removed the drop rule (%s)",
                            msg.datapath.id, msg.match.get("ipv4_src"), why)

    def blocked_sources(self, dpid, timestamp):
        return self.policy.active(dpid, timestamp)
