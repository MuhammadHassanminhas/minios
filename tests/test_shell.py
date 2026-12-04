import contextlib
import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from minios.errors import E01, E99, MiniOSError
from minios.pcb import PCB, ProcessTable, State, format_table
from minios.shell import Shell, main


class ErrorTypeTests(unittest.TestCase):
    def test_error_carries_code_and_message(self):
        error = MiniOSError(E01, "unknown command 'x' (type help)")
        self.assertEqual(error.code, "E01")
        self.assertEqual(error.message, "unknown command 'x' (type help)")
        self.assertEqual(str(error), "unknown command 'x' (type help)")

    def test_internal_error_code_is_e99(self):
        self.assertEqual(E99, "E99")


HELP_TEXT = (
    "help  - list all commands\n"
    "load <file>  - load processes from a CSV file\n"
    "ps [--tree]  - show the process table (or the parent/child tree)\n"
    "spawn <name> <arrival> <burst> <priority>  - add one process\n"
    "kill <pid>  - terminate a process\n"
    "fork <pid>  - copy a process as its child\n"
    "log  - show every process state change\n"
    "reset  - clear all state\n"
    "sched <algo> [quantum] [--preempt] [--aging] [--animate]  - simulate CPU scheduling (aging: priority -1 per 5 ticks ready)\n"
    "sync <problem> [threads] [seconds]  - run a real multithreaded demo\n"
    "bankers <file>  - load a Banker's file and check safety\n"
    "request <pid> <r1> <r2> ...  - request resources for a process\n"
    "detect <file>  - find deadlocked processes in a file\n"
    "mem [init <size>]  - show the memory map or create memory\n"
    "malloc <pid> <size> <fit>  - allocate a block (first best worst)\n"
    "free <pid>  - release a process's block\n"
    "pagesize <bytes>  - set the page size\n"
    "pagetable <pid> <f0> <f1> ...  - set a process's page table\n"
    "translate <pid> <logical>  - turn a logical address into a physical one\n"
    "tlb <pid> <logical...>  - translate addresses through a 4-entry LRU TLB\n"
    "pagerep <fifo|lru|opt|all> <frames> <ref...>  - count page faults for a reference string\n"
    "advise <file>  - recommend a scheduling policy for a CSV\n"
    "probe [--policy normal|batch|rr] [--cores 1|all]  - run the Linux process experiment\n"
    "bench  - run the scheduler benchmark\n"
    "gui [port]  - start the HTTP API for the GUI\n"
    "exit  - leave the shell"
)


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
        self.assertEqual(self.shell.execute("help"), HELP_TEXT)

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
            + HELP_TEXT
            + "\nminios> exit\n",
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
            "minios> help\n" + HELP_TEXT + "\nminios> exit\n",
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


SPEC_PS_HEADER = "PID  NAME  STATE       ARR  BURST REM  PRIO FIRST FINISH"


class FormatTableTests(unittest.TestCase):
    def sample_lines(self):
        table = ProcessTable()
        table.load_csv(SAMPLE)
        table.kill(2)
        table.get(1).first_run = 0
        table.get(1).finish = 5
        return format_table(table.procs).split("\n")

    def test_header_is_the_spec_14_line(self):
        self.assertEqual(format_table([]), SPEC_PS_HEADER)

    def test_sample_after_a_kill_matches_the_hand_typed_table(self):
        self.assertEqual(
            self.sample_lines(),
            [
                "PID  NAME  STATE       ARR  BURST REM  PRIO FIRST FINISH",
                "1    P1    NEW         0    5     5    2    0     5",
                "2    P2    TERMINATED  1    3     3    1    -     -",
                "3    P3    NEW         2    8     8    4    -     -",
                "4    P4    NEW         3    6     6    3    -     -",
            ],
        )

    def test_every_column_starts_where_the_header_column_starts(self):
        lines = self.sample_lines()
        starts = [match.start() for match in re.finditer(r"\S+", lines[0])]
        self.assertEqual(starts, [0, 5, 11, 23, 28, 34, 39, 44, 50])
        for line in lines[1:]:
            self.assertEqual([m.start() for m in re.finditer(r"\S+", line)], starts)

    def test_last_column_has_no_trailing_space(self):
        for line in self.sample_lines():
            self.assertEqual(line, line.rstrip())

    def test_unset_times_print_a_dash_and_set_times_print_numbers(self):
        proc = PCB(12, "job", 3, 7, 2, first_run=4, finish=11)
        self.assertEqual(
            format_table([proc]).split("\n")[1], "12   job   NEW         3    7     7    2    4     11"
        )

    def test_a_value_longer_than_its_column_still_gets_one_space(self):
        proc = PCB(1, "longname", 0, 1, 0)
        self.assertEqual(
            format_table([proc]).split("\n")[1], "1    longname NEW         0    1     1    0    -     -"
        )

    def test_rows_follow_table_order_not_pid_order(self):
        lines = format_table([PCB(7, "B", 0, 1, 0), PCB(2, "A", 0, 1, 0)]).split("\n")
        self.assertEqual([line.split()[0] for line in lines[1:]], ["7", "2"])


PS_HEADER = "PID  NAME  STATE       ARR  BURST REM  PRIO FIRST FINISH"
PS_SAMPLE_ROWS = (
    "1    P1    NEW         0    5     5    2    -     -\n"
    "2    P2    NEW         1    3     3    1    -     -\n"
    "3    P3    NEW         2    8     8    4    -     -\n"
    "4    P4    NEW         3    6     6    3    -     -"
)


class ShellCommandTests(unittest.TestCase):
    def setUp(self):
        self.shell = Shell()

    def run_command(self, line):
        return self.shell.execute(line)

    def test_load_sample_prints_loaded_line_and_ps_shows_four_new_rows(self):
        self.assertEqual(
            self.run_command(f"load {SAMPLE}"), f"LOADED 4 processes from {SAMPLE}"
        )
        self.assertEqual(self.run_command("ps"), PS_HEADER + "\n" + PS_SAMPLE_ROWS)

    def test_load_replaces_the_table(self):
        self.run_command("spawn A 0 1 0")
        self.run_command(f"load {SAMPLE}")
        self.assertEqual(self.run_command("ps"), PS_HEADER + "\n" + PS_SAMPLE_ROWS)

    def test_loaded_count_follows_the_file_not_a_fixed_number(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        header = "pid,name,arrival,burst,priority\n"
        for rows, count in [("", 0), ("5,A,0,2,1\n", 1), ("5,A,0,2,1\n6,B,1,2,1\n", 2)]:
            path = Path(folder.name) / f"w{count}.csv"
            path.write_text(header + rows, encoding="utf-8")
            with self.subTest(count=count):
                self.assertEqual(
                    self.run_command(f"load {path}"), f"LOADED {count} processes from {path}"
                )
                self.assertEqual(len(self.run_command("ps").split("\n")), count + 1)

    def test_load_without_a_file_is_e02(self):
        self.assertEqual(self.run_command("load"), "ERR E02: usage: load <file>")
        self.assertEqual(self.run_command("load a b"), "ERR E02: usage: load <file>")

    def test_load_missing_file_is_e04(self):
        self.assertEqual(
            self.run_command("load nofile.csv"), "ERR E04: cannot open 'nofile.csv'"
        )

    def test_load_bad_file_reports_the_line_and_keeps_the_old_table(self):
        self.run_command(f"load {SAMPLE}")
        bad = str(Path(SAMPLE).with_name("bad_short_row.csv"))
        self.assertEqual(
            self.run_command(f"load {bad}"), "ERR E05: line 4: expected 5 fields, got 4"
        )
        self.assertEqual(self.run_command("ps"), PS_HEADER + "\n" + PS_SAMPLE_ROWS)

    def test_ps_on_an_empty_table_prints_only_the_header(self):
        self.assertEqual(self.run_command("ps"), PS_HEADER)

    def test_ps_with_an_argument_is_e02(self):
        self.assertEqual(self.run_command("ps now"), "ERR E02: usage: ps [--tree]")

    def test_spawn_on_an_empty_table_gives_pid_1(self):
        self.assertEqual(self.run_command("spawn A 0 4 1"), "SPAWNED A as pid 1")
        self.assertEqual(
            self.run_command("ps"),
            PS_HEADER + "\n1    A     NEW         0    4     4    1    -     -",
        )

    def test_spawn_after_the_sample_gives_pid_5(self):
        self.run_command(f"load {SAMPLE}")
        self.assertEqual(self.run_command("spawn Z 9 2 0"), "SPAWNED Z as pid 5")
        self.assertEqual(
            self.run_command("ps").split("\n")[-1],
            "5    Z     NEW         9    2     2    0    -     -",
        )

    def test_spawn_with_the_wrong_number_of_arguments_is_e02(self):
        usage = "ERR E02: usage: spawn <name> <arrival> <burst> <priority>"
        for line in ["spawn", "spawn A", "spawn A 0 4", "spawn A 0 4 1 9"]:
            with self.subTest(line=line):
                self.assertEqual(self.run_command(line), usage)

    def test_spawn_bad_values_are_e03_and_leave_the_table_alone(self):
        for line, message in [
            ("spawn A 0 x 1", "ERR E03: burst must be an integer >= 1, got 'x'"),
            ("spawn A 0 0 1", "ERR E03: burst must be an integer >= 1, got '0'"),
            ("spawn A -1 4 1", "ERR E03: arrival must be an integer >= 0, got '-1'"),
            ("spawn A 0 4 -1", "ERR E03: priority must be an integer >= 0, got '-1'"),
            ("spawn A 1.5 4 1", "ERR E03: arrival must be an integer >= 0, got '1.5'"),
        ]:
            with self.subTest(line=line):
                self.assertEqual(self.run_command(line), message)
        self.assertEqual(self.run_command("ps"), PS_HEADER)

    def test_kill_marks_terminated_and_ps_still_shows_the_row(self):
        self.run_command(f"load {SAMPLE}")
        self.assertEqual(self.run_command("kill 2"), "KILLED pid 2")
        self.assertEqual(
            self.run_command("ps").split("\n")[2],
            "2    P2    TERMINATED  1    3     3    1    -     -",
        )

    def test_kill_unknown_pid_is_e07(self):
        self.run_command(f"load {SAMPLE}")
        self.assertEqual(self.run_command("kill 9"), "ERR E07: no process with pid 9")
        self.assertEqual(self.run_command("ps"), PS_HEADER + "\n" + PS_SAMPLE_ROWS)

    def test_kill_bad_arguments(self):
        self.assertEqual(self.run_command("kill"), "ERR E02: usage: kill <pid>")
        self.assertEqual(self.run_command("kill 1 2"), "ERR E02: usage: kill <pid>")
        self.assertEqual(
            self.run_command("kill x"), "ERR E03: pid must be an integer >= 1, got 'x'"
        )
        self.assertEqual(
            self.run_command("kill 0"), "ERR E03: pid must be an integer >= 1, got '0'"
        )

    def test_killing_twice_prints_killed_both_times(self):
        self.run_command(f"load {SAMPLE}")
        self.run_command("kill 3")
        self.assertEqual(self.run_command("kill 3"), "KILLED pid 3")

    def test_reset_clears_the_table_and_pids_start_again(self):
        self.run_command(f"load {SAMPLE}")
        self.assertEqual(self.run_command("reset"), "RESET")
        self.assertEqual(self.run_command("ps"), PS_HEADER)
        self.assertEqual(self.run_command("spawn A 0 1 0"), "SPAWNED A as pid 1")

    def test_reset_with_an_argument_is_e02(self):
        self.assertEqual(self.run_command("reset all"), "ERR E02: usage: reset")

    def test_script_transcript_for_the_task_demo(self):
        out = io.StringIO()
        Shell().run_lines(
            [f"load {SAMPLE}", "kill 9", "kill 2", "spawn Z 9 2 0", "ps", "exit"], out
        )
        self.assertEqual(
            out.getvalue(),
            f"minios> load {SAMPLE}\nLOADED 4 processes from {SAMPLE}\n"
            "minios> kill 9\nERR E07: no process with pid 9\n"
            "minios> kill 2\nKILLED pid 2\n"
            "minios> spawn Z 9 2 0\nSPAWNED Z as pid 5\n"
            "minios> ps\n"
            "PID  NAME  STATE       ARR  BURST REM  PRIO FIRST FINISH\n"
            "1    P1    NEW         0    5     5    2    -     -\n"
            "2    P2    TERMINATED  1    3     3    1    -     -\n"
            "3    P3    NEW         2    8     8    4    -     -\n"
            "4    P4    NEW         3    6     6    3    -     -\n"
            "5    Z     NEW         9    2     2    0    -     -\n"
            "minios> exit\n",
        )

    def test_commands_are_registered_in_the_order_of_the_brief(self):
        self.assertEqual(
            list(self.shell.commands), ["help", "load", "ps", "spawn", "kill", "fork", "log", "reset", "sched", "sync", "bankers", "request", "detect", "mem", "malloc", "free", "pagesize", "pagetable", "translate", "tlb", "pagerep", "advise", "probe", "bench", "gui", "exit"]
        )


class ConsoleEncodingTests(unittest.TestCase):
    def run_main(self, stdin_bytes=None, script_text=None):
        raw = io.BytesIO()
        console = io.TextIOWrapper(raw, encoding="cp1252", newline="\n", write_through=True)
        patches = [mock.patch("sys.stdout", console)]
        if stdin_bytes is not None:
            keyboard = io.TextIOWrapper(io.BytesIO(stdin_bytes), encoding="utf-8")
            patches.append(mock.patch("sys.stdin", keyboard))
        script = None
        if script_text is not None:
            folder = tempfile.TemporaryDirectory()
            self.addCleanup(folder.cleanup)
            script = str(Path(folder.name) / "wide.txt")
            Path(script).write_text(script_text, encoding="utf-8")
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            code = main(script)
        return code, raw.getvalue().decode("ascii")

    def test_script_with_a_character_the_console_cannot_show_still_runs(self):
        code, text = self.run_main(script_text="spawn A \u0663 2 1\nps\n")
        self.assertEqual(code, 0)
        self.assertEqual(
            text,
            "minios> spawn A \\u0663 2 1\n"
            "ERR E03: arrival must be an integer >= 0, got '\\u0663'\n"
            "minios> ps\n" + PS_HEADER + "\n",
        )

    def test_piped_input_that_is_not_valid_utf8_still_runs(self):
        code, text = self.run_main(stdin_bytes=b"foo \xff\nps\n")
        self.assertEqual(code, 0)
        self.assertEqual(
            text,
            "minios> foo \\ufffd\n"
            "ERR E01: unknown command 'foo' (type help)\n"
            "minios> ps\n" + PS_HEADER + "\n",
        )


if __name__ == "__main__":
    unittest.main()
