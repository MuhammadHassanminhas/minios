import random
import unittest
from pathlib import Path

from minios.pcb import PCB, ProcessTable
from minios.scheduler import AGING_TICKS, simulate
from minios.shell import Shell

ROOT = Path(__file__).resolve().parent.parent
STARVE = ROOT / "workloads" / "starve.csv"


def procs(*specs):
    return [PCB(index + 1, f"P{index + 1}", *spec) for index, spec in enumerate(specs)]


def gantt(result):
    return " ".join(f"[{s.start}-{s.name}-{s.end}]" for s in result.gantt)


def reference_schedule(jobs, preempt, aging):
    left = {job.pid: job.burst for job in jobs}
    waited = {job.pid: 0 for job in jobs}
    order = []
    current = None
    clock = 0
    while any(left.values()):
        present = [job for job in jobs if job.arrival <= clock and left[job.pid] > 0]
        others = [job for job in present if job is not current]

        def rank(job):
            level = job.priority - (waited[job.pid] // 5 if aging else 0)
            return (max(level, 0), job.arrival, job.pid)

        if current is not None and preempt and others and min(rank(j)[0] for j in others) < rank(current)[0]:
            current = None
        if current is None and present:
            current = min(present, key=rank)
        order.append(current.pid if current else None)
        for job in present:
            if job is not current:
                waited[job.pid] += 1
        if current is not None:
            left[current.pid] -= 1
            if left[current.pid] == 0:
                current = None
        clock += 1
    return order


class PreemptTests(unittest.TestCase):
    def test_task_oracle(self):
        jobs = procs((0, 5, 3), (1, 2, 1), (2, 1, 2))
        self.assertEqual(gantt(simulate(jobs, "priority", preempt=True)), "[0-P1-1] [1-P2-3] [3-P3-4] [4-P1-8]")

    def test_without_flag_nothing_changes(self):
        jobs = procs((0, 5, 3), (1, 2, 1), (2, 1, 2))
        self.assertEqual(gantt(simulate(jobs, "priority")), "[0-P1-5] [5-P2-7] [7-P3-8]")

    def test_equal_priority_does_not_preempt(self):
        jobs = procs((0, 4, 2), (1, 2, 2))
        self.assertEqual(gantt(simulate(jobs, "priority", preempt=True)), "[0-P1-4] [4-P2-6]")

    def test_tie_after_preemption_uses_arrival_then_pid(self):
        jobs = procs((0, 3, 5), (2, 2, 1), (2, 1, 1))
        self.assertEqual(gantt(simulate(jobs, "priority", preempt=True)), "[0-P1-2] [2-P2-4] [4-P3-5] [5-P1-6]")

    def test_preemption_reason_is_recorded(self):
        jobs = procs((0, 5, 3), (1, 2, 1))
        tick = simulate(jobs, "priority", preempt=True).trace[1]
        self.assertEqual((tick.running, tick.ready, tick.reason), (2, [1], "preempt: higher priority"))

    def test_metrics_of_oracle(self):
        result = simulate(procs((0, 5, 3), (1, 2, 1), (2, 1, 2)), "priority", preempt=True)
        self.assertEqual([(r.ct, r.wt, r.rt) for r in result.rows], [(8, 3, 0), (3, 0, 0), (4, 1, 1)])
        self.assertEqual(result.switches, 3)


class AgingTests(unittest.TestCase):
    def test_constant(self):
        self.assertEqual(AGING_TICKS, 5)

    def test_hand_trace_three_jobs(self):
        jobs = procs((0, 11, 0), (1, 3, 3), (9, 2, 1))
        plain = simulate(jobs, "priority")
        aged = simulate(jobs, "priority", aging=True)
        self.assertEqual(gantt(plain), "[0-P1-11] [11-P3-13] [13-P2-16]")
        self.assertEqual(gantt(aged), "[0-P1-11] [11-P2-14] [14-P3-16]")
        self.assertEqual((plain.max_wt, aged.max_wt), (12, 10))

    def test_priority_never_goes_below_zero(self):
        jobs = procs((0, 30, 0), (1, 1, 0), (2, 1, 3))
        self.assertEqual(gantt(simulate(jobs, "priority", aging=True)), "[0-P1-30] [30-P2-31] [31-P3-32]")

    def test_aged_job_preempts_the_running_one(self):
        jobs = procs((0, 20, 2), (1, 3, 3))
        result = simulate(jobs, "priority", preempt=True, aging=True)
        self.assertEqual(gantt(result), "[0-P1-11] [11-P2-14] [14-P1-23]")

    def test_starve_csv_max_wt_drops(self):
        table = ProcessTable()
        table.load_csv(str(STARVE))
        for preempt in (False, True):
            plain = simulate(table.procs, "priority", preempt=preempt)
            aged = simulate(table.procs, "priority", preempt=preempt, aging=True)
            self.assertEqual((plain.max_wt, aged.max_wt), (79, 45))
            self.assertLess(aged.max_wt, plain.max_wt)


class IndependentRecomputationTests(unittest.TestCase):
    def test_random_workloads_agree_with_reference(self):
        rng = random.Random(23)
        for _ in range(300):
            count = rng.randint(1, 6)
            jobs = procs(*[(rng.randint(0, 12), rng.randint(1, 8), rng.randint(0, 6)) for _ in range(count)])
            for preempt in (False, True):
                for aging in (False, True):
                    result = simulate(jobs, "priority", preempt=preempt, aging=aging)
                    expected = reference_schedule(jobs, preempt, aging)
                    self.assertEqual([tick.running for tick in result.trace], expected, (jobs, preempt, aging))


class ShellFlagTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()
        for line in ("spawn P1 0 5 3", "spawn P2 1 2 1", "spawn P3 2 1 2"):
            self.shell.execute(line)

    def test_flags_in_any_order(self):
        first = self.shell.execute("sched priority --preempt --aging")
        self.assertTrue(first.startswith("GANTT: [0-P1-1] [1-P2-3] [3-P3-4] [4-P1-8]\n"))
        self.assertEqual(self.shell.execute("sched --aging priority --preempt"), first)

    def test_planted_faults(self):
        cases = {
            "sched fcfs --preempt": "ERR E03: flag '--preempt' only works with priority",
            "sched rr 4 --aging": "ERR E03: flag '--aging' only works with priority",
            "sched priority --fast": "ERR E03: unknown flag '--fast' (--preempt --aging --animate)",
            "sched priority --preempt --preempt": "ERR E03: flag '--preempt' given twice",
            "sched --preempt": "ERR E02: usage: sched <algo> [quantum] [--preempt] [--aging] [--animate]",
            "sched lifo --aging": "ERR E09: unknown algorithm 'lifo' (fcfs sjf srtf rr priority mlfq)",
            "sched priority 3 --preempt": "ERR E03: algorithm 'priority' takes no quantum, got '3'",
        }
        for line, expected in cases.items():
            self.assertEqual(self.shell.execute(line), expected, line)

    def test_core_rejects_flags_for_other_algorithms(self):
        with self.assertRaises(ValueError):
            simulate(procs((0, 1, 0)), "fcfs", preempt=True)


if __name__ == "__main__":
    unittest.main()
