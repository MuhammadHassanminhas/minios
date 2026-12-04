import random
import tempfile
import unittest
from itertools import permutations
from pathlib import Path

from minios import banker
from minios.errors import MiniOSError
from minios.shell import Shell

CLEAR = "NO DEADLOCK: P0,P2,P1,P3,P4"
STUCK = "\n".join(
    ["DEADLOCKED: P1,P2,P3,P4"]
    + "P1 -> P2,P1 -> P3,P1 -> P4,P2 -> P3,P2 -> P4,P3 -> P1,P3 -> P2,P4 -> P2,P4 -> P3".split(",")
)


def text(available, allocation, requests):
    rows = [["available", *available], ["allocation"], *allocation, ["request"], *requests]
    return "\n".join(" ".join(map(str, row)) for row in rows) + "\n"


def run(available, allocation, requests):
    return banker.detect(banker.parse_detect(text(available, allocation, requests)))


def brute_deadlocked(available, allocation, requests):
    holders = [pid for pid, row in enumerate(allocation) if any(row)]
    best = set()
    for order in permutations(holders):
        free = list(available)
        done = set()
        for pid in order:
            if all(want <= have for want, have in zip(requests[pid], free)):
                free = [have + held for have, held in zip(free, allocation[pid])]
                done.add(pid)
        if len(done) > len(best):
            best = done
    return sorted(set(holders) - best)


class DetectTest(unittest.TestCase):
    def test_textbook_state_has_no_deadlock(self):
        self.assertEqual(Shell().execute("detect workloads/detect.txt"), CLEAR)

    def test_one_extra_request_deadlocks_four(self):
        self.assertEqual(Shell().execute("detect workloads/detect_deadlock.txt"), STUCK)

    def test_process_holding_nothing_is_never_deadlocked(self):
        result = run([0], [[0], [1], [1]], [[5], [1], [1]])
        self.assertEqual((result.deadlocked, result.order), ([1, 2], []))
        self.assertEqual(result.edges, [(1, 2), (2, 1)])

    def test_request_equal_to_free_is_satisfiable(self):
        result = run([1], [[1]], [[1]])
        self.assertEqual((result.deadlocked, result.order), ([], [0]))

    def test_agrees_with_trying_every_order(self):
        rng = random.Random(27)
        for _ in range(500):
            count, kinds = rng.randint(1, 5), rng.randint(1, 3)
            available = [rng.randint(0, 2) for _ in range(kinds)]
            allocation = [[rng.randint(0, 2) for _ in range(kinds)] for _ in range(count)]
            requests = [[rng.randint(0, 3) for _ in range(kinds)] for _ in range(count)]
            expected = brute_deadlocked(available, allocation, requests)
            self.assertEqual(run(available, allocation, requests).deadlocked, expected)

    def test_bad_files(self):
        cases = ["", "available 1\nallocation\n1\n", "available 1\nallocation\n1\nrequest\n",
                 "available 1\nallocation\n1\nrequest\n1\n1\n", "available 1\nallocation\n1\nrequest\nx\n",
                 "available 1 1\nallocation\n1 0\nrequest\n1\n"]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(MiniOSError) as caught:
                    banker.parse_detect(case)
                self.assertEqual(caught.exception.code, "E05")

    def test_shell_errors_and_banker_state_untouched(self):
        shell = Shell()
        self.assertEqual(shell.execute("detect"), "ERR E02: usage: detect <file>")
        self.assertEqual(shell.execute("detect nofile.txt"), "ERR E04: cannot open 'nofile.txt'")
        shell.execute("bankers workloads/bankers.txt")
        before = shell.banker
        shell.execute("detect workloads/detect.txt")
        self.assertIs(shell.banker, before)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "wrong.txt"
            path.write_text("hello\n", encoding="utf-8")
            self.assertTrue(shell.execute(f"detect {path}").startswith("ERR E05: "))
