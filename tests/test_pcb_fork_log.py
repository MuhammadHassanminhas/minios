import unittest
from collections import Counter
from pathlib import Path

from minios.errors import MiniOSError
from minios.pcb import PCB, ProcessTable, State, format_log, format_tree
from minios.shell import Shell
from tests.test_api import ApiCase

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = str(ROOT / "workloads" / "sample.csv")
LEGAL = {("NEW", "READY"), ("READY", "RUNNING"), ("RUNNING", "READY"), ("RUNNING", "TERMINATED")}


def run(shell, *lines):
    return [shell.execute(line) for line in lines]


class ForkTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()
        self.shell.execute(f"load {SAMPLE}")

    def test_fork_copies_the_parent(self):
        self.assertEqual(self.shell.execute("fork 2"), "FORKED pid 2 as pid 5")
        child = self.shell.table.get(5)
        self.assertEqual(
            (child.name, child.arrival, child.burst, child.priority, child.parent, child.state),
            ("P2.c", 1, 3, 1, 2, State.NEW),
        )

    def test_child_of_child_and_pid_is_max_plus_one(self):
        self.assertEqual(run(self.shell, "fork 2", "fork 5", "spawn X 0 1 0"), ["FORKED pid 2 as pid 5", "FORKED pid 5 as pid 6", "SPAWNED X as pid 7"])
        self.assertEqual(self.shell.table.get(6).name, "P2.c.c")

    def test_remaining_is_copied(self):
        table = ProcessTable()
        parent = table.spawn("A", 0, 9, 1)
        parent.remaining = 4
        self.assertEqual((table.fork(1).remaining, table.fork(1).burst), (4, 9))

    def test_kill_parent_leaves_child(self):
        run(self.shell, "fork 2", "kill 2")
        self.assertEqual(self.shell.table.get(5).state, State.NEW)
        self.assertIn("P2.c", self.shell.execute("sched fcfs"))

    def test_planted_faults(self):
        cases = {
            "fork 9": "ERR E07: no process with pid 9",
            "fork": "ERR E02: usage: fork <pid>",
            "fork 1 2": "ERR E02: usage: fork <pid>",
            "fork x": "ERR E03: pid must be an integer >= 1, got 'x'",
            "fork 0": "ERR E03: pid must be an integer >= 1, got '0'",
        }
        for line, expected in cases.items():
            self.assertEqual(self.shell.execute(line), expected, line)
        self.shell.execute("kill 3")
        self.assertEqual(self.shell.execute("fork 3"), "ERR E03: cannot fork terminated pid 3")
        self.assertEqual(len(self.shell.table.procs), 4)

    def test_fork_on_empty_table(self):
        self.assertEqual(Shell().execute("fork 1"), "ERR E07: no process with pid 1")


class TreeTests(unittest.TestCase):
    def test_tree_after_forks_and_kill(self):
        shell = Shell()
        run(shell, f"load {SAMPLE}", "fork 2", "fork 5", "fork 1", "kill 2")
        self.assertEqual(
            shell.execute("ps --tree"),
            "1 P1 NEW\n  7 P1.c NEW\n2 P2 TERMINATED\n  5 P2.c NEW\n    6 P2.c.c NEW\n3 P3 NEW\n4 P4 NEW",
        )

    def test_two_children_in_pid_order(self):
        shell = Shell()
        run(shell, "spawn A 0 1 0", "fork 1", "fork 1")
        self.assertEqual(shell.execute("ps --tree"), "1 A NEW\n  2 A.c NEW\n  3 A.c NEW")

    def test_child_of_missing_parent_is_a_root(self):
        procs = [PCB(3, "C", 0, 1, 0, parent=99), PCB(1, "A", 0, 1, 0)]
        self.assertEqual(format_tree(procs), "1 A NEW\n3 C NEW")

    def test_empty_table_and_bad_arguments(self):
        shell = Shell()
        self.assertEqual(shell.execute("ps --tree"), "")
        for line in ("ps --tree x", "ps -t", "ps tree"):
            self.assertEqual(shell.execute(line), "ERR E02: usage: ps [--tree]", line)

    def test_plain_ps_unchanged(self):
        shell = Shell()
        run(shell, "spawn A 0 1 0", "fork 1")
        self.assertEqual(shell.execute("ps").splitlines()[2].split()[:3], ["2", "A.c", "NEW"])


class LogTests(unittest.TestCase):
    def test_log_lines_for_each_command(self):
        shell = Shell()
        self.assertEqual(shell.execute("log"), "LOG: empty")
        run(shell, "spawn A 0 2 0", "fork 1", "kill 1", "kill 1", "fork 7")
        self.assertEqual(
            shell.execute("log"),
            "1: pid 1 - -> NEW (spawn)\n2: pid 2 - -> NEW (fork)\n3: pid 1 NEW -> TERMINATED (kill)",
        )

    def test_load_and_sched_lines(self):
        shell = Shell()
        run(shell, "spawn A 0 2 0", "spawn B 1 1 0", "sched fcfs")
        self.assertEqual(
            shell.execute("log"),
            "1: pid 1 - -> NEW (spawn)\n2: pid 2 - -> NEW (spawn)\n"
            "3: pid 1 NEW -> READY (sched)\n4: pid 1 READY -> RUNNING (sched)\n"
            "5: pid 2 NEW -> READY (sched)\n6: pid 1 RUNNING -> TERMINATED (sched)\n"
            "7: pid 2 READY -> RUNNING (sched)\n8: pid 2 RUNNING -> TERMINATED (sched)",
        )

    def test_reset_clears_and_numbering_restarts(self):
        shell = Shell()
        run(shell, f"load {SAMPLE}", "reset", "spawn Z 0 1 0")
        self.assertEqual(shell.execute("log"), "1: pid 1 - -> NEW (spawn)")
        self.assertEqual(shell.execute("log x"), "ERR E02: usage: log")

    def test_sched_log_replays_to_the_gantt(self):
        for line in ("sched rr 2", "sched srtf", "sched mlfq", "sched priority --preempt"):
            shell = Shell()
            shell.execute(f"load {SAMPLE}")
            gantt_text = shell.execute(line).splitlines()[0]
            entries = [entry for entry in shell.table.log if entry.cmd == "sched"]
            state = {}
            for entry in entries:
                self.assertIn((entry.old, entry.new), LEGAL, line)
                self.assertEqual(state.get(entry.pid, "NEW"), entry.old, line)
                state[entry.pid] = entry.new
            self.assertEqual(set(state.values()), {"TERMINATED"}, line)
            dispatches = Counter(entry.pid for entry in entries if entry.new == "RUNNING")
            segments = Counter(int(seg.split("-")[1][1:]) for seg in gantt_text[7:].split())
            self.assertEqual(dispatches, segments, line)
            ticks = [entry.tick for entry in entries]
            self.assertEqual(ticks, sorted(ticks), line)

    def test_core_format(self):
        self.assertEqual(format_log([]), "LOG: empty")
        with self.assertRaises(MiniOSError):
            ProcessTable().fork(1)


class LogApiTest(ApiCase):
    def test_log_endpoint_matches_the_repl(self):
        self.ok("/api/load", {"csv": "pid,name,arrival,burst,priority\n1,A,0,2,0\n"})
        self.ok("/api/sched", {"algo": "fcfs"})
        data = self.ok("/api/log")
        self.assertEqual(
            data["transitions"][:2],
            [
                {"tick": None, "pid": 1, "from": "-", "to": "NEW", "reason": "load"},
                {"tick": 0, "pid": 1, "from": "NEW", "to": "READY", "reason": "sched"},
            ],
        )
        lines = self.server.shell.execute("log").splitlines()
        self.assertEqual(len(lines), len(data["transitions"]))
        self.assertEqual(lines[-1], "4: pid 1 RUNNING -> TERMINATED (sched)")


if __name__ == "__main__":
    unittest.main()
