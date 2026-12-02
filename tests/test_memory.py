import random
import unittest

from minios.errors import MiniOSError
from minios.memory import ContiguousMemory, Region, format_mem, require_memory


class MallocBasicTests(unittest.TestCase):
    def test_new_memory_is_one_hole_covering_everything(self):
        memory = ContiguousMemory(1000)
        self.assertEqual(memory.regions, [Region(0, 1000, None)])

    def test_three_allocations_are_laid_out_back_to_back(self):
        memory = ContiguousMemory(1000)
        self.assertEqual(memory.malloc(1, 100, "first"), Region(0, 100, 1))
        self.assertEqual(memory.malloc(2, 200, "first"), Region(100, 300, 2))
        self.assertEqual(memory.malloc(3, 100, "first"), Region(300, 400, 3))
        self.assertEqual(memory.regions[-1], Region(400, 1000, None))

    def test_exact_fit_leaves_no_hole(self):
        memory = ContiguousMemory(100)
        memory.malloc(1, 100, "best")
        self.assertEqual(memory.regions, [Region(0, 100, 1)])
        self.assertEqual(memory.holes(), [])

    def test_best_and_worst_in_a_single_hole_start_at_its_beginning(self):
        for fit in ("best", "worst"):
            memory = ContiguousMemory(500)
            self.assertEqual(memory.malloc(7, 50, fit), Region(0, 50, 7))


class MallocErrorTests(unittest.TestCase):
    def assert_error(self, code, message, call, *args):
        with self.assertRaises(MiniOSError) as caught:
            call(*args)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(caught.exception.message, message)

    def test_too_big_names_the_request_and_the_largest_hole(self):
        memory = ContiguousMemory(1000)
        memory.malloc(1, 700, "first")
        self.assert_error("E10", "no hole of 400 KB (largest 300 KB)", memory.malloc, 2, 400, "first")

    def test_full_memory_reports_largest_hole_zero(self):
        memory = ContiguousMemory(10)
        memory.malloc(1, 10, "first")
        self.assert_error("E10", "no hole of 1 KB (largest 0 KB)", memory.malloc, 2, 1, "first")

    def test_second_block_for_same_pid_is_refused(self):
        memory = ContiguousMemory(1000)
        memory.malloc(1, 100, "first")
        self.assert_error("E10", "pid 1 already has a block", memory.malloc, 1, 50, "first")

    def test_unknown_fit_is_e09(self):
        memory = ContiguousMemory(1000)
        self.assert_error("E09", "unknown fit 'next' (first best worst)", memory.malloc, 1, 10, "next")

    def test_zero_negative_and_text_sizes_are_e03(self):
        memory = ContiguousMemory(1000)
        self.assert_error("E03", "size must be an integer >= 1, got 0", memory.malloc, 1, 0, "first")
        self.assert_error("E03", "size must be an integer >= 1, got -5", memory.malloc, 1, -5, "first")
        self.assert_error("E03", "size must be an integer >= 1, got 'x'", memory.malloc, 1, "x", "first")

    def test_negative_pid_is_e03(self):
        memory = ContiguousMemory(1000)
        self.assert_error("E03", "pid must be an integer >= 0, got -1", memory.malloc, -1, 10, "first")

    def test_bad_memory_size_is_e03(self):
        self.assert_error("E03", "memory size must be an integer >= 1, got 0", ContiguousMemory, 0)
        self.assert_error("E03", "memory size must be an integer >= 1, got True", ContiguousMemory, True)

    def test_failed_malloc_changes_nothing(self):
        memory = ContiguousMemory(1000)
        memory.malloc(1, 600, "first")
        before = list(memory.regions)
        with self.assertRaises(MiniOSError):
            memory.malloc(2, 500, "first")
        self.assertEqual(memory.regions, before)


def three_hole_memory():
    memory = ContiguousMemory(1000)
    for pid, size in ((1, 200), (4, 50), (2, 130), (5, 50), (3, 300), (6, 270)):
        memory.malloc(pid, size, "first")
    for pid in (1, 2, 3):
        memory.free(pid)
    return memory


class FitPolicyTests(unittest.TestCase):
    def test_setup_has_holes_200_130_300_by_hand(self):
        memory = three_hole_memory()
        self.assertEqual(
            [(h.start, h.end) for h in memory.holes()], [(0, 200), (250, 380), (430, 730)]
        )

    def test_first_fit_takes_the_lowest_address_hole(self):
        self.assertEqual(three_hole_memory().malloc(7, 120, "first"), Region(0, 120, 7))

    def test_best_fit_takes_the_smallest_hole_that_fits(self):
        self.assertEqual(three_hole_memory().malloc(7, 120, "best"), Region(250, 370, 7))

    def test_worst_fit_takes_the_largest_hole(self):
        self.assertEqual(three_hole_memory().malloc(7, 120, "worst"), Region(430, 550, 7))

    def test_best_fit_skips_a_hole_that_is_too_small(self):
        self.assertEqual(three_hole_memory().malloc(7, 150, "best"), Region(0, 150, 7))

    def test_equal_holes_tie_goes_to_the_lower_address(self):
        for fit in ("first", "best", "worst"):
            memory = ContiguousMemory(300)
            for pid, size in ((1, 100), (2, 50), (3, 100), (4, 50)):
                memory.malloc(pid, size, "first")
            memory.free(1)
            memory.free(3)
            self.assertEqual(memory.malloc(9, 60, fit).start, 0, fit)

    def test_spec_example_best_goes_in_the_200_hole_worst_in_the_largest(self):
        results = {}
        for fit in ("best", "worst"):
            memory = ContiguousMemory(1000)
            memory.malloc(1, 100, "first")
            memory.malloc(2, 200, "first")
            memory.malloc(3, 100, "first")
            memory.free(2)
            results[fit] = memory.malloc(4, 150, fit)
        self.assertEqual(results["best"], Region(100, 250, 4))
        self.assertEqual(results["worst"], Region(400, 550, 4))


class FreeTests(unittest.TestCase):
    def test_free_turns_the_block_into_a_hole(self):
        memory = ContiguousMemory(1000)
        memory.malloc(1, 100, "first")
        memory.malloc(2, 200, "first")
        self.assertEqual(memory.free(1), Region(0, 100, 1))
        self.assertEqual(memory.regions[0], Region(0, 100, None))
        self.assertEqual(memory.regions[1], Region(100, 300, 2))

    def test_free_merges_with_the_hole_after_it(self):
        memory = ContiguousMemory(1000)
        memory.malloc(1, 100, "first")
        memory.free(1)
        self.assertEqual(memory.regions, [Region(0, 1000, None)])

    def test_free_merges_both_neighbours_into_one_hole(self):
        memory = three_hole_memory()
        memory.free(4)
        memory.free(5)
        self.assertEqual(
            [(r.start, r.end, r.pid) for r in memory.regions],
            [(0, 730, None), (730, 1000, 6)],
        )

    def test_free_unknown_pid_is_e07(self):
        memory = ContiguousMemory(1000)
        with self.assertRaises(MiniOSError) as caught:
            memory.free(9)
        self.assertEqual((caught.exception.code, caught.exception.message), ("E07", "no block for pid 9"))

    def test_free_of_none_or_text_is_e03_and_never_touches_a_hole(self):
        memory = ContiguousMemory(100)
        before = list(memory.regions)
        for bad in (None, "x", -1):
            with self.assertRaises(MiniOSError) as caught:
                memory.free(bad)
            self.assertEqual(caught.exception.code, "E03")
        self.assertEqual(memory.regions, before)

    def test_pid_can_allocate_again_after_free(self):
        memory = ContiguousMemory(100)
        memory.malloc(1, 60, "first")
        memory.free(1)
        self.assertEqual(memory.malloc(1, 100, "first"), Region(0, 100, 1))


class MapAndFormatTests(unittest.TestCase):
    def test_snapshot_sums_holes_and_finds_the_largest(self):
        snap = three_hole_memory().snapshot()
        self.assertEqual((snap.size_kb, snap.external_frag_kb, snap.largest_hole_kb), (1000, 630, 300))

    def test_snapshot_of_full_memory_has_zero_fragmentation(self):
        memory = ContiguousMemory(50)
        memory.malloc(1, 50, "first")
        snap = memory.snapshot()
        self.assertEqual((snap.external_frag_kb, snap.largest_hole_kb), (0, 0))

    def test_format_mem_is_byte_exact_for_the_spec_example(self):
        memory = ContiguousMemory(1000)
        memory.malloc(1, 100, "first")
        memory.malloc(2, 200, "first")
        memory.malloc(3, 100, "first")
        memory.free(2)
        memory.malloc(4, 150, "best")
        self.assertEqual(
            format_mem(memory.snapshot()),
            "[0-100] P1\n[100-250] P4\n[250-300] HOLE\n[300-400] P3\n[400-1000] HOLE\n"
            "EXTERNAL_FRAG=650 KB LARGEST_HOLE=600 KB",
        )

    def test_format_mem_of_fresh_memory(self):
        self.assertEqual(
            format_mem(ContiguousMemory(64).snapshot()),
            "[0-64] HOLE\nEXTERNAL_FRAG=64 KB LARGEST_HOLE=64 KB",
        )

    def test_require_memory_before_init_is_e06(self):
        with self.assertRaises(MiniOSError) as caught:
            require_memory(None)
        self.assertEqual(caught.exception.code, "E06")
        memory = ContiguousMemory(8)
        self.assertIs(require_memory(memory), memory)

    def test_regions_always_tile_memory_after_random_operations(self):
        rng = random.Random(5)
        memory = ContiguousMemory(500)
        for _ in range(400):
            pid = rng.randrange(12)
            try:
                if rng.random() < 0.55:
                    memory.malloc(pid, rng.randint(1, 120), rng.choice(("first", "best", "worst")))
                else:
                    memory.free(pid)
            except MiniOSError:
                pass
            edges = [0] + [r.end for r in memory.regions]
            self.assertEqual(edges[:-1], [r.start for r in memory.regions])
            self.assertEqual(edges[-1], 500)
            holes = [r for r in memory.regions if r.is_hole]
            self.assertFalse(any(a.end == b.start for a, b in zip(memory.regions, memory.regions[1:]) if a.is_hole and b.is_hole))
            self.assertEqual(memory.snapshot().external_frag_kb, sum(h.size for h in holes))


if __name__ == "__main__":
    unittest.main()
