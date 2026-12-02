import contextlib
import io
import unittest
from pathlib import Path
from unittest import mock

from minios.errors import E01, E99, MiniOSError
from minios.pcb import PCB, ProcessTable, State
from minios.shell import Shell


class ErrorTypeTests(unittest.TestCase):
    def test_error_carries_code_and_message(self):
        error = MiniOSError(E01, "unknown command 'x' (type help)")
        self.assertEqual(error.code, "E01")
        self.assertEqual(error.message, "unknown command 'x' (type help)")
        self.assertEqual(str(error), "unknown command 'x' (type help)")

    def test_internal_error_code_is_e99(self):
        self.assertEqual(E99, "E99")


def boom(args):
    raise RuntimeError("bad state")


def refuse(args):
    raise MiniOSError("E03", "burst must be an integer >= 1, got 'x'")


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()

    def test_unknown_command_is_e01(self):
        self.assertEqual(
            self.shell.execute("foo"), "ERR E01: unknown command 'foo' (type help)"
        )

    def test_command_names_are_case_sensitive(self):
        self.assertEqual(
            self.shell.execute("HELP"), "ERR E01: unknown command 'HELP' (type help)"
        )

    def test_blank_line_gives_no_output(self):
        self.assertEqual(self.shell.execute(""), "")
        self.assertEqual(self.shell.execute("   \t "), "")
        self.assertTrue(self.shell.running)

    def test_help_lists_one_line_per_command(self):
        self.assertEqual(
            self.shell.execute("help"),
            "help  - list all commands\nexit  - leave the shell",
        )

    def test_help_with_argument_is_e02(self):
        self.assertEqual(self.shell.execute("help me"), "ERR E02: usage: help")

    def test_exit_stops_the_shell(self):
        self.assertEqual(self.shell.execute("exit"), "")
        self.assertFalse(self.shell.running)

    def test_exit_with_argument_is_e02_and_keeps_running(self):
        self.assertEqual(self.shell.execute("exit now"), "ERR E02: usage: exit")
        self.assertTrue(self.shell.running)

    def test_handler_miniOS_error_is_printed_with_its_code(self):
        self.shell.register("refuse", "refuse", "always fails", refuse)
        self.assertEqual(
            self.shell.execute("refuse"),
            "ERR E03: burst must be an integer >= 1, got 'x'",
        )

    def test_injected_exception_becomes_e99_and_shell_survives(self):
        self.shell.register("boom", "boom", "always crashes", boom)
        self.assertEqual(
            self.shell.execute("boom"), "ERR E99: internal error: RuntimeError: bad state"
        )
        self.assertTrue(self.shell.running)
        self.assertEqual(self.shell.execute("exit"), "")


class RunLinesTests(unittest.TestCase):
    def run_script(self, lines, shell=None):
        out = io.StringIO()
        shell = shell or Shell()
        shell.run_lines(lines, out)
        return out.getvalue()

    def test_script_echoes_each_line_after_the_prompt(self):
        self.assertEqual(
            self.run_script(["foo", "help", "exit"]),
            "minios> foo\n"
            "ERR E01: unknown command 'foo' (type help)\n"
            "minios> help\n"
            "help  - list all commands\n"
            "exit  - leave the shell\n"
            "minios> exit\n",
        )

    def test_lines_after_exit_are_not_run(self):
        self.assertEqual(self.run_script(["exit", "foo"]), "minios> exit\n")

    def test_script_ending_without_exit_stops_cleanly(self):
        self.assertEqual(
            self.run_script(["foo"]),
            "minios> foo\nERR E01: unknown command 'foo' (type help)\n",
        )

    def test_crlf_line_endings_are_stripped(self):
        self.assertEqual(
            self.run_script(["help\r\n", "exit\r\n"]),
            "minios> help\n"
            "help  - list all commands\n"
            "exit  - leave the shell\n"
            "minios> exit\n",
        )

    def test_blank_line_is_echoed_with_empty_prompt(self):
        self.assertEqual(self.run_script(["", "exit"]), "minios> \nminios> exit\n")

    def test_errors_do_not_stop_the_script(self):
        shell = Shell()
        shell.register("boom", "boom", "always crashes", boom)
        self.assertEqual(
            self.run_script(["boom", "bogus", "help me", "exit"], shell),
            "minios> boom\n"
            "ERR E99: internal error: RuntimeError: bad state\n"
            "minios> bogus\n"
            "ERR E01: unknown command 'bogus' (type help)\n"
            "minios> help me\n"
            "ERR E02: usage: help\n"
            "minios> exit\n",
        )


class RunInteractiveTests(unittest.TestCase):
    def run_with_input(self, side_effect):
        out = io.StringIO()
        shell = Shell()
        with mock.patch("builtins.input", side_effect=side_effect) as fake_input:
            with contextlib.redirect_stdout(out):
                shell.run_interactive()
        return out.getvalue(), fake_input, shell

    def test_prompt_is_minios_with_trailing_space(self):
        text, fake_input, shell = self.run_with_input(["exit"])
        fake_input.assert_called_once_with("minios> ")
        self.assertEqual(text, "")
        self.assertFalse(shell.running)

    def test_output_is_printed_after_each_command(self):
        text, _, _ = self.run_with_input(["foo", "exit"])
        self.assertEqual(text, "ERR E01: unknown command 'foo' (type help)\n")

    def test_end_of_input_ends_the_loop(self):
        text, _, shell = self.run_with_input(["foo", EOFError()])
        self.assertEqual(text, "ERR E01: unknown command 'foo' (type help)\n\n")
        self.assertTrue(shell.running)

    def test_ctrl_c_returns_to_the_prompt(self):
        text, fake_input, _ = self.run_with_input(
            ["foo", KeyboardInterrupt(), "help me", "exit"]
        )
        self.assertEqual(fake_input.call_count, 4)
        self.assertEqual(
            text,
            "ERR E01: unknown command 'foo' (type help)\n"
            "\n"
            "ERR E02: usage: help\n",
        )


SAMPLE = str(Path(__file__).resolve().parent.parent / "workloads" / "sample.csv")


class ProcessTableCoreTests(unittest.TestCase):
    def setUp(self):
        self.table = ProcessTable()

    def test_spawn_on_an_empty_table_gives_pid_1(self):
        proc = self.table.spawn("A", 0, 4, 1)
        self.assertEqual(proc.pid, 1)
        self.assertEqual(
            (proc.name, proc.arrival, proc.burst, proc.priority, proc.remaining),
            ("A", 0, 4, 1, 4),
        )
        self.assertEqual(proc.state, State.NEW)
        self.assertEqual(self.table.procs, [proc])

    def test_spawn_after_the_sample_gives_pid_5(self):
        self.table.load_csv(SAMPLE)
        self.assertEqual(self.table.spawn("Z", 9, 2, 0).pid, 5)
        self.assertEqual([p.pid for p in self.table.procs], [1, 2, 3, 4, 5])

    def test_spawn_uses_highest_pid_plus_one_not_the_count(self):
        self.table.procs = [PCB(7, "B", 0, 1, 0), PCB(2, "A", 0, 1, 0)]
        self.assertEqual(self.table.spawn("C", 0, 1, 0).pid, 8)

    def test_a_killed_process_still_counts_for_the_next_pid(self):
        self.table.load_csv(SAMPLE)
        self.table.kill(4)
        self.assertEqual(self.table.spawn("Z", 0, 1, 0).pid, 5)

    def test_get_returns_the_process_and_unknown_pid_is_e07(self):
        self.table.load_csv(SAMPLE)
        self.assertEqual(self.table.get(3).name, "P3")
        with self.assertRaises(MiniOSError) as caught:
            self.table.get(9)
        self.assertEqual(caught.exception.code, "E07")
        self.assertEqual(caught.exception.message, "no process with pid 9")

    def test_kill_marks_terminated_and_keeps_the_row(self):
        self.table.load_csv(SAMPLE)
        proc = self.table.kill(2)
        self.assertEqual(proc.state, State.TERMINATED)
        self.assertEqual((proc.burst, proc.remaining), (3, 3))
        self.assertEqual(len(self.table.procs), 4)
        self.assertEqual(self.table.get(1).state, State.NEW)

    def test_kill_unknown_pid_changes_nothing(self):
        self.table.load_csv(SAMPLE)
        with self.assertRaises(MiniOSError) as caught:
            self.table.kill(9)
        self.assertEqual(caught.exception.code, "E07")
        self.assertTrue(all(p.state == State.NEW for p in self.table.procs))

    def test_killing_twice_is_allowed(self):
        self.table.load_csv(SAMPLE)
        self.table.kill(2)
        self.assertEqual(self.table.kill(2).state, State.TERMINATED)

    def test_reset_empties_the_table_and_numbering_starts_again(self):
        self.table.load_csv(SAMPLE)
        self.table.reset()
        self.assertEqual(self.table.procs, [])
        self.assertEqual(self.table.spawn("A", 0, 1, 0).pid, 1)


if __name__ == "__main__":
    unittest.main()
