import random
import unittest

from minios import bench

WORKLOADS = ("cpu_heavy", "interactive", "mixed")
SEEDS = range(1, 11)


def every_workload():
    return [(name, seed, bench.generate(name, seed)) for name in WORKLOADS for seed in SEEDS]


class GeneratorTest(unittest.TestCase):
    def test_fifty_processes_with_contract_fields(self):
        for name, seed, procs in every_workload():
            self.assertEqual([p.pid for p in procs], list(range(1, 51)), (name, seed))
            self.assertTrue(all(p.name == f"P{p.pid}" for p in procs))

    def test_arrivals_start_at_zero_and_never_decrease(self):
        for name, seed, procs in every_workload():
            arrivals = [p.arrival for p in procs]
            self.assertEqual(arrivals[0], 0, (name, seed))
            self.assertEqual(arrivals, sorted(arrivals), (name, seed))
            self.assertTrue(all(type(a) is int for a in arrivals))

    def test_burst_and_priority_ranges(self):
        allowed = {"cpu_heavy": set(range(20, 61)), "interactive": set(range(1, 7))}
        allowed["mixed"] = allowed["cpu_heavy"] | allowed["interactive"]
        for name, seed, procs in every_workload():
            self.assertTrue({p.burst for p in procs} <= allowed[name], (name, seed))
            self.assertTrue({p.priority for p in procs} <= set(range(10)), (name, seed))

    def test_mixed_is_about_eighty_percent_short(self):
        bursts = [p.burst for seed in SEEDS for p in bench.generate("mixed", seed)]
        share = sum(b <= 6 for b in bursts) / len(bursts)
        self.assertTrue(0.74 <= share <= 0.86, share)

    def test_seed_reproduces_and_global_random_is_untouched(self):
        random.seed(99)
        before = random.getstate()
        self.assertEqual(bench.generate("mixed", 3), bench.generate("mixed", 3))
        self.assertNotEqual(bench.generate("mixed", 3), bench.generate("mixed", 4))
        self.assertEqual(random.getstate(), before)


if __name__ == "__main__":
    unittest.main()
