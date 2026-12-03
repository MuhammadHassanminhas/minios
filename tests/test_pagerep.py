import random
import unittest

from minios.errors import MiniOSError
from minios.memory import fifo_faults, format_pagerep, lru_faults, opt_faults, opt_victim, pagerep
from minios.shell import Shell

TEXTBOOK = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
BELADY = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]


def reference_fifo(frames, refs):
    loaded_at = {}
    faults = 0
    for time, page in enumerate(refs):
        if page not in loaded_at:
            faults += 1
            if len(loaded_at) == frames:
                del loaded_at[min(loaded_at, key=loaded_at.get)]
            loaded_at[page] = time
    return faults


def reference_lru(frames, refs):
    used_at = {}
    faults = 0
    for time, page in enumerate(refs):
        if page not in used_at:
            faults += 1
            if len(used_at) == frames:
                del used_at[min(used_at, key=used_at.get)]
        used_at[page] = time
    return faults


def reference_opt(frames, refs):
    memory = set()
    faults = 0
    for time, page in enumerate(refs):
        if page in memory:
            continue
        faults += 1
        if len(memory) == frames:
            later = refs[time + 1 :]
            never = sorted(p for p in memory if p not in later)
            victim = never[0] if never else max(memory, key=later.index)
            memory.discard(victim)
        memory.add(page)
    return faults


class TextbookOracleTests(unittest.TestCase):
    def test_three_frames(self):
        self.assertEqual(format_pagerep(pagerep("all", 3, TEXTBOOK)), "FIFO faults=15\nLRU faults=12\nOPT faults=9")

    def test_four_frames(self):
        self.assertEqual(format_pagerep(pagerep("all", 4, TEXTBOOK)), "FIFO faults=10\nLRU faults=8\nOPT faults=8")

    def test_belady_anomaly_fifo(self):
        self.assertEqual(fifo_faults(3, BELADY), 9)
        self.assertEqual(fifo_faults(4, BELADY), 10)

    def test_lru_and_opt_have_no_belady_anomaly_here(self):
        self.assertGreaterEqual(lru_faults(3, BELADY), lru_faults(4, BELADY))
        self.assertGreaterEqual(opt_faults(3, BELADY), opt_faults(4, BELADY))


class HandComputedEdgeTests(unittest.TestCase):
    def test_single_reference_is_one_fault(self):
        for count in (fifo_faults, lru_faults, opt_faults):
            self.assertEqual(count(1, [5]), 1)

    def test_one_frame_faults_on_every_change(self):
        refs = [1, 1, 2, 2, 1, 3, 3]
        for count in (fifo_faults, lru_faults, opt_faults):
            self.assertEqual(count(1, refs), 4)

    def test_enough_frames_only_cold_misses(self):
        refs = [3, 1, 3, 2, 1, 2, 3]
        for count in (fifo_faults, lru_faults, opt_faults):
            self.assertEqual(count(5, refs), 3)

    def test_fifo_hit_does_not_refresh(self):
        self.assertEqual(fifo_faults(2, [1, 2, 1, 3, 1]), 4)
        self.assertEqual(lru_faults(2, [1, 2, 1, 3, 1]), 3)

    def test_opt_tie_evicts_lowest_page(self):
        self.assertEqual(opt_victim([5, 3], [9]), 3)
        self.assertEqual(opt_victim([3, 5], [9]), 3)
        self.assertEqual(opt_victim([8, 2, 6], [6, 1]), 2)

    def test_opt_evicts_farthest_next_use(self):
        self.assertEqual(opt_faults(2, [5, 3, 9, 5]), 3)
        self.assertEqual(opt_victim([1, 2, 3], [3, 1, 2]), 2)

    def test_single_algorithm_is_one_line(self):
        self.assertEqual(format_pagerep(pagerep("lru", 3, TEXTBOOK)), "LRU faults=12")


class IndependentRecomputationTests(unittest.TestCase):
    def test_random_strings_agree_with_reference(self):
        rng = random.Random(24)
        for _ in range(300):
            refs = [rng.randint(0, 7) for _ in range(rng.randint(1, 30))]
            frames = rng.randint(1, 6)
            self.assertEqual(fifo_faults(frames, refs), reference_fifo(frames, refs), (frames, refs))
            self.assertEqual(lru_faults(frames, refs), reference_lru(frames, refs), (frames, refs))
            self.assertEqual(opt_faults(frames, refs), reference_opt(frames, refs), (frames, refs))

    def test_opt_is_never_worse(self):
        rng = random.Random(7)
        for _ in range(200):
            refs = [rng.randint(0, 9) for _ in range(25)]
            frames = rng.randint(1, 5)
            best = opt_faults(frames, refs)
            self.assertLessEqual(best, fifo_faults(frames, refs))
            self.assertLessEqual(best, lru_faults(frames, refs))


class CoreErrorTests(unittest.TestCase):
    def check(self, code, *args):
        with self.assertRaises(MiniOSError) as caught:
            pagerep(*args)
        self.assertEqual(caught.exception.code, code)

    def test_bad_inputs(self):
        self.check("E09", "lifo", 3, [1])
        self.check("E03", "fifo", 0, [1])
        self.check("E03", "fifo", 3, [])
        self.check("E03", "fifo", 3, [1, -2])


class ShellPagerepTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()

    def run_line(self, line):
        return self.shell.execute(line)

    def test_all_through_shell(self):
        line = "pagerep all 3 " + " ".join(map(str, TEXTBOOK))
        self.assertEqual(self.run_line(line), "FIFO faults=15\nLRU faults=12\nOPT faults=9")

    def test_belady_through_shell(self):
        refs = " ".join(map(str, BELADY))
        self.assertEqual(self.run_line(f"pagerep fifo 3 {refs}"), "FIFO faults=9")
        self.assertEqual(self.run_line(f"pagerep fifo 4 {refs}"), "FIFO faults=10")

    def test_planted_faults(self):
        cases = {
            "pagerep": "ERR E02: usage: pagerep <fifo|lru|opt|all> <frames> <ref...>",
            "pagerep fifo 3": "ERR E02: usage: pagerep <fifo|lru|opt|all> <frames> <ref...>",
            "pagerep lifo 3 1 2": "ERR E09: unknown algorithm 'lifo' (fifo lru opt all)",
            "pagerep FIFO 3 1": "ERR E09: unknown algorithm 'FIFO' (fifo lru opt all)",
            "pagerep fifo 0 1": "ERR E03: frames must be an integer >= 1, got '0'",
            "pagerep fifo x 1": "ERR E03: frames must be an integer >= 1, got 'x'",
            "pagerep lru 3 1 -1": "ERR E03: page must be an integer >= 0, got '-1'",
            "pagerep opt 3 1 2.5": "ERR E03: page must be an integer >= 0, got '2.5'",
        }
        for line, expected in cases.items():
            self.assertEqual(self.run_line(line), expected, line)

    def test_state_is_not_needed_or_changed(self):
        self.assertEqual(self.run_line("pagerep opt 3 1 2 3"), "OPT faults=3")
        self.assertEqual(self.run_line("mem"), "ERR E06: memory not initialised (use mem init <size>)")


if __name__ == "__main__":
    unittest.main()
