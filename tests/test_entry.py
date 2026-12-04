import random
import string
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HELP_BLOCK = (
    "help  - list all commands\n"
    "load <file>  - load processes from a CSV file\n"
    "ps [--tree]  - show the process table (or the parent/child tree)\n"
    "spawn <name> <arrival> <burst> <priority>  - add one process\n"
    "kill <pid>  - terminate a process\n"
    "fork <pid>  - copy a process as its child\n"
    "log  - show every process state change\n"
    "reset  - clear all state\n"
    "sched <algo> [quantum] [--preempt] [--aging] [--animate]  - simulate CPU scheduling (aging: priority -1 per 5 ticks ready)\n"
    "sync <problem> [threads] [seconds]  - run a real multithreaded demo\n"
    "bankers <file>  - load a Banker's file and check safety\n"
    "request <pid> <r1> <r2> ...  - request resources for a process\n"
    "detect <file>  - find deadlocked processes in a file\n"
    "mem [init <size>]  - show the memory map or create memory\n"
    "malloc <pid> <size> <fit>  - allocate a block (first best worst)\n"
    "free <pid>  - release a process's block\n"
    "pagesize <bytes>  - set the page size\n"
    "pagetable <pid> <f0> <f1> ...  - set a process's page table\n"
    "translate <pid> <logical>  - turn a logical address into a physical one\n"
    "tlb <pid> <logical...>  - translate addresses through a 4-entry LRU TLB\n"
    "pagerep <fifo|lru|opt|all> <frames> <ref...>  - count page faults for a reference string\n"
    "advise <file>  - recommend a scheduling policy for a CSV\n"
    "probe [--policy normal|batch|rr] [--cores 1|all]  - run the Linux process experiment\n"
    "bench  - run the scheduler benchmark\n"
    "gui [port]  - start the HTTP API for the GUI\n"
    "exit  - leave the shell\n"
)


def run_minios(*args, stdin=""):
    return subprocess.run(
        [sys.executable, "-m", "minios", *args],
        input=stdin,
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=30,
    )


class PipedStdinTests(unittest.TestCase):
    def test_brief_demo_foo_help_exit(self):
        result = run_minios(stdin="foo\nhelp\nexit\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout,
            "minios> foo\n"
            "ERR E01: unknown command 'foo' (type help)\n"
            "minios> help\n" + HELP_BLOCK + "minios> exit\n",
        )
        self.assertEqual(result.stderr, "")

    def test_end_of_input_without_exit_ends_with_code_0(self):
        result = run_minios(stdin="foo\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout,
            "minios> foo\nERR E01: unknown command 'foo' (type help)\n",
        )

    def test_empty_input_ends_with_code_0(self):
        result = run_minios(stdin="")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


class ScriptFlagTests(unittest.TestCase):
    def write_script(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "demo.txt"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_script_echoes_lines_and_exits_with_code_0(self):
        path = self.write_script("help\nbogus\nexit\n")
        result = run_minios("--script", path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout,
            "minios> help\n" + HELP_BLOCK + "minios> bogus\n"
            "ERR E01: unknown command 'bogus' (type help)\n"
            "minios> exit\n",
        )

    def test_script_ignores_stdin(self):
        path = self.write_script("exit\n")
        result = run_minios("--script", path, stdin="foo\n")
        self.assertEqual(result.stdout, "minios> exit\n")

    def test_missing_script_file_is_e04(self):
        result = run_minios("--script", "no_such_script.txt")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "ERR E04: cannot open 'no_such_script.txt'\n")

    def test_seed_flag_is_accepted_with_a_script(self):
        path = self.write_script("exit\n")
        result = run_minios("--seed", "42", "--script", path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "minios> exit\n")

    def test_non_integer_seed_is_rejected_by_the_command_line(self):
        result = run_minios("--seed", "abc")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid int value: 'abc'", result.stderr)


class FuzzTests(unittest.TestCase):
    def test_random_lines_never_crash_the_shell(self):
        rng = random.Random(1234)
        alphabet = string.ascii_letters + string.digits + string.punctuation + "  "
        lines = []
        while len(lines) < 300:
            line = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
            words = line.split()
            if words and words[0] in ("help", "exit"):
                continue
            lines.append(line)
        expected = ""
        for line in lines:
            expected += "minios> " + line + "\n"
            words = line.split()
            if words:
                expected += "ERR E01: unknown command '" + words[0] + "' (type help)\n"
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "fuzz.txt"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        result = run_minios("--script", str(path))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.stdout, expected)


if __name__ == "__main__":
    unittest.main()
