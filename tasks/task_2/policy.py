"""Task 2 (4 points): decision engine, independent of OpenFlow/Mininet."""
from common.models import BlockDecision, SourceRate
from dataclasses import dataclass


def check_ip(ip: str) -> bool:
    arr = ip.split('.')
    if len(arr) != 4:
        return False

    for i in arr:
        if not i.isnumeric():
            return False

        if not 0 <= int(i) <= 255:
            return False

    return True


@dataclass
class Policy:
    max_pps: int
    block_seconds: int


class PolicyEngine:
    def __init__(self, config: dict):
        """config format: {'rules': [{src_ip, max_pps, block_seconds}, ...]}."""

        # _policy[ip]
        self._policy: dict[str, Policy] = {}
        for i in config['rules']:
            if not check_ip(i['src_ip']):
                raise ValueError
            if not i['max_pps'] >= 0:
                raise ValueError
            if not i['block_seconds'] > 0:
                raise ValueError
            if i['src_ip'] in self._policy:
                raise ValueError

            self._policy[i['src_ip']] = Policy(i['max_pps'], i['block_seconds'])

        # _blocks[(dpid, ip)] = stop
        self._blocks: dict[tuple[int, str], float] = {}

    def evaluate(
        self, dpid: int, timestamp: float, rates: dict[str, SourceRate]
    ) -> list[BlockDecision]:
        """Return NEW blocks only, for sources with pps > configured threshold.

        No duplicate blocks while block_seconds has not elapsed.
        A different source or switch must not be affected.
        """

        ans: list[BlockDecision] = []
        for i in rates:
            if i in self._policy and rates[i].pps > self._policy[i].max_pps:
                if (dpid, i) in self._blocks and self._blocks[(dpid, i)] > timestamp:
                    # have block
                    continue

                ans.append(BlockDecision(dpid, i, self._policy[i].block_seconds))
                self._blocks[(dpid, i)] = timestamp + self._policy[i].block_seconds

        return ans

    def active(self, dpid: int, timestamp: float) -> list[dict]:
        """Return active blocks as [{'src_ip': ..., 'until': ...}, ...]."""

        ans: list[dict] = []
        for i in self._blocks:
            if i[0] == dpid and timestamp < self._blocks[i]:
                ans.append({'src_ip': i[1], 'until': self._blocks[i]})

        return ans

    def reset(self, dpid: int) -> None:
        """Forget blocks after disconnect/reconnect of this switch."""

        keys = list(self._blocks.keys())
        for i in keys:
            if i[0] == dpid:
                self._blocks.pop(i)
