import unittest
from collections import namedtuple

from minios import scheduler

Proc = namedtuple("Proc", "pid name arrival burst priority")


def make(*rows):
    return [Proc(row[0], f"P{row[0]}", row[1], row[2], row[3] if len(row) > 3 else 1) for row in rows]


SAMPLE = make((1, 0, 5, 2), (2, 1, 3, 1), (3, 2, 8, 4), (4, 3, 6, 3))


def gantt(procs):
    trace = scheduler.run_ticks(procs, "fcfs")
    return [(s.start, s.name, s.end) for s in scheduler.build_gantt(trace, procs)]


class FcfsEngineTest(unittest.TestCase):
    def test_sample_gantt(self):
        self.assertEqual(gantt(SAMPLE), [(0, "P1", 5), (5, "P2", 8), (8, "P3", 16), (16, "P4", 22)])

    def test_leading_and_middle_idle(self):
        self.assertEqual(
            gantt(make((1, 4, 2), (2, 0, 1), (3, 10, 3))),
            [(0, "P2", 1), (1, "IDLE", 4), (4, "P1", 6), (6, "IDLE", 10), (10, "P3", 13)],
        )

    def test_tie_earlier_arrival_then_lower_pid(self):
        self.assertEqual(gantt(make((2, 1, 2), (1, 1, 2), (3, 0, 4))), [(0, "P3", 4), (4, "P1", 6), (6, "P2", 8)])

    def test_trace_records_ready_order_and_events(self):
        trace = scheduler.run_ticks(SAMPLE, "fcfs")
        self.assertEqual(len(trace), 22)
        self.assertEqual((trace[3].running, trace[3].ready), (1, [2, 3, 4]))
        self.assertEqual(trace[4].events, [{"pid": 1, "from": "RUNNING", "to": "TERMINATED"}])
        self.assertEqual(trace[5].events, [{"pid": 2, "from": "READY", "to": "RUNNING"}])

    def test_tie_reason(self):
        trace = scheduler.run_ticks(make((1, 0, 1), (2, 0, 1)), "fcfs")
        self.assertEqual(trace[0].reason, "tie: lower pid")


GOLDEN_FCFS = "\n".join(
    [
        "GANTT: [0-P1-5] [5-P2-8] [8-P3-16] [16-P4-22]",
        "PID  CT   TAT  WT   RT",
        "P1   5    5    0    0",
        "P2   8    7    4    4",
        "P3   16   14   6    6",
        "P4   22   19   13   13",
        "AVG_WT=5.75 AVG_TAT=11.25 AVG_RT=5.75 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=3",
    ]
)


def report(procs):
    return scheduler.format_schedule(scheduler.simulate(procs, "fcfs")).split("\n")


class FcfsReportTest(unittest.TestCase):
    def test_sample_is_byte_exact(self):
        self.assertEqual("\n".join(report(SAMPLE)), GOLDEN_FCFS)

    def test_idle_before_first_arrival(self):
        lines = report(make((1, 2, 3)))
        self.assertEqual(lines[0], "GANTT: [0-IDLE-2] [2-P1-5]")
        self.assertEqual(lines[-1], "AVG_WT=0.00 AVG_TAT=3.00 AVG_RT=0.00 CPU_UTIL=60.00% THROUGHPUT=0.20 SWITCHES=0")

    def test_all_arrive_at_once(self):
        lines = report(make((1, 0, 3), (2, 0, 1), (3, 0, 2)))
        self.assertEqual(lines[0], "GANTT: [0-P1-3] [3-P2-4] [4-P3-6]")
        self.assertEqual(lines[-1], "AVG_WT=2.33 AVG_TAT=4.33 AVG_RT=2.33 CPU_UTIL=100.00% THROUGHPUT=0.50 SWITCHES=2")

    def test_two_idle_gaps_rows_in_pid_order(self):
        lines = report(make((1, 4, 2), (2, 0, 1), (3, 10, 3)))
        self.assertEqual(lines[2:5], ["P1   6    2    0    0", "P2   1    1    0    0", "P3   13   3    0    0"])
        self.assertEqual(lines[-1], "AVG_WT=0.00 AVG_TAT=2.00 AVG_RT=0.00 CPU_UTIL=46.15% THROUGHPUT=0.23 SWITCHES=2")

    def test_ties(self):
        lines = report(make((2, 1, 2), (1, 1, 2), (3, 0, 4)))
        self.assertEqual(lines[-1], "AVG_WT=2.67 AVG_TAT=5.33 AVG_RT=2.67 CPU_UTIL=100.00% THROUGHPUT=0.38 SWITCHES=2")

    def test_long_value_keeps_one_space(self):
        self.assertEqual(report(make((1, 0, 10000)))[2], "P1   10000 10000 0    0")

    def test_input_processes_are_not_changed(self):
        procs = make((1, 0, 2))
        scheduler.simulate(procs, "fcfs")
        self.assertEqual(procs, make((1, 0, 2)))

    def test_switches_skip_idle(self):
        seg = scheduler.Segment
        gap = [seg(0, 1, 1, "P1"), seg(1, 2, None, "IDLE"), seg(2, 3, 1, "P1"), seg(3, 4, 2, "P2")]
        self.assertEqual(scheduler.count_switches(gap), 1)


GOLDEN_NONPREEMPTIVE = "\n".join(
    [
        "GANTT: [0-P1-5] [5-P2-8] [8-P4-14] [14-P3-22]",
        "PID  CT   TAT  WT   RT",
        "P1   5    5    0    0",
        "P2   8    7    4    4",
        "P3   22   20   12   12",
        "P4   14   11   5    5",
        "AVG_WT=5.25 AVG_TAT=10.75 AVG_RT=5.25 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=3",
    ]
)

MIXED = make((1, 2, 4, 3), (2, 3, 2, 5), (3, 3, 2, 1), (4, 20, 1, 2), (5, 4, 1, 5))


def full(procs, algo):
    return scheduler.format_schedule(scheduler.simulate(procs, algo))


class NonPreemptiveTest(unittest.TestCase):
    def test_sjf_sample_is_byte_exact(self):
        self.assertEqual(full(SAMPLE, "sjf"), GOLDEN_NONPREEMPTIVE)

    def test_priority_sample_is_byte_exact(self):
        self.assertEqual(full(SAMPLE, "priority"), GOLDEN_NONPREEMPTIVE)

    def test_sjf_mixed_with_idle(self):
        lines = full(MIXED, "sjf").split("\n")
        self.assertEqual(lines[0], "GANTT: [0-IDLE-2] [2-P1-6] [6-P5-7] [7-P2-9] [9-P3-11] [11-IDLE-20] [20-P4-21]")
        self.assertEqual(lines[-1], "AVG_WT=2.40 AVG_TAT=4.40 AVG_RT=2.40 CPU_UTIL=47.62% THROUGHPUT=0.24 SWITCHES=4")

    def test_priority_mixed_with_idle(self):
        lines = full(MIXED, "priority").split("\n")
        self.assertEqual(lines[0], "GANTT: [0-IDLE-2] [2-P1-6] [6-P3-8] [8-P2-10] [10-P5-11] [11-IDLE-20] [20-P4-21]")
        self.assertEqual(lines[-1], "AVG_WT=2.80 AVG_TAT=4.80 AVG_RT=2.80 CPU_UTIL=47.62% THROUGHPUT=0.24 SWITCHES=4")

    def test_same_key_same_arrival_lower_pid_first(self):
        for algo in ("sjf", "priority"):
            trace = scheduler.run_ticks(make((2, 0, 3), (1, 0, 3)), algo)
            self.assertEqual((trace[0].running, trace[0].reason), (1, "tie: lower pid"), algo)

    def test_same_key_earlier_arrival_first(self):
        for algo in ("sjf", "priority"):
            trace = scheduler.run_ticks(make((3, 0, 4, 0), (2, 1, 2, 1), (1, 2, 2, 1)), algo)
            self.assertEqual((trace[4].running, trace[4].reason), (2, "tie: earlier arrival"), algo)

    def test_running_job_is_not_preempted(self):
        for algo in ("sjf", "priority"):
            trace = scheduler.run_ticks(make((1, 0, 5, 9), (2, 1, 1, 0)), algo)
            self.assertEqual([tick.running for tick in trace], [1, 1, 1, 1, 1, 2], algo)


GOLDEN_SRTF = "\n".join(
    [
        "GANTT: [0-P1-1] [1-P2-4] [4-P1-8] [8-P4-14] [14-P3-22]",
        "PID  CT   TAT  WT   RT",
        "P1   8    8    3    0",
        "P2   4    3    0    0",
        "P3   22   20   12   12",
        "P4   14   11   5    5",
        "AVG_WT=5.00 AVG_TAT=10.50 AVG_RT=4.25 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=4",
    ]
)

GAPPY = make((1, 2, 7), (2, 4, 4), (3, 5, 1), (4, 7, 4), (5, 25, 2))


class SrtfTest(unittest.TestCase):
    def test_sample_is_byte_exact(self):
        self.assertEqual(full(SAMPLE, "srtf"), GOLDEN_SRTF)

    def test_mixed_with_idle(self):
        lines = full(GAPPY, "srtf").split("\n")
        self.assertEqual(
            lines[0],
            "GANTT: [0-IDLE-2] [2-P1-4] [4-P2-5] [5-P3-6] [6-P2-9] [9-P4-13] [13-P1-18] [18-IDLE-25] [25-P5-27]",
        )
        self.assertEqual(lines[-1], "AVG_WT=2.40 AVG_TAT=6.00 AVG_RT=0.40 CPU_UTIL=66.67% THROUGHPUT=0.19 SWITCHES=6")

    def test_equal_remaining_does_not_preempt(self):
        trace = scheduler.run_ticks(make((1, 0, 4), (2, 2, 2)), "srtf")
        self.assertEqual([tick.running for tick in trace], [1, 1, 1, 1, 2, 2])
        self.assertEqual(trace[2].reason, "running")
        self.assertEqual(trace[2].events, [{"pid": 2, "from": "NEW", "to": "READY"}])

    def test_preemption_is_recorded(self):
        tick = scheduler.run_ticks(SAMPLE, "srtf")[1]
        self.assertEqual((tick.running, tick.ready, tick.reason), (2, [1], "preempt: shorter remaining"))
        self.assertIn({"pid": 1, "from": "RUNNING", "to": "READY"}, tick.events)


GOLDEN_RR4 = "\n".join(
    [
        "GANTT: [0-P1-4] [4-P2-7] [7-P3-11] [11-P4-15] [15-P1-16] [16-P3-20] [20-P4-22]",
        "PID  CT   TAT  WT   RT",
        "P1   16   16   11   0",
        "P2   7    6    3    3",
        "P3   20   18   10   5",
        "P4   22   19   13   8",
        "AVG_WT=9.25 AVG_TAT=14.75 AVG_RT=4.00 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=6",
    ]
)

C5_CASE = make((1, 0, 4), (2, 2, 2))


def lines_of(procs, quantum):
    return scheduler.format_schedule(scheduler.simulate(procs, "rr", quantum)).split("\n")


class RoundRobinTest(unittest.TestCase):
    def test_sample_quantum_4_is_byte_exact(self):
        self.assertEqual("\n".join(lines_of(SAMPLE, 4)), GOLDEN_RR4)

    def test_arrival_at_quantum_end_goes_before_preempted(self):
        self.assertEqual(lines_of(C5_CASE, 2)[0], "GANTT: [0-P1-2] [2-P2-4] [4-P1-6]")
        tick = scheduler.run_ticks(C5_CASE, "rr", 2)[2]
        self.assertEqual((tick.running, tick.ready, tick.reason), (2, [1], "quantum expired"))

    def test_quantum_1_single_process_is_one_segment(self):
        lines = lines_of(make((1, 0, 5)), 1)
        self.assertEqual(lines[0], "GANTT: [0-P1-5]")
        self.assertTrue(lines[-1].endswith("SWITCHES=0"))

    def test_quantum_1_alternates(self):
        self.assertEqual(lines_of(C5_CASE, 1)[0], "GANTT: [0-P1-2] [2-P2-3] [3-P1-4] [4-P2-5] [5-P1-6]")

    def test_all_arrive_at_once_in_pid_order(self):
        self.assertEqual(
            lines_of(make((2, 0, 2), (1, 0, 2), (3, 0, 2)), 2)[0], "GANTT: [0-P1-2] [2-P2-4] [4-P3-6]"
        )

    def test_mixed_with_idle(self):
        lines = lines_of(GAPPY, 2)
        self.assertEqual(
            lines[0],
            "GANTT: [0-IDLE-2] [2-P1-4] [4-P2-6] [6-P1-8] [8-P3-9] [9-P2-11] [11-P4-13] [13-P1-15] "
            "[15-P4-17] [17-P1-18] [18-IDLE-25] [25-P5-27]",
        )
        self.assertEqual(lines[-1], "AVG_WT=4.20 AVG_TAT=7.80 AVG_RT=1.40 CPU_UTIL=66.67% THROUGHPUT=0.19 SWITCHES=9")

    def test_quantum_is_stored_and_required(self):
        self.assertEqual(scheduler.simulate(SAMPLE, "rr", 4).quantum, 4)
        for bad in (None, 0):
            with self.assertRaises(ValueError):
                scheduler.simulate(SAMPLE, "rr", bad)


if __name__ == "__main__":
    unittest.main()
