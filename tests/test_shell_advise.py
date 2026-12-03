import tempfile
import unittest
from pathlib import Path

from minios.shell import Shell
from tests.test_advisor import SAMPLE_TEXT
from tests.test_entry import run_minios

WORKLOADS = Path(__file__).resolve().parent.parent / "workloads"


class AdviseScriptTest(unittest.TestCase):
    def test_sample_through_script_equals_the_advisor_oracle(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "demo.txt"
            script.write_text("advise workloads/sample.csv\n", encoding="utf-8")
            result = run_minios("--script", str(script))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "minios> advise workloads/sample.csv\n" + SAMPLE_TEXT + "\n")


class AdviseCommandTest(unittest.TestCase):
    def test_starve_recommends_rr_q4_with_starvation_risks(self):
        lines = Shell().execute("advise workloads/starve.csv").split("\n")
        self.assertIn("RECOMMEND: RR q=4 (AVG_RT=8.85)", lines)
        self.assertIn("RUNNER_UP: RR q=8 (AVG_RT=9.29)", lines)
        risks = [line for line in lines if line.startswith("STARVATION RISK")]
        self.assertEqual(len(risks), 5)

    def test_missing_file_is_e04(self):
        self.assertEqual(Shell().execute("advise nofile.csv"), "ERR E04: cannot open 'nofile.csv'")

    def test_every_bad_file_gives_the_same_error_as_load(self):
        bad = sorted(WORKLOADS.glob("bad_*.csv"))
        self.assertEqual(len(bad), 11)
        for path in bad:
            advised = Shell().execute(f"advise {path}")
            self.assertTrue(advised.startswith("ERR E0"), advised)
            self.assertEqual(advised, Shell().execute(f"load {path}"), path.name)

    def test_header_only_file_is_e06(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.csv"
            path.write_text("pid,name,arrival,burst,priority\n", encoding="utf-8")
            self.assertEqual(
                Shell().execute(f"advise {path}"), "ERR E06: no processes loaded (use load or spawn)"
            )

    def test_advise_does_not_touch_the_process_table(self):
        shell = Shell()
        shell.execute("advise workloads/sample.csv")
        self.assertEqual(shell.table.procs, [])

    def test_argument_count_is_e02(self):
        for line in ("advise", "advise a b"):
            self.assertEqual(Shell().execute(line), "ERR E02: usage: advise <file>")


if __name__ == "__main__":
    unittest.main()
