import io
import re
import unittest
from unittest import mock

from minios import sync_lab
from minios.shell import Shell

LINE = re.compile(r"\[(\d+) ms\] (reader|writer)-(\d+) (WAIT|READ|WRITE|DONE) (\S+)")


def check_rw_log(lines):
    readers, writers, waiting = set(), set(), set()
    reads = writes = most = 0
    for line in lines:
        match = LINE.fullmatch(line)
        if match is None:
            raise AssertionError(f"bad log line: {line}")
        _, role, number, kind, detail = match.groups()
        who = f"{role}-{number}"
        if kind == "WAIT":
            if (role, detail) not in (("reader", "read"), ("writer", "write")):
                raise AssertionError(line)
            if role == "writer":
                waiting.add(who)
        elif kind == "READ":
            if writers or waiting:
                raise AssertionError(f"reader entered while writers={writers} waiting={waiting}: {line}")
            readers.add(who)
            most = max(most, len(readers))
            if detail != f"readers={len(readers)}":
                raise AssertionError(line)
        elif kind == "WRITE":
            if readers or writers:
                raise AssertionError(f"writer overlaps readers={readers} writers={writers}: {line}")
            waiting.discard(who)
            writers.add(who)
            writes_so_far = writes + 1
            if detail != f"value={writes_so_far}":
                raise AssertionError(line)
        elif detail == "read":
            readers.remove(who)
            reads += 1
        else:
            writers.remove(who)
            writes += 1
    if readers or writers or waiting:
        raise AssertionError(f"left active: {readers} {writers} {waiting}")
    return reads, writes, most


def run(threads=6, seconds=3):
    lines = []
    result = sync_lab.readers_writers(threads, seconds, lines.append)
    return result, lines


class ReadersWritersTest(unittest.TestCase):
    def test_twenty_runs_pass_the_log_checker_and_match_the_summary(self):
        for _ in range(20):
            result, lines = run()
            reads, writes, most = check_rw_log(lines)
            self.assertEqual((reads, writes), (12, 6))
            self.assertEqual((result.reads, result.writes, result.max_readers), (reads, writes, most))
            self.assertTrue(1 <= most <= 4)

    def test_thread_split(self):
        for threads, writers, readers in ((2, 1, 1), (3, 1, 2), (6, 2, 4), (7, 2, 5), (9, 3, 6), (64, 21, 43)):
            result, lines = run(threads, 10)
            check_rw_log(lines)
            self.assertEqual((result.reads, result.writes), (3 * readers, 3 * writers), threads)
            names = {LINE.fullmatch(line).group(2) + LINE.fullmatch(line).group(3) for line in lines}
            self.assertEqual(names, {f"writer{n}" for n in range(1, writers + 1)} | {f"reader{n}" for n in range(1, readers + 1)})

    def test_format(self):
        self.assertEqual(sync_lab.format_rw(sync_lab.RWResult(12, 6, 4, [])), "RW: reads=12 writes=6 max_readers=4")


class CheckerSelfTest(unittest.TestCase):
    def test_reader_entering_while_writer_waits_is_caught(self):
        lines = [
            "[0 ms] reader-1 READ readers=1",
            "[1 ms] writer-1 WAIT write",
            "[2 ms] reader-2 READ readers=2",
        ]
        with self.assertRaises(AssertionError):
            check_rw_log(lines)

    def test_writer_overlapping_a_reader_is_caught(self):
        with self.assertRaises(AssertionError):
            check_rw_log(["[0 ms] reader-1 READ readers=1", "[1 ms] writer-1 WRITE value=1"])

    def test_two_writers_overlapping_is_caught(self):
        with self.assertRaises(AssertionError):
            check_rw_log(["[0 ms] writer-1 WRITE value=1", "[1 ms] writer-2 WRITE value=2"])

    def test_clean_writer_priority_log_passes(self):
        lines = [
            "[0 ms] reader-1 READ readers=1",
            "[1 ms] writer-1 WAIT write",
            "[2 ms] reader-2 WAIT read",
            "[3 ms] reader-1 DONE read",
            "[4 ms] writer-1 WRITE value=1",
            "[5 ms] writer-1 DONE write",
            "[6 ms] reader-2 READ readers=1",
            "[7 ms] reader-2 DONE read",
        ]
        self.assertEqual(check_rw_log(lines), (2, 1, 1))


class ReadersWritersShellTest(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()

    def test_defaults_are_six_threads_and_the_log_passes_the_checker(self):
        logged = []
        self.shell.emit = logged.append
        text = self.shell.execute("sync readers-writers")
        reads, writes, most = check_rw_log(logged)
        self.assertEqual((reads, writes), (12, 6))
        self.assertEqual(text, f"RW: reads=12 writes=6 max_readers={most}")

    def test_script_mode_echo_log_summary_then_next_command(self):
        out = io.StringIO()
        self.shell.run_lines(["sync readers-writers 2 1", "ps"], out)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "minios> sync readers-writers 2 1")
        self.assertEqual(check_rw_log(lines[1:-3]), (3, 3, 1))
        self.assertEqual(lines[-3:], ["RW: reads=3 writes=3 max_readers=1", "minios> ps", "PID  NAME  STATE       ARR  BURST REM  PRIO FIRST FINISH"])

    def test_argument_errors(self):
        cases = {
            "sync readers-writers 1": "ERR E03: threads must be an integer from 2 to 64, got '1'",
            "sync readers-writers 65": "ERR E03: threads must be an integer from 2 to 64, got '65'",
            "sync readers-writers x": "ERR E03: threads must be an integer from 2 to 64, got 'x'",
            "sync readers-writers 6 0": "ERR E03: seconds must be an integer from 1 to 60, got '0'",
            "sync readers-writers 6 3 1": "ERR E02: usage: sync <problem> [threads] [seconds]",
            "sync readers-writers --deadlock": "ERR E03: unknown flag '--deadlock'",
            "sync readers": "ERR E09: unknown problem 'readers' (race bounded-buffer philosophers readers-writers)",
        }
        for line, expected in cases.items():
            self.assertEqual(self.shell.execute(line), expected, line)

    def test_timeout_is_e12(self):
        def never_finish(lock, who):
            lock.turn.acquire()

        with mock.patch.object(sync_lab.ReadWriteLock, "start_read", never_finish):
            self.assertEqual(
                self.shell.execute("sync readers-writers 2 1"), "ERR E12: readers-writers did not finish within 1 s"
            )

if __name__ == "__main__":
    unittest.main()
