import tempfile
import unittest
from pathlib import Path
from unittest import mock

from minios.shell import Shell
from tests.test_entry import run_minios

SAMPLE_FCFS = (
    "GANTT: [0-P1-5] [5-P2-8] [8-P3-16] [16-P4-22]\n"
    "PID  CT   TAT  WT   RT\n"
    "P1   5    5    0    0\n"
    "P2   8    7    4    4\n"
    "P3   16   14   6    6\n"
    "P4   22   19   13   13\n"
    "AVG_WT=5.75 AVG_TAT=11.25 AVG_RT=5.75 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=3\n"
)
USAGE = "ERR E02: usage: sched <algo> [quantum] [--preempt] [--aging] [--animate]"
EMPTY = "ERR E06: no processes loaded (use load or spawn)"


def loaded_shell():
    shell = Shell()
    shell.execute("load workloads/sample.csv")
    return shell


class SchedScriptTest(unittest.TestCase):
    def test_sample_fcfs_through_script_is_byte_exact(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "demo.txt"
            script.write_text("load workloads/sample.csv\nsched fcfs\n", encoding="utf-8")
            result = run_minios("--script", str(script))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            result.stdout,
            "minios> load workloads/sample.csv\nLOADED 4 processes from workloads/sample.csv\n"
            "minios> sched fcfs\n" + SAMPLE_FCFS,
        )


class SchedCommandTest(unittest.TestCase):
    def test_every_algorithm_gives_the_known_summary(self):
        shell = loaded_shell()
        for line, start in (
            ("sched sjf", "AVG_WT=5.25 AVG_TAT=10.75 AVG_RT=5.25"),
            ("sched srtf", "AVG_WT=5.00 AVG_TAT=10.50 AVG_RT=4.25"),
            ("sched rr 4", "AVG_WT=9.25 AVG_TAT=14.75 AVG_RT=4.00"),
            ("sched priority", "AVG_WT=5.25 AVG_TAT=10.75 AVG_RT=5.25"),
        ):
            self.assertIn(start, shell.execute(line).split("\n")[-1], line)

    def test_argument_errors(self):
        shell = loaded_shell()
        for line, want in (
            ("sched", USAGE),
            ("sched rr", USAGE),
            ("sched rr 4 5", USAGE),
            ("sched rr 0", "ERR E03: quantum must be an integer >= 1, got '0'"),
            ("sched rr -2", "ERR E03: quantum must be an integer >= 1, got '-2'"),
            ("sched rr two", "ERR E03: quantum must be an integer >= 1, got 'two'"),
            ("sched fcfs 3", "ERR E03: algorithm 'fcfs' takes no quantum, got '3'"),
            ("sched lifo", "ERR E09: unknown algorithm 'lifo' (fcfs sjf srtf rr priority mlfq)"),
            ("sched FCFS", "ERR E09: unknown algorithm 'FCFS' (fcfs sjf srtf rr priority mlfq)"),
        ):
            self.assertEqual(shell.execute(line), want, line)

    def test_empty_table_is_e06(self):
        self.assertEqual(Shell().execute("sched fcfs"), EMPTY)

    def test_all_killed_is_e06(self):
        shell = Shell()
        shell.execute("spawn a 0 2 1")
        shell.execute("kill 1")
        self.assertEqual(shell.execute("sched fcfs"), EMPTY)

    def test_killed_process_is_left_out(self):
        shell = loaded_shell()
        shell.execute("kill 3")
        lines = shell.execute("sched fcfs").split("\n")
        self.assertEqual(lines[0], "GANTT: [0-P1-5] [5-P2-8] [8-P4-14]")
        self.assertEqual([line.split()[0] for line in lines[2:-1]], ["P1", "P2", "P4"])

    def test_sched_does_not_change_the_process_table(self):
        shell = loaded_shell()
        before = shell.execute("ps")
        first = shell.execute("sched rr 2")
        self.assertEqual(shell.execute("ps"), before)
        self.assertEqual(shell.execute("sched rr 2"), first)

    def test_spawned_name_appears_in_output(self):
        shell = Shell()
        shell.execute("spawn editor 2 3 1")
        self.assertEqual(shell.execute("sched fcfs").split("\n")[0], "GANTT: [0-IDLE-2] [2-editor-5]")


def shell_with(*processes):
    shell = Shell()
    for arrival, burst in processes:
        shell.execute(f"spawn p {arrival} {burst} 1")
    return shell


def too_long(ticks):
    return f"ERR E03: workload too long: {ticks} ticks (limit 200000)"


class SchedLimitTest(unittest.TestCase):
    def test_one_tick_over_the_limit_is_refused_without_simulating(self):
        shell = shell_with((0, 200001))
        with mock.patch("minios.shell.simulate") as simulate:
            self.assertEqual(shell.execute("sched fcfs"), too_long(200001))
        simulate.assert_not_called()

    def test_exactly_the_limit_still_runs(self):
        self.assertTrue(shell_with((0, 200000)).execute("sched fcfs").startswith("GANTT: [0-p-200000]\n"))

    def test_limit_adds_latest_arrival_to_all_bursts(self):
        shell = shell_with((199990, 5), (0, 6))
        self.assertEqual(shell.execute("sched rr 4"), too_long(200001))

    def test_huge_values_are_refused(self):
        self.assertEqual(shell_with((10**15, 10**15)).execute("sched sjf"), too_long(2 * 10**15))

    def test_killed_processes_do_not_count(self):
        shell = shell_with((0, 10**9), (0, 2))
        shell.execute("kill 1")
        self.assertTrue(shell.execute("sched fcfs").startswith("GANTT: [0-p-2]\n"))

    def test_load_and_spawn_stay_unlimited(self):
        self.assertIn("1000000000", shell_with((0, 10**9)).execute("ps"))


if __name__ == "__main__":
    unittest.main()
