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

    def get_datapath_by_dpid(self, dpid: int):
        for dp in list(self.datapaths.values()):
            if dp.id == dpid:
                return dp
        return None

    def after_rates(self, dpid, timestamp, rates):
        for i in self.policy.evaluate(dpid, timestamp, rates):
            dp = self.get_datapath_by_dpid(dpid)
            if dp is not None:
                self.install_block(dp, i.src_ip, i.block_seconds)

    def install_block(self, datapath, src_ip, seconds):
        self.logger.info("Block %s on h%d", src_ip, datapath.id)

        datapath.send_msg(datapath.ofproto_parser.OFPFlowMod(
            datapath=datapath,
            priority=300,
            match=datapath.ofproto_parser.OFPMatch(0x0800, src_ip),
            instructions=[],
            hard_timeout=seconds
        ))

    def blocked_sources(self, dpid, timestamp):
        return self.policy.active(dpid, timestamp)
