import contextlib
import csv
import importlib.util
import io
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HAVE_LIBS = all(importlib.util.find_spec(name) for name in ("pandas", "matplotlib"))
HEADER = "workload,algo,quantum,metric,mean,ci95_low,ci95_high,n"


def run_analysis(folder):
    sys.path.insert(0, str(ROOT))
    import analysis

    with contextlib.redirect_stdout(io.StringIO()):
        analysis.main(["--out", str(folder)])
    return (Path(folder) / "summary.csv").read_bytes()


@unittest.skipUnless(HAVE_LIBS, "pandas and matplotlib are not installed")
class SummaryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.first = run_analysis(folder)
            cls.second = run_analysis(folder)
        cls.lines = cls.first.decode().split("\n")
        cls.rows = list(csv.DictReader(cls.lines))
        with (ROOT / "results" / "bench.csv").open(newline="") as handle:
            cls.bench = list(csv.DictReader(handle))

    def test_header_and_row_count(self):
        self.assertEqual(self.lines[0], HEADER)
        self.assertEqual(len(self.rows), 3 * 9 * 4)

    def test_every_interval_matches_statistics_module(self):
        for row in self.rows:
            key = (row["workload"], row["algo"], row["quantum"])
            values = [float(b[row["metric"]]) for b in self.bench if (b["workload"], b["algo"], b["quantum"]) == key]
            mean = statistics.mean(values)
            half = 2.262 * statistics.stdev(values) / 10 ** 0.5
            self.assertEqual((len(values), row["n"]), (10, "10"), key)
            for column, want in (("mean", mean), ("ci95_low", mean - half), ("ci95_high", mean + half)):
                self.assertRegex(row[column], r"^-?\d+\.\d{4}$")
                self.assertAlmostEqual(float(row[column]), want, delta=0.0001, msg=(key, row["metric"], column))

    def test_rerun_is_identical(self):
        self.assertEqual(self.first, self.second)


@unittest.skipUnless(HAVE_LIBS, "pandas and matplotlib are not installed")
class PlotTest(unittest.TestCase):
    def test_three_png_files_are_written(self):
        with tempfile.TemporaryDirectory() as folder:
            run_analysis(folder)
            for name in ("wt_by_algo", "rr_quantum", "rt_vs_tat"):
                data = (Path(folder) / "plots" / f"{name}.png").read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n", name)

    def test_every_plot_has_title_and_axis_labels_with_units(self):
        sys.path.insert(0, str(ROOT))
        import analysis

        summary = analysis.summarise(analysis.load_bench(ROOT / "results" / "bench.csv"))
        for name, draw in analysis.PLOTS.items():
            figure = draw(summary)
            self.assertTrue(figure.get_suptitle(), name)
            for axis in figure.axes:
                for label in (axis.get_xlabel(), axis.get_ylabel()):
                    self.assertRegex(label, r"\((ticks|count|name)", name)
            analysis.plt.close(figure)


if __name__ == "__main__":
    unittest.main()
