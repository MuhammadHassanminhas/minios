import json
import unittest
from dataclasses import asdict

from minios.pcb import PCB, State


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


if __name__ == "__main__":
    unittest.main()
