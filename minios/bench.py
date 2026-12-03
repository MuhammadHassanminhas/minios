import argparse
import csv
import random
from dataclasses import dataclass
from pathlib import Path

from minios.pcb import ProcessTable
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
EXTRAS_HEADER = "workload,seed,algo,quantum,jain_wt,max_wt,l_measured,lambda,w,lambda_w".split(",")
STARVATION_HEADER = "variant,max_wt,max_wt_name,avg_wt,jain_wt".split(",")
STARVE_CSV = Path("workloads") / "starve.csv"
STARVATION_RUNS = (
    ("priority", {}),
    ("priority --aging", {"aging": True}),
    ("priority --preempt", {"preempt": True}),
    ("priority --preempt --aging", {"preempt": True, "aging": True}),
)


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


def jain_index(values):
    squares = sum(value * value for value in values)
    if squares == 0:
        return 1.0
    return sum(values) ** 2 / (len(values) * squares)


def jobs_in_system(result):
    present = [len(tick.ready) + (tick.running is not None) for tick in result.trace]
    return sum(present) / len(present)


def extras_row(workload, seed, result):
    waits = [row.wt for row in result.rows]
    rate = len(result.rows) / len(result.trace)
    numbers = [jain_index(waits), jobs_in_system(result), rate, result.avg_tat, rate * result.avg_tat]
    text = [f"{value:.4f}" for value in numbers]
    quantum = "" if result.quantum is None else result.quantum
    return [workload, seed, result.algo, quantum, text[0], result.max_wt, *text[1:]]


def run_extras():
    rows = []
    for workload in SHORT_SHARE:
        for seed in SEEDS:
            procs = generate(workload, seed)
            rows += [extras_row(workload, seed, simulate(procs, algo, q)) for algo, q in RUNS]
    return rows


def starvation_rows(path=STARVE_CSV):
    table = ProcessTable()
    procs = table.load_csv(path)
    rows = []
    for label, options in STARVATION_RUNS:
        result = simulate(procs, "priority", **options)
        worst = max(result.rows, key=lambda row: row.wt)
        jain = jain_index([row.wt for row in result.rows])
        rows.append([label, result.max_wt, worst.name, f"{result.avg_wt:.4f}", f"{jain:.4f}"])
    return rows


def write_csv(rows, path, header=HEADER):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    return path


def run_extras_to(folder):
    rows = run_extras()
    write_csv(rows, Path(folder) / "extras.csv", EXTRAS_HEADER)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m minios.bench")
    parser.add_argument("--out", default=DEFAULT_OUT, help="CSV file to write")
    parser.add_argument("--extras", action="store_true", help="write extras.csv and starvation.csv beside it")
    args = parser.parse_args(argv)
    if args.extras:
        folder = Path(args.out).parent
        print(f"wrote {len(run_extras_to(folder))} rows to {folder / 'extras.csv'}")
        print(f"wrote {len(STARVATION_RUNS)} rows to {write_csv(starvation_rows(), folder / 'starvation.csv', STARVATION_HEADER)}")
        return
    rows = run_bench()
    path = write_csv(rows, args.out)
    print(f"wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
