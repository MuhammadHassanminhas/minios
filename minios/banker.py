import re
from dataclasses import dataclass
from pathlib import Path

from .errors import E03, E04, E05, E07, MiniOSError

GRANTED = "GRANTED"
EXCEEDS_NEED = "DENIED (exceeds need)"
INSUFFICIENT = "DENIED (insufficient available)"
UNSAFE_STATE = "DENIED (unsafe state)"


@dataclass
class BankerState:
    available: list
    allocation: list
    max: list


@dataclass
class DetectState:
    available: list
    allocation: list
    request: list


@dataclass(frozen=True)
class DetectResult:
    deadlocked: list
    order: list
    edges: list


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


def numbered_lines(text):
    pairs = [(number, line.split()) for number, line in enumerate(text.split("\n"), 1)]
    return [(number, words) for number, words in pairs if words]


def parse_ints(number, words, count):
    if len(words) != count:
        raise MiniOSError(E05, f"line {number}: expected {count} values, got {len(words)}")
    for word in words:
        if not re.fullmatch(r"[0-9]+", word):
            raise MiniOSError(
                E05, f"line {number}: expected a whole number >= 0, got '{word}'"
            )
    return [int(word) for word in words]


def parse_available(lines):
    if not lines:
        raise MiniOSError(E05, "empty file, expected 'available <n1> <n2> ...'")
    number, words = lines[0]
    if words[0] != "available" or len(words) < 2:
        shown = " ".join(words)
        raise MiniOSError(
            E05, f"line {number}: expected 'available <n1> <n2> ...', got '{shown}'"
        )
    return parse_ints(number, words[1:], len(words) - 1)


def expect_word(lines, index, word):
    if index >= len(lines):
        raise MiniOSError(E05, f"unexpected end of file, expected '{word}'")
    number, words = lines[index]
    if words != [word]:
        shown = " ".join(words)
        raise MiniOSError(E05, f"line {number}: expected '{word}', got '{shown}'")


def split_sections(lines, word="max"):
    expect_word(lines, 1, "allocation")
    ends = [i for i, (_, words) in enumerate(lines) if i > 1 and words == [word]]
    if not ends:
        raise MiniOSError(E05, f"unexpected end of file, expected '{word}'")
    return lines[2 : ends[0]], lines[ends[0] + 1 :]


def parse_rows(lines, size, label):
    if not lines:
        raise MiniOSError(E05, f"{label} has no rows")
    return [(number, parse_ints(number, words, size)) for number, words in lines]


def check_rows(allocation, maximum):
    if len(allocation) != len(maximum):
        raise MiniOSError(
            E05, f"max has {len(maximum)} rows, allocation has {len(allocation)}"
        )
    for pid, ((_, held), (number, wanted)) in enumerate(zip(allocation, maximum)):
        for resource, (have, most) in enumerate(zip(held, wanted)):
            if have > most:
                raise MiniOSError(
                    E05,
                    f"line {number}: P{pid} holds {have} of resource {resource}"
                    f" but its max is {most}",
                )


def parse_bankers(text):
    lines = numbered_lines(text)
    available = parse_available(lines)
    allocation_lines, max_lines = split_sections(lines)
    allocation = parse_rows(allocation_lines, len(available), "allocation")
    maximum = parse_rows(max_lines, len(available), "max")
    check_rows(allocation, maximum)
    return BankerState(
        available, [row for _, row in allocation], [row for _, row in maximum]
    )


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise MiniOSError(E04, f"cannot open '{path}'") from None


def load_bankers(path):
    return parse_bankers(read_text(path))


def parse_detect(text):
    lines = numbered_lines(text)
    available = parse_available(lines)
    allocation_lines, request_lines = split_sections(lines, "request")
    allocation = parse_rows(allocation_lines, len(available), "allocation")
    requests = parse_rows(request_lines, len(available), "request")
    if len(requests) != len(allocation):
        raise MiniOSError(
            E05, f"request has {len(requests)} rows, allocation has {len(allocation)}"
        )
    return DetectState(
        available, [row for _, row in allocation], [row for _, row in requests]
    )


def load_detect(path):
    return parse_detect(read_text(path))


def waits_for(state, waiter, holder, work):
    pairs = zip(state.request[waiter], work, state.allocation[holder])
    return any(asked > free and held > 0 for asked, free, held in pairs)


def wait_for_edges(state, deadlocked, work):
    return [
        (waiter, holder)
        for waiter in deadlocked
        for holder in deadlocked
        if waiter != holder and waits_for(state, waiter, holder, work)
    ]


def detect(state):
    work = list(state.available)
    finished = [not any(row) for row in state.allocation]
    order = [pid for pid, done in enumerate(finished) if done]
    pid = next_finisher(state.request, work, finished)
    while pid is not None:
        work = [free + held for free, held in zip(work, state.allocation[pid])]
        finished[pid] = True
        order.append(pid)
        pid = next_finisher(state.request, work, finished)
    deadlocked = [pid for pid, done in enumerate(finished) if not done]
    edges = wait_for_edges(state, deadlocked, work)
    return DetectResult(deadlocked, [] if deadlocked else order, edges)


def process_names(pids):
    return ",".join(f"P{pid}" for pid in pids)


def format_detect(result):
    if not result.deadlocked:
        return "NO DEADLOCK: " + process_names(result.order)
    lines = ["DEADLOCKED: " + process_names(result.deadlocked)]
    lines += [f"P{waiter} -> P{holder}" for waiter, holder in result.edges]
    return "\n".join(lines)


def format_need(state):
    lines = ["NEED"]
    for pid, row in enumerate(need_matrix(state)):
        lines.append(f"P{pid} " + " ".join(str(value) for value in row))
    return "\n".join(lines)
