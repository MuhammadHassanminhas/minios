import unittest

from minios.banker import BankerState, fits, format_need, need_matrix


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


if __name__ == "__main__":
    unittest.main()
