import json
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from minios.errors import MiniOSError
from minios.pcb import PCB, ProcessTable, State, parse_csv, parse_int, parse_row
from minios.scheduler import format_schedule, simulate


class PcbTests(unittest.TestCase):
    def test_new_pcb_starts_new_with_full_remaining_time(self):
        pcb = PCB(1, "P1", 0, 5, 2)
        self.assertEqual(pcb.state, State.NEW)
        self.assertEqual(pcb.remaining, 5)
        self.assertIsNone(pcb.first_run)
        self.assertIsNone(pcb.finish)
        self.assertIsNone(pcb.parent)

    def test_explicit_remaining_is_kept(self):
        self.assertEqual(PCB(1, "P1", 0, 5, 2, remaining=3).remaining, 3)

    def test_zero_remaining_is_not_replaced_by_burst(self):
        self.assertEqual(PCB(1, "P1", 0, 5, 2, remaining=0).remaining, 0)

    def test_the_five_states_of_the_brief(self):
        self.assertEqual(
            [state.value for state in State],
            ["NEW", "READY", "RUNNING", "WAITING", "TERMINATED"],
        )

    def test_pcb_serialises_to_the_contract_fields(self):
        data = json.loads(json.dumps(asdict(PCB(1, "P1", 0, 5, 2))))
        self.assertEqual(
            data,
            {
                "pid": 1,
                "name": "P1",
                "arrival": 0,
                "burst": 5,
                "priority": 2,
                "state": "NEW",
                "remaining": 5,
                "first_run": None,
                "finish": None,
                "parent": None,
            },
        )


class ParseIntTests(unittest.TestCase):
    def test_accepts_plain_integers_at_and_above_the_minimum(self):
        self.assertEqual(parse_int("burst", "1", 1), 1)
        self.assertEqual(parse_int("arrival", "0", 0), 0)
        self.assertEqual(parse_int("arrival", "007", 0), 7)
        self.assertEqual(parse_int("burst", "250", 1), 250)

    def test_burst_text_gives_the_spec_example_message(self):
        with self.assertRaises(MiniOSError) as caught:
            parse_int("burst", "x", 1)
        self.assertEqual(caught.exception.code, "E03")
        self.assertEqual(caught.exception.message, "burst must be an integer >= 1, got 'x'")

    def test_below_minimum_is_refused(self):
        for label, text, minimum in [
            ("burst", "0", 1),
            ("burst", "-3", 1),
            ("arrival", "-1", 0),
            ("priority", "-2", 0),
            ("pid", "0", 1),
        ]:
            with self.subTest(label=label, text=text):
                with self.assertRaises(MiniOSError) as caught:
                    parse_int(label, text, minimum)
                self.assertEqual(
                    caught.exception.message,
                    f"{label} must be an integer >= {minimum}, got '{text}'",
                )

    def test_things_that_are_not_plain_integers_are_refused(self):
        for text in ["", " ", "2.5", "1e3", "+4", "4 ", "0x10", "1_000", "--1", "-", "٣", "²"]:
            with self.subTest(text=text):
                with self.assertRaises(MiniOSError) as caught:
                    parse_int("burst", text, 1)
                self.assertEqual(caught.exception.code, "E03")


class ParseRowTests(unittest.TestCase):
    def test_good_row_builds_a_new_pcb(self):
        self.assertEqual(
            parse_row(["1", "P1", "0", "5", "2"]),
            PCB(1, "P1", 0, 5, 2),
        )

    def test_wrong_field_count_is_e05_with_the_spec_wording(self):
        with self.assertRaises(MiniOSError) as caught:
            parse_row(["3", "P3", "2", "8"])
        self.assertEqual(caught.exception.code, "E05")
        self.assertEqual(caught.exception.message, "expected 5 fields, got 4")

    def test_extra_field_is_e05(self):
        with self.assertRaises(MiniOSError) as caught:
            parse_row(["1", "P1", "0", "5", "2", "9"])
        self.assertEqual(caught.exception.message, "expected 5 fields, got 6")

    def test_empty_name_is_e03(self):
        with self.assertRaises(MiniOSError) as caught:
            parse_row(["1", "", "0", "5", "2"])
        self.assertEqual(caught.exception.code, "E03")
        self.assertEqual(caught.exception.message, "name must not be empty")

    def test_first_bad_column_in_file_order_is_reported(self):
        with self.assertRaises(MiniOSError) as caught:
            parse_row(["x", "P1", "-1", "0", "-1"])
        self.assertEqual(caught.exception.message, "pid must be an integer >= 1, got 'x'")
        with self.assertRaises(MiniOSError) as caught:
            parse_row(["1", "P1", "-1", "0", "-1"])
        self.assertEqual(caught.exception.message, "arrival must be an integer >= 0, got '-1'")


SAMPLE_TEXT = "pid,name,arrival,burst,priority\n1,P1,0,5,2\n2,P2,1,3,1\n3,P3,2,8,4\n4,P4,3,6,3\n"


def message_of(text):
    with unittest.TestCase().assertRaises(MiniOSError) as caught:
        parse_csv(text)
    return caught.exception.code, caught.exception.message


class ParseCsvTests(unittest.TestCase):
    def test_spec_sample_gives_four_new_pcbs_exactly_as_written(self):
        procs = parse_csv(SAMPLE_TEXT)
        self.assertEqual(
            procs,
            [
                PCB(1, "P1", 0, 5, 2),
                PCB(2, "P2", 1, 3, 1),
                PCB(3, "P3", 2, 8, 4),
                PCB(4, "P4", 3, 6, 3),
            ],
        )
        self.assertTrue(all(p.state == State.NEW and p.remaining == p.burst for p in procs))

    def test_rows_keep_file_order_not_pid_order(self):
        procs = parse_csv("pid,name,arrival,burst,priority\n7,B,0,1,0\n2,A,0,1,0\n")
        self.assertEqual([p.pid for p in procs], [7, 2])

    def test_blank_lines_and_crlf_are_skipped(self):
        text = "\r\n\r\npid,name,arrival,burst,priority\r\n\r\n1,P1,0,5,2\r\n   \r\n2,P2,1,3,1\r\n\r\n"
        self.assertEqual([p.name for p in parse_csv(text)], ["P1", "P2"])

    def test_spaces_around_fields_are_ignored(self):
        procs = parse_csv("pid, name , arrival,burst ,priority\n 1 , P1 , 0 , 5 , 2 \n")
        self.assertEqual(procs, [PCB(1, "P1", 0, 5, 2)])

    def test_header_only_file_loads_zero_processes(self):
        self.assertEqual(parse_csv("pid,name,arrival,burst,priority\n"), [])

    def test_no_final_newline_is_fine(self):
        self.assertEqual(len(parse_csv("pid,name,arrival,burst,priority\n1,P1,0,5,2")), 1)

    def test_empty_text_is_e05(self):
        self.assertEqual(
            message_of(""),
            ("E05", "empty file, expected header 'pid,name,arrival,burst,priority'"),
        )

    def test_only_blank_lines_counts_as_empty(self):
        self.assertEqual(message_of("\n  \n\r\n")[0], "E05")

    def test_no_header_is_e05_on_line_1(self):
        self.assertEqual(
            message_of("1,P1,0,5,2\n2,P2,1,3,1\n"),
            (
                "E05",
                "line 1: expected header 'pid,name,arrival,burst,priority', got '1,P1,0,5,2'",
            ),
        )

    def test_header_line_number_counts_leading_blank_lines(self):
        self.assertEqual(
            message_of("\n\nfoo,bar\n"),
            ("E05", "line 3: expected header 'pid,name,arrival,burst,priority', got 'foo,bar'"),
        )

    def test_missing_extra_misspelt_or_reordered_header_columns_are_e05(self):
        for header in [
            "pid,name,arrival,burst",
            "pid,name,arrival,burst,priority,extra",
            "pid,name,arrival,burst,prio",
            "pid,name,burst,arrival,priority",
            "PID,name,arrival,burst,priority",
        ]:
            with self.subTest(header=header):
                code, message = message_of(header + "\n1,P1,0,5,2\n")
                self.assertEqual(code, "E05")
                self.assertTrue(message.startswith("line 1: expected header "))

    def test_short_row_names_its_line_number(self):
        self.assertEqual(
            message_of("pid,name,arrival,burst,priority\n1,P1,0,5,2\n2,P2,1,3,1\n3,P3,2,8\n"),
            ("E05", "line 4: expected 5 fields, got 4"),
        )

    def test_blank_lines_still_count_in_line_numbers(self):
        self.assertEqual(
            message_of("pid,name,arrival,burst,priority\n\n\n3,P3,2,8\n"),
            ("E05", "line 4: expected 5 fields, got 4"),
        )

    def test_burst_zero_negative_arrival_text_burst_negative_priority(self):
        header = "pid,name,arrival,burst,priority\n"
        self.assertEqual(
            message_of(header + "1,P1,0,0,2\n"),
            ("E03", "line 2: burst must be an integer >= 1, got '0'"),
        )
        self.assertEqual(
            message_of(header + "1,P1,-1,5,2\n"),
            ("E03", "line 2: arrival must be an integer >= 0, got '-1'"),
        )
        self.assertEqual(
            message_of(header + "1,P1,0,x,2\n"),
            ("E03", "line 2: burst must be an integer >= 1, got 'x'"),
        )
        self.assertEqual(
            message_of(header + "1,P1,0,5,-2\n"),
            ("E03", "line 2: priority must be an integer >= 0, got '-2'"),
        )

    def test_duplicate_pid_is_e08_on_the_second_line(self):
        self.assertEqual(
            message_of("pid,name,arrival,burst,priority\n1,P1,0,5,2\n2,P2,1,3,1\n2,P9,4,4,4\n"),
            ("E08", "line 4: pid 2 already exists"),
        )

    def test_an_earlier_bad_line_beats_a_later_duplicate(self):
        self.assertEqual(
            message_of("pid,name,arrival,burst,priority\n1,P1,0,5,2\n2,P2,1,x,1\n1,P3,2,8,4\n")[0],
            "E03",
        )


WORKLOADS = Path(__file__).resolve().parent.parent / "workloads"
HEADER_LINE = "pid,name,arrival,burst,priority"


class LoadCsvTests(unittest.TestCase):
    def setUp(self):
        self.table = ProcessTable()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def load_error(self, path):
        with self.assertRaises(MiniOSError) as caught:
            self.table.load_csv(str(path))
        return caught.exception.code, caught.exception.message

    def test_sample_csv_loads_four_new_pcbs_exactly_as_in_the_file(self):
        procs = self.table.load_csv(str(WORKLOADS / "sample.csv"))
        self.assertEqual(
            [(p.pid, p.name, p.arrival, p.burst, p.priority) for p in procs],
            [(1, "P1", 0, 5, 2), (2, "P2", 1, 3, 1), (3, "P3", 2, 8, 4), (4, "P4", 3, 6, 3)],
        )
        self.assertTrue(all(p.state == State.NEW and p.remaining == p.burst for p in procs))
        self.assertIs(self.table.procs, procs)

    def test_each_bad_workload_file_fires_its_own_error(self):
        expected = {
            "bad_no_header.csv": (
                "E05",
                "line 1: expected header 'pid,name,arrival,burst,priority', got '1,P1,0,5,2'",
            ),
            "bad_wrong_header.csv": (
                "E05",
                "line 1: expected header 'pid,name,arrival,burst,priority', "
                "got 'pid,name,arrival,burst,prio'",
            ),
            "bad_missing_column.csv": (
                "E05",
                "line 1: expected header 'pid,name,arrival,burst,priority', "
                "got 'pid,name,arrival,burst'",
            ),
            "bad_extra_column.csv": (
                "E05",
                "line 1: expected header 'pid,name,arrival,burst,priority', "
                "got 'pid,name,arrival,burst,priority,extra'",
            ),
            "bad_short_row.csv": ("E05", "line 4: expected 5 fields, got 4"),
            "bad_burst_zero.csv": ("E03", "line 2: burst must be an integer >= 1, got '0'"),
            "bad_burst_text.csv": ("E03", "line 2: burst must be an integer >= 1, got 'x'"),
            "bad_negative_arrival.csv": (
                "E03",
                "line 2: arrival must be an integer >= 0, got '-1'",
            ),
            "bad_negative_priority.csv": (
                "E03",
                "line 2: priority must be an integer >= 0, got '-2'",
            ),
            "bad_duplicate_pid.csv": ("E08", "line 4: pid 2 already exists"),
            "bad_empty.csv": (
                "E05",
                "empty file, expected header 'pid,name,arrival,burst,priority'",
            ),
        }
        on_disk = sorted(path.name for path in WORKLOADS.glob("bad_*.csv"))
        self.assertEqual(on_disk, sorted(expected))
        for name, outcome in expected.items():
            with self.subTest(file=name):
                self.assertEqual(self.load_error(WORKLOADS / name), outcome)

    def test_missing_file_is_e04_with_the_path_as_typed(self):
        self.assertEqual(self.load_error("nofile.csv"), ("E04", "cannot open 'nofile.csv'"))

    def test_a_directory_is_e04(self):
        self.assertEqual(self.load_error(self.folder)[0], "E04")

    def test_a_binary_file_is_e04(self):
        path = self.folder / "binary.csv"
        path.write_bytes(b"\xff\xfe\x00\x80\x81")
        self.assertEqual(self.load_error(path), ("E04", f"cannot open '{path}'"))

    def test_utf8_byte_order_mark_before_the_header_is_accepted(self):
        path = self.folder / "bom.csv"
        path.write_bytes(b"\xef\xbb\xbf" + (HEADER_LINE + "\n1,P1,0,5,2\n").encode("ascii"))
        self.assertEqual(self.table.load_csv(str(path)), [PCB(1, "P1", 0, 5, 2)])

    def test_failed_load_keeps_the_old_table(self):
        self.table.load_csv(str(WORKLOADS / "sample.csv"))
        before = list(self.table.procs)
        self.load_error(WORKLOADS / "bad_burst_zero.csv")
        self.load_error("nofile.csv")
        self.assertEqual(self.table.procs, before)
        self.assertEqual(len(self.table.procs), 4)

    def test_successful_load_replaces_the_table(self):
        self.table.load_csv(str(WORKLOADS / "sample.csv"))
        path = self.folder / "one.csv"
        path.write_text(HEADER_LINE + "\n9,Z,5,2,1\n", encoding="utf-8")
        self.table.load_csv(str(path))
        self.assertEqual([p.pid for p in self.table.procs], [9])

    def test_loaded_sample_feeds_the_scheduler_to_the_spec_fcfs_line(self):
        procs = self.table.load_csv(str(WORKLOADS / "sample.csv"))
        text = format_schedule(simulate(procs, "fcfs"))
        self.assertEqual(
            text.split("\n")[0], "GANTT: [0-P1-5] [5-P2-8] [8-P3-16] [16-P4-22]"
        )
        self.assertEqual(
            text.split("\n")[-1],
            "AVG_WT=5.75 AVG_TAT=11.25 AVG_RT=5.75 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=3",
        )


if __name__ == "__main__":
    unittest.main()
