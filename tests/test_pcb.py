import json
import unittest
from dataclasses import asdict

from minios.errors import MiniOSError
from minios.pcb import PCB, State, parse_int, parse_row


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


if __name__ == "__main__":
    unittest.main()
