import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from minios.shell import Shell
from tests.test_probe import can_probe

ROOT = Path(__file__).resolve().parents[1]
HEAD = "KIND NICE VOL_CTXT NONVOL_CTXT CPU_S  WALL_S  (mean over runs)"
FOOT = "wrote 30 rows to results/probe.csv and results/system.txt"


class ProbeCommandTest(unittest.TestCase):
    def test_non_linux_is_e11(self):
        with mock.patch.object(sys, "platform", "win32"):
            self.assertEqual(Shell().execute("probe"), "ERR E11: probe needs Linux (/proc, taskset)")

    def test_extra_argument_is_e02_and_nothing_runs(self):
        with mock.patch("minios.probe.run_probe") as run_probe:
            self.assertEqual(Shell().execute("probe 3"), "ERR E02: usage: probe [--policy normal|batch|rr] [--cores 1|all]")
        run_probe.assert_not_called()


@unittest.skipUnless(can_probe(), "probe needs Linux with taskset, ps and pstree")
class ProbeScriptTest(unittest.TestCase):
    def test_script_prints_summary_and_writes_both_files(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "demo.txt").write_text("probe\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "minios", "--script", "demo.txt"],
                cwd=folder,
                env=dict(os.environ, PYTHONPATH=str(ROOT)),
                capture_output=True,
                text=True,
                timeout=120,
            )
            written = sorted(path.name for path in (Path(folder) / "results").iterdir())
        lines = result.stdout.rstrip("\n").split("\n")
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertEqual((lines[0], lines[1], lines[-1]), ("minios> probe", HEAD, FOOT))
        self.assertEqual([line.split()[:2] for line in lines[2:-1]], [[k, n] for k in ("cpu", "io") for n in "0 5 10".split()])
        self.assertEqual(written, ["probe.csv", "system.txt"])


if __name__ == "__main__":
    unittest.main()
