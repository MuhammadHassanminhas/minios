import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_script(folder, text):
    (Path(folder) / "demo.txt").write_text(text, encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "minios", "--script", "demo.txt"],
        cwd=folder,
        env=dict(os.environ, PYTHONPATH=str(ROOT)),
        capture_output=True,
        text=True,
        timeout=120,
    )


class BenchScriptTest(unittest.TestCase):
    def test_script_writes_the_committed_csv_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as folder:
            result = run_script(folder, "bench\n")
            written = (Path(folder) / "results" / "bench.csv").read_bytes()
        self.assertEqual(result.stdout, "minios> bench\nwrote 270 rows to results/bench.csv\n")
        self.assertEqual(written, (ROOT / "results" / "bench.csv").read_bytes())

    def test_extra_argument_is_e02_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            result = run_script(folder, "bench now\n")
            self.assertFalse((Path(folder) / "results").exists())
        self.assertEqual(result.stdout, "minios> bench now\nERR E02: usage: bench\n")

    def test_unwritable_output_is_e04(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "results").write_text("a file, not a folder", encoding="utf-8")
            result = run_script(folder, "bench\n")
        self.assertEqual(result.stdout, "minios> bench\nERR E04: cannot open 'results/bench.csv'\n")


if __name__ == "__main__":
    unittest.main()
