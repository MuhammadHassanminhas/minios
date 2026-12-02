from dataclasses import dataclass

from .errors import E06, MiniOSError
from .pcb import ProcessTable
from .scheduler import simulate

SHORT_BURST_MAX = 10
INTERACTIVE_SHARE = 0.90
CPU_HEAVY_SHARE = 0.10
SWITCH_CAP_FACTOR = 3
FAIRNESS_FACTOR = 2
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


@dataclass(frozen=True)
class Advice:
    profile: Profile
    kind: str
    metric: str
    switch_cap: int
    fairness_cap: int
    rows: list
    recommend: object
    runner_up: object
    trade_off: str
    starvation: list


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


def _name(row):
    return label(row["algo"], row["quantum"])


def _value(row, metric):
    return f"{metric.upper()}={row[metric]:.2f}"


def drop_reason(row, switch_cap, fairness_cap):
    reasons = []
    if row["switches"] > switch_cap:
        reasons.append(f"{row['switches']} switches (> cap {switch_cap})")
    if row["max_wt"] > fairness_cap:
        reasons.append(f"max WT {row['max_wt']} (> cap {fairness_cap})")
    return " and ".join(reasons) or None


def rank(rows, metric):
    return sorted(rows, key=lambda row: (row[metric], row["switches"]))


def trade_off(ranked, winner, metric):
    best = ranked[0]
    if best["dropped"]:
        return f"{_name(best)} has {_value(best, metric)} but {best['dropped']}"
    fairest = min(ranked, key=lambda row: (row["max_wt"], row["switches"]))
    return f"{_name(winner)} max WT={winner['max_wt']} vs fairest {_name(fairest)} max WT={fairest['max_wt']}"


def advise(procs):
    # Lecture 7 (ch. 6): pick a scheduling policy by the criterion that matters, with switch and starvation limits
    profile = profile_workload(procs)
    kind = classify(profile)
    metric = METRICS[kind]
    rows = evaluate(procs)
    best_max = min(row["max_wt"] for row in rows)
    switch_cap, fairness_cap = SWITCH_CAP_FACTOR * profile.jobs, FAIRNESS_FACTOR * best_max
    for row in rows:
        row["dropped"] = drop_reason(row, switch_cap, fairness_cap)
    ranked = rank(rows, metric)
    passing = [row for row in ranked if not row["dropped"]]
    winner, second = (passing + [None, None])[:2]
    starved = [
        f"STARVATION RISK: {_name(row)} max WT={row['max_wt']} vs best {best_max}"
        for row in rows
        if row["max_wt"] > fairness_cap
    ]
    note = trade_off(ranked, winner, metric) if winner else "every policy is dropped by a guard"
    return Advice(profile, kind, metric, switch_cap, fairness_cap, ranked, winner, second, note, starved)


def _choice(row, metric):
    return "none" if row is None else f"{_name(row)} ({_value(row, metric)})"


def _row_line(row):
    line = (
        f"{_name(row)} AVG_WT={row['avg_wt']:.2f} AVG_TAT={row['avg_tat']:.2f} AVG_RT={row['avg_rt']:.2f} "
        f"SWITCHES={row['switches']} MAX_WT={row['max_wt']}"
    )
    return f"{line} DROPPED: {row['dropped']}" if row["dropped"] else line


def format_advice(advice):
    p = advice.profile
    lines = [
        f"PROFILE: jobs={p.jobs} mean_burst={p.mean_burst:.2f} std_burst={p.std_burst:.2f} "
        f"short_share={p.short_share:.2f} mean_gap={p.mean_gap:.2f} class={advice.kind}",
        f"RANK BY {advice.metric.upper()} (switch cap {advice.switch_cap}, fairness cap max_wt <= {advice.fairness_cap})",
    ]
    lines += [_row_line(row) for row in advice.rows]
    lines.append(f"RECOMMEND: {_choice(advice.recommend, advice.metric)}")
    lines.append(f"RUNNER_UP: {_choice(advice.runner_up, advice.metric)}")
    lines.append(f"TRADE_OFF: {advice.trade_off}")
    return "\n".join(lines + advice.starvation)
