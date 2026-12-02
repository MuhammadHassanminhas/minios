import unittest


class PlantedFailureTest(unittest.TestCase):
    def test_planted_failure(self):
        self.assertEqual(1, 2)
