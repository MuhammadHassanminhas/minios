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


if __name__ == "__main__":
    unittest.main()
