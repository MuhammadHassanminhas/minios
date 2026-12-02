from dataclasses import dataclass


@dataclass
class BankerState:
    available: list
    allocation: list
    max: list


@dataclass(frozen=True)
class SafetyStep:
    pid: int
    need: list
    work_before: list
    work_after: list


@dataclass(frozen=True)
class SafetyResult:
    safe: bool
    sequence: list
    steps: list


def fits(small, big):
    return all(a <= b for a, b in zip(small, big))


def need_matrix(state):
    return [
        [wanted - held for wanted, held in zip(max_row, alloc_row)]
        for max_row, alloc_row in zip(state.max, state.allocation)
    ]


def next_finisher(need, work, finished):
    for pid, row in enumerate(need):
        if not finished[pid] and fits(row, work):
            return pid
    return None


def safety(state):
    need = need_matrix(state)
    work = list(state.available)
    finished = [False] * len(need)
    steps = []
    pid = next_finisher(need, work, finished)
    while pid is not None:
        after = [w + held for w, held in zip(work, state.allocation[pid])]
        steps.append(SafetyStep(pid, list(need[pid]), list(work), after))
        work = after
        finished[pid] = True
        pid = next_finisher(need, work, finished)
    safe = all(finished)
    return SafetyResult(safe, [step.pid for step in steps] if safe else [], steps)


def format_safe(result):
    if not result.safe:
        return "UNSAFE"
    return "SAFE: <" + ",".join(f"P{pid}" for pid in result.sequence) + ">"


def format_need(state):
    lines = ["NEED"]
    for pid, row in enumerate(need_matrix(state)):
        lines.append(f"P{pid} " + " ".join(str(value) for value in row))
    return "\n".join(lines)
