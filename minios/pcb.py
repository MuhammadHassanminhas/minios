import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

from .errors import E03, E04, E05, E07, E08, MiniOSError

CREATED = "-"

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


@dataclass(frozen=True)
class Transition:
    pid: int
    old: str
    new: str
    cmd: str
    tick: Optional[int] = None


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
        self.log = []

    def record(self, pid, old, new, cmd, tick=None):
        self.log.append(Transition(pid, old, new, cmd, tick))

    def replace(self, procs):
        self.procs = procs
        for proc in procs:
            self.record(proc.pid, CREATED, proc.state.value, "load")
        return procs

    def load_csv(self, path):
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise MiniOSError(E04, f"cannot open '{path}'") from None
        return self.replace(parse_csv(text))

    def next_pid(self):
        return max((proc.pid for proc in self.procs), default=0) + 1

    def add(self, proc, cmd):
        self.procs.append(proc)
        self.record(proc.pid, CREATED, proc.state.value, cmd)
        return proc

    def spawn(self, name, arrival, burst, priority):
        return self.add(PCB(self.next_pid(), name, arrival, burst, priority), "spawn")

    def fork(self, pid):
        parent = self.get(pid)
        if parent.state is State.TERMINATED:
            raise MiniOSError(E03, f"cannot fork terminated pid {pid}")
        child = PCB(self.next_pid(), f"{parent.name}.c", parent.arrival, parent.burst, parent.priority)
        child.remaining, child.parent = parent.remaining, parent.pid
        return self.add(child, "fork")

    def record_trace(self, trace):
        for tick in trace:
            for event in tick.events:
                self.record(event["pid"], event["from"], event["to"], "sched", tick.t)

    def get(self, pid):
        for proc in self.procs:
            if proc.pid == pid:
                return proc
        raise MiniOSError(E07, f"no process with pid {pid}")

    def kill(self, pid):
        proc = self.get(pid)
        if proc.state is not State.TERMINATED:
            self.record(pid, proc.state.value, State.TERMINATED.value, "kill")
        proc.state = State.TERMINATED
        return proc

    def reset(self):
        self.procs = []
        self.log = []


def table_line(values):
    cells = [f"{value:<{width}} " for value, width in zip(values, TABLE_WIDTHS)]
    return "".join(cells) + str(values[-1])


def unset(value):
    return "-" if value is None else value


def table_cells(proc):
    return [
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


def format_table(procs):
    lines = [table_line(TABLE_HEADS)]
    lines += [table_line(table_cells(proc)) for proc in procs]
    return "\n".join(lines)


def format_log(log):
    if not log:
        return "LOG: empty"
    return "\n".join(
        f"{number}: pid {entry.pid} {entry.old} -> {entry.new} ({entry.cmd})" for number, entry in enumerate(log, 1)
    )


def tree_lines(proc, children, depth):
    lines = [f"{'  ' * depth}{proc.pid} {proc.name} {proc.state.value}"]
    for child in children.get(proc.pid, []):
        lines += tree_lines(child, children, depth + 1)
    return lines


def format_tree(procs):
    ordered = sorted(procs, key=lambda proc: proc.pid)
    pids = {proc.pid for proc in ordered}
    children = {}
    for proc in ordered:
        children.setdefault(proc.parent, []).append(proc)
    roots = [proc for proc in ordered if proc.parent is None or proc.parent not in pids]
    lines = []
    for root in roots:
        lines += tree_lines(root, children, 0)
    return "\n".join(lines)
