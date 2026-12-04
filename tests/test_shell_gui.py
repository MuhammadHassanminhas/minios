import io
import json
import re
import socket
import threading
import unittest
import urllib.request
from unittest import mock

from minios.shell import GUI_THREAD, Shell

URL = re.compile(r"GUI http://127\.0\.0\.1:([0-9]+)/")


class GuiCommandTest(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()
        self.browser = mock.patch("webbrowser.open").start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.stop_server)

    def stop_server(self):
        if self.shell.gui is not None:
            if any(thread.name == GUI_THREAD for thread in threading.enumerate()):
                self.shell.gui.shutdown()
            self.shell.gui.server_close()

    def start(self, line="gui 0"):
        text = self.shell.execute(line)
        match = URL.fullmatch(text)
        self.assertIsNotNone(match, text)
        return int(match.group(1))

    def get(self, port, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as reply:
            return json.load(reply)

    def post_shell(self, port, line):
        body = json.dumps({"line": line}).encode()
        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/shell", data=body, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request, timeout=10) as reply:
            return json.load(reply)

    def test_port_zero_binds_a_real_loopback_port_and_serves_the_api(self):
        port = self.start()
        self.assertGreater(port, 0)
        self.assertEqual(self.shell.gui.server_address, ("127.0.0.1", port))
        health = self.get(port, "/api/health")
        self.assertEqual(health["version"], "1.6")
        self.assertTrue(health["ok"])

    def test_server_shares_the_repl_session_both_ways(self):
        port = self.start()
        self.assertEqual(self.shell.execute("spawn editor 0 3 1"), "SPAWNED editor as pid 1")
        names = [proc["name"] for proc in self.get(port, "/api/processes")["processes"]]
        self.assertEqual(names, ["editor"])
        self.post_shell(port, "spawn compiler 2 5 0")
        self.assertIn("compiler", self.shell.execute("ps"))

    def test_second_gui_reports_the_same_server(self):
        port = self.start()
        first = self.shell.gui
        self.assertEqual(self.shell.execute("gui 0"), f"GUI http://127.0.0.1:{port}/")
        self.assertEqual(self.shell.execute("gui"), f"GUI http://127.0.0.1:{port}/")
        self.assertIs(self.shell.gui, first)

    def test_bad_ports_are_e03_and_start_nothing(self):
        for word in ("x", "-1", "65536", "1.5", "99999999999999999999"):
            self.assertEqual(
                self.shell.execute(f"gui {word}"),
                f"ERR E03: port must be an integer from 0 to 65535, got '{word}'",
            )
        self.assertIsNone(self.shell.gui)

    def test_two_arguments_is_e02(self):
        self.assertEqual(self.shell.execute("gui 1 2"), "ERR E02: usage: gui [port]")
        self.assertIsNone(self.shell.gui)

    def test_busy_port_is_e03_and_a_later_gui_still_works(self):
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0))
            taken.listen()
            busy = taken.getsockname()[1]
            self.assertEqual(self.shell.execute(f"gui {busy}"), f"ERR E03: port {busy} is in use")
            self.assertIsNone(self.shell.gui)
        self.assertGreater(self.start(), 0)

    def test_script_mode_never_opens_a_browser(self):
        out = io.StringIO()
        self.shell.run_lines(["gui 0", "exit"], out)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "minios> gui 0")
        self.assertIsNotNone(URL.fullmatch(lines[1]))
        self.assertEqual(lines[2], "minios> exit")
        self.browser.assert_not_called()

    def test_interactive_mode_opens_the_browser_once(self):
        self.shell.interactive = True
        port = self.start()
        self.shell.execute("gui")
        self.browser.assert_called_once_with(f"http://127.0.0.1:{port}/")

    def test_help_lists_gui(self):
        self.assertIn("gui [port]  - start the HTTP API for the GUI", self.shell.execute("help").splitlines())


if __name__ == "__main__":
    unittest.main()
