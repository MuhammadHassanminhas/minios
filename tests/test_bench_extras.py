import contextlib
import csv
import io
import random
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

from minios import bench
from minios.pcb import PCB
from minios.scheduler import simulate
from tests.test_analysis import HAVE_LIBS

ROOT = Path(__file__).resolve().parents[1]


def present_by_definition(procs, result):
    finish = {row.pid: row.ct for row in result.rows}
    span = result.gantt[-1].end
    return sum(1 for t in range(span) for proc in procs if proc.arrival <= t < finish[proc.pid]) / span


class JainTests(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(bench.jain_index([4, 4, 4]), 1.0)
        self.assertEqual(f"{bench.jain_index([1, 2, 3]):.3f}", "0.857")
        self.assertEqual(bench.jain_index([0, 0, 0]), 1.0)
        self.assertAlmostEqual(bench.jain_index([0, 0, 9]), 1 / 3)
        self.assertAlmostEqual(bench.jain_index([79] + [0] * 40), 1 / 41)

    def test_range(self):
        rng = random.Random(31)
        for _ in range(200):
            values = [rng.randint(0, 50) for _ in range(rng.randint(1, 20))]
            self.assertTrue(1 / len(values) - 1e-12 <= bench.jain_index(values) <= 1 + 1e-12)


class LittleTests(unittest.TestCase):
    def test_hand_case(self):
        result = simulate([PCB(1, "A", 0, 2, 0), PCB(2, "B", 1, 1, 0)], "fcfs")
        self.assertAlmostEqual(bench.jobs_in_system(result), 4 / 3)
        self.assertEqual(bench.extras_row("w", 1, result)[4:], ["0.5000", 1, "1.3333", "0.6667", "2.0000", "1.3333"])

    def test_leading_idle_counts_in_the_window(self):
        result = simulate([PCB(1, "A", 2, 1, 0)], "fcfs")
        self.assertAlmostEqual(bench.jobs_in_system(result), 1 / 3)

    def test_trace_count_equals_definition(self):
        rng = random.Random(7)
        for _ in range(100):
            procs = [PCB(i, f"P{i}", rng.randint(0, 30), rng.randint(1, 9), rng.randint(0, 4)) for i in range(1, 7)]
            for algo, quantum in (("fcfs", None), ("srtf", None), ("rr", 2), ("mlfq", None)):
                result = simulate(procs, algo, quantum)
                self.assertAlmostEqual(bench.jobs_in_system(result), present_by_definition(procs, result))

    def test_every_bench_run_satisfies_little(self):
        rows = bench.run_extras()
        self.assertEqual(len(rows), 3 * 10 * 9)
        for row in rows:
            self.assertAlmostEqual(float(row[6]), float(row[9]), places=3, msg=row[:4])


class StarvationTests(unittest.TestCase):
    def test_hand_derived_rows(self):
        self.assertEqual(
            bench.starvation_rows(ROOT / "workloads" / "starve.csv"),
            [
                ["priority", 79, "LONG", "1.9268", "0.0244"],
                ["priority --aging", 45, "LONG", "5.2439", "0.3027"],
                ["priority --preempt", 79, "LONG", "1.9268", "0.0244"],
                ["priority --preempt --aging", 45, "LONG", "5.2439", "0.3027"],
            ],
        )


class CliTests(unittest.TestCase):
    def test_extras_flag_writes_both_files(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "bench.csv"
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                bench.main(["--extras", "--out", str(out)])
            self.assertFalse(out.exists())
            extras = (Path(folder) / "extras.csv").read_text().splitlines()
            starvation = (Path(folder) / "starvation.csv").read_text().splitlines()
        self.assertEqual(extras[0], ",".join(bench.EXTRAS_HEADER))
        self.assertEqual(len(extras), 271)
        self.assertEqual(starvation[0], "variant,max_wt,max_wt_name,avg_wt,jain_wt")
        self.assertIn("wrote 270 rows", printed.getvalue())

    def test_committed_files_are_current(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()):
                bench.main(["--extras", "--out", str(Path(folder) / "bench.csv")])
            for name in ("extras.csv", "starvation.csv"):
                self.assertEqual((Path(folder) / name).read_bytes(), (ROOT / "results" / name).read_bytes(), name)


@unittest.skipUnless(HAVE_LIBS, "pandas and matplotlib are not installed")
class ExtrasSummaryTest(unittest.TestCase):
    def test_two_cells_recomputed_with_statistics(self):
        sys.path.insert(0, str(ROOT))
        import analysis

        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()):
                analysis.main(["--out", folder])
            summary = list(csv.DictReader((Path(folder) / "extras_summary.csv").open()))
        with (ROOT / "results" / "extras.csv").open(newline="") as handle:
            extras = list(csv.DictReader(handle))
        self.assertEqual(len(summary), 27)
        for workload, algo, quantum in (("mixed", "rr", "4"), ("interactive", "priority", "")):
            cell = [r for r in extras if (r["workload"], r["algo"], r["quantum"]) == (workload, algo, quantum)]
            row = next(r for r in summary if (r["workload"], r["algo"], r["quantum"]) == (workload, algo, quantum))
            jain = statistics.mean(float(r["jain_wt"]) for r in cell)
            self.assertAlmostEqual(float(row["mean_jain_wt"]), jain, delta=0.00006)
            self.assertEqual(row["mean_max_wt"], f"{statistics.mean(int(r['max_wt']) for r in cell):.4f}")
            self.assertEqual((row["max_little_gap"], row["n"]), ("0.0000", "10"))

    def test_gap_is_the_largest_absolute_difference(self):
        sys.path.insert(0, str(ROOT))
        import analysis
        import pandas as pd

        frame = pd.DataFrame(
            {
                "workload": ["w", "w", "w"], "algo": ["fcfs"] * 3, "quantum": [""] * 3,
                "jain_wt": [0.5, 0.7, 0.9], "max_wt": [3, 5, 10],
                "l_measured": [2.0, 3.0, 1.0], "lambda_w": [2.0, 3.5, 0.75],
            }
        )
        row = analysis.summarise_extras(frame).iloc[0]
        self.assertEqual((row["max_little_gap"], row["n"]), (0.5, 3))
        self.assertAlmostEqual(row["mean_jain_wt"], 0.7)
        self.assertAlmostEqual(row["mean_max_wt"], 6.0)


if __name__ == "__main__":
    unittest.main()
