import tempfile
import unittest
from pathlib import Path

from minios import advisor, errors, pcb

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "workloads" / "sample.csv"
STARVE = ROOT / "workloads" / "starve.csv"
SAMPLE_TABLE = [
    (5.75, 11.25, 5.75, 3, 13),
    (5.25, 10.75, 5.25, 3, 12),
    (5.00, 10.50, 4.25, 4, 12),
    (5.25, 10.75, 5.25, 3, 12),
    (9.25, 14.75, 0.75, 20, 12),
    (9.75, 15.25, 2.00, 11, 12),
    (9.25, 14.75, 4.00, 6, 13),
    (5.75, 11.25, 5.75, 3, 13),
    (5.75, 11.25, 5.75, 3, 13),
]
STARVE_TABLE = [
    (9.54, 11.73, 9.54, 40, 10),
    (1.93, 4.12, 1.93, 40, 79),
    (1.93, 4.12, 1.93, 40, 79),
    (1.93, 4.12, 1.93, 40, 79),
    (11.49, 13.68, 4.93, 89, 39),
    (8.76, 10.95, 8.07, 44, 29),
    (9.24, 11.44, 8.85, 42, 17),
    (9.54, 11.73, 9.29, 41, 11),
    (9.54, 11.73, 9.54, 40, 10),
]


def table(path):
    rows = advisor.evaluate(advisor.load_workload(path))
    return [
        (round(r["avg_wt"], 2), round(r["avg_tat"], 2), round(r["avg_rt"], 2), r["switches"], r["max_wt"])
        for r in rows
    ]


def bursts(*values):
    return [pcb.PCB(pid, f"P{pid}", 0, burst, 0) for pid, burst in enumerate(values, 1)]


class ProfileTest(unittest.TestCase):
    def test_sample_profile(self):
        p = advisor.profile_workload(advisor.load_workload(SAMPLE))
        self.assertEqual((p.jobs, p.mean_burst, round(p.std_burst, 2)), (4, 5.5, 1.8))
        self.assertEqual((p.short_share, p.mean_gap, p.all_at_once), (1.0, 1.0, False))

    def test_class_boundaries(self):
        for values, want in (
            ((10,) * 9 + (11,), "interactive"),
            ((10,) * 8 + (11,) * 2, "mixed"),
            ((10,) * 2 + (11,) * 8, "mixed"),
            ((10,) + (11,) * 9, "cpu-heavy"),
        ):
            self.assertEqual(advisor.classify(advisor.profile_workload(bursts(*values))), want, values)

    def test_single_process(self):
        p = advisor.profile_workload(bursts(3))
        self.assertEqual((p.std_burst, p.mean_gap, p.all_at_once), (0.0, 0.0, True))

    def test_header_only_file_is_e06_and_missing_file_is_e04(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.csv"
            path.write_text("pid,name,arrival,burst,priority\n", encoding="utf-8")
            for target, code in ((path, "E06"), (Path(folder) / "none.csv", "E04")):
                with self.assertRaises(errors.MiniOSError) as caught:
                    advisor.load_workload(target)
                self.assertEqual(caught.exception.code, code)


class EvaluateTest(unittest.TestCase):
    def test_sample_matches_the_fixed_table(self):
        self.assertEqual(table(SAMPLE), SAMPLE_TABLE)

    def test_starve_matches_the_fixed_table(self):
        self.assertEqual(table(STARVE), STARVE_TABLE)


SAMPLE_TEXT = "\n".join(
    [
        "PROFILE: jobs=4 mean_burst=5.50 std_burst=1.80 short_share=1.00 mean_gap=1.00 class=interactive",
        "RANK BY AVG_RT (switch cap 12, fairness cap max_wt <= 24)",
        "RR q=1 AVG_WT=9.25 AVG_TAT=14.75 AVG_RT=0.75 SWITCHES=20 MAX_WT=12 DROPPED: 20 switches (> cap 12)",
        "RR q=2 AVG_WT=9.75 AVG_TAT=15.25 AVG_RT=2.00 SWITCHES=11 MAX_WT=12",
        "RR q=4 AVG_WT=9.25 AVG_TAT=14.75 AVG_RT=4.00 SWITCHES=6 MAX_WT=13",
        "SRTF AVG_WT=5.00 AVG_TAT=10.50 AVG_RT=4.25 SWITCHES=4 MAX_WT=12",
        "SJF AVG_WT=5.25 AVG_TAT=10.75 AVG_RT=5.25 SWITCHES=3 MAX_WT=12",
        "Priority AVG_WT=5.25 AVG_TAT=10.75 AVG_RT=5.25 SWITCHES=3 MAX_WT=12",
        "FCFS AVG_WT=5.75 AVG_TAT=11.25 AVG_RT=5.75 SWITCHES=3 MAX_WT=13",
        "RR q=8 AVG_WT=5.75 AVG_TAT=11.25 AVG_RT=5.75 SWITCHES=3 MAX_WT=13",
        "RR q=16 AVG_WT=5.75 AVG_TAT=11.25 AVG_RT=5.75 SWITCHES=3 MAX_WT=13",
        "RECOMMEND: RR q=2 (AVG_RT=2.00)",
        "RUNNER_UP: RR q=4 (AVG_RT=4.00)",
        "TRADE_OFF: RR q=1 has AVG_RT=0.75 but 20 switches (> cap 12)",
    ]
)


def advice_for(procs):
    return advisor.advise(procs)


class DecisionTest(unittest.TestCase):
    def test_sample_report_is_exact(self):
        self.assertEqual(advisor.format_advice(advice_for(advisor.load_workload(SAMPLE))), SAMPLE_TEXT)

    def test_starve_recommendation_and_risks(self):
        text = advisor.format_advice(advice_for(advisor.load_workload(STARVE))).split("\n")
        self.assertIn("RECOMMEND: RR q=4 (AVG_RT=8.85)", text)
        self.assertIn("RUNNER_UP: RR q=8 (AVG_RT=9.29)", text)
        self.assertIn("TRADE_OFF: SJF has AVG_RT=1.93 but max WT 79 (> cap 20)", text)
        self.assertEqual(
            [line for line in text if line.startswith("STARVATION RISK")],
            [
                "STARVATION RISK: SJF max WT=79 vs best 10",
                "STARVATION RISK: SRTF max WT=79 vs best 10",
                "STARVATION RISK: Priority max WT=79 vs best 10",
                "STARVATION RISK: RR q=1 max WT=39 vs best 10",
                "STARVATION RISK: RR q=2 max WT=29 vs best 10",
            ],
        )

    def test_metric_follows_the_class(self):
        self.assertEqual(advice_for(bursts(30, 40, 25)).metric, "avg_tat")
        self.assertEqual(advice_for(bursts(3, 40, 2)).metric, "avg_wt")

    def test_trade_off_when_the_best_policy_is_kept(self):
        advice = advice_for(bursts(4))
        self.assertEqual((advice.recommend["algo"], advice.runner_up["algo"]), ("fcfs", "sjf"))
        self.assertEqual(advice.trade_off, "FCFS max WT=0 vs fairest FCFS max WT=0")

    def test_input_is_not_changed(self):
        procs = advisor.load_workload(SAMPLE)
        before = pcb.format_table(procs)
        advice_for(procs)
        self.assertEqual(pcb.format_table(procs), before)


if __name__ == "__main__":
    unittest.main()
