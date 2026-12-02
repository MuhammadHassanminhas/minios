import json
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from minios import api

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


if __name__ == "__main__":
    unittest.main()
