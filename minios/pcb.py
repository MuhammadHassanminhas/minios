from dataclasses import dataclass
from enum import Enum
from typing import Optional


class State(str, Enum):
    NEW = "NEW"
    READY = "READY"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    TERMINATED = "TERMINATED"


@dataclass
class PCB:
    pid: int
    name: str
    arrival: int
    burst: int
    priority: int
    state: State = State.NEW
    remaining: Optional[int] = None
    first_run: Optional[int] = None
    finish: Optional[int] = None
    parent: Optional[int] = None

    def __post_init__(self):
        if self.remaining is None:
            self.remaining = self.burst
