import queue
import threading
import time
from dataclasses import dataclass

from .errors import E12, MiniOSError

RACE_INCREMENTS = 1000000
RACE_TIMEOUT = 60
BUFFER_SIZE = 5
ITEMS_PER_PRODUCER = 5
MEALS = 3
RW_OPERATIONS = 3
EAT_SECONDS = 0.002
STEP_SECONDS = 0.001
POLL_SECONDS = 0.01
STOP_SECONDS = 2


@dataclass(frozen=True)
class LogEvent:
    t_ms: int
    thread: str
    kind: str
    detail: str


@dataclass(frozen=True)
class RaceResult:
    no_lock_total: int
    with_lock_total: int
    expected: int


@dataclass(frozen=True)
class BufferResult:
    produced: int
    consumed: int
    max_count: int
    size: int
    events: list


@dataclass(frozen=True)
class PhilosophersResult:
    meals: list
    events: list


@dataclass(frozen=True)
class RWResult:
    reads: int
    writes: int
    max_readers: int
    events: list


@dataclass(frozen=True)
class DeadlockResult:
    cycle: list
    events: list


class EventLog:
    def __init__(self):
        self.start = time.monotonic()
        self.events = queue.Queue()

    def add(self, thread, kind, detail):
        t_ms = int((time.monotonic() - self.start) * 1000)
        self.events.put(LogEvent(t_ms, thread, kind, detail))


def format_event(event):
    return f"[{event.t_ms} ms] {event.thread} {event.kind} {event.detail}"


# Lecture 8 (ch. 5): the main thread waits for workers with a deadline instead of hanging
def run_threads(threads, seconds, name, log=None, emit=None):
    seen = []
    deadline = time.monotonic() + seconds
    for thread in threads:
        thread.daemon = True
        thread.start()
    while any(thread.is_alive() for thread in threads):
        if time.monotonic() > deadline:
            raise MiniOSError(E12, f"{name} did not finish within {seconds} s")
        if log is None:
            next(thread for thread in threads if thread.is_alive()).join(0.02)
        else:
            seen.extend(drain(log, emit, 0.02))
    if log is not None:
        seen.extend(drain(log, emit, 0))
    return seen


def drain(log, emit, wait):
    events = []
    try:
        events.append(log.events.get(timeout=wait) if wait else log.events.get_nowait())
        while True:
            events.append(log.events.get_nowait())
    except queue.Empty:
        pass
    if emit is not None:
        for event in events:
            emit(format_event(event))
    return events


class Counter:
    def __init__(self):
        self.value = 0


def yield_point():
    pass


def add_without_lock(counter, times):
    for _ in range(times):
        value = counter.value
        yield_point()
        counter.value = value + 1


def add_with_lock(counter, times, lock):
    for _ in range(times):
        with lock:
            value = counter.value
            yield_point()
            counter.value = value + 1


def count_race(worker, extra, increments, seconds):
    counter = Counter()
    threads = [threading.Thread(target=worker, args=(counter, increments) + extra) for _ in range(2)]
    run_threads(threads, seconds, "race")
    return counter.value


def race(increments=RACE_INCREMENTS, seconds=RACE_TIMEOUT):
    no_lock = count_race(add_without_lock, (), increments, seconds)
    with_lock = count_race(add_with_lock, (threading.Lock(),), increments, seconds)
    return RaceResult(no_lock, with_lock, 2 * increments)


def format_race(result):
    lost = result.expected - result.no_lock_total
    return (
        f"NO_LOCK: total={result.no_lock_total} expected={result.expected} lost={lost}\n"
        f"WITH_LOCK: total={result.with_lock_total} expected={result.expected}"
        f" lost={result.expected - result.with_lock_total}"
    )


class BoundedBuffer:
    def __init__(self, size, log):
        self.items = []
        self.max_count = 0
        self.mutex = threading.Lock()
        self.empty = threading.Semaphore(size)
        self.full = threading.Semaphore(0)
        self.log = log

    def put(self, who, item):
        if not self.empty.acquire(blocking=False):
            self.log.add(who, "WAIT", "buffer full")
            self.empty.acquire()
        with self.mutex:
            self.items.append(item)
            self.max_count = max(self.max_count, len(self.items))
            self.log.add(who, "PRODUCE", f"item={item} count={len(self.items)}")
        self.full.release()

    def take(self, who):
        if not self.full.acquire(blocking=False):
            self.log.add(who, "WAIT", "buffer empty")
            self.full.acquire()
        with self.mutex:
            item = self.items.pop(0)
            self.log.add(who, "CONSUME", f"item={item} count={len(self.items)}")
        self.empty.release()
        return item


def produce(buffer, number, items):
    for index in range(1, items + 1):
        buffer.put(f"producer-{number}", f"P{number}-{index}")
        time.sleep(STEP_SECONDS)


def consume(buffer, number, items, taken):
    for _ in range(items):
        taken.append(buffer.take(f"consumer-{number}"))
        time.sleep(STEP_SECONDS)


def shares(total, parts):
    return [total // parts + (1 if index < total % parts else 0) for index in range(parts)]


# Lecture 9 (ch. 5): bounded buffer — mutex for the list, semaphores empty/full count free and used slots
def bounded_buffer(threads=4, seconds=3, emit=None):
    log = EventLog()
    buffer = BoundedBuffer(BUFFER_SIZE, log)
    producers = (threads + 1) // 2
    consumers = threads - producers
    total = producers * ITEMS_PER_PRODUCER
    taken = []
    workers = [
        threading.Thread(target=produce, args=(buffer, number, ITEMS_PER_PRODUCER))
        for number in range(1, producers + 1)
    ]
    workers += [
        threading.Thread(target=consume, args=(buffer, number, share, taken))
        for number, share in enumerate(shares(total, consumers), 1)
    ]
    events = run_threads(workers, seconds, "bounded-buffer", log, emit)
    return BufferResult(total, len(taken), buffer.max_count, BUFFER_SIZE, events)


def format_buffer(result):
    return (
        f"BUFFER: produced={result.produced} consumed={result.consumed}"
        f" max_count={result.max_count} size={result.size}"
    )


def dine(forks, number, meals, log, eaten):
    who = f"phil-{number}"
    left, right = number, (number + 1) % len(forks)
    for meal in range(1, meals + 1):
        for fork in sorted((left, right)):
            forks[fork].acquire()
            log.add(who, "PICKUP", f"fork={fork}")
        log.add(who, "EAT", f"meal={meal}")
        time.sleep(EAT_SECONDS)
        eaten[number] += 1
        for fork in sorted((left, right), reverse=True):
            log.add(who, "PUTDOWN", f"fork={fork}")
            forks[fork].release()


def philosophers(count=5, seconds=3, emit=None):
    log = EventLog()
    forks = [threading.Lock() for _ in range(count)]
    eaten = [0] * count
    workers = [
        threading.Thread(target=dine, args=(forks, number, MEALS, log, eaten))
        for number in range(count)
    ]
    events = run_threads(workers, seconds, "philosophers", log, emit)
    return PhilosophersResult(eaten, events)


def format_philosophers(result):
    meals = " ".join(f"P{number}={count}" for number, count in enumerate(result.meals))
    ate = sum(1 for count in result.meals if count > 0)
    return f"MEALS: {meals}\nALL_ATE: {ate} of {len(result.meals)}"


class Table:
    def __init__(self, count):
        self.forks = [threading.Lock() for _ in range(count)]
        self.holder = {}
        self.waiting = {}
        self.barrier = threading.Barrier(count)
        self.stop = threading.Event()


# Lecture 10 (ch. 7): hold-and-wait in a circle — every philosopher holds the left fork and waits for the right
def dine_deadlock(table, number, log):
    who = f"phil-{number}"
    left, right = number, (number + 1) % len(table.forks)
    table.forks[left].acquire()
    table.holder[left] = number
    log.add(who, "PICKUP", f"fork={left}")
    try:
        table.barrier.wait()
        table.waiting[number] = right
        log.add(who, "WAIT", f"fork={right}")
        while not table.stop.is_set():
            if table.forks[right].acquire(timeout=POLL_SECONDS):
                table.forks[right].release()
                break
    except threading.BrokenBarrierError:
        log.add(who, "PUTDOWN", f"fork={left}")
    finally:
        table.holder.pop(left, None)
        table.forks[left].release()


def wait_for_cycle(holder, waiting):
    edges = {pid: holder.get(fork) for pid, fork in waiting.items() if holder.get(fork) is not None}
    for start in sorted(edges):
        path = [start]
        while edges.get(path[-1]) is not None and edges[path[-1]] not in path:
            path.append(edges[path[-1]])
        if edges.get(path[-1]) == start:
            return path
    return []


def watch(workers, seconds, log, emit):
    seen = []
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and any(worker.is_alive() for worker in workers):
        seen.extend(drain(log, emit, 0.02))
    return seen


# Lecture 11 (ch. 7): a watchdog detects the deadlock from the wait-for graph, then recovers by stopping every thread
def philosophers_deadlock(count=5, seconds=3, emit=None):
    log = EventLog()
    table = Table(count)
    workers = [
        threading.Thread(target=dine_deadlock, args=(table, number, log), name=f"phil-{number}", daemon=True)
        for number in range(count)
    ]
    for worker in workers:
        worker.start()
    events = watch(workers, seconds, log, emit)
    cycle = wait_for_cycle(dict(table.holder), dict(table.waiting))
    table.stop.set()
    table.barrier.abort()
    stop_by = time.monotonic() + STOP_SECONDS
    for worker in workers:
        worker.join(max(0, stop_by - time.monotonic()))
    events.extend(drain(log, emit, 0))
    if any(worker.is_alive() for worker in workers):
        raise MiniOSError(E12, f"philosophers did not stop within {STOP_SECONDS} s")
    if not cycle:
        raise MiniOSError(E12, f"philosophers did not deadlock within {seconds} s")
    return DeadlockResult(cycle, events)


def format_deadlock(result):
    return "DEADLOCK: " + " -> ".join(f"P{pid}" for pid in result.cycle + result.cycle[:1])


class ReadWriteLock:
    def __init__(self, log):
        self.turn = threading.Condition()
        self.readers = 0
        self.writing = False
        self.waiting_writers = 0
        self.max_readers = 0
        self.value = 0
        self.reads = 0
        self.writes = 0
        self.log = log

    def start_read(self, who):
        with self.turn:
            if self.writing or self.waiting_writers:
                self.log.add(who, "WAIT", "read")
                self.turn.wait_for(lambda: not self.writing and not self.waiting_writers)
            self.readers += 1
            self.max_readers = max(self.max_readers, self.readers)
            self.log.add(who, "READ", f"readers={self.readers}")

    def end_read(self, who):
        with self.turn:
            self.readers -= 1
            self.reads += 1
            self.log.add(who, "DONE", "read")
            self.turn.notify_all()

    def start_write(self, who):
        with self.turn:
            if self.writing or self.readers:
                self.waiting_writers += 1
                self.log.add(who, "WAIT", "write")
                self.turn.wait_for(lambda: not self.writing and not self.readers)
                self.waiting_writers -= 1
            self.writing = True
            self.value += 1
            self.log.add(who, "WRITE", f"value={self.value}")

    def end_write(self, who):
        with self.turn:
            self.writing = False
            self.writes += 1
            self.log.add(who, "DONE", "write")
            self.turn.notify_all()


def reader(lock, number):
    who = f"reader-{number}"
    for _ in range(RW_OPERATIONS):
        lock.start_read(who)
        time.sleep(STEP_SECONDS)
        lock.end_read(who)
        time.sleep(STEP_SECONDS)


def writer(lock, number):
    who = f"writer-{number}"
    for _ in range(RW_OPERATIONS):
        lock.start_write(who)
        time.sleep(STEP_SECONDS)
        lock.end_write(who)
        time.sleep(STEP_SECONDS)


# Lecture 9 (ch. 5): readers-writers with writer priority — a waiting writer blocks new readers
def readers_writers(threads=6, seconds=3, emit=None):
    log = EventLog()
    lock = ReadWriteLock(log)
    writers = max(1, threads // 3)
    workers = [threading.Thread(target=writer, args=(lock, number)) for number in range(1, writers + 1)]
    workers += [threading.Thread(target=reader, args=(lock, number)) for number in range(1, threads - writers + 1)]
    events = run_threads(workers, seconds, "readers-writers", log, emit)
    return RWResult(lock.reads, lock.writes, lock.max_readers, events)


def format_rw(result):
    return f"RW: reads={result.reads} writes={result.writes} max_readers={result.max_readers}"
