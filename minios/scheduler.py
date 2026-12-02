from dataclasses import dataclass


@dataclass(frozen=True)
class Segment:
    start: int
    end: int
    pid: object
    name: str


@dataclass(frozen=True)
class TraceTick:
    t: int
    running: object
    ready: list
    events: list
    reason: str


def _arrival_order(proc):
    return (proc.arrival, proc.pid)


SELECTORS = {"fcfs": _arrival_order}


def _event(proc, old, new):
    return {"pid": proc.pid, "from": old, "to": new}


def _dispatch_reason(chosen, ready):
    if any(other.arrival == chosen.arrival for other in ready):
        return "tie: lower pid"
    return "dispatch: earliest arrival"


def run_ticks(procs, algo):
    # Lecture 7 (ch. 6): tick-driven CPU scheduling, ready queue and dispatcher
    key = SELECTORS[algo]
    pending = sorted(procs, key=_arrival_order)
    remaining = {proc.pid: proc.burst for proc in procs}
    ready, trace, running, t = [], [], None, 0
    while pending or ready or running:
        events, reason = [], "running" if running else "idle"
        while pending and pending[0].arrival == t:
            ready.append(pending.pop(0))
            events.append(_event(ready[-1], "NEW", "READY"))
        if running is None and ready:
            running = min(ready, key=key)
            ready.remove(running)
            events.append(_event(running, "READY", "RUNNING"))
            reason = _dispatch_reason(running, ready)
        order = [proc.pid for proc in sorted(ready, key=key)]
        trace.append(TraceTick(t, running.pid if running else None, order, events, reason))
        if running:
            remaining[running.pid] -= 1
            if remaining[running.pid] == 0:
                events.append(_event(running, "RUNNING", "TERMINATED"))
                running = None
        t += 1
    return trace


def build_gantt(trace, procs):
    # Lecture 7 (ch. 6): Gantt chart, consecutive ticks of one process form one burst
    names = {proc.pid: proc.name for proc in procs}
    segments = []
    for tick in trace:
        if segments and segments[-1].pid == tick.running:
            last = segments.pop()
            segments.append(Segment(last.start, tick.t + 1, last.pid, last.name))
        else:
            name = "IDLE" if tick.running is None else names[tick.running]
            segments.append(Segment(tick.t, tick.t + 1, tick.running, name))
    return segments
