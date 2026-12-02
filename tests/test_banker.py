import copy
import tempfile
import unittest
from pathlib import Path

from minios.banker import (
    BankerState,
    fits,
    format_need,
    format_safe,
    load_bankers,
    need_matrix,
    parse_bankers,
    request,
    safety,
)
from minios.errors import MiniOSError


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


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.state = textbook()
        self.before = copy.deepcopy(self.state)

    def test_the_four_verdicts_of_the_task_oracle_in_order(self):
        granted = request(self.state, 1, [1, 0, 2])
        self.assertEqual((granted.verdict, granted.granted), ("GRANTED", True))
        self.assertEqual(granted.sequence, [1, 3, 0, 2, 4])
        self.assertEqual(request(self.state, 4, [3, 3, 0]).verdict, "DENIED (insufficient available)")
        self.assertEqual(request(self.state, 0, [0, 2, 0]).verdict, "DENIED (unsafe state)")
        self.assertEqual(request(self.state, 0, [8, 0, 0]).verdict, "DENIED (exceeds need)")

    def test_a_grant_moves_the_units_from_available_to_the_process(self):
        request(self.state, 1, [1, 0, 2])
        self.assertEqual(self.state.available, [2, 3, 0])
        self.assertEqual(self.state.allocation[1], [3, 0, 2])
        self.assertEqual(need_matrix(self.state)[1], [0, 2, 0])
        self.assertEqual(
            [row for i, row in enumerate(self.state.allocation) if i != 1],
            [[0, 1, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
        )
        self.assertEqual(self.state.max, self.before.max)

    def test_the_state_after_a_grant_is_still_safe(self):
        request(self.state, 1, [1, 0, 2])
        self.assertTrue(safety(self.state).safe)

    def test_every_denial_leaves_the_state_untouched(self):
        for pid, vector in [(0, [8, 0, 0]), (2, [6, 0, 0])]:
            with self.subTest(pid=pid, vector=vector):
                result = request(self.state, pid, vector)
                self.assertFalse(result.granted)
                self.assertEqual(result.sequence, [])
                self.assertEqual(self.state, self.before)

    def test_p0_asking_for_0_2_0_is_fine_on_the_fresh_state(self):
        self.assertEqual(request(self.state, 0, [0, 2, 0]).verdict, "GRANTED")

    def test_the_unsafe_oracle_request_on_the_fresh_state(self):
        request(self.state, 1, [1, 0, 2])
        after = copy.deepcopy(self.state)
        self.assertEqual(request(self.state, 0, [0, 2, 0]).verdict, "DENIED (unsafe state)")
        self.assertEqual(self.state, after)

    def test_exceeds_need_is_checked_before_insufficient_available(self):
        self.assertEqual(request(self.state, 0, [8, 8, 8]).verdict, "DENIED (exceeds need)")

    def test_within_need_but_over_available_is_insufficient(self):
        self.assertEqual(request(self.state, 2, [6, 0, 0]).verdict, "DENIED (insufficient available)")

    def test_asking_for_exactly_the_whole_need_is_allowed(self):
        result = request(self.state, 1, [1, 2, 2])
        self.assertEqual(result.verdict, "GRANTED")
        self.assertEqual(self.state.allocation[1], [3, 2, 2])
        self.assertEqual(self.state.available, [2, 1, 0])

    def test_asking_for_one_more_than_the_need_exceeds_it(self):
        self.assertEqual(request(self.state, 1, [1, 2, 3]).verdict, "DENIED (exceeds need)")

    def test_need_shrinks_after_a_grant_so_the_same_request_exceeds_it(self):
        request(self.state, 1, [1, 0, 2])
        self.assertEqual(request(self.state, 1, [1, 0, 2]).verdict, "DENIED (exceeds need)")

    def test_a_zero_request_is_granted_when_the_state_is_safe(self):
        self.assertEqual(request(self.state, 3, [0, 0, 0]).verdict, "GRANTED")
        self.assertEqual(self.state, self.before)

    def test_a_zero_request_in_an_unsafe_state_is_denied_as_unsafe(self):
        state = BankerState([0], [[1], [1]], [[2], [2]])
        self.assertEqual(request(state, 0, [0]).verdict, "DENIED (unsafe state)")

    def test_unknown_pid_is_e07_and_changes_nothing(self):
        for pid in [5, 9, -1]:
            with self.subTest(pid=pid):
                with self.assertRaises(MiniOSError) as caught:
                    request(self.state, pid, [0, 0, 0])
                self.assertEqual(caught.exception.code, "E07")
                self.assertEqual(caught.exception.message, f"no process with pid {pid}")
        self.assertEqual(self.state, self.before)

    def test_wrong_length_or_bad_values_are_e03(self):
        for vector, message in [
            ([1, 0], "request must have 3 values, got 2"),
            ([1, 0, 0, 0], "request must have 3 values, got 4"),
            ([], "request must have 3 values, got 0"),
            ([1, -1, 0], "request values must be integers >= 0, got '-1'"),
            ([1.5, 0, 0], "request values must be integers >= 0, got '1.5'"),
            (["x", 0, 0], "request values must be integers >= 0, got 'x'"),
        ]:
            with self.subTest(vector=vector):
                with self.assertRaises(MiniOSError) as caught:
                    request(self.state, 1, vector)
                self.assertEqual(caught.exception.code, "E03")
                self.assertEqual(caught.exception.message, message)
        self.assertEqual(self.state, self.before)

    def test_the_request_vector_is_not_kept_or_changed(self):
        vector = [1, 0, 2]
        request(self.state, 1, vector)
        self.assertEqual(vector, [1, 0, 2])
        vector[0] = 99
        self.assertEqual(self.state.allocation[1], [3, 0, 2])


TEXTBOOK_TEXT = (
    "available 3 3 2\nallocation\n0 1 0\n2 0 0\n3 0 2\n2 1 1\n0 0 2\n"
    "max\n7 5 3\n3 2 2\n9 0 2\n2 2 2\n4 3 3\n"
)
BANKERS_FILE = str(Path(__file__).resolve().parent.parent / "workloads" / "bankers.txt")
TINY = "available 1\nallocation\n0\nmax\n1\n"


def parse_error(text):
    try:
        parse_bankers(text)
    except MiniOSError as error:
        return error.code, error.message
    raise AssertionError("no error raised")


class ParseTests(unittest.TestCase):
    def test_the_lecture_file_text_gives_the_textbook_state(self):
        self.assertEqual(parse_bankers(TEXTBOOK_TEXT), textbook())

    def test_workloads_bankers_txt_loads_to_the_same_state(self):
        self.assertEqual(load_bankers(BANKERS_FILE), textbook())

    def test_file_to_need_and_safe_lines_end_to_end(self):
        state = load_bankers(BANKERS_FILE)
        self.assertEqual(
            format_need(state) + "\n" + format_safe(safety(state)),
            "NEED\nP0 7 4 3\nP1 1 2 2\nP2 6 0 0\nP3 0 1 1\nP4 4 3 1\nSAFE: <P1,P3,P0,P2,P4>",
        )

    def test_crlf_blank_lines_tabs_and_extra_spaces_are_fine(self):
        messy = "\r\n\r\navailable\t3  3 2 \r\n\r\nallocation\r\n0 1 0\r\n2 0 0\r\n3 0 2\r\n2 1 1\r\n0 0 2\r\n\r\n"
        messy += "max\r\n7 5 3\r\n3 2 2\r\n9 0 2\r\n  2 2 2\r\n4 3 3\r\n\r\n"
        self.assertEqual(parse_bankers(messy), textbook())

    def test_no_final_newline_is_fine(self):
        self.assertEqual(parse_bankers(TINY.rstrip("\n")), BankerState([1], [[0]], [[1]]))

    def test_other_numbers_of_resources_and_processes(self):
        text = "available 0 0 0 0\nallocation\n1 2 3 4\nmax\n1 2 3 9\n"
        self.assertEqual(
            parse_bankers(text), BankerState([0, 0, 0, 0], [[1, 2, 3, 4]], [[1, 2, 3, 9]])
        )

    def test_a_byte_order_mark_is_accepted_by_load(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "bom.txt"
        path.write_bytes(b"\xef\xbb\xbf" + TINY.encode("ascii"))
        self.assertEqual(load_bankers(str(path)), BankerState([1], [[0]], [[1]]))

    def test_malformed_files_give_the_exact_e05_message(self):
        cases = [
            ("", "empty file, expected 'available <n1> <n2> ...'"),
            ("\n  \n", "empty file, expected 'available <n1> <n2> ...'"),
            (
                "allocation\n0 1 0\nmax\n1 1 1\n",
                "line 1: expected 'available <n1> <n2> ...', got 'allocation'",
            ),
            (
                "available\nallocation\n0\nmax\n1\n",
                "line 1: expected 'available <n1> <n2> ...', got 'available'",
            ),
            (
                "Available 1\nallocation\n0\nmax\n1\n",
                "line 1: expected 'available <n1> <n2> ...', got 'Available 1'",
            ),
            ("available 3 x 2\nallocation\n0 1 0\nmax\n1 1 1\n", "line 1: expected a whole number >= 0, got 'x'"),
            ("available 3 -2 2\nallocation\n0 1 0\nmax\n1 1 1\n", "line 1: expected a whole number >= 0, got '-2'"),
            ("available 1.5\nallocation\n0\nmax\n1\n", "line 1: expected a whole number >= 0, got '1.5'"),
            ("available +3\nallocation\n0\nmax\n1\n", "line 1: expected a whole number >= 0, got '+3'"),
            ("available ٣\nallocation\n0\nmax\n1\n", "line 1: expected a whole number >= 0, got '٣'"),
            ("available 3 3 2\n", "unexpected end of file, expected 'allocation'"),
            ("available 3 3 2\nmax\n1 1 1\n", "line 2: expected 'allocation', got 'max'"),
            ("available 1\nallocation\n0\n", "unexpected end of file, expected 'max'"),
            ("available 1\nallocation\nmax\n1\n", "allocation has no rows"),
            ("available 1\nallocation\n0\nmax\n", "max has no rows"),
            ("available 3 3 2\nallocation\n0 1\nmax\n1 1 1\n", "line 3: expected 3 values, got 2"),
            ("available 3 3 2\nallocation\n0 1 0 0\nmax\n1 1 1\n", "line 3: expected 3 values, got 4"),
            ("available 1\nallocation\n0\nmax\n1 1\n", "line 5: expected 1 values, got 2"),
            ("available 1\nallocation\n0\nmax\nq\n", "line 5: expected a whole number >= 0, got 'q'"),
            ("available 1\nallocation\n0\n1\nmax\n1\n", "max has 1 rows, allocation has 2"),
            ("available 1\nallocation\n0\nmax\n1\n2\n", "max has 2 rows, allocation has 1"),
            (
                "available 1\nallocation\n3\nmax\n2\n",
                "line 5: P0 holds 3 of resource 0 but its max is 2",
            ),
            (
                "available 1 1\nallocation\n0 0\n1 2\nmax\n1 1\n1 1\n",
                "line 7: P1 holds 2 of resource 1 but its max is 1",
            ),
        ]
        for text, message in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_error(text), ("E05", message))

    def test_line_numbers_count_blank_lines(self):
        self.assertEqual(
            parse_error("\n\navailable 1\n\nallocation\n0 0\nmax\n1\n"),
            ("E05", "line 6: expected 1 values, got 2"),
        )

    def test_missing_file_is_e04_with_the_path_as_typed(self):
        with self.assertRaises(MiniOSError) as caught:
            load_bankers("nofile.txt")
        self.assertEqual((caught.exception.code, caught.exception.message), ("E04", "cannot open 'nofile.txt'"))

    def test_a_directory_and_a_binary_file_are_e04(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        binary = Path(folder.name) / "bin.txt"
        binary.write_bytes(b"\xff\xfe\x00\x80")
        for path in [folder.name, str(binary)]:
            with self.subTest(path=path):
                with self.assertRaises(MiniOSError) as caught:
                    load_bankers(path)
                self.assertEqual(caught.exception.code, "E04")


if __name__ == "__main__":
    unittest.main()
