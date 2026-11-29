from dataclasses import dataclass


@dataclass(frozen=True)
class PendingStatRequest:
    start_time: float
    xid: int
