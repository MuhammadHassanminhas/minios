from dataclasses import dataclass

AGING_TICKS = 5
MLFQ_QUANTA = (4, 8, None)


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


@dataclass(frozen=True)
class Row:
    pid: int
    name: str
    ct: int
    tat: int
    wt: int
    rt: int


@dataclass(frozen=True)
class ScheduleResult:
    algo: str
    quantum: object
    gantt: list
    rows: list
    avg_wt: float
    avg_tat: float
    avg_rt: float
    cpu_util: float
    throughput: float
    switches: int
    max_wt: int
    trace: list


def _arrival_order(proc):
    return (proc.arrival, proc.pid)


def _burst_order(proc):
    return (proc.burst, proc.arrival, proc.pid)


def _priority_order(proc):
    return (proc.priority, proc.arrival, proc.pid)


SELECTORS = {"fcfs": _arrival_order, "sjf": _burst_order, "priority": _priority_order}
REASONS = {
    "fcfs": "earliest arrival",
    "sjf": "shortest burst",
    "priority": "highest priority",
    "srtf": "shortest remaining",
}


def _event(proc, old, new):
    return {"pid": proc.pid, "from": old, "to": new}


def _queue_order(ready, key):
    return list(ready) if key is None else sorted(ready, key=key)


def _sort_key(algo, remaining, effective):
    if algo == "rr":
        return None
    if algo == "srtf":
        return lambda proc: (remaining[proc.pid], proc.arrival, proc.pid)
    if algo == "priority":
        return lambda proc: (effective(proc), proc.arrival, proc.pid)
    return SELECTORS[algo]


def _aged_priority(waited, aging):
    def effective(proc):
        if not aging:
            return proc.priority
        return max(0, proc.priority - waited[proc.pid] // AGING_TICKS)

    return effective


def _dispatch_reason(chosen, ready, algo, key):
    if key is None:
        return "dispatch: front of ready queue"
    tied = [other for other in ready if key(other)[:-2] == key(chosen)[:-2]]
    if any(other.arrival == chosen.arrival for other in tied):
        return "tie: lower pid"
    if tied and algo != "fcfs":
        return "tie: earlier arrival"
    return f"dispatch: {REASONS[algo]}"


def _preempt_reason(algo, running, ready, remaining, expired, priority_of):
    if algo == "rr" and expired:
        return "quantum expired"
    if algo == "srtf" and any(remaining[other.pid] < remaining[running.pid] for other in ready):
        return "preempt: shorter remaining"
    if priority_of and any(priority_of(other) < priority_of(running) for other in ready):
        return "preempt: higher priority"
    return None


def run_ticks(procs, algo, quantum=None, preempt=False, aging=False):
    # Lecture 7 (ch. 6): tick-driven CPU scheduling, ready queue, dispatcher, pre-emption and aging
    if algo == "rr" and (quantum is None or quantum < 1):
        raise ValueError("rr needs a quantum >= 1")
    if (preempt or aging) and algo != "priority":
        raise ValueError("preempt and aging need the priority algorithm")
    pending = sorted(procs, key=_arrival_order)
    remaining = {proc.pid: proc.burst for proc in procs}
    waited = {proc.pid: 0 for proc in procs}
    effective = _aged_priority(waited, aging)
    key = _sort_key(algo, remaining, effective)
    priority_of = effective if preempt else None
    ready, trace, running, used, t = [], [], None, 0, 0
    while pending or ready or running:
        events, reason = [], "running" if running else "idle"
        while pending and pending[0].arrival == t:
            ready.append(pending.pop(0))
            events.append(_event(ready[-1], "NEW", "READY"))
        preempted = _preempt_reason(algo, running, ready, remaining, used == quantum, priority_of) if running else None
        if preempted:
            ready.append(running)
            events.append(_event(running, "RUNNING", "READY"))
            running = None
        if running is None and ready:
            running, used = _queue_order(ready, key)[0], 0
            ready.remove(running)
            events.append(_event(running, "READY", "RUNNING"))
            reason = preempted or _dispatch_reason(running, ready, algo, key)
        order = [proc.pid for proc in _queue_order(ready, key)]
        trace.append(TraceTick(t, running.pid if running else None, order, events, reason))
        for proc in ready:
            waited[proc.pid] += 1
        if running:
            remaining[running.pid] -= 1
            used += 1
            if remaining[running.pid] == 0:
                events.append(_event(running, "RUNNING", "TERMINATED"))
                running = None
        t += 1
    return trace


def _mlfq_take_off(running, queues, level, used):
    current = level[running.pid]
    quantum = MLFQ_QUANTA[current]
    if quantum is not None and used[running.pid] == quantum:
        level[running.pid], used[running.pid] = current + 1, 0
        queues[current + 1].append(running)
        return f"quantum expired: demote to Q{current + 1}"
    if any(queues[:current]):
        queues[current].insert(0, running)
        return "preempt: higher queue"
    return None


def run_mlfq(procs):
    # Lecture 7 (ch. 6): multilevel feedback queue — Q0 q=4, Q1 q=8, Q2 FCFS, demotion and pre-emption
    pending = sorted(procs, key=_arrival_order)
    remaining = {proc.pid: proc.burst for proc in procs}
    level = {proc.pid: 0 for proc in procs}
    used = {proc.pid: 0 for proc in procs}
    queues, trace, running, t = [[] for _ in MLFQ_QUANTA], [], None, 0
    while pending or any(queues) or running:
        events, reason = [], "running" if running else "idle"
        while pending and pending[0].arrival == t:
            queues[0].append(pending.pop(0))
            events.append(_event(queues[0][-1], "NEW", "READY"))
        moved = _mlfq_take_off(running, queues, level, used) if running else None
        if moved:
            events.append(_event(running, "RUNNING", "READY"))
            running = None
        if running is None and any(queues):
            index = next(i for i, queue in enumerate(queues) if queue)
            running = queues[index].pop(0)
            events.append(_event(running, "READY", "RUNNING"))
            reason = moved or f"dispatch: queue {index}"
        trace.append(TraceTick(t, running.pid if running else None, [p.pid for q in queues for p in q], events, reason))
        if running:
            remaining[running.pid] -= 1
            used[running.pid] += 1
            if remaining[running.pid] == 0:
                events.append(_event(running, "RUNNING", "TERMINATED"))
                running = None
        t += 1
    return trace


def build_gantt(trace, procs):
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


def _row(proc, gantt):
    mine = [segment for segment in gantt if segment.pid == proc.pid]
    ct = mine[-1].end
    tat = ct - proc.arrival
    return Row(proc.pid, proc.name, ct, tat, tat - proc.burst, mine[0].start - proc.arrival)


def count_switches(gantt):
    pids = [segment.pid for segment in gantt if segment.pid is not None]
    return sum(1 for before, after in zip(pids, pids[1:]) if before != after)


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def simulate(procs, algo, quantum=None, preempt=False, aging=False):
    # Lecture 7 (ch. 6): scheduling criteria — CT, TAT, WT, RT, utilisation, throughput
    trace = run_mlfq(procs) if algo == "mlfq" else run_ticks(procs, algo, quantum, preempt, aging)
    gantt = build_gantt(trace, procs)
    rows = [_row(proc, gantt) for proc in sorted(procs, key=lambda proc: proc.pid)]
    makespan = len(trace)
    busy = sum(proc.burst for proc in procs)
    return ScheduleResult(
        algo=algo,
        quantum=quantum,
        gantt=gantt,
        rows=rows,
        avg_wt=_mean([row.wt for row in rows]),
        avg_tat=_mean([row.tat for row in rows]),
        avg_rt=_mean([row.rt for row in rows]),
        cpu_util=busy / makespan * 100 if makespan else 0.0,
        throughput=len(rows) / makespan if makespan else 0.0,
        switches=count_switches(gantt),
        max_wt=max((row.wt for row in rows), default=0),
        trace=trace,
    )


def _columns(values):
    return "".join(f"{value:<4} " for value in values[:-1]) + str(values[-1])


def format_schedule(result):
    chart = " ".join(f"[{s.start}-{s.name}-{s.end}]" for s in result.gantt)
    lines = [f"GANTT: {chart}", _columns(["PID", "CT", "TAT", "WT", "RT"])]
    lines += [_columns([r.name, r.ct, r.tat, r.wt, r.rt]) for r in result.rows]
    lines.append(
        f"AVG_WT={result.avg_wt:.2f} AVG_TAT={result.avg_tat:.2f} AVG_RT={result.avg_rt:.2f} "
        f"CPU_UTIL={result.cpu_util:.2f}% THROUGHPUT={result.throughput:.2f} SWITCHES={result.switches}"
    )
    return "\n".join(lines)
