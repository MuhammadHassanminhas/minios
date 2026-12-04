import http.client
import json
import re
import unittest
from unittest import mock

from minios import api, sync_lab
from tests.test_api import ApiCase

PROBLEMS = "(race bounded-buffer philosophers readers-writers)"
SUMMARIES = {
    "bounded-buffer": r"BUFFER: produced=\d+ consumed=\d+ max_count=\d+ size=5",
    "philosophers": r"MEALS:( P\d+=\d+){5}\nALL_ATE: \d+ of 5",
    "deadlock": r"DEADLOCK: P0 -> P1 -> P2 -> P3 -> P4 -> P0",
    "readers-writers": r"RW: reads=\d+ writes=\d+ max_readers=\d+",
    "race": r"NO_LOCK: total=\d+ expected=2000000 lost=\d+\nWITH_LOCK: total=2000000 expected=2000000 lost=0",
}


class SyncApiTest(ApiCase):
    def stream(self, run_id):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=90)
        self.addCleanup(connection.close)
        connection.request("GET", f"/api/sync/stream/{run_id}")
        reply = connection.getresponse()
        self.assertEqual(reply.status, 200)
        self.assertTrue(reply.getheader("Content-Type").startswith("text/event-stream"))
        blocks = reply.read().decode().split("\n\n")[:-1]
        events = []
        for block in blocks:
            name, data = block.split("\n")
            events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
        return events

    def check_run(self, problem, body, shape):
        events = self.stream(self.ok(f"/api/sync/{problem}", body)["run_id"])
        self.assertEqual(events[-1][0], "done")
        self.assertEqual(events[-1][1]["problem"], problem)
        self.assertRegex(events[-1][1]["text"], f"^{SUMMARIES[shape]}$")
        logs = events[:-1]
        self.assertEqual({name for name, _ in logs}, set() if problem == "race" else {"log"})
        for _, data in logs:
            event = sync_lab.LogEvent(data["t_ms"], data["thread"], data["kind"], data["detail"])
            self.assertEqual(data["line"], sync_lab.format_event(event))

    def test_every_problem_streams_log_then_done(self):
        self.check_run("bounded-buffer", {"threads": 4, "seconds": 1}, "bounded-buffer")
        self.check_run("philosophers", {"threads": 5, "seconds": 1}, "philosophers")
        self.check_run("philosophers", {"threads": 5, "seconds": 1, "deadlock": True}, "deadlock")
        self.check_run("readers-writers", {"threads": "4", "seconds": "1"}, "readers-writers")
        self.check_run("race", {}, "race")

    def test_errors_before_start(self):
        cases = [
            ("foo", {}, "E09", f"unknown problem 'foo' {PROBLEMS}"),
            ("bounded-buffer", {"threads": 1}, "E03", "threads must be an integer from 2 to 64, got '1'"),
            ("philosophers", {"threads": 99}, "E03", "threads must be an integer from 2 to 64, got '99'"),
            ("readers-writers", {"seconds": 99}, "E03", "seconds must be an integer from 1 to 60, got '99'"),
            ("race", {"threads": 4}, "E02", "usage: sync race"),
            ("race", {"seconds": 1}, "E02", "usage: sync race"),
            ("race", {"deadlock": True}, "E03", "unknown flag '--deadlock'"),
            ("bounded-buffer", {"threads": 4, "seconds": 1, "deadlock": True}, "E03", "unknown flag '--deadlock'"),
            ("philosophers", {"deadlock": "yes"}, "E03", "deadlock must be true or false"),
        ]
        for problem, body, code, message in cases:
            with self.subTest(problem=problem, body=body):
                self.assertEqual(self.error(f"/api/sync/{problem}", body), (400, code, message))

    def test_second_run_is_refused_while_one_runs(self):
        run_id = self.ok("/api/sync/philosophers", {"seconds": 1, "deadlock": True})["run_id"]
        self.assertEqual(self.error("/api/sync/race", {}), (400, "E03", f"sync run {run_id} still running"))
        self.stream(run_id)
        self.check_run("philosophers", {"seconds": 1}, "philosophers")

    def test_timeout_inside_a_run_ends_the_stream(self):
        problem = api.MiniOSError("E12", "race did not finish within 60 s")
        with mock.patch.object(sync_lab, "race", side_effect=problem):
            events = self.stream(self.ok("/api/sync/race", {})["run_id"])
        self.assertEqual(events, [("done", {"problem": "race", "text": "ERR E12: race did not finish within 60 s"})])

    def test_unknown_run_id_is_404(self):
        self.assertEqual(self.error("/api/sync/stream/7"), (404, "E01", "unknown path '/api/sync/stream/7'"))


if __name__ == "__main__":
    unittest.main()
