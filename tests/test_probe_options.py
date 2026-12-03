import contextlib
import csv
import io
import os
import resource
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from minios import errors, probe
from minios.shell import Shell
from tests.test_probe import can_probe

USAGE = "ERR E02: usage: probe [--policy normal|batch|rr] [--cores 1|all]"


def rt_refused():
    return os.geteuid() != 0 and resource.getrlimit(resource.RLIMIT_RTPRIO)[0] == 0


class OptionTests(unittest.TestCase):
    def test_bad_values(self):
        for policy, cores, code in (("fifo", "1", "E09"), ("normal", "2", "E03"), ("RR", "1", "E09"), ("batch", "ALL", "E03")):
            with self.assertRaises(errors.MiniOSError) as caught:
                probe.check_options(policy, cores)
            self.assertEqual(caught.exception.code, code, (policy, cores))

    def test_cli_rejects_bad_values_before_running(self):
        for argv, text in (
            (["--policy", "fifo"], "ERR E09: unknown policy 'fifo' (normal batch rr)\n"),
            (["--cores", "8"], "ERR E03: cores must be 1 or all, got '8'\n"),
        ):
            with tempfile.TemporaryDirectory() as folder, mock.patch("minios.probe.run_once") as run_once:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = probe.main(argv + ["--out", folder])
                self.assertEqual((code, out.getvalue()), (1, text))
                self.assertEqual(list(Path(folder).iterdir()), [])
            run_once.assert_not_called()

    def test_child_command(self):
        pinned = probe.child_command("cpu", 5, "batch", "1")
        self.assertEqual(pinned[:5], ["taskset", "-c", "0", "nice", "-n"])
        self.assertEqual(pinned[-4:], ["--child", "cpu", "--policy", "batch"])
        self.assertEqual(probe.child_command("io", 0, "normal", "all")[:3], ["nice", "-n", "0"])

    def test_shell_errors_run_nothing(self):
        cases = {
            "probe --policy": USAGE,
            "probe --policy rr --policy rr": USAGE,
            "probe --policy rr --cores 1 --policy rr": USAGE,
            "probe 3": USAGE,
            "probe --speed 1": "ERR E03: unknown flag '--speed' (--policy --cores)",
            "probe --policy fifo": "ERR E09: unknown policy 'fifo' (normal batch rr)",
            "probe --cores 2": "ERR E03: cores must be 1 or all, got '2'",
        }
        with mock.patch("minios.probe.run_probe") as run_probe:
            for line, expected in cases.items():
                self.assertEqual(Shell().execute(line), expected, line)
        run_probe.assert_not_called()

    def test_shell_passes_options(self):
        with mock.patch("minios.probe.run_probe", return_value=[]) as run_probe:
            Shell().execute("probe --cores all --policy batch")
        run_probe.assert_called_once_with(5, probe.DEFAULT_OUT, "batch", "all")

    def test_non_linux_with_options_is_e11(self):
        with mock.patch.object(sys, "platform", "win32"):
            self.assertEqual(Shell().execute("probe --policy batch"), "ERR E11: probe needs Linux (/proc, taskset)")


@unittest.skipUnless(can_probe(), "probe needs Linux with taskset, ps and pstree")
class RealKernelTests(unittest.TestCase):
    def start(self, folder, policy, cores):
        child = probe.start_child("io", 0, folder, policy, cores)
        self.addCleanup(child.stdout.close)
        self.addCleanup(child.stdin.close)
        return child

    def test_own_policy_is_normal(self):
        self.assertEqual(probe.read_policy(os.getpid()), "normal")

    def test_batch_child_is_batch_in_proc(self):
        with tempfile.TemporaryDirectory() as folder:
            child = self.start(folder, "batch", "1")
            self.assertEqual((probe.read_policy(child.pid), probe.read_status(child.pid)["Cpus_allowed_list"]), ("batch", "0"))
            child.communicate("go\n", timeout=60)
        self.assertEqual(child.returncode, 0)

    def test_all_cores_child_is_not_pinned(self):
        with tempfile.TemporaryDirectory() as folder:
            child = self.start(folder, "normal", "all")
            allowed = probe.read_status(child.pid)["Cpus_allowed_list"]
            child.communicate("go\n", timeout=60)
        self.assertEqual(allowed, probe.read_status(os.getpid())["Cpus_allowed_list"])
        if os.cpu_count() > 1:
            self.assertNotEqual(allowed, "0")

    @unittest.skipUnless(rt_refused(), "this user may set SCHED_RR")
    def test_rr_without_permission_is_e11_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = probe.main(["--runs", "1", "--policy", "rr", "--out", folder])
            left = list(Path(folder).iterdir())
        self.assertEqual(code, 1)
        self.assertEqual(out.getvalue(), "ERR E11: probe --policy rr needs permission (sched_setscheduler: Operation not permitted)\n")
        self.assertEqual(left, [])

    def test_one_run_batch_on_all_cores(self):
        with tempfile.TemporaryDirectory() as folder:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(probe.main(["--runs", "1", "--policy", "batch", "--cores", "all", "--out", folder]), 0)
            rows = list(csv.DictReader((Path(folder) / "probe.csv").open()))
        self.assertEqual(len(rows), 6)
        self.assertEqual({row["policy"] for row in rows}, {"batch"})
        self.assertEqual({row["cpus"] for row in rows}, {probe.read_status(os.getpid())["Cpus_allowed_list"]})


if __name__ == "__main__":
    unittest.main()
