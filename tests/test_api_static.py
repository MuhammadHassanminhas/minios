import io
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from minios import api
from minios.shell import Shell


class StaticTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base_dir = Path(folder.name)
        self.dist = self.base_dir / "dist"
        (self.dist / "assets").mkdir(parents=True)
        (self.dist / "index.html").write_bytes(b"<p>home</p>")
        (self.dist / "assets" / "app.js").write_bytes(b"let a = 1")
        (self.dist / "assets" / "app.css").write_bytes(b"p {}")
        (self.base_dir / "secret.txt").write_bytes(b"secret")
        self.server = api.make_server(port=0)
        self.server.dist = self.dist
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path, headers={}):
        url = f"http://127.0.0.1:{self.server.server_address[1]}{path}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as reply:
                return reply.status, reply.headers["Content-Type"], reply.read()
        except urllib.error.HTTPError as reply:
            with reply:
                return reply.code, reply.headers["Content-Type"], reply.read()

    def assert_missing(self, path, message=None):
        status, _, body = self.get(path)
        error = json.loads(body)["error"]
        self.assertEqual((status, error["code"]), (404, "E01"), path)
        self.assertEqual(error["message"], message or f"unknown path '{path}'")

    def test_index_and_types(self):
        self.assertEqual(self.get("/"), (200, "text/html; charset=utf-8", b"<p>home</p>"))
        self.assertEqual(self.get("/index.html?x=1")[2], b"<p>home</p>")
        self.assertEqual(self.get("/assets/app.js"), (200, "text/javascript; charset=utf-8", b"let a = 1"))
        self.assertEqual(self.get("/assets/app.css")[1], "text/css; charset=utf-8")

    def test_nothing_outside_dist_is_served(self):
        absolute = (self.base_dir / "secret.txt").as_posix()
        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt",
                     "/%2f" + absolute.lstrip("/"), "/a%00b"):
            self.assert_missing(path)

    @unittest.skipUnless(hasattr(os, "symlink") and os.name == "posix", "needs symlinks")
    def test_symlink_out_of_dist_is_refused(self):
        (self.dist / "link.txt").symlink_to(self.base_dir / "secret.txt")
        self.assert_missing("/link.txt")

    def test_unknown_and_directory_paths(self):
        for path in ("/nope", "/assets", "/api", "/api/nope"):
            self.assert_missing(path)

    def test_not_built(self):
        self.server.dist = self.base_dir / "absent"
        self.assert_missing("/", "gui/dist not built (run: cd gui && npm ci && npm run build)")
        self.assert_missing("/app.js")

    def test_foreign_host_is_refused(self):
        self.assertEqual(self.get("/", {"Host": "evil.example"})[0], 400)


class ReplLockTest(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()
        self.shell.execute("gui 0")
        self.addCleanup(self.shell.gui.server_close)
        self.addCleanup(self.shell.gui.shutdown)

    def run_in_thread(self):
        out = io.StringIO()
        thread = threading.Thread(target=self.shell.run_lines, args=(["spawn a 0 1 1"], out), daemon=True)
        thread.start()
        return thread, out

    def test_repl_command_waits_for_the_server_lock(self):
        with self.shell.gui.lock:
            thread, out = self.run_in_thread()
            thread.join(0.5)
            self.assertTrue(thread.is_alive())
            self.assertEqual(self.shell.table.procs, [])
        thread.join(5)
        self.assertIn("SPAWNED a as pid 1", out.getvalue())

    def test_terminal_endpoint_does_not_deadlock(self):
        url = f"http://127.0.0.1:{self.shell.gui.server_address[1]}/api/shell"
        request = urllib.request.Request(url, b'{"line": "ps"}', {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as reply:
            self.assertIn("PID", json.load(reply)["output"])
