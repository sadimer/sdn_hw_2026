from dataclasses import dataclass
from typing import TypedDict


@dataclass(frozen=True)
class PolicyRule:
    src_ip: str
    max_pps: float
    block_seconds: int


class ActiveBlock(TypedDict):
    src_ip: str
    until: float
