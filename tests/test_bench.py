import contextlib
import csv
import io
import random
import tempfile
import unittest
from pathlib import Path

from minios import bench, scheduler

WORKLOADS = ("cpu_heavy", "interactive", "mixed")
SEEDS = range(1, 11)


def every_workload():
    return [(name, seed, bench.generate(name, seed)) for name in WORKLOADS for seed in SEEDS]


class GeneratorTest(unittest.TestCase):
    def test_fifty_processes_with_contract_fields(self):
        for name, seed, procs in every_workload():
            self.assertEqual([p.pid for p in procs], list(range(1, 51)), (name, seed))
            self.assertTrue(all(p.name == f"P{p.pid}" for p in procs))

    def test_arrivals_start_at_zero_and_never_decrease(self):
        for name, seed, procs in every_workload():
            arrivals = [p.arrival for p in procs]
            self.assertEqual(arrivals[0], 0, (name, seed))
            self.assertEqual(arrivals, sorted(arrivals), (name, seed))
            self.assertTrue(all(type(a) is int for a in arrivals))

    def test_burst_and_priority_ranges(self):
        allowed = {"cpu_heavy": set(range(20, 61)), "interactive": set(range(1, 7))}
        allowed["mixed"] = allowed["cpu_heavy"] | allowed["interactive"]
        for name, seed, procs in every_workload():
            self.assertTrue({p.burst for p in procs} <= allowed[name], (name, seed))
            self.assertTrue({p.priority for p in procs} <= set(range(10)), (name, seed))

    def test_mixed_is_about_eighty_percent_short(self):
        bursts = [p.burst for seed in SEEDS for p in bench.generate("mixed", seed)]
        share = sum(b <= 6 for b in bursts) / len(bursts)
        self.assertTrue(0.74 <= share <= 0.86, share)

    def test_seed_reproduces_and_global_random_is_untouched(self):
        random.seed(99)
        before = random.getstate()
        self.assertEqual(bench.generate("mixed", 3), bench.generate("mixed", 3))
        self.assertNotEqual(bench.generate("mixed", 3), bench.generate("mixed", 4))
        self.assertEqual(random.getstate(), before)


HEADER = "workload,seed,algo,quantum,avg_wt,avg_tat,avg_rt,cpu_util,throughput,switches"


def write_to(path):
    with contextlib.redirect_stdout(io.StringIO()):
        bench.main(["--out", str(path)])
    return path.read_bytes()


class CsvTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.first = write_to(Path(folder) / "new" / "a.csv")
            cls.second = write_to(Path(folder) / "b.csv")
        cls.lines = cls.first.decode().split("\n")
        cls.rows = list(csv.DictReader(cls.lines))

    def test_header_row_count_and_line_endings(self):
        self.assertEqual(self.lines[0], HEADER)
        self.assertEqual(len(self.rows), 270)
        self.assertNotIn(b"\r", self.first)

    def test_every_combination_once(self):
        runs = [("fcfs", ""), ("sjf", ""), ("srtf", ""), ("priority", "")]
        runs += [("rr", q) for q in ("1", "2", "4", "8", "16")]
        want = {(w, str(s), a, q) for w in WORKLOADS for s in SEEDS for a, q in runs}
        got = [(r["workload"], r["seed"], r["algo"], r["quantum"]) for r in self.rows]
        self.assertEqual((set(got), len(got)), (want, 270))

    def test_number_formats(self):
        for row in self.rows:
            for field in ("avg_wt", "avg_tat", "avg_rt", "cpu_util", "throughput"):
                self.assertRegex(row[field], r"^\d+\.\d{4}$")
            self.assertRegex(row["switches"], r"^\d+$")
            self.assertTrue(0 < float(row["cpu_util"]) <= 100)

    def test_two_runs_are_byte_identical(self):
        self.assertEqual(self.first, self.second)

    def test_rows_recompute_from_simulate(self):
        for row in self.rows:
            procs = bench.generate(row["workload"], int(row["seed"]))
            quantum = int(row["quantum"]) if row["quantum"] else None
            result = scheduler.simulate(procs, row["algo"], quantum)
            self.assertEqual(row["avg_wt"], f"{result.avg_wt:.4f}")
            self.assertEqual(row["avg_tat"], f"{result.avg_tat:.4f}")
            self.assertEqual(row["avg_rt"], f"{result.avg_rt:.4f}")
            self.assertEqual(row["cpu_util"], f"{result.cpu_util:.4f}")
            self.assertEqual(row["throughput"], f"{result.throughput:.4f}")
            self.assertEqual(int(row["switches"]), result.switches)


if __name__ == "__main__":
    unittest.main()
