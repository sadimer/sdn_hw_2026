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

from os_ken.controller.controller import Datapath

from common.forwarding import BLOCK_PRIORITY
from common.models import SourceRate
from tasks.task_1.task import FlowMonitorApp
from tasks.task_2.models import ActiveBlock
from tasks.task_2.policy import PolicyEngine

POLICY = json.loads((ROOT / 'config/policies.json').read_text(encoding='utf-8'))


class AnomalyDetectionApp(FlowMonitorApp):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.policy = PolicyEngine(POLICY)

    def on_switch_reset(self, dpid: int) -> None:
        super().on_switch_reset(dpid)
        if hasattr(self, 'policy'):
            self.policy.reset(dpid)

    def after_rates(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> None:
        datapath = self.datapaths.get(dpid)
        if datapath is None:
            return
        for decision in self.policy.evaluate(dpid, timestamp, rates):
            self.install_block(datapath, decision.src_ip, decision.block_seconds)

    def install_block(self, datapath: Datapath, src_ip: str, seconds: int) -> None:
        parser = datapath.ofproto_parser
        message = parser.OFPFlowMod(
            datapath=datapath,
            priority=BLOCK_PRIORITY,
            match=parser.OFPMatch(eth_type=0x0800, ipv4_src=src_ip),
            instructions=[],
            hard_timeout=seconds,
        )
        datapath.send_msg(message)
        self.logger.info(
            'dpid=%s blocked src=%s seconds=%s', datapath.id, src_ip, seconds
        )

    def blocked_sources(self, dpid: int, timestamp: float) -> list[ActiveBlock]:
        return self.policy.active(dpid, timestamp)
