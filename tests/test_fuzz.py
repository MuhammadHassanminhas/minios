import random
import re
import tempfile
import unittest
from pathlib import Path

from tests.test_entry import run_minios

NUMBERS = ["0", "1", "2", "3", "4", "5", "7", "9", "100", "4096", "9000", "-1", "x", "1.5", "", "99999999999999999999"]
FILES = ["workloads/sample.csv", "workloads/starve.csv", "workloads/bankers.txt", "workloads/detect.txt", "workloads/detect_deadlock.txt", "nofile.csv", "workloads/bad_empty.csv"]
WORDS = {
    "help": [[], ["x"]],
    "load": [["F"], [], ["F", "F"]],
    "ps": [[], ["N"], ["--tree"]],
    "spawn": [["A", "N", "N", "N"], ["A", "N", "N"], ["", "N", "N", "N"]],
    "kill": [["N"], []],
    "fork": [["N"], [], ["N", "N"]],
    "log": [[], ["N"]],
    "reset": [[], ["N"]],
    "sched": [["fcfs"], ["sjf"], ["srtf"], ["priority"], ["mlfq"], ["fcfs", "--animate"], ["rr", "N", "--animate"], ["priority", "--preempt", "--aging"], ["rr", "N"], ["rr"], ["lifo"], ["fcfs", "N"]],
    "sync": [["bounded-buffer", "N"], ["philosophers", "N"], ["race", "N"], ["readers"], []],
    "bankers": [["F"], []],
    "request": [["N", "N", "N", "N"], ["N", "N"], ["N"]],
    "mem": [[], ["init", "N"], ["init"], ["N"]],
    "malloc": [["N", "N", "first"], ["N", "N", "best"], ["N", "N", "worst"], ["N", "N", "next"], ["N"]],
    "free": [["N"], []],
    "pagesize": [["N"], []],
    "pagetable": [["N", "N", "N", "N"], ["N"]],
    "translate": [["N", "N"], ["N"]],
    "tlb": [["N", "N", "N", "N"], ["N", "N"], ["N"]],
    "detect": [["F"], [], ["F", "N"]],
    "pagerep": [["fifo", "N", "N", "N"], ["all", "N", "N"], ["lru", "N"], ["opt", "N", "N", "N"], ["lifo", "N", "N"]],
    "advise": [["F"], []],
    "shed": [[]],
    "": [[]],
}
TRAPS = ["a" * 5000, "load\tworkloads/sample.csv", "   ps   ", "spawn é 0 1 1", "kill ٣", "mem init \x00", "​"]
KNOWN = [
    r"ERR E(0[1-9]|1[0-2]): .+",
    r"LOADED \d+ processes from .+",
    r"SPAWNED \S+ as pid \d+",
    r"KILLED pid \d+",
    r"FORKED pid \d+ as pid \d+",
    r"LOG: empty",
    r"\d+: pid \d+ (-|NEW|READY|RUNNING|WAITING|TERMINATED) -> (NEW|READY|RUNNING|WAITING|TERMINATED) \((load|spawn|kill|fork|sched)\)",
    r"( {2})*\d+ \S+ (NEW|READY|RUNNING|WAITING|TERMINATED)",
    r"RESET",
    r"PID  NAME  STATE +ARR  BURST REM  PRIO FIRST FINISH",
    r"\d+ +\S+ +(NEW|READY|RUNNING|WAITING|TERMINATED) +\d+ +\d+ +\d+ +\d+ +(\d+|-) +(\d+|-)",
    r"GANTT:( \[\d+-\S+-\d+\])+",
    r"PID  CT   TAT  WT   RT",
    r"\S+ +\d+ +\d+ +\d+ +\d+",
    r"AVG_WT=\d+\.\d\d AVG_TAT=\d+\.\d\d AVG_RT=\d+\.\d\d CPU_UTIL=\d+\.\d\d% THROUGHPUT=\d+\.\d\d SWITCHES=\d+",
    r"\S.*  - .+",
    r"NEED",
    r"P\d+( \d+)+",
    r"SAFE: <P\d+(,P\d+)*>",
    r"UNSAFE",
    r"NO DEADLOCK: (P\d+(,P\d+)*)?",
    r"DEADLOCKED: P\d+(,P\d+)*",
    r"P\d+ -> P\d+",
    r"GRANTED|DENIED \((exceeds need|insufficient available|unsafe state)\)",
    r"MEMORY \d+ KB",
    r"(ALLOCATED|FREED) P\d+ \[\d+-\d+\]",
    r"\[\d+-\d+\] (P\d+|HOLE)",
    r"EXTERNAL_FRAG=\d+ KB LARGEST_HOLE=\d+ KB",
    r"PAGESIZE \d+",
    r" +\d+( +\d+)*",
    r"\S+ +[#. ]*[#.]",
    r"PAGETABLE P\d+( \d+)+",
    r"PAGE=\d+ OFFSET=\d+ FRAME=\d+ PHYSICAL=\d+",
    r"INVALID: page beyond page table",
    r"(FIFO|LRU|OPT) faults=\d+",
    r"(HIT|MISS) PAGE=\d+ OFFSET=\d+ FRAME=\d+ PHYSICAL=\d+",
    r"MISS INVALID: page beyond page table",
    r"TLB: hits=\d+ misses=\d+ ratio=\d\.\d\d EAT=\d+\.\d\d ns",
    r"\[\d+ ms\] \S+ (PRODUCE|CONSUME|WAIT|PICKUP|PUTDOWN|EAT) .+",
    r"BUFFER: produced=\d+ consumed=\d+ max_count=\d+ size=5",
    r"MEALS:( P\d+=\d+)+",
    r"ALL_ATE: \d+ of \d+",
    r"PROFILE: jobs=\d+ .+ class=(interactive|cpu-heavy|mixed)",
    r"RANK BY AVG_(RT|TAT|WT) .+",
    r"(FCFS|SJF|SRTF|Priority|RR q=\d+) AVG_WT=.+",
    r"(RECOMMEND|RUNNER_UP|TRADE_OFF|STARVATION RISK): .+",
]
PATTERN = re.compile("|".join(f"(?:{form})" for form in KNOWN))


def fill(word, rng):
    if word == "N":
        return rng.choice(NUMBERS)
    if word == "F":
        return rng.choice(FILES)
    if word == "A":
        return rng.choice(["A", "job", "P9"])
    return word


def random_lines(seed, count):
    rng = random.Random(seed)
    lines = []
    for _ in range(count):
        if rng.random() < 0.03:
            lines.append(rng.choice(TRAPS))
            continue
        command = rng.choice(list(WORDS))
        args = [fill(word, rng) for word in rng.choice(WORDS[command])]
        lines.append(" ".join([command] + args))
    return lines


def run_script(lines):
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / "fuzz.txt"
        script.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return run_minios("--script", str(script))


class FuzzTest(unittest.TestCase):
    def check_run(self, seed):
        lines = random_lines(seed, 500) + ["exit"]
        result = run_script(lines)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        output = result.stdout.split("\n")
        self.assertEqual(output[-1], "")
        prompts = [line for line in output if line.startswith("minios> ")]
        self.assertEqual(len(prompts), 501)
        unknown = [line for line in output[:-1] if not line.startswith("minios> ")]
        unknown = [line for line in unknown if not PATTERN.fullmatch(line)]
        self.assertEqual(unknown, [], f"seed {seed}")
        return output

    def test_500_random_lines_never_crash_seed_1(self):
        output = self.check_run(1)
        self.assertTrue(any(line.startswith("ERR E") for line in output))
        self.assertFalse(any(line.startswith("ERR E99") for line in output))

    def test_500_random_lines_never_crash_seed_2(self):
        self.check_run(2)

    def test_generator_reaches_success_lines(self):
        output = "\n".join(self.check_run(4))
        for form in ("LOADED", "GANTT", "SAFE", "MEMORY", "PAGESIZE", "PROFILE", "MEALS", "DEADLOCK"):
            self.assertIn(form, output)

    def test_pattern_rejects_unknown_lines(self):
        for line in ("Traceback (most recent call last):", "ERR E99: internal error: X", "ok", "None"):
            self.assertIsNone(PATTERN.fullmatch(line), line)


if __name__ == "__main__":
    unittest.main()
