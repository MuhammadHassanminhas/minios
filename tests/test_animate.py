import os
import select
import subprocess
import sys
import time
import unittest
from pathlib import Path

from minios import render
from minios.pcb import PCB, ProcessTable
from minios.scheduler import format_schedule, simulate
from minios.shell import Shell
from tests.test_entry import run_minios

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "workloads" / "sample.csv"
FCFS_CHART = (
    "    0    5    10   15   20\n"
    "P1  #####\n"
    "P2   ....###\n"
    "P3    ......########\n"
    "P4     .............######"
)


def sample():
    table = ProcessTable()
    table.load_csv(str(SAMPLE))
    return table.procs


class ChartTests(unittest.TestCase):
    def test_fcfs_chart_by_hand(self):
        self.assertEqual(render.final_chart(simulate(sample(), "fcfs")), FCFS_CHART)

    def test_dots_are_waiting_and_hashes_are_burst(self):
        procs = sample()
        bursts = {proc.pid: proc.burst for proc in procs}
        for algo, quantum in (("fcfs", None), ("sjf", None), ("srtf", None), ("rr", 1), ("rr", 4), ("priority", None), ("mlfq", None)):
            result = simulate(procs, algo, quantum)
            rows = render.final_chart(result).split("\n")[1:]
            for row, line in zip(result.rows, rows):
                marks = line[4:]
                self.assertEqual((marks.count("#"), marks.count(".")), (bursts[row.pid], row.wt), (algo, row.name))

    def test_idle_gap_and_wide_names(self):
        result = simulate([PCB(1, "server", 2, 2, 0), PCB(2, "db", 3, 1, 0)], "fcfs")
        self.assertEqual(render.final_chart(result), "       0    5\nserver   ##\ndb        .#")

    def test_axis_labels(self):
        self.assertEqual(render.axis(2, 12), "  0    5    10")
        self.assertEqual(render.axis(4, 100)[-3:], "100")
        self.assertEqual(render.axis(0, 3), "0")

    def test_size_limit(self):
        long_job = simulate([PCB(1, "A", 0, 101, 0)], "fcfs")
        with self.assertRaises(Exception) as caught:
            render.check_size(long_job)
        self.assertEqual(str(caught.exception), "--animate supports at most 100 ticks, got 101")
        render.check_size(simulate([PCB(1, "A", 0, 100, 0)], "fcfs"))


class PlayTests(unittest.TestCase):
    def test_one_frame_per_tick_and_total_delay(self):
        result = simulate(sample(), "rr", 4)
        written, pauses = [], []
        render.play(result, written.append, pauses.append)
        frames = [text for text in written if not text.startswith("\x1b")]
        self.assertEqual(len(frames), 22)
        self.assertEqual(frames[-1], render.final_chart(result) + "\nt=21 running\n")
        self.assertEqual(frames[4].split("\n")[-2], "t=4 quantum expired")
        self.assertEqual(written[1], "\x1b[6F\x1b[J")
        self.assertEqual(pauses, [0.1] * 22)

    def test_long_runs_are_capped_at_three_seconds(self):
        result = simulate([PCB(1, "A", 0, 60, 0)], "fcfs")
        self.assertAlmostEqual(render.delay_for(result) * len(result.trace), 3.0)

    def test_frame_shows_only_the_ticks_so_far(self):
        result = simulate(sample(), "srtf")
        frame = render.frames(result)[3].split("\n")
        self.assertEqual(frame[1:3], ["P1  #...", "P2   ###"])
        self.assertEqual(frame[-1], "t=3 running")


class ShellTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()
        self.shell.execute(f"load {SAMPLE}")

    def test_script_output_is_normal_output_plus_chart(self):
        for line in ("sched fcfs", "sched rr 4", "sched priority --preempt", "sched mlfq"):
            plain = self.shell.execute(line)
            self.assertEqual(self.shell.execute(line + " --animate"), plain + "\n" + render.final_chart(simulate(sample(), *self.args(line))))

    def args(self, line):
        words = line.split()[1:]
        quantum = int(words[1]) if len(words) > 1 and words[1].isdigit() else None
        return words[0], quantum, "--preempt" in words

    def test_flag_errors(self):
        cases = {
            "sched fcfs --animate --animate": "ERR E03: flag '--animate' given twice",
            "sched fcfs --animate --preempt": "ERR E03: flag '--preempt' only works with priority",
            "sched rr --animate": "ERR E02: usage: sched <algo> [quantum] [--preempt] [--aging] [--animate]",
        }
        for line, expected in cases.items():
            self.assertEqual(self.shell.execute(line), expected, line)

    def test_too_long_is_e03_and_logs_nothing(self):
        shell = Shell()
        shell.execute("spawn A 0 150 0")
        before = len(shell.table.log)
        self.assertEqual(shell.execute("sched fcfs --animate"), "ERR E03: --animate supports at most 100 ticks, got 150")
        self.assertEqual(len(shell.table.log), before)

    def test_script_run_is_fast_and_byte_exact(self):
        start = time.perf_counter()
        result = run_minios(stdin=f"load {SAMPLE}\nsched fcfs --animate\nexit\n")
        took = time.perf_counter() - start
        self.assertLess(took, 1.0)
        expected = format_schedule(simulate(sample(), "fcfs")) + "\n" + FCFS_CHART + "\n"
        self.assertIn(f"minios> sched fcfs --animate\n{expected}minios> exit\n", result.stdout)
        self.assertNotIn("\x1b", result.stdout)


@unittest.skipUnless(sys.platform.startswith("linux"), "needs a pseudo-terminal")
class TerminalTests(unittest.TestCase):
    def test_repl_on_a_terminal_redraws_then_prints_the_result(self):
        import pty

        leader, follower = pty.openpty()
        child = subprocess.Popen([sys.executable, "-m", "minios"], cwd=ROOT, stdin=follower, stdout=follower, stderr=follower)
        os.close(follower)
        os.write(leader, f"load {SAMPLE}\nsched fcfs --animate\nexit\n".encode())
        seen, start = b"", time.perf_counter()
        while child.poll() is None or select.select([leader], [], [], 0)[0]:
            if select.select([leader], [], [], 0.2)[0]:
                try:
                    seen += os.read(leader, 65536)
                except OSError:
                    break
            if time.perf_counter() - start > 30:
                child.kill()
                break
        took = time.perf_counter() - start
        child.wait(timeout=10)
        os.close(leader)
        text = seen.decode().replace("\r\n", "\n")
        self.assertEqual(text.count("\x1b[6F\x1b[J"), 21)
        self.assertIn("t=21 running", text)
        self.assertIn("AVG_WT=5.75 AVG_TAT=11.25", text)
        self.assertLess(text.index("t=21 running"), text.index("AVG_WT=5.75"))
        self.assertIn(FCFS_CHART, text)
        self.assertGreater(took, 2.0)


if __name__ == "__main__":
    unittest.main()
