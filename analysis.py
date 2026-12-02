import argparse
from pathlib import Path

import pandas as pd

METRICS = ("avg_wt", "avg_tat", "avg_rt", "switches")
KEYS = ["workload", "algo", "quantum"]
SUMMARY_COLUMNS = KEYS + ["metric", "mean", "ci95_low", "ci95_high", "n"]
SEED_COUNT = 10
T_VALUE = 2.262
RESULTS = Path(__file__).resolve().parent / "results"


def load_bench(path):
    return pd.read_csv(path, dtype={"quantum": str}).fillna({"quantum": ""})


def interval(values):
    mean = values.mean()
    half = T_VALUE * values.std(ddof=1) / len(values) ** 0.5
    return mean, mean - half, mean + half


def summarise(bench):
    # Lecture 7 (ch. 6): compare scheduling criteria across many workloads with a 95% interval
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


def main(argv=None):
    parser = argparse.ArgumentParser(description="Summarise and plot results/bench.csv")
    parser.add_argument("--bench", type=Path, default=RESULTS / "bench.csv")
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    summary = summarise(load_bench(args.bench))
    write_summary(summary, args.out / "summary.csv")
    print(f"wrote {len(summary)} rows to {args.out / 'summary.csv'}")


if __name__ == "__main__":
    main()
