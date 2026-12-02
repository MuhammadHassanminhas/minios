import unittest

from minios.errors import MiniOSError
from minios.memory import ContiguousMemory, Region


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


if __name__ == "__main__":
    unittest.main()
