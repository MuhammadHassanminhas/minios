from dataclasses import dataclass

from .errors import E06, MiniOSError
from .pcb import ProcessTable
from .scheduler import simulate

SHORT_BURST_MAX = 10
INTERACTIVE_SHARE = 0.90
CPU_HEAVY_SHARE = 0.10
CONFIGS = (("fcfs", None), ("sjf", None), ("srtf", None), ("priority", None)) + tuple(
    ("rr", quantum) for quantum in (1, 2, 4, 8, 16)
)
NAMES = {"fcfs": "FCFS", "sjf": "SJF", "srtf": "SRTF", "priority": "Priority", "rr": "RR"}
METRICS = {"interactive": "avg_rt", "cpu-heavy": "avg_tat", "mixed": "avg_wt"}


@dataclass(frozen=True)
class Profile:
    jobs: int
    mean_burst: float
    std_burst: float
    short_share: float
    mean_gap: float
    all_at_once: bool


def load_workload(path):
    procs = ProcessTable().load_csv(path)
    if not procs:
        raise MiniOSError(E06, "no processes loaded (use load or spawn)")
    return procs


def profile_workload(procs):
    # Lecture 7 (ch. 6): describe the workload — burst lengths and arrival pattern decide which policy suits it
    bursts = [proc.burst for proc in procs]
    arrivals = sorted(proc.arrival for proc in procs)
    count = len(bursts)
    mean = sum(bursts) / count
    variance = sum((burst - mean) ** 2 for burst in bursts) / count
    gaps = [later - earlier for earlier, later in zip(arrivals, arrivals[1:])]
    return Profile(
        jobs=count,
        mean_burst=mean,
        std_burst=variance**0.5,
        short_share=sum(1 for burst in bursts if burst <= SHORT_BURST_MAX) / count,
        mean_gap=sum(gaps) / len(gaps) if gaps else 0.0,
        all_at_once=arrivals[0] == arrivals[-1],
    )


def classify(profile):
    if profile.short_share >= INTERACTIVE_SHARE:
        return "interactive"
    if profile.short_share <= CPU_HEAVY_SHARE:
        return "cpu-heavy"
    return "mixed"


def label(algo, quantum):
    return NAMES[algo] if quantum is None else f"{NAMES[algo]} q={quantum}"


def evaluate(procs):
    # Lecture 7 (ch. 6): compare scheduling algorithms on the same workload by their criteria
    rows = []
    for algo, quantum in CONFIGS:
        result = simulate(procs, algo, quantum)
        rows.append(
            {
                "algo": algo,
                "quantum": quantum,
                "avg_wt": result.avg_wt,
                "avg_tat": result.avg_tat,
                "avg_rt": result.avg_rt,
                "switches": result.switches,
                "max_wt": result.max_wt,
                "dropped": None,
            }
        )
    return rows
