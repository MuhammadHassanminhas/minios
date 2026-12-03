import tempfile
import unittest
from pathlib import Path

from minios.shell import Shell
from tests.test_entry import run_minios

NO_MEMORY = "ERR E06: memory not initialised (use mem init <size>)"
NO_PAGE_SIZE = "ERR E06: page size not set (use pagesize <bytes>)"
SPEC_STEPS = [
    ("mem init 1000", "MEMORY 1000 KB"),
    ("malloc 1 100 first", "ALLOCATED P1 [0-100]"),
    ("malloc 2 200 first", "ALLOCATED P2 [100-300]"),
    ("malloc 3 100 first", "ALLOCATED P3 [300-400]"),
    ("free 2", "FREED P2 [100-300]"),
    ("malloc 4 150 best", "ALLOCATED P4 [100-250]"),
    (
        "mem",
        "[0-100] P1\n[100-250] P4\n[250-300] HOLE\n[300-400] P3\n[400-1000] HOLE\n"
        "EXTERNAL_FRAG=650 KB LARGEST_HOLE=600 KB",
    ),
]
PAGING_STEPS = [
    ("pagesize 4096", "PAGESIZE 4096"),
    ("pagetable 1 5 2 7 1", "PAGETABLE P1 5 2 7 1"),
    ("translate 1 9000", "PAGE=2 OFFSET=808 FRAME=7 PHYSICAL=29480"),
    ("translate 1 16400", "INVALID: page beyond page table"),
]


def script_output(lines):
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / "demo.txt"
        script.write_text("\n".join(lines) + "\n", encoding="utf-8")
        result = run_minios("--script", str(script))
    return result.returncode, result.stdout


def transcript(steps):
    return "".join(f"minios> {line}\n{text}\n" for line, text in steps)


def shell_with(lines):
    shell = Shell()
    for line in lines:
        shell.execute(line)
    return shell


class MemoryScriptTest(unittest.TestCase):
    def test_contiguous_example_through_script_is_byte_exact(self):
        steps = [("mem", NO_MEMORY)] + SPEC_STEPS
        self.assertEqual(script_output([line for line, _ in steps]), (0, transcript(steps)))

    def test_paging_self_check_through_script_is_byte_exact(self):
        steps = [("translate 1 9000", NO_PAGE_SIZE)] + PAGING_STEPS
        self.assertEqual(script_output([line for line, _ in steps]), (0, transcript(steps)))


class MemoryCommandTest(unittest.TestCase):
    def test_every_memory_command_before_init_is_e06(self):
        for line in ("mem", "malloc 1 10 first", "free 1"):
            self.assertEqual(Shell().execute(line), NO_MEMORY, line)

    def test_fit_policies_pick_the_hand_computed_hole(self):
        setup = ["mem init 730", "malloc 1 200 first", "malloc 2 50 first", "malloc 3 130 first"]
        setup += ["malloc 4 50 first", "malloc 5 300 first", "free 1", "free 3", "free 5"]
        expected = {"first": "[0-120]", "best": "[250-370]", "worst": "[430-550]"}
        for fit, block in expected.items():
            self.assertEqual(shell_with(setup).execute(f"malloc 9 120 {fit}"), f"ALLOCATED P9 {block}")

    def test_e10_texts(self):
        shell = shell_with(["mem init 100", "malloc 1 60 first"])
        self.assertEqual(shell.execute("malloc 2 50 best"), "ERR E10: no hole of 50 KB (largest 40 KB)")
        self.assertEqual(shell.execute("malloc 1 10 first"), "ERR E10: pid 1 already has a block")
        shell.execute("malloc 2 40 first")
        self.assertEqual(shell.execute("malloc 3 1 worst"), "ERR E10: no hole of 1 KB (largest 0 KB)")

    def test_free_merges_neighbouring_holes(self):
        shell = shell_with(["mem init 300", "malloc 1 100 first", "malloc 2 100 first", "free 1"])
        shell.execute("free 2")
        self.assertEqual(shell.execute("mem"), "[0-300] HOLE\nEXTERNAL_FRAG=300 KB LARGEST_HOLE=300 KB")

    def test_bad_values_and_names(self):
        shell = shell_with(["mem init 100"])
        cases = {
            "mem init 0": "ERR E03: memory size must be an integer >= 1, got '0'",
            "malloc x 10 first": "ERR E03: pid must be an integer >= 0, got 'x'",
            "malloc 1 0 first": "ERR E03: size must be an integer >= 1, got '0'",
            "malloc 1 10 next": "ERR E09: unknown fit 'next' (first best worst)",
            "free 7": "ERR E07: no block for pid 7",
            "free -1": "ERR E03: pid must be an integer >= 0, got '-1'",
        }
        for line, expected in cases.items():
            self.assertEqual(shell.execute(line), expected, line)
        self.assertEqual(shell.execute("mem"), "[0-100] HOLE\nEXTERNAL_FRAG=100 KB LARGEST_HOLE=100 KB")

    def test_wrong_argument_counts_are_e02(self):
        cases = {
            "mem init": "mem [init <size>]",
            "mem 100": "mem [init <size>]",
            "mem init 1 2": "mem [init <size>]",
            "malloc 1 10": "malloc <pid> <size> <fit>",
            "free": "free <pid>",
        }
        for line, usage in cases.items():
            self.assertEqual(Shell().execute(line), f"ERR E02: usage: {usage}", line)

    def test_mem_init_again_starts_fresh(self):
        shell = shell_with(["mem init 100", "malloc 1 60 first", "mem init 50"])
        self.assertEqual(shell.execute("mem"), "[0-50] HOLE\nEXTERNAL_FRAG=50 KB LARGEST_HOLE=50 KB")


class PagingCommandTest(unittest.TestCase):
    def test_translate_without_table_is_e06(self):
        shell = shell_with(["pagesize 4096"])
        self.assertEqual(
            shell.execute("translate 1 0"),
            "ERR E06: no page table for pid 1 (use pagetable <pid> <f0 f1 ...>)",
        )

    def test_table_set_before_pagesize_still_works(self):
        shell = shell_with(["pagetable 1 5 2 7 1"])
        self.assertEqual(shell.execute("translate 1 9000"), NO_PAGE_SIZE)
        shell.execute("pagesize 4096")
        self.assertEqual(shell.execute("translate 1 9000"), "PAGE=2 OFFSET=808 FRAME=7 PHYSICAL=29480")

    def test_bad_paging_values_are_e03(self):
        shell = shell_with(["pagesize 4096", "pagetable 1 5 2 7 1"])
        cases = {
            "translate 1 -5": "ERR E03: logical address must be an integer >= 0, got '-5'",
            "translate 1 9k": "ERR E03: logical address must be an integer >= 0, got '9k'",
            "pagesize 0": "ERR E03: page size must be an integer >= 1, got '0'",
            "pagetable 1 5 -2": "ERR E03: frame must be an integer >= 0, got '-2'",
            "pagetable p 5": "ERR E03: pid must be an integer >= 0, got 'p'",
        }
        for line, expected in cases.items():
            self.assertEqual(shell.execute(line), expected, line)
        self.assertEqual(shell.execute("translate 1 9000"), "PAGE=2 OFFSET=808 FRAME=7 PHYSICAL=29480")

    def test_wrong_argument_counts_are_e02(self):
        cases = {
            "pagesize": "pagesize <bytes>",
            "pagetable 1": "pagetable <pid> <f0> <f1> ...",
            "translate 1": "translate <pid> <logical>",
            "translate 1 2 3": "translate <pid> <logical>",
        }
        for line, usage in cases.items():
            self.assertEqual(Shell().execute(line), f"ERR E02: usage: {usage}", line)

    def test_reset_forgets_memory_and_paging(self):
        shell = shell_with(["mem init 100", "pagesize 4096", "pagetable 1 5"])
        self.assertEqual(shell.execute("reset"), "RESET")
        self.assertEqual(shell.execute("mem"), NO_MEMORY)
        self.assertEqual(shell.execute("translate 1 0"), NO_PAGE_SIZE)


if __name__ == "__main__":
    unittest.main()
