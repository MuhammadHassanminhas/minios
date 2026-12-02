import unittest
from collections import namedtuple

from minios import scheduler

Proc = namedtuple("Proc", "pid name arrival burst priority")


def make(*rows):
    return [Proc(pid, f"P{pid}", arrival, burst, 1) for pid, arrival, burst in rows]


SAMPLE = make((1, 0, 5), (2, 1, 3), (3, 2, 8), (4, 3, 6))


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


if __name__ == "__main__":
    unittest.main()
