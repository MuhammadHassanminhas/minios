from dataclasses import dataclass

from .errors import E03, E07, MiniOSError

GRANTED = "GRANTED"
EXCEEDS_NEED = "DENIED (exceeds need)"
INSUFFICIENT = "DENIED (insufficient available)"
UNSAFE_STATE = "DENIED (unsafe state)"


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


@dataclass(frozen=True)
class RequestResult:
    verdict: str
    granted: bool
    sequence: list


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


def check_request(state, pid, vector):
    if not isinstance(pid, int) or not 0 <= pid < len(state.allocation):
        raise MiniOSError(E07, f"no process with pid {pid}")
    if len(vector) != len(state.available):
        raise MiniOSError(
            E03, f"request must have {len(state.available)} values, got {len(vector)}"
        )
    bad = next((v for v in vector if not isinstance(v, int) or v < 0), None)
    if bad is not None:
        raise MiniOSError(E03, f"request values must be integers >= 0, got '{bad}'")


def with_request(state, pid, vector):
    available = [free - asked for free, asked in zip(state.available, vector)]
    allocation = [list(row) for row in state.allocation]
    allocation[pid] = [held + asked for held, asked in zip(allocation[pid], vector)]
    return BankerState(available, allocation, state.max)


def request(state, pid, vector):
    check_request(state, pid, vector)
    if not fits(vector, need_matrix(state)[pid]):
        return RequestResult(EXCEEDS_NEED, False, [])
    if not fits(vector, state.available):
        return RequestResult(INSUFFICIENT, False, [])
    trial = with_request(state, pid, vector)
    result = safety(trial)
    if not result.safe:
        return RequestResult(UNSAFE_STATE, False, [])
    state.available, state.allocation = trial.available, trial.allocation
    return RequestResult(GRANTED, True, result.sequence)


def format_safe(result):
    if not result.safe:
        return "UNSAFE"
    return "SAFE: <" + ",".join(f"P{pid}" for pid in result.sequence) + ">"


def format_need(state):
    lines = ["NEED"]
    for pid, row in enumerate(need_matrix(state)):
        lines.append(f"P{pid} " + " ".join(str(value) for value in row))
    return "\n".join(lines)
