import os
import sys
import tempfile
import unittest
from unittest import mock

from minios import errors, probe

HEADER = "run,pid,kind,nice,voluntary_ctxt,nonvoluntary_ctxt,utime_s,stime_s,wall_s"


def can_probe():
    try:
        probe.check_platform()
    except errors.MiniOSError:
        return False
    return True


class PlatformTest(unittest.TestCase):
    def test_non_linux_is_refused_with_e11(self):
        with mock.patch.object(sys, "platform", "win32"), self.assertRaises(errors.MiniOSError) as caught:
            probe.check_platform()
        self.assertEqual(caught.exception.code, "E11")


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


if __name__ == "__main__":
    unittest.main()
