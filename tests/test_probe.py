import contextlib
import csv
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from minios import errors, probe

HEADER = "run,pid,kind,nice,voluntary_ctxt,nonvoluntary_ctxt,utime_s,stime_s,wall_s,policy,cpus"


def can_probe():
    try:
        probe.check_platform()
    except errors.MiniOSError:
        return False
    return True


def call_main(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = probe.main(argv)
    return code, out.getvalue()


class ProbeErrorTest(unittest.TestCase):
    def test_non_linux_prints_e11(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(sys, "platform", "win32"):
            code, text = call_main(["--out", folder])
            self.assertEqual((code, text), (1, "ERR E11: probe needs Linux (/proc, taskset)\n"))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_runs_below_one_is_rejected(self):
        self.assertEqual(call_main(["--runs", "0"]), (1, "ERR E03: runs must be an integer >= 1, got 0\n"))


@unittest.skipUnless(can_probe(), "probe needs Linux with taskset, ps and pstree")
class ProcReadingTest(unittest.TestCase):
    def test_own_process_is_read_from_proc(self):
        utime, stime, nice = probe.read_stat(os.getpid())
        self.assertGreaterEqual(utime + stime, 0)
        self.assertEqual(nice, os.nice(0))
        self.assertIn("voluntary_ctxt_switches", probe.read_status(os.getpid()))

    def test_child_waits_for_go_then_exits(self):
        with tempfile.TemporaryDirectory() as folder:
            child = probe.start_child("io", 5, folder)
            self.assertIsNone(child.poll())
            self.assertEqual(probe.read_status(child.pid)["Cpus_allowed_list"], "0")
            child.communicate("go\n", timeout=60)
            self.assertEqual(child.returncode, 0)


@unittest.skipUnless(can_probe(), "probe needs Linux with taskset, ps and pstree")
class ProbeRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.code, cls.text = call_main(["--runs", "2", "--out", folder])
            cls.lines = (Path(folder) / "probe.csv").read_text().split("\n")
            cls.system = (Path(folder) / "system.txt").read_text()
            cls.left = sorted(path.name for path in Path(folder).iterdir())
        cls.rows = list(csv.DictReader(cls.lines))

    def test_header_and_six_children_per_run(self):
        self.assertEqual((self.code, self.lines[0]), (0, HEADER))
        want = [(run, kind, nice) for run in "12" for kind in ("cpu", "io") for nice in ("0", "5", "10")]
        self.assertEqual(sorted((r["run"], r["kind"], r["nice"]) for r in self.rows), sorted(want))

    def test_measurements_are_positive(self):
        for row in self.rows:
            self.assertGreater(float(row["wall_s"]), 0, row)
            if row["kind"] == "cpu":
                self.assertGreater(float(row["utime_s"]) + float(row["stime_s"]), 0, row)
            else:
                self.assertGreater(int(row["voluntary_ctxt"]), 0, row)

    def test_system_file_shows_pinned_children(self):
        for part in ("$ uname -r", "$ ps -eo pid,ni,pri,stat,comm", "$ pstree -p"):
            self.assertIn(part, self.system)
        pinned = [line for line in self.system.split("\n") if line.endswith("Cpus_allowed_list: 0")]
        self.assertEqual(len(pinned), 6)
        for row in self.rows[:6]:
            self.assertIn(f"{row['pid']}: Cpus_allowed_list: 0", self.system)

    def test_default_policy_and_pinning_read_back_from_proc(self):
        self.assertEqual({(row["policy"], row["cpus"]) for row in self.rows}, {("normal", "0")})

    def test_only_the_two_result_files_remain(self):
        self.assertEqual(self.left, ["probe.csv", "system.txt"])


if __name__ == "__main__":
    unittest.main()
