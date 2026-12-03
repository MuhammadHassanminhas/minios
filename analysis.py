import argparse
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")

from matplotlib import pyplot as plt

METRICS = ("avg_wt", "avg_tat", "avg_rt", "switches")
KEYS = ["workload", "algo", "quantum"]
SUMMARY_COLUMNS = KEYS + ["metric", "mean", "ci95_low", "ci95_high", "n"]
SEED_COUNT = 10
T_VALUE = 2.262
WORKLOADS = ("cpu_heavy", "interactive", "mixed")
ALGORITHMS = (("fcfs", ""), ("sjf", ""), ("srtf", ""), ("priority", ""), ("rr", "4"))
LABELS = ("FCFS", "SJF", "SRTF", "Priority", "RR q=4")
COLORS = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac")
MARKERS = ("o", "s", "^", "D", "v")
QUANTA = (1, 2, 4, 8, 16)
RESULTS = Path(__file__).resolve().parent / "results"
EXTRAS_COLUMNS = KEYS + ["mean_jain_wt", "mean_max_wt", "max_little_gap", "n"]


def load_bench(path):
    return pd.read_csv(path, dtype={"quantum": str}).fillna({"quantum": ""})


def interval(values):
    mean = values.mean()
    half = T_VALUE * values.std(ddof=1) / len(values) ** 0.5
    return mean, mean - half, mean + half


def summarise(bench):
    rows = []
    for key, group in bench.groupby(KEYS, sort=False):
        if len(group) != SEED_COUNT:
            raise ValueError(f"{key}: expected {SEED_COUNT} seeds, got {len(group)}")
        for metric in METRICS:
            mean, low, high = interval(group[metric])
            rows.append([*key, metric, mean, low, high, len(group)])
    return pd.DataFrame(rows, columns=SUMMARY_COLUMNS)


def write_summary(summary, path):
    summary.to_csv(path, index=False, float_format="%.4f", lineterminator="\n")


def pick(summary, workload, algo, quantum, metric):
    match = summary.query("workload == @workload and algo == @algo and quantum == @quantum and metric == @metric")
    return match.iloc[0]


def error_bars(rows):
    return [row["ci95_high"] - row["mean"] for row in rows]


def plot_wt_by_algo(summary):
    figure, axes = plt.subplots(1, len(WORKLOADS), figsize=(13, 4.5))
    for axis, workload in zip(axes, WORKLOADS):
        rows = [pick(summary, workload, algo, q, "avg_wt") for algo, q in ALGORITHMS]
        means = [row["mean"] for row in rows]
        bars = axis.bar(LABELS, means, yerr=error_bars(rows), capsize=4, width=0.7, color=COLORS[0])
        axis.bar_label(bars, fmt="%.1f", fontsize=8, padding=2)
        axis.margins(y=0.12)
        axis.set_title(workload)
        axis.set_xlabel("Scheduling algorithm (name)")
        axis.set_ylabel("Average waiting time (ticks)")
        axis.tick_params(axis="x", labelrotation=45)
    figure.suptitle("Average waiting time by algorithm (mean of 10 seeds, 95% CI)")
    return figure


def plot_rr_quantum(summary):
    # Lecture 7 (ch. 6): Round Robin quantum trade-off between waiting time and context switches
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    panels = (("avg_wt", "Average waiting time (ticks, log scale)"), ("switches", "Context switches (count, log scale)"))
    for axis, (metric, label) in zip(axes, panels):
        for workload, color, marker in zip(WORKLOADS, COLORS, MARKERS):
            rows = [pick(summary, workload, "rr", str(q), metric) for q in QUANTA]
            means = [row["mean"] for row in rows]
            axis.errorbar(QUANTA, means, yerr=error_bars(rows), color=color, marker=marker, capsize=3, label=workload)
        axis.set_xscale("log", base=2)
        axis.set_xticks(QUANTA, [str(q) for q in QUANTA])
        axis.set_yscale("log")
        axis.set_xlabel("RR quantum (ticks)")
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
    axes[0].legend(loc=(0.04, 0.74))
    axes[1].legend()
    figure.suptitle("Round Robin: effect of the quantum (mean of 10 seeds, 95% CI)")
    return figure


def plot_rt_vs_tat(summary):
    figure, axes = plt.subplots(1, len(WORKLOADS), figsize=(13, 4.5))
    for axis, workload in zip(axes, WORKLOADS):
        for (algo, q), label, color, marker in zip(ALGORITHMS, LABELS, COLORS, MARKERS):
            x = pick(summary, workload, algo, q, "avg_tat")["mean"]
            y = pick(summary, workload, algo, q, "avg_rt")["mean"]
            axis.scatter(x, y, s=80, color=color, marker=marker, label=label, alpha=0.85)
        axis.set_title(workload)
        axis.set_xlabel("Average turnaround time (ticks)")
        axis.set_ylabel("Average response time (ticks)")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
    figure.suptitle("Response time against turnaround time (mean of 10 seeds, lower left is better)")
    return figure


PLOTS = {"wt_by_algo": plot_wt_by_algo, "rr_quantum": plot_rr_quantum, "rt_vs_tat": plot_rt_vs_tat}


def save_plots(summary, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, draw in PLOTS.items():
        figure = draw(summary)
        figure.tight_layout()
        figure.savefig(folder / f"{name}.png", dpi=150)
        plt.close(figure)


def summarise_extras(extras):
    rows = []
    for key, group in extras.groupby(KEYS, sort=False):
        gap = (group["l_measured"] - group["lambda_w"]).abs().max()
        rows.append([*key, group["jain_wt"].mean(), group["max_wt"].mean(), gap, len(group)])
    return pd.DataFrame(rows, columns=EXTRAS_COLUMNS)


def write_extras(source, target):
    extras = summarise_extras(load_bench(source))
    write_summary(extras, target)
    print(f"wrote {len(extras)} rows to {target}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Summarise and plot results/bench.csv")
    parser.add_argument("--bench", type=Path, default=RESULTS / "bench.csv")
    parser.add_argument("--out", type=Path, default=RESULTS)
    parser.add_argument("--extras", type=Path, default=RESULTS / "extras.csv")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    summary = summarise(load_bench(args.bench))
    write_summary(summary, args.out / "summary.csv")
    save_plots(summary, args.out / "plots")
    print(f"wrote {len(summary)} rows to {args.out / 'summary.csv'}")
    print(f"wrote {len(PLOTS)} plots to {args.out / 'plots'}")
    if args.extras.exists():
        write_extras(args.extras, args.out / "extras_summary.csv")


if __name__ == "__main__":
    main()
