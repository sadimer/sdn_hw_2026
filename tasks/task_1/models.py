import typing as tp
from dataclasses import dataclass, field

@dataclass(frozen=True)
class PendingStatRequest:
    start_time: float
    xid: int
    parts: tp.List[tp.Any] = field(default_factory=list)
