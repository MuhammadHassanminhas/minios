import json
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

from minios import api, memory

LONG = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
BELADY = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]
COLUMNS = {
    "fifo": "7-- 70- 701 201 201 231 230 430 420 423 023 023 023 013 012 012 012 712 702 701",
    "lru": "7-- 70- 701 201 201 203 203 403 402 432 032 032 032 132 132 102 102 107 107 107",
    "opt": "7-- 70- 701 201 201 203 203 243 243 243 203 203 203 201 201 201 201 701 701 701",
}


def text_columns(columns):
    return " ".join("".join("-" if page is None else str(page) for page in column) for column in columns)


class MemoryApiTest(unittest.TestCase):
    def setUp(self):
        self.server = api.make_server(port=0)
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)

    def post(self, path, body):
        url = f"http://127.0.0.1:{self.server.server_address[1]}{path}"
        request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                status, data = reply.status, json.load(reply)
        except urllib.error.HTTPError as problem:
            status, data = problem.code, json.load(problem)
            problem.close()
        self.assertEqual(data.pop("version"), "1.7")
        return status, data

    def pagerep(self, algos, frames, refs):
        status, data = self.post("/api/pagerep", {"algos": algos, "frames": frames, "refs": refs})
        self.assertEqual(status, 200, data)
        return data["results"]

    def test_textbook_columns(self):
        results = self.pagerep(["opt", "fifo", "lru"], 3, LONG)
        self.assertEqual([one["algo"] for one in results], ["opt", "fifo", "lru"])
        self.assertEqual([one["faults"] for one in results], [9, 15, 12])
        for one in results:
            self.assertEqual(text_columns(one["frames_over_time"]), COLUMNS[one["algo"]])

    def test_belady(self):
        self.assertEqual(self.pagerep(["fifo"], 3, BELADY)[0]["faults"], 9)
        self.assertEqual(self.pagerep(["fifo"], 4, BELADY)[0]["faults"], 10)

    def test_faults_match_repl_and_columns(self):
        for frames, refs in ((3, LONG), (4, BELADY), (2, [1, 1, 2, 3, 2, 1])):
            results = self.pagerep(["fifo", "lru", "opt"], frames, refs)
            lines = [f"{one['algo'].upper()} faults={one['faults']}" for one in results]
            self.assertEqual("\n".join(lines), memory.format_pagerep(memory.pagerep("all", frames, refs)))
            for one in results:
                previous = [[]] + one["frames_over_time"]
                self.assertEqual(sum(page not in before for page, before in zip(refs, previous)), one["faults"])

    def test_translate(self):
        cases = {
            2100: (True, 2, 52, 7, 7220, "PAGE=2 OFFSET=52 FRAME=7 PHYSICAL=7220"),
            0: (True, 0, 0, 5, 5120, "PAGE=0 OFFSET=0 FRAME=5 PHYSICAL=5120"),
            3072: (False, 3, 0, None, None, "INVALID: page beyond page table"),
        }
        for logical, expected in cases.items():
            body = {"pagesize": 1024, "table": [5, 2, 7], "pid": 1, "logical": logical}
            status, data = self.post("/api/translate", body)
            keys = ("valid", "page", "offset", "frame", "physical", "text")
            self.assertEqual((status, tuple(data[key] for key in keys)), (200, expected))
        self.assertIsNone(self.server.shell.paging.page_size)

    def test_oversized_pagerep_is_refused_before_computing(self):
        body = {"algos": ["opt"], "frames": 100, "refs": list(range(1001))}
        with mock.patch.object(memory, "pagerep", side_effect=AssertionError("computed")):
            status, data = self.post("/api/pagerep", body)
        self.assertEqual((status, data["error"]["code"]), (400, "E03"))

    def test_errors(self):
        pagerep = {"algos": ["fifo"], "frames": 3, "refs": [1]}
        translate = {"pagesize": 1024, "table": [5], "logical": 0}
        cases = [
            ("pagerep", {**pagerep, "algos": ["lifo"]}, "E09", "unknown algorithm 'lifo' (fifo lru opt all)"),
            ("pagerep", {**pagerep, "frames": 0}, "E03", "frames must be an integer >= 1, got '0'"),
            ("pagerep", {**pagerep, "refs": []}, "E03", "reference string needs at least one page"),
            ("pagerep", {**pagerep, "algos": []}, "E03", "algos must name 1 to 3 algorithms"),
            ("pagerep", {**pagerep, "frames": 100001}, "E03", "frames x references must be at most 100000"),
            ("translate", {**translate, "pagesize": 0}, "E03", "page size must be an integer >= 1, got 0"),
            ("translate", {**translate, "logical": -1}, "E03", "logical address must be an integer >= 0, got -1"),
            ("translate", {**translate, "table": []}, "E03", "page table needs at least one frame"),
            ("mem/init", {"kb": 0}, "E03", "memory size must be an integer >= 1, got '0'"),
            ("malloc", {"pid": 1, "kb": 0, "fit": "first"}, "E03", "size must be an integer >= 1, got '0'"),
        ]
        for path, body, code, message in cases:
            with self.subTest(path=path, body=body):
                expected = (400, {"error": {"code": code, "message": message}})
                self.assertEqual(self.post(f"/api/{path}", body), expected)


if __name__ == "__main__":
    unittest.main()
