import re
import time
import unittest
from collections import Counter
from unittest import mock

from minios import sync_lab
from minios.errors import MiniOSError
from minios.shell import Shell

LINE = re.compile(r"\[(\d+) ms\] (\S+) ([A-Z]+) (.*)")


def parse(lines):
    events = []
    for line in lines:
        match = LINE.fullmatch(line)
        if match is None:
            raise AssertionError(f"bad log line {line!r}")
        events.append((int(match[1]), match[2], match[3], match[4]))
    return events


def check_buffer_log(lines, size):
    count, produced, consumed, last_ms = 0, [], [], 0
    for t_ms, thread, kind, detail in parse(lines):
        assert t_ms >= last_ms, f"time went back at {detail}"
        last_ms = t_ms
        if kind == "WAIT":
            continue
        match = re.fullmatch(r"item=(\S+) count=(-?\d+)", detail)
        assert match is not None, f"bad detail {detail!r}"
        item, shown = match.groups()
        if kind == "PRODUCE":
            assert thread.startswith("producer-"), thread
            count += 1
            produced.append(item)
        else:
            assert kind == "CONSUME" and thread.startswith("consumer-"), (kind, thread)
            assert item in produced and item not in consumed, f"{item} consumed wrongly"
            count -= 1
            consumed.append(item)
        assert int(shown) == count and 0 <= count <= size, f"count {shown} vs {count}"
    assert sorted(produced) == sorted(consumed) and len(set(produced)) == len(produced)
    return len(produced)


def check_philosopher_log(lines, count, meals):
    holder, eating, eaten = {}, set(), Counter()
    for _, thread, kind, detail in parse(lines):
        number = int(thread.split("-")[1])
        forks = {number, (number + 1) % count}
        if kind == "PICKUP":
            fork = int(detail.split("=")[1])
            assert fork in forks and fork not in holder, f"{thread} took fork {fork}"
            holder[fork] = number
        elif kind == "EAT":
            assert all(holder.get(fork) == number for fork in forks), f"{thread} ate without forks"
            for other in eating:
                assert not forks & {other, (other + 1) % count}, f"neighbours {number} {other}"
            eating.add(number)
            eaten[number] += 1
        else:
            fork = int(detail.split("=")[1])
            assert holder.pop(fork) == number
            eating.discard(number)
    assert sorted(eaten) == list(range(count)) and set(eaten.values()) == {meals}, eaten
    assert not holder


class RaceTest(unittest.TestCase):
    def test_lock_is_exact_and_no_lock_loses_updates_ten_times(self):
        lost = []
        for _ in range(10):
            result = sync_lab.race()
            self.assertEqual(result.with_lock_total, 2000000)
            self.assertEqual(result.expected, 2000000)
            lost.append(result.expected - result.no_lock_total)
        self.assertTrue(all(value > 0 for value in lost), lost)

    def test_format_race_matches_spec(self):
        text = sync_lab.format_race(sync_lab.RaceResult(1500000, 2000000, 2000000))
        self.assertEqual(
            text,
            "NO_LOCK: total=1500000 expected=2000000 lost=500000\n"
            "WITH_LOCK: total=2000000 expected=2000000 lost=0",
        )

    def test_stuck_race_is_e12(self):
        with mock.patch.object(sync_lab, "yield_point", lambda: time.sleep(0.002)):
            with self.assertRaises(MiniOSError) as caught:
                sync_lab.race(increments=1000, seconds=1)
        self.assertEqual(caught.exception.code, "E12")
        self.assertEqual(caught.exception.message, "race did not finish within 1 s")


class BoundedBufferTest(unittest.TestCase):
    def test_log_checker_passes_twenty_runs(self):
        for run in range(20):
            threads = 2 + run % 7
            lines = []
            result = sync_lab.bounded_buffer(threads, 3, lines.append)
            producers = (threads + 1) // 2
            self.assertEqual(check_buffer_log(lines, 5), producers * 5)
            self.assertEqual((result.produced, result.consumed), (producers * 5, producers * 5))
            self.assertLessEqual(result.max_count, 5)

    def test_checker_rejects_planted_bad_logs(self):
        good = ["[0 ms] producer-1 PRODUCE item=P1-1 count=1", "[1 ms] consumer-1 CONSUME item=P1-1 count=0"]
        bad = [
            good + ["[2 ms] consumer-1 CONSUME item=P1-1 count=-1"],
            ["[0 ms] consumer-1 CONSUME item=P1-1 count=0"],
            [f"[0 ms] producer-1 PRODUCE item=P1-{i} count={i}" for i in range(1, 7)],
            good[:1],
            ["[0 ms] producer-1 PRODUCE item=P1-1 count=2"],
        ]
        self.assertEqual(check_buffer_log(good, 5), 1)
        for lines in bad:
            with self.assertRaises(AssertionError):
                check_buffer_log(lines, 5)

    def test_consumer_waiting_for_too_many_items_is_e12(self):
        with mock.patch.object(sync_lab, "shares", lambda total, parts: [total + 1] + [0] * (parts - 1)):
            with self.assertRaises(MiniOSError) as caught:
                sync_lab.bounded_buffer(2, 1, None)
        self.assertEqual(caught.exception.code, "E12")
        self.assertEqual(caught.exception.message, "bounded-buffer did not finish within 1 s")

    def test_shares_split_items_fairly(self):
        self.assertEqual(sync_lab.shares(10, 3), [4, 3, 3])
        self.assertEqual(sync_lab.shares(5, 1), [5])


class PhilosophersTest(unittest.TestCase):
    def test_log_checker_passes_twenty_runs(self):
        for run in range(20):
            count = 2 + run % 6
            lines = []
            result = sync_lab.philosophers(count, 3, lines.append)
            check_philosopher_log(lines, count, 3)
            self.assertEqual(result.meals, [3] * count)

    def test_last_philosopher_picks_fork_zero_first(self):
        lines = []
        sync_lab.philosophers(5, 3, lines.append)
        first = next(line for line in lines if "phil-4 PICKUP" in line)
        self.assertTrue(first.endswith("fork=0"), first)

    def test_checker_rejects_planted_bad_logs(self):
        bad = [
            ["[0 ms] phil-0 EAT meal=1"],
            ["[0 ms] phil-0 PICKUP fork=0", "[0 ms] phil-2 PICKUP fork=0"],
            ["[0 ms] phil-0 PICKUP fork=2"],
        ]
        for lines in bad:
            with self.assertRaises(AssertionError):
                check_philosopher_log(lines, 3, 1)

    def test_slow_meals_are_e12(self):
        with mock.patch.object(sync_lab, "EAT_SECONDS", 0.5):
            with self.assertRaises(MiniOSError) as caught:
                sync_lab.philosophers(5, 1, None)
        self.assertEqual(caught.exception.message, "philosophers did not finish within 1 s")

    def test_format_philosophers(self):
        text = sync_lab.format_philosophers(sync_lab.PhilosophersResult([3, 3, 0], []))
        self.assertEqual(text, "MEALS: P0=3 P1=3 P2=0\nALL_ATE: 2 of 3")


class SyncShellTest(unittest.TestCase):
    def test_argument_errors(self):
        cases = {
            "sync": "ERR E02: usage: sync <problem> [threads] [seconds]",
            "sync philosophers 5 3 1": "ERR E02: usage: sync <problem> [threads] [seconds]",
            "sync lifo": "ERR E09: unknown problem 'lifo' (race bounded-buffer philosophers readers-writers)",
            "sync race 2": "ERR E02: usage: sync race",
            "sync bounded-buffer 1": "ERR E03: threads must be an integer from 2 to 64, got '1'",
            "sync bounded-buffer 65": "ERR E03: threads must be an integer from 2 to 64, got '65'",
            "sync philosophers x": "ERR E03: threads must be an integer from 2 to 64, got 'x'",
            "sync philosophers ٣": "ERR E03: threads must be an integer from 2 to 64, got '٣'",
            "sync philosophers 5 0": "ERR E03: seconds must be an integer from 1 to 60, got '0'",
            "sync philosophers 5 61": "ERR E03: seconds must be an integer from 1 to 60, got '61'",
        }
        for line, expected in cases.items():
            self.assertEqual(Shell().execute(line), expected, line)

    def test_race_through_shell(self):
        lines = Shell().execute("sync race").split("\n")
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r"NO_LOCK: total=\d+ expected=2000000 lost=[1-9]\d*")
        self.assertEqual(lines[1], "WITH_LOCK: total=2000000 expected=2000000 lost=0")

    def test_without_live_output_the_log_comes_back_with_the_summary(self):
        lines = Shell().execute("sync bounded-buffer").split("\n")
        self.assertEqual(check_buffer_log(lines[:-1], 5), 10)
        self.assertRegex(lines[-1], r"BUFFER: produced=10 consumed=10 max_count=[1-5] size=5")

    def test_live_output_goes_to_emit_before_the_summary(self):
        shell, live = Shell(), []
        shell.emit = live.append
        text = shell.execute("sync philosophers")
        self.assertEqual(text, "MEALS: P0=3 P1=3 P2=3 P3=3 P4=3\nALL_ATE: 5 of 5")
        check_philosopher_log(live, 5, 3)


if __name__ == "__main__":
    unittest.main()
