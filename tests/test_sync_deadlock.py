import io
import re
import threading
import time
import unittest
from unittest import mock

from minios import sync_lab
from minios.errors import MiniOSError
from minios.shell import Shell

LINE = re.compile(r"\[(\d+) ms\] phil-(\d+) (PICKUP|WAIT|PUTDOWN) fork=(\d+)")


def run(count=5, seconds=1):
    lines = []
    result = sync_lab.philosophers_deadlock(count, seconds, lines.append)
    return result, lines


def live_philosophers():
    return [thread.name for thread in threading.enumerate() if thread.name.startswith("phil-")]


def expected_cycle(count):
    names = [f"P{number}" for number in range(count)] + ["P0"]
    return "DEADLOCK: " + " -> ".join(names)


class WaitForCycleTest(unittest.TestCase):
    def test_full_ring_starts_at_lowest_pid(self):
        holder = {0: 0, 1: 1, 2: 2}
        waiting = {0: 1, 1: 2, 2: 0}
        self.assertEqual(sync_lab.wait_for_cycle(holder, waiting), [0, 1, 2])

    def test_chain_without_cycle_is_empty(self):
        holder = {1: 1, 2: 2}
        waiting = {0: 1, 1: 2}
        self.assertEqual(sync_lab.wait_for_cycle(holder, waiting), [])

    def test_free_fork_breaks_the_cycle(self):
        holder = {0: 0, 1: 1}
        waiting = {0: 1, 1: 2, 2: 0}
        self.assertEqual(sync_lab.wait_for_cycle(holder, waiting), [])

    def test_cycle_that_does_not_contain_pid_zero(self):
        holder = {2: 2, 3: 3, 4: 4}
        waiting = {0: 2, 2: 3, 3: 4, 4: 2}
        self.assertEqual(sync_lab.wait_for_cycle(holder, waiting), [2, 3, 4])

    def test_cycle_in_non_consecutive_order(self):
        holder = {0: 0, 1: 1, 3: 3}
        waiting = {0: 3, 3: 1, 1: 0}
        self.assertEqual(sync_lab.wait_for_cycle(holder, waiting), [0, 3, 1])

    def test_nobody_waiting_is_empty(self):
        self.assertEqual(sync_lab.wait_for_cycle({0: 0}, {}), [])


class DeadlockRunTest(unittest.TestCase):
    def test_twenty_runs_all_find_the_five_cycle_and_leave_no_thread(self):
        before = threading.active_count()
        for _ in range(20):
            result, _ = run()
            self.assertEqual(sync_lab.format_deadlock(result), expected_cycle(5))
            self.assertEqual(threading.active_count(), before)
            self.assertEqual(live_philosophers(), [])

    def test_cycle_length_follows_n(self):
        for count in (2, 3, 7):
            result, _ = run(count)
            self.assertEqual(sync_lab.format_deadlock(result), expected_cycle(count))

    def test_log_shows_hold_and_wait_for_every_philosopher(self):
        _, lines = run()
        events = [LINE.fullmatch(line).groups()[1:] for line in lines]
        for number in range(5):
            self.assertIn((str(number), "PICKUP", str(number)), events)
            self.assertIn((str(number), "WAIT", str((number + 1) % 5)), events)
        self.assertNotIn("EAT", " ".join(lines))

    def test_every_pickup_happens_before_any_wait(self):
        _, lines = run()
        kinds = [LINE.fullmatch(line).group(3) for line in lines]
        pickups = [index for index, kind in enumerate(kinds) if kind == "PICKUP"]
        waits = [index for index, kind in enumerate(kinds) if kind == "WAIT"]
        self.assertEqual(len(pickups), 5)
        self.assertEqual(len(waits), 5)
        self.assertLess(max(pickups), min(waits))

    def test_watchdog_waits_the_given_seconds(self):
        start = time.monotonic()
        run(seconds=2)
        self.assertGreaterEqual(time.monotonic() - start, 2)

    def test_no_cycle_at_the_deadline_is_e12(self):
        with mock.patch.object(sync_lab, "wait_for_cycle", return_value=[]):
            with self.assertRaises(MiniOSError) as caught:
                run()
        self.assertEqual(caught.exception.code, "E12")
        self.assertEqual(caught.exception.message, "philosophers did not deadlock within 1 s")


class DeadlockShellTest(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()

    def run_shell(self, line):
        logged = []
        self.shell.emit = logged.append
        return self.shell.execute(line), logged

    def test_flag_in_any_position_gives_the_cycle_as_a_normal_result(self):
        for line, count in (
            ("sync philosophers --deadlock", 5),
            ("sync philosophers 3 1 --deadlock", 3),
            ("sync philosophers --deadlock 2", 2),
            ("sync philosophers 4 --deadlock 1", 4),
        ):
            text, logged = self.run_shell(line)
            self.assertEqual(text, expected_cycle(count))
            self.assertEqual(len(logged), 2 * count)
            self.assertEqual(live_philosophers(), [])

    def test_script_mode_prints_log_then_the_cycle_and_continues(self):
        out = io.StringIO()
        self.shell.run_lines(["sync philosophers 3 1 --deadlock", "ps"], out)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "minios> sync philosophers 3 1 --deadlock")
        self.assertTrue(all(LINE.fullmatch(line) for line in lines[1:7]))
        self.assertEqual(lines[7:], [expected_cycle(3), "minios> ps", "PID  NAME  STATE       ARR  BURST REM  PRIO FIRST FINISH"])

    def test_flag_errors(self):
        cases = {
            "sync race --deadlock": "ERR E03: unknown flag '--deadlock'",
            "sync bounded-buffer 4 --deadlock": "ERR E03: unknown flag '--deadlock'",
            "sync philosophers --x": "ERR E03: unknown flag '--x'",
            "sync philosophers --deadlock --deadlock": "ERR E03: unknown flag '--deadlock'",
            "sync readers --deadlock": "ERR E09: unknown problem 'readers' (race bounded-buffer philosophers readers-writers)",
            "sync philosophers 1 --deadlock": "ERR E03: threads must be an integer from 2 to 64, got '1'",
            "sync philosophers 5 0 --deadlock": "ERR E03: seconds must be an integer from 1 to 60, got '0'",
            "sync philosophers 5 3 9 --deadlock": "ERR E02: usage: sync <problem> [threads] [seconds]",
            "sync --deadlock": "ERR E09: unknown problem '--deadlock' (race bounded-buffer philosophers readers-writers)",
        }
        for line, expected in cases.items():
            self.assertEqual(self.shell.execute(line), expected, line)
        self.assertEqual(live_philosophers(), [])


if __name__ == "__main__":
    unittest.main()
