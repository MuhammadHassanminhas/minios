import contextlib
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from minios import advisor, api
from tests.test_entry import run_minios

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = str(ROOT / "workloads" / "sample.csv")
JSON = {"Content-Type": "application/json"}


class ApiCase(unittest.TestCase):
    def setUp(self):
        self.server = api.make_server(port=0)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def call(self, path, body=None, raw=None, headers=JSON):
        if body is not None:
            raw = json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=raw, headers=headers if raw is not None else {})
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                status, data = reply.status, json.load(reply)
        except urllib.error.HTTPError as reply:
            with reply:
                status, data = reply.code, json.load(reply)
        self.assertEqual(data.pop("version"), "1.7")
        return status, data

    def ok(self, path, body=None):
        status, data = self.call(path, body)
        self.assertEqual(status, 200, data)
        return data

    def error(self, path, body=None, **extra):
        status, data = self.call(path, body, **extra)
        return status, data["error"]["code"], data["error"]["message"]


class ProcessApiTest(ApiCase):
    def test_binds_loopback_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertTrue(self.ok("/api/health")["ok"])

    def test_load_by_path_and_by_text_and_shared_state(self):
        procs = self.ok("/api/load", {"path": SAMPLE})["processes"]
        self.assertEqual(
            procs[0],
            {"pid": 1, "name": "P1", "arrival": 0, "burst": 5, "priority": 2, "state": "NEW",
             "remaining": 5, "first_run": None, "finish": None, "parent": None},
        )
        self.assertIn("P4", self.server.shell.execute("ps"))
        text = Path(SAMPLE).read_text(encoding="utf-8")
        self.assertEqual(self.ok("/api/load", {"csv": text})["processes"], procs)
        self.assertEqual(self.ok("/api/processes")["processes"], procs)

    def test_spawn_kill_reset(self):
        spawned = self.ok("/api/spawn", {"name": "X", "arrival": 0, "burst": 3, "priority": 1})["process"]
        self.assertEqual(spawned["pid"], 1)
        self.assertEqual(self.ok("/api/kill", {"pid": 1})["process"]["state"], "TERMINATED")
        self.assertTrue(self.ok("/api/reset", {})["ok"])
        self.assertEqual(self.ok("/api/processes")["processes"], [])

    def test_errors_use_repl_codes_and_messages(self):
        bad = {"name": "X", "arrival": 0, "burst": "x", "priority": 1}
        self.assertEqual(self.error("/api/spawn", bad), (400, "E03", "burst must be an integer >= 1, got 'x'"))
        self.assertEqual(self.error("/api/kill", {"pid": 9}), (400, "E07", "no process with pid 9"))
        self.assertEqual(self.error("/api/kill", {}), (400, "E02", "missing field 'pid'"))
        self.assertEqual(self.error("/api/load", {"path": "no.csv"}), (400, "E04", "cannot open 'no.csv'"))
        self.assertEqual(self.error("/api/nope"), (404, "E01", "unknown path '/api/nope'"))

    def test_bad_requests_are_refused(self):
        self.assertEqual(self.error("/api/kill", raw=b"[1]")[:2], (400, "E03"))
        self.assertEqual(self.error("/api/kill", raw=b"{oops")[:2], (400, "E03"))
        self.assertEqual(self.error("/api/reset", raw=b"{}", headers={"Content-Type": "text/plain"})[:2], (400, "E03"))
        foreign = dict(JSON, Host="evil.example:80")
        self.assertEqual(self.error("/api/reset", raw=b"{}", headers=foreign)[:2], (400, "E03"))

    def test_unexpected_error_is_500_e99(self):
        self.server.shell.table = None
        self.assertEqual(self.error("/api/processes")[:2], (500, "E99"))


class ScheduleApiTest(ApiCase):
    def setUp(self):
        super().setUp()
        self.ok("/api/load", {"path": SAMPLE})

    def test_result_shape_and_text_equal_the_repl(self):
        data = self.ok("/api/sched", {"algo": "rr", "quantum": 4, "preempt": False, "aging": False})
        self.assertEqual(data["text"], self.server.shell.execute("sched rr 4"))
        self.assertEqual((data["algo"], data["quantum"], data["switches"], data["max_wt"]), ("rr", 4, 6, 13))
        self.assertEqual(data["gantt"][0], {"start": 0, "end": 4, "pid": 1, "name": "P1"})
        self.assertEqual(data["rows"][0], {"pid": 1, "name": "P1", "ct": 16, "tat": 16, "wt": 11, "rt": 0})
        self.assertEqual(sorted(data["trace"][0]), ["events", "ready", "reason", "running", "t"])

    def test_errors_match_the_repl(self):
        for body, line in (
            ({"algo": "rr"}, "sched rr"),
            ({"algo": "rr", "quantum": 0}, "sched rr 0"),
            ({"algo": "lifo"}, "sched lifo"),
            ({"algo": "fcfs", "quantum": 3}, "sched fcfs 3"),
        ):
            status, code, message = self.error("/api/sched", body)
            self.assertEqual((status, f"ERR {code}: {message}"), (400, self.server.shell.execute(line)))
        self.assertEqual(self.error("/api/sched", {"algo": "fcfs", "aging": True})[:2], (400, "E03"))

    def test_preempt_and_aging_match_the_repl(self):
        for flags in ({"preempt": True}, {"aging": True}, {"preempt": True, "aging": True}):
            data = self.ok("/api/sched", dict({"algo": "priority"}, **flags))
            line = "sched priority " + " ".join(f"--{name}" for name in flags)
            self.assertEqual(data["text"], self.server.shell.execute(line), line)
        self.assertEqual(self.error("/api/sched", {"algo": "priority", "preempt": "yes"})[:2], (400, "E03"))

    def test_mlfq_matches_the_repl(self):
        self.assertEqual(self.ok("/api/sched", {"algo": "mlfq"})["text"], self.server.shell.execute("sched mlfq"))

    def test_empty_table_and_tick_limit(self):
        self.ok("/api/reset", {})
        self.assertEqual(self.error("/api/sched", {"algo": "fcfs"})[:2], (400, "E06"))
        self.ok("/api/spawn", {"name": "big", "arrival": 0, "burst": 200001, "priority": 0})
        for path, body in (("/api/sched", {"algo": "fcfs"}), ("/api/sched/compare", {})):
            self.assertEqual(self.error(path, body)[2], "workload too long: 200001 ticks (limit 200000)")

    def test_compare_runs_every_policy(self):
        results = self.ok("/api/sched/compare", {"quanta": [2, 4]})["results"]
        self.assertEqual(
            [(r["algo"], r["quantum"]) for r in results],
            [("fcfs", None), ("sjf", None), ("srtf", None), ("priority", None), ("rr", 2), ("rr", 4)],
        )
        self.assertEqual(self.error("/api/sched/compare", {"quanta": []})[:2], (400, "E03"))
        self.assertEqual(self.error("/api/sched/compare", {"quanta": [0]})[:2], (400, "E03"))

    def test_advice_text_equals_the_formatter(self):
        data = self.ok("/api/advise", {"path": SAMPLE})
        self.assertEqual(data["text"], advisor.format_advice(advisor.advise(advisor.load_workload(SAMPLE))))
        self.assertEqual((data["class"], data["metric"], data["recommend"]["quantum"]), ("interactive", "avg_rt", 2))
        self.assertEqual(len(data["rows"]), 9)
        self.assertEqual(self.ok("/api/advise", {"csv": Path(SAMPLE).read_text()})["text"], data["text"])
        self.assertEqual(self.error("/api/advise", {"path": "no.csv"})[:2], (400, "E04"))


BANKERS = str(ROOT / "workloads" / "bankers.txt")
PARITY = [
    "help",
    "load workloads/sample.csv",
    "ps",
    "spawn X 0 3 1",
    "kill 5",
    "sched fcfs",
    "sched sjf",
    "sched srtf",
    "sched priority",
    "sched rr 4",
    "sched lifo",
    "ps",
]


@contextlib.contextmanager
def working_folder(path):
    before = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(before)


class ParityTest(ApiCase):
    def test_terminal_output_equals_script_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "parity.txt"
            path.write_text("\n".join(PARITY) + "\n", encoding="utf-8")
            script = run_minios("--script", str(path)).stdout
        pieces = []
        with working_folder(ROOT):
            for line in PARITY:
                output = self.ok("/api/shell", {"line": line})["output"]
                pieces.append(f"minios> {line}\n" + (output + "\n" if output else ""))
        self.assertEqual(len(PARITY), 12)
        self.assertEqual("".join(pieces).encode(), script.encode())

    def test_exit_over_the_api_does_not_stop_the_shell(self):
        self.ok("/api/shell", {"line": "exit"})
        self.assertTrue(self.server.shell.running)


class BankerMemoryApiTest(ApiCase):
    def test_banker_by_path_and_by_matrices(self):
        data = self.ok("/api/bankers", {"path": BANKERS})
        self.assertEqual((data["safe"], data["sequence"]), (True, [1, 3, 0, 2, 4]))
        self.assertEqual(data["need"][0], [7, 4, 3])
        self.assertEqual(sorted(data["steps"][0]), ["need", "pid", "work_after", "work_before"])
        self.assertEqual(data["state"]["available"], [3, 3, 2])
        self.assertEqual(data["state"]["allocation"], [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]])
        self.assertEqual(data["state"]["max"], [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]])
        self.assertEqual(data["state"]["need"], data["need"])
        state = self.server.shell.banker
        body = {"available": state.available, "allocation": state.allocation, "max": state.max}
        self.assertEqual(self.ok("/api/bankers", body), data)

    def test_malformed_matrices_are_400_not_500(self):
        good = {"available": [1], "allocation": [[0]], "max": [[1]]}
        for key, value in (("allocation", 5), ("max", [1]), ("available", "1 2")):
            self.assertEqual(self.error("/api/bankers", dict(good, **{key: value}))[:2], (400, "E03"), key)
        self.assertEqual(self.error("/api/bankers", dict(good, available=["x"]))[:2], (400, "E05"))

    def test_request_changes_shared_state(self):
        self.assertEqual(self.error("/api/request", {"pid": 1, "request": [1, 0, 2]})[:2], (400, "E06"))
        self.ok("/api/bankers", {"path": BANKERS})
        data = self.ok("/api/request", {"pid": 1, "request": [1, 0, 2]})
        self.assertEqual((data["verdict"], data["state"]["available"]), ("GRANTED", [2, 3, 0]))
        self.ok("/api/shell", {"line": "reset"})
        self.assertIsNone(self.server.shell.banker)

    def test_detect_by_path_and_by_matrices(self):
        clear = self.ok("/api/detect", {"path": str(ROOT / "workloads" / "detect.txt")})
        self.assertEqual((clear["deadlocked"], clear["wait_for"]), ([], {"edges": []}))
        body = {
            "available": [0, 0, 0],
            "allocation": [[0, 1, 0], [2, 0, 0], [3, 0, 3], [2, 1, 1], [0, 0, 2]],
            "request": [[0, 0, 0], [2, 0, 2], [0, 0, 1], [1, 0, 0], [0, 0, 2]],
        }
        self.assertEqual(
            (clear["order"], clear["processes"], clear["text"]), ([0, 2, 1, 3, 4], 5, "NO DEADLOCK: P0,P2,P1,P3,P4")
        )
        data = self.ok("/api/detect", body)
        edges = "1 2,1 3,1 4,2 3,2 4,3 1,3 2,4 2,4 3".split(",")
        lines = ["DEADLOCKED: P1,P2,P3,P4"] + ["P{} -> P{}".format(*edge.split()) for edge in edges]
        self.assertEqual((data["order"], data["processes"], data["text"]), ([], 5, "\n".join(lines)))
        self.assertEqual(data["deadlocked"], [1, 2, 3, 4])
        self.assertEqual(
            data["wait_for"]["edges"],
            [[1, 2], [1, 3], [1, 4], [2, 3], [2, 4], [3, 1], [3, 2], [4, 2], [4, 3]],
        )
        self.assertIsNone(self.server.shell.banker)
        self.assertEqual(self.error("/api/detect", dict(body, request=5))[:2], (400, "E03"))
        self.assertEqual(self.error("/api/detect", {"path": "nofile.txt"})[:2], (400, "E04"))

    def test_memory_map_and_errors(self):
        self.assertEqual(self.error("/api/mem")[:2], (400, "E06"))
        self.ok("/api/mem/init", {"kb": 1000})
        self.ok("/api/malloc", {"pid": 1, "kb": 100, "fit": "first"})
        data = self.ok("/api/mem")
        self.assertEqual(data["regions"], [{"start": 0, "end": 100, "pid": 1}, {"start": 100, "end": 1000, "pid": None}])
        self.assertEqual(data["text"], "[0-100] P1\n[100-1000] HOLE\nEXTERNAL_FRAG=900 KB LARGEST_HOLE=900 KB")
        self.assertEqual(self.ok("/api/free", {"pid": 1})["largest_hole_kb"], 1000)
        self.assertEqual(self.error("/api/free", {"pid": 7})[:2], (400, "E07"))
        self.assertEqual(self.error("/api/malloc", {"pid": 2, "kb": 5000, "fit": "best"})[:2], (400, "E10"))


class ResultsApiTest(ApiCase):
    def test_reads_files_without_running_experiments(self):
        with working_folder(ROOT), mock.patch("minios.probe.run_probe") as probe, mock.patch(
            "minios.bench.run_bench"
        ) as bench:
            self.assertEqual(len(self.ok("/api/probe")["rows"]), 30)
            data = self.ok("/api/bench")
        self.assertEqual(len(data["rows"]), 270)
        self.assertEqual(len(data["summary"]), 108)
        self.assertEqual(
            data["summary"][0],
            {
                "workload": "cpu_heavy",
                "algo": "fcfs",
                "quantum": "",
                "metric": "avg_wt",
                "mean": "855.1700",
                "ci95_low": "804.7116",
                "ci95_high": "905.6284",
                "n": "10",
            },
        )
        probe.assert_not_called()
        bench.assert_not_called()

    def test_missing_results_are_e04(self):
        with tempfile.TemporaryDirectory() as folder, working_folder(folder):
            self.assertEqual(self.error("/api/bench"), (400, "E04", "cannot open 'results/bench.csv'"))
            self.assertEqual(self.error("/api/probe")[:2], (400, "E04"))
            Path("results").mkdir()
            Path("results/bench.csv").write_text("workload\n")
            self.assertEqual(self.error("/api/bench"), (400, "E04", "cannot open 'results/summary.csv'"))


if __name__ == "__main__":
    unittest.main()
