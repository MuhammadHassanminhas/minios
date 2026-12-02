import unittest

from minios.banker import BankerState, fits, format_need, format_safe, need_matrix, safety


def textbook():
    return BankerState(
        available=[3, 3, 2],
        allocation=[[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
        max=[[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]],
    )


class NeedTests(unittest.TestCase):
    def test_need_matrix_of_the_lecture_example_matches_spec_15(self):
        self.assertEqual(
            need_matrix(textbook()),
            [[7, 4, 3], [1, 2, 2], [6, 0, 0], [0, 1, 1], [4, 3, 1]],
        )

    def test_format_need_is_the_spec_7_block(self):
        self.assertEqual(
            format_need(textbook()),
            "NEED\nP0 7 4 3\nP1 1 2 2\nP2 6 0 0\nP3 0 1 1\nP4 4 3 1",
        )

    def test_need_is_max_minus_allocation_for_other_sizes(self):
        one = BankerState([5], [[2], [0]], [[4], [0]])
        self.assertEqual(need_matrix(one), [[2], [0]])
        four = BankerState([0, 0, 0, 0], [[1, 2, 3, 4]], [[1, 5, 3, 9]])
        self.assertEqual(need_matrix(four), [[0, 3, 0, 5]])
        self.assertEqual(format_need(four), "NEED\nP0 0 3 0 5")

    def test_need_does_not_change_the_state(self):
        state = textbook()
        need_matrix(state)
        self.assertEqual(state.allocation[1], [2, 0, 0])
        self.assertEqual(state.max[1], [3, 2, 2])

    def test_fits_compares_every_resource(self):
        self.assertTrue(fits([1, 2, 2], [3, 3, 2]))
        self.assertTrue(fits([3, 3, 2], [3, 3, 2]))
        self.assertFalse(fits([4, 0, 0], [3, 3, 2]))
        self.assertFalse(fits([0, 0, 3], [3, 3, 2]))
        self.assertTrue(fits([0, 0, 0], [0, 0, 0]))


def replay_is_valid(state, result):
    work = list(state.available)
    need = need_matrix(state)
    seen = set()
    for step in result.steps:
        if step.pid in seen or step.need != need[step.pid] or step.work_before != work:
            return False
        if any(n > w for n, w in zip(need[step.pid], work)):
            return False
        work = [w + a for w, a in zip(work, state.allocation[step.pid])]
        if step.work_after != work:
            return False
        seen.add(step.pid)
    return True


class SafetyTests(unittest.TestCase):
    def test_lecture_example_is_safe_with_the_lowest_first_sequence(self):
        result = safety(textbook())
        self.assertTrue(result.safe)
        self.assertEqual(result.sequence, [1, 3, 0, 2, 4])
        self.assertEqual(format_safe(result), "SAFE: <P1,P3,P0,P2,P4>")

    def test_every_step_of_the_lecture_example_by_hand(self):
        steps = safety(textbook()).steps
        self.assertEqual(
            [(s.pid, s.need, s.work_before, s.work_after) for s in steps],
            [
                (1, [1, 2, 2], [3, 3, 2], [5, 3, 2]),
                (3, [0, 1, 1], [5, 3, 2], [7, 4, 3]),
                (0, [7, 4, 3], [7, 4, 3], [7, 5, 3]),
                (2, [6, 0, 0], [7, 5, 3], [10, 5, 5]),
                (4, [4, 3, 1], [10, 5, 5], [10, 5, 7]),
            ],
        )

    def test_the_returned_sequence_replays_correctly(self):
        state = textbook()
        self.assertTrue(replay_is_valid(state, safety(state)))

    def test_two_processes_each_holding_the_only_wanted_unit_deadlock(self):
        state = BankerState([0], [[1], [1]], [[2], [2]])
        result = safety(state)
        self.assertFalse(result.safe)
        self.assertEqual((result.sequence, result.steps), ([], []))
        self.assertEqual(format_safe(result), "UNSAFE")

    def test_partial_progress_is_still_unsafe_and_has_no_sequence(self):
        state = BankerState([1], [[1], [0]], [[1], [5]])
        result = safety(state)
        self.assertFalse(result.safe)
        self.assertEqual(result.sequence, [])
        self.assertEqual([s.pid for s in result.steps], [0])

    def test_a_later_process_can_unlock_an_earlier_one(self):
        state = BankerState([0], [[0], [1]], [[1], [1]])
        self.assertEqual(safety(state).sequence, [1, 0])

    def test_nobody_needs_anything_gives_pid_order(self):
        state = BankerState([0, 0], [[1, 1], [2, 0], [0, 3]], [[1, 1], [2, 0], [0, 3]])
        self.assertEqual(safety(state).sequence, [0, 1, 2])

    def test_need_exactly_equal_to_work_is_allowed(self):
        state = BankerState([2], [[0]], [[2]])
        self.assertTrue(safety(state).safe)

    def test_one_unit_short_is_not_allowed(self):
        state = BankerState([1], [[0]], [[2]])
        self.assertFalse(safety(state).safe)

    def test_safety_does_not_change_the_state(self):
        state = textbook()
        safety(state)
        self.assertEqual(state.available, [3, 3, 2])
        self.assertEqual(state.allocation[1], [2, 0, 0])


if __name__ == "__main__":
    unittest.main()
