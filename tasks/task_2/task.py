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

    def after_rates(self, dpid, timestamp, rates):
        """Check rates using PolicyEngine and add OFP drop flows."""
        decisions = self.policy.evaluate(dpid, timestamp, rates)
        if not decisions:
            return
        datapath = self.datapaths.get(dpid)
        if datapath is None:
            return
        for d in decisions:
            self.install_block(datapath, d.src_ip, d.block_seconds)

    def install_block(self, datapath, src_ip, seconds):
        """Send a higher-priority IPv4 src drop flow."""
        parser = datapath.ofproto_parser
        ofp = datapath.ofproto

        match = parser.OFPMatch(eth_type=0x0800, ipv4_src=src_ip)
        mod = parser.OFPFlowMod(
            datapath=datapath,
            command=ofp.OFPFC_ADD,
            priority=300,  # Высокий приоритет (тест check_live.py ищет именно priority=300)
            match=match,
            instructions=[],           # Нет действий -> drop
            hard_timeout=int(seconds), # Правило удалится само
        )
        datapath.send_msg(mod)

    def blocked_sources(self, dpid, timestamp):
        return self.policy.active(dpid, timestamp)
