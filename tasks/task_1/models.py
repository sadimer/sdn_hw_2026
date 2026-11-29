import typing as tp
from dataclasses import dataclass, field

from common.models import FlowCounter


@dataclass(frozen=True)
class PendingStatRequest:
    start_time: float
    xid: int
    parts: tp.List[tp.Any] = field(default_factory=list)


@dataclass(frozen=True)
class DatapathStatisticStorage:
    timestamp: float
    flows: dict[str, FlowCounter]
