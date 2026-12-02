import random
from dataclasses import dataclass

PROCESS_COUNT = 50
SEEDS = range(1, 11)
MEAN_ARRIVAL_GAP = 5
SHORT_BURST = (1, 6)
LONG_BURST = (20, 60)
PRIORITY_RANGE = (0, 9)
SHORT_SHARE = {"cpu_heavy": 0.0, "interactive": 1.0, "mixed": 0.8}


@dataclass(frozen=True)
class BenchProcess:
    pid: int
    name: str
    arrival: int
    burst: int
    priority: int


def _burst(rng, short_share):
    bounds = SHORT_BURST if rng.random() < short_share else LONG_BURST
    return rng.randint(*bounds)


def generate(workload, seed):
    rng = random.Random(seed)
    arrival, procs = 0, []
    for pid in range(1, PROCESS_COUNT + 1):
        if pid > 1:
            arrival += round(rng.expovariate(1 / MEAN_ARRIVAL_GAP))
        burst = _burst(rng, SHORT_SHARE[workload])
        priority = rng.randint(*PRIORITY_RANGE)
        procs.append(BenchProcess(pid, f"P{pid}", arrival, burst, priority))
    return procs
