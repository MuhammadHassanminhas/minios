import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

from .errors import E03, E04, E05, E07, E08, MiniOSError

HEADER = ["pid", "name", "arrival", "burst", "priority"]
TABLE_HEADS = ["PID", "NAME", "STATE", "ARR", "BURST", "REM", "PRIO", "FIRST", "FINISH"]
TABLE_WIDTHS = [4, 5, 11, 4, 5, 4, 4, 5]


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


def parse_int(label, text, minimum):
    if not re.fullmatch(r"-?[0-9]+", text) or int(text) < minimum:
        raise MiniOSError(E03, f"{label} must be an integer >= {minimum}, got '{text}'")
    return int(text)


def parse_name(text):
    if not text:
        raise MiniOSError(E03, "name must not be empty")
    return text


def parse_row(fields):
    if len(fields) != len(HEADER):
        raise MiniOSError(E05, f"expected {len(HEADER)} fields, got {len(fields)}")
    pid = parse_int("pid", fields[0], 1)
    name = parse_name(fields[1])
    arrival = parse_int("arrival", fields[2], 0)
    burst = parse_int("burst", fields[3], 1)
    priority = parse_int("priority", fields[4], 0)
    return PCB(pid, name, arrival, burst, priority)


def check_header(number, line):
    fields = [field.strip() for field in line.split(",")]
    if fields != HEADER:
        raise MiniOSError(
            E05, f"line {number}: expected header '{','.join(HEADER)}', got '{line}'"
        )


def row_at(number, line):
    try:
        return parse_row([field.strip() for field in line.split(",")])
    except MiniOSError as error:
        raise MiniOSError(error.code, f"line {number}: {error.message}") from None


def parse_csv(text):
    numbered = [(number, line.strip()) for number, line in enumerate(text.split("\n"), 1)]
    numbered = [(number, line) for number, line in numbered if line]
    if not numbered:
        raise MiniOSError(E05, f"empty file, expected header '{','.join(HEADER)}'")
    check_header(*numbered[0])
    procs = []
    seen = set()
    for number, line in numbered[1:]:
        proc = row_at(number, line)
        if proc.pid in seen:
            raise MiniOSError(E08, f"line {number}: pid {proc.pid} already exists")
        seen.add(proc.pid)
        procs.append(proc)
    return procs


class ProcessTable:
    def __init__(self):
        self.procs = []

    def load_csv(self, path):
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise MiniOSError(E04, f"cannot open '{path}'") from None
        self.procs = parse_csv(text)
        return self.procs

    def spawn(self, name, arrival, burst, priority):
        pid = max((proc.pid for proc in self.procs), default=0) + 1
        proc = PCB(pid, name, arrival, burst, priority)
        self.procs.append(proc)
        return proc

    def get(self, pid):
        for proc in self.procs:
            if proc.pid == pid:
                return proc
        raise MiniOSError(E07, f"no process with pid {pid}")

    def kill(self, pid):
        proc = self.get(pid)
        proc.state = State.TERMINATED
        return proc

    def reset(self):
        self.procs = []


def table_line(values):
    cells = [f"{value:<{width}} " for value, width in zip(values, TABLE_WIDTHS)]
    return "".join(cells) + str(values[-1])


def unset(value):
    return "-" if value is None else value


def format_table(procs):
    lines = [table_line(TABLE_HEADS)]
    for proc in procs:
        lines.append(
            table_line(
                [
                    proc.pid,
                    proc.name,
                    proc.state.value,
                    proc.arrival,
                    proc.burst,
                    proc.remaining,
                    proc.priority,
                    unset(proc.first_run),
                    unset(proc.finish),
                ]
            )
        )
    return "\n".join(lines)
