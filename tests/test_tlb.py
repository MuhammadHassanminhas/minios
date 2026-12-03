import random
import unittest

from minios.errors import MiniOSError
from minios.memory import Paging, format_tlb, tlb_run
from minios.shell import Shell

ORACLE_TABLE = [5, 6, 7, 8, 9]
ORACLE_ADDRESSES = [0, 4096, 8192, 100, 12288, 16384, 200, 4200, 9000]
ORACLE_TEXT = (
    "MISS PAGE=0 OFFSET=0 FRAME=5 PHYSICAL=20480\n"
    "MISS PAGE=1 OFFSET=0 FRAME=6 PHYSICAL=24576\n"
    "MISS PAGE=2 OFFSET=0 FRAME=7 PHYSICAL=28672\n"
    "HIT PAGE=0 OFFSET=100 FRAME=5 PHYSICAL=20580\n"
    "MISS PAGE=3 OFFSET=0 FRAME=8 PHYSICAL=32768\n"
    "MISS PAGE=4 OFFSET=0 FRAME=9 PHYSICAL=36864\n"
    "HIT PAGE=0 OFFSET=200 FRAME=5 PHYSICAL=20680\n"
    "MISS PAGE=1 OFFSET=104 FRAME=6 PHYSICAL=24680\n"
    "MISS PAGE=2 OFFSET=808 FRAME=7 PHYSICAL=29480\n"
    "TLB: hits=2 misses=7 ratio=0.22 EAT=187.78 ns"
)


def reference_hits(pages, size=4):
    last_used = {}
    pattern = []
    for time, page in enumerate(pages):
        if page in last_used:
            pattern.append(True)
        else:
            pattern.append(False)
            if len(last_used) == size:
                del last_used[min(last_used, key=last_used.get)]
        last_used[page] = time
    return pattern


class OracleTests(unittest.TestCase):
    def test_task_oracle_is_byte_exact(self):
        self.assertEqual(format_tlb(tlb_run(4096, ORACLE_TABLE, ORACLE_ADDRESSES)), ORACLE_TEXT)

    def test_oracle_numbers(self):
        report = tlb_run(4096, ORACLE_TABLE, ORACLE_ADDRESSES)
        self.assertEqual((report.hits, report.misses), (2, 7))
        self.assertAlmostEqual(report.eat_ns, (2 * 110 + 7 * 210) / 9)

    def test_eighty_percent_hit_ratio_gives_130_ns(self):
        report = tlb_run(100, [2], [0, 1, 2, 3, 4])
        self.assertEqual(format_tlb(report).splitlines()[-1], "TLB: hits=4 misses=1 ratio=0.80 EAT=130.00 ns")


class HandComputedEdgeTests(unittest.TestCase):
    def test_single_address_is_one_miss(self):
        self.assertEqual(format_tlb(tlb_run(10, [3], [7])).splitlines()[-1], "TLB: hits=0 misses=1 ratio=0.00 EAT=210.00 ns")

    def test_same_page_repeated(self):
        report = tlb_run(10, [3], [0, 1, 2, 9])
        self.assertEqual([lookup.hit for lookup in report.lookups], [False, True, True, True])
        self.assertEqual(format_tlb(report).splitlines()[-1], "TLB: hits=3 misses=1 ratio=0.75 EAT=135.00 ns")

    def test_five_pages_in_a_cycle_always_miss(self):
        report = tlb_run(1, [0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 0, 1, 2])
        self.assertEqual(report.hits, 0)

    def test_lru_keeps_recently_used_page(self):
        report = tlb_run(1, [0, 1, 2, 3, 4], [0, 1, 2, 3, 0, 4, 0, 1])
        self.assertEqual([lookup.hit for lookup in report.lookups], [False] * 4 + [True, False, True, False])

    def test_invalid_address_is_a_miss_and_not_cached(self):
        report = tlb_run(10, [3], [0, 15, 15, 0])
        self.assertEqual([lookup.hit for lookup in report.lookups], [False, False, False, True])
        self.assertEqual(format_tlb(report).splitlines()[1], "MISS INVALID: page beyond page table")

    def test_invalid_address_does_not_evict_a_valid_page(self):
        report = tlb_run(10, [1, 2, 3, 4], [0, 10, 20, 30, 90, 0])
        self.assertEqual([lookup.hit for lookup in report.lookups], [False] * 5 + [True])
        report = tlb_run(10, [1, 2, 3, 4, 5], [0, 10, 20, 30, 90, 40, 0])
        self.assertEqual([lookup.hit for lookup in report.lookups], [False] * 7)

    def test_each_run_starts_with_an_empty_tlb(self):
        paging = Paging()
        paging.set_page_size(4096)
        paging.set_table(1, ORACLE_TABLE)
        first = format_tlb(paging.tlb(1, ORACLE_ADDRESSES))
        self.assertEqual(format_tlb(paging.tlb(1, ORACLE_ADDRESSES)), first)


class IndependentRecomputationTests(unittest.TestCase):
    def test_random_runs_agree_with_reference(self):
        rng = random.Random(25)
        for _ in range(300):
            size = rng.randint(1, 64)
            table = [rng.randint(0, 50) for _ in range(rng.randint(1, 8))]
            addresses = [rng.randint(0, size * len(table) - 1) for _ in range(rng.randint(1, 25))]
            report = tlb_run(size, table, addresses)
            pages = [address // size for address in addresses]
            self.assertEqual([lookup.hit for lookup in report.lookups], reference_hits(pages))
            hits = sum(reference_hits(pages))
            self.assertAlmostEqual(report.eat_ns, (hits * 110 + (len(pages) - hits) * 210) / len(pages))


class ErrorTests(unittest.TestCase):
    def test_core_needs_an_address(self):
        with self.assertRaises(MiniOSError) as caught:
            tlb_run(10, [1], [])
        self.assertEqual(caught.exception.code, "E03")

    def test_shell_planted_faults(self):
        shell = Shell()
        cases = [
            ("tlb 1 0", "ERR E06: page size not set (use pagesize <bytes>)"),
            ("pagesize 4096", "PAGESIZE 4096"),
            ("tlb 1 0", "ERR E06: no page table for pid 1 (use pagetable <pid> <f0 f1 ...>)"),
            ("pagetable 1 5 6 7 8 9", "PAGETABLE P1 5 6 7 8 9"),
            ("tlb", "ERR E02: usage: tlb <pid> <logical...>"),
            ("tlb 1", "ERR E02: usage: tlb <pid> <logical...>"),
            ("tlb x 0", "ERR E03: pid must be an integer >= 0, got 'x'"),
            ("tlb 1 0 -5", "ERR E03: logical address must be an integer >= 0, got '-5'"),
            ("tlb 1 0 1.5", "ERR E03: logical address must be an integer >= 0, got '1.5'"),
            ("tlb 2 0", "ERR E06: no page table for pid 2 (use pagetable <pid> <f0 f1 ...>)"),
            ("tlb 1 " + " ".join(map(str, ORACLE_ADDRESSES)), ORACLE_TEXT),
        ]
        for line, expected in cases:
            self.assertEqual(shell.execute(line), expected, line)

    def test_reset_clears_tables(self):
        shell = Shell()
        for line in ("pagesize 10", "pagetable 1 3", "reset"):
            shell.execute(line)
        self.assertEqual(shell.execute("tlb 1 0"), "ERR E06: page size not set (use pagesize <bytes>)")


if __name__ == "__main__":
    unittest.main()
