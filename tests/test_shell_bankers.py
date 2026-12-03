import tempfile
import unittest
from pathlib import Path

from minios.shell import Shell
from tests.test_entry import run_minios

LECTURE = (
    "NEED\n"
    "P0 7 4 3\n"
    "P1 1 2 2\n"
    "P2 6 0 0\n"
    "P3 0 1 1\n"
    "P4 4 3 1\n"
    "SAFE: <P1,P3,P0,P2,P4>"
)
NO_FILE = "ERR E06: no bankers file loaded (use bankers <file>)"
VALID = "available 3 3 2\nallocation\n0 1 0\n2 0 0\nmax\n7 5 3\n3 2 2\n"


def loaded_shell():
    shell = Shell()
    shell.execute("bankers workloads/bankers.txt")
    return shell


class BankersScriptTest(unittest.TestCase):
    def test_lecture_transcript_through_script_is_byte_exact(self):
        lines = [
            "request 1 1 0 2",
            "bankers workloads/bankers.txt",
            "request 1 2 0 0",
            "request 1 1 0 2",
            "request 4 3 3 0",
            "request 0 0 2 0",
        ]
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "demo.txt"
            script.write_text("\n".join(lines) + "\n", encoding="utf-8")
            result = run_minios("--script", str(script))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout,
            "minios> request 1 1 0 2\n" + NO_FILE + "\n"
            "minios> bankers workloads/bankers.txt\n" + LECTURE + "\n"
            "minios> request 1 2 0 0\nDENIED (exceeds need)\n"
            "minios> request 1 1 0 2\nGRANTED\n"
            "minios> request 4 3 3 0\nDENIED (insufficient available)\n"
            "minios> request 0 0 2 0\nDENIED (unsafe state)\n",
        )


class BankersCommandTest(unittest.TestCase):
    def test_bankers_prints_need_and_safe_sequence(self):
        self.assertEqual(Shell().execute("bankers workloads/bankers.txt"), LECTURE)

    def test_unsafe_file_prints_unsafe(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "unsafe.txt"
            path.write_text("available 0 0\nallocation\n1 0\n0 1\nmax\n1 1\n1 1\n", encoding="utf-8")
            text = Shell().execute(f"bankers {path}")
        self.assertEqual(text, "NEED\nP0 0 1\nP1 1 0\nUNSAFE")

    def test_missing_file_is_e04(self):
        self.assertEqual(Shell().execute("bankers nofile.txt"), "ERR E04: cannot open 'nofile.txt'")

    def test_malformed_files_are_e05(self):
        cases = {
            "": "ERR E05: empty file, expected 'available <n1> <n2> ...'",
            "available 3 x 2\n": "ERR E05: line 1: expected a whole number >= 0, got 'x'",
            "available 3 3\nmax\n": "ERR E05: line 2: expected 'allocation', got 'max'",
            "available 3 3\nallocation\n1 1\n": "ERR E05: unexpected end of file, expected 'max'",
            "available 3 3\nallocation\n1 1 1\nmax\n2 2\n": "ERR E05: line 3: expected 2 values, got 3",
            "available 3 3\nallocation\n1 1\n1 1\nmax\n2 2\n": "ERR E05: max has 1 rows, allocation has 2",
            "available 3 3\nallocation\n5 1\nmax\n2 2\n": (
                "ERR E05: line 5: P0 holds 5 of resource 0 but its max is 2"
            ),
        }
        with tempfile.TemporaryDirectory() as folder:
            for number, (content, expected) in enumerate(cases.items()):
                path = Path(folder) / f"bad{number}.txt"
                path.write_text(content, encoding="utf-8")
                self.assertEqual(Shell().execute(f"bankers {path}"), expected, content)

    def test_failed_load_keeps_previous_state(self):
        shell = loaded_shell()
        shell.execute("bankers nofile.txt")
        self.assertEqual(shell.execute("request 1 1 0 2"), "GRANTED")

    def test_bankers_argument_count_is_e02(self):
        for line in ("bankers", "bankers a b"):
            self.assertEqual(Shell().execute(line), "ERR E02: usage: bankers <file>")


class RequestCommandTest(unittest.TestCase):
    def test_request_before_bankers_is_e06(self):
        self.assertEqual(Shell().execute("request 1 1 0 2"), NO_FILE)

    def test_granted_request_changes_state(self):
        shell = loaded_shell()
        self.assertEqual(shell.execute("request 1 1 0 2"), "GRANTED")
        self.assertEqual(shell.banker.available, [2, 3, 0])
        self.assertEqual(shell.banker.allocation[1], [3, 0, 2])
        self.assertEqual(shell.execute("request 1 0 2 1"), "DENIED (exceeds need)")

    def test_denied_request_leaves_state(self):
        shell = loaded_shell()
        shell.execute("request 1 1 0 2")
        self.assertEqual(shell.execute("request 0 0 2 0"), "DENIED (unsafe state)")
        self.assertEqual(shell.banker.available, [2, 3, 0])
        self.assertEqual(shell.banker.allocation[0], [0, 1, 0])

    def test_wrong_vector_length_is_e03(self):
        shell = loaded_shell()
        self.assertEqual(shell.execute("request 1 1 0"), "ERR E03: request must have 3 values, got 2")
        self.assertEqual(shell.execute("request 1 1 0 2 0"), "ERR E03: request must have 3 values, got 4")

    def test_bad_values_are_e03(self):
        shell = loaded_shell()
        self.assertEqual(
            shell.execute("request 1 x 0 0"), "ERR E03: request value must be an integer >= 0, got 'x'"
        )
        self.assertEqual(
            shell.execute("request 1 -1 0 0"), "ERR E03: request value must be an integer >= 0, got '-1'"
        )
        self.assertEqual(shell.execute("request p1 1 0 2"), "ERR E03: pid must be an integer >= 0, got 'p1'")

    def test_unknown_pid_is_e07(self):
        self.assertEqual(loaded_shell().execute("request 5 0 0 0"), "ERR E07: no process with pid 5")

    def test_too_few_arguments_is_e02(self):
        for line in ("request", "request 1"):
            self.assertEqual(loaded_shell().execute(line), "ERR E02: usage: request <pid> <r1> <r2> ...")

    def test_reset_forgets_bankers_file(self):
        shell = loaded_shell()
        self.assertEqual(shell.execute("reset"), "RESET")
        self.assertEqual(shell.execute("request 1 1 0 2"), NO_FILE)


if __name__ == "__main__":
    unittest.main()
