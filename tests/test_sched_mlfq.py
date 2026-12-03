import random
import unittest

from minios.pcb import PCB
from minios.scheduler import MLFQ_QUANTA, simulate
from minios.shell import Shell


def procs(*specs):
    return [PCB(index + 1, name, arrival, burst, 0) for index, (name, arrival, burst) in enumerate(specs)]


def gantt(result):
    return " ".join(f"[{s.start}-{s.name}-{s.end}]" for s in result.gantt)


def reference_mlfq(jobs):
    quanta = [4, 8, 0]
    left = {job.pid: job.burst for job in jobs}
    queue_of = {job.pid: 0 for job in jobs}
    spent = {job.pid: 0 for job in jobs}
    lines = [[], [], []]
    arrivals = sorted(jobs, key=lambda job: (job.arrival, job.pid))
    on_cpu = None
    order = []
    clock = 0
    while arrivals or any(lines) or on_cpu:
        while arrivals and arrivals[0].arrival == clock:
            lines[0].append(arrivals.pop(0))
        if on_cpu:
            level = queue_of[on_cpu.pid]
            if quanta[level] and spent[on_cpu.pid] >= quanta[level]:
                queue_of[on_cpu.pid] = level + 1
                spent[on_cpu.pid] = 0
                lines[level + 1].append(on_cpu)
                on_cpu = None
            elif any(lines[k] for k in range(level)):
                lines[level] = [on_cpu] + lines[level]
                on_cpu = None
        if on_cpu is None:
            for line in lines:
                if line:
                    on_cpu = line.pop(0)
                    break
        order.append(on_cpu.pid if on_cpu else None)
        if on_cpu:
            left[on_cpu.pid] -= 1
            spent[on_cpu.pid] += 1
            if left[on_cpu.pid] == 0:
                on_cpu = None
        clock += 1
    return order


class OracleTests(unittest.TestCase):
    def test_quanta(self):
        self.assertEqual(MLFQ_QUANTA, (4, 8, None))

    def test_stated_gantt_with_a_burst_14(self):
        result = simulate(procs(("A", 0, 14), ("B", 0, 3)), "mlfq")
        self.assertEqual(gantt(result), "[0-A-4] [4-B-7] [7-A-17]")
        self.assertEqual([row.ct for row in result.rows], [17, 7])

    def test_a_burst_10_by_hand(self):
        result = simulate(procs(("A", 0, 10), ("B", 0, 3)), "mlfq")
        self.assertEqual(gantt(result), "[0-A-4] [4-B-7] [7-A-13]")
        self.assertEqual([row.ct for row in result.rows], [13, 7])


class HandTraceTests(unittest.TestCase):
    def test_preempted_job_returns_to_front_and_keeps_used_ticks(self):
        result = simulate(procs(("A", 0, 20), ("C", 0, 6), ("B", 10, 2)), "mlfq")
        self.assertEqual(
            gantt(result), "[0-A-4] [4-C-8] [8-A-10] [10-B-12] [12-A-18] [18-C-20] [20-A-28]"
        )

    def test_long_job_alone_demotes_twice_then_runs_to_end(self):
        result = simulate(procs(("A", 0, 30)), "mlfq")
        self.assertEqual(gantt(result), "[0-A-30]")
        reasons = {tick.t: tick.reason for tick in result.trace}
        self.assertEqual((reasons[4], reasons[12]), ("quantum expired: demote to Q1", "quantum expired: demote to Q2"))
        self.assertEqual(result.switches, 0)

    def test_new_job_preempts_queue_two(self):
        result = simulate(procs(("A", 0, 15), ("B", 13, 1)), "mlfq")
        self.assertEqual(gantt(result), "[0-A-13] [13-B-14] [14-A-16]")
        self.assertEqual(result.trace[13].reason, "preempt: higher queue")

    def test_short_jobs_finish_in_queue_zero_like_rr4(self):
        jobs = procs(("A", 0, 3), ("B", 1, 4), ("C", 2, 2))
        self.assertEqual(gantt(simulate(jobs, "mlfq")), "[0-A-3] [3-B-7] [7-C-9]")

    def test_idle_gap_and_same_arrival_pid_order(self):
        jobs = procs(("A", 2, 1), ("B", 2, 1))
        self.assertEqual(gantt(simulate(jobs, "mlfq")), "[0-IDLE-2] [2-A-3] [3-B-4]")

    def test_ready_order_lists_queue_zero_first(self):
        result = simulate(procs(("A", 0, 10), ("B", 0, 3), ("C", 5, 2)), "mlfq")
        self.assertEqual((result.trace[5].running, result.trace[5].ready), (2, [3, 1]))


class IndependentRecomputationTests(unittest.TestCase):
    def test_random_workloads_agree_with_reference(self):
        rng = random.Random(29)
        for _ in range(300):
            jobs = procs(*[(f"J{i}", rng.randint(0, 20), rng.randint(1, 25)) for i in range(rng.randint(1, 6))])
            result = simulate(jobs, "mlfq")
            self.assertEqual([tick.running for tick in result.trace], reference_mlfq(jobs), jobs)


class ShellTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()
        self.shell.execute("spawn A 0 14 0")
        self.shell.execute("spawn B 0 3 0")

    def test_sched_mlfq(self):
        self.assertTrue(self.shell.execute("sched mlfq").startswith("GANTT: [0-A-4] [4-B-7] [7-A-17]\n"))

    def test_planted_faults(self):
        cases = {
            "sched mlfq 4": "ERR E03: algorithm 'mlfq' takes no quantum, got '4'",
            "sched mlfq --preempt": "ERR E03: flag '--preempt' only works with priority",
            "sched MLFQ": "ERR E09: unknown algorithm 'MLFQ' (fcfs sjf srtf rr priority mlfq)",
        }
        for line, expected in cases.items():
            self.assertEqual(self.shell.execute(line), expected, line)


if __name__ == "__main__":
    unittest.main()
