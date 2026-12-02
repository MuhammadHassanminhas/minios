import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from minios import advisor, api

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
        self.assertEqual(data.pop("version"), "1.0")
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


if __name__ == "__main__":
    unittest.main()
