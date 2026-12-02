import unittest

from minios.errors import E01, E99, MiniOSError


class ErrorTypeTests(unittest.TestCase):
    def test_error_carries_code_and_message(self):
        error = MiniOSError(E01, "unknown command 'x' (type help)")
        self.assertEqual(error.code, "E01")
        self.assertEqual(error.message, "unknown command 'x' (type help)")
        self.assertEqual(str(error), "unknown command 'x' (type help)")

    def test_internal_error_code_is_e99(self):
        self.assertEqual(E99, "E99")


if __name__ == "__main__":
    unittest.main()
