import argparse
import csv
import random
from dataclasses import dataclass
from pathlib import Path

from minios.scheduler import simulate

PROCESS_COUNT = 50
SEEDS = range(1, 11)
MEAN_ARRIVAL_GAP = 5
SHORT_BURST = (1, 6)
LONG_BURST = (20, 60)
PRIORITY_RANGE = (0, 9)
SHORT_SHARE = {"cpu_heavy": 0.0, "interactive": 1.0, "mixed": 0.8}
QUANTA = (1, 2, 4, 8, 16)
RUNS = (("fcfs", None), ("sjf", None), ("srtf", None), ("priority", None)) + tuple(("rr", q) for q in QUANTA)
HEADER = "workload,seed,algo,quantum,avg_wt,avg_tat,avg_rt,cpu_util,throughput,switches".split(",")
FLOAT_FIELDS = ("avg_wt", "avg_tat", "avg_rt", "cpu_util", "throughput")
DEFAULT_OUT = Path("results") / "bench.csv"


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


def _csv_row(workload, seed, result):
    floats = [f"{getattr(result, field):.4f}" for field in FLOAT_FIELDS]
    quantum = "" if result.quantum is None else result.quantum
    return [workload, seed, result.algo, quantum, *floats, result.switches]


def run_bench():
    rows = []
    for workload in SHORT_SHARE:
        for seed in SEEDS:
            procs = generate(workload, seed)
            rows += [_csv_row(workload, seed, simulate(procs, algo, q)) for algo, q in RUNS]
    return rows


def write_csv(rows, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m minios.bench")
    parser.add_argument("--out", default=DEFAULT_OUT, help="CSV file to write")
    args = parser.parse_args(argv)
    rows = run_bench()
    path = write_csv(rows, args.out)
    print(f"wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
