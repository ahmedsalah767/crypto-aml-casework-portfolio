import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from aml_casework import Alert, Customer, Transaction, consolidate_cases, detect_rapid_movement, detect_structuring, render_case


class AmlCaseworkTests(unittest.TestCase):
    def transaction(self, tx_id, customer, hour, direction, amount):
        return Transaction(tx_id, customer, datetime(2026, 1, 1, hour, tzinfo=timezone.utc), direction, amount,
                           "USDT", "CP", "low", "on-chain", "UAE", "D1")

    def test_structuring_rule(self):
        transactions = [self.transaction("T1", "C1", 1, "outgoing", 9000), self.transaction("T2", "C1", 2, "outgoing", 9500),
                        self.transaction("T3", "C1", 3, "outgoing", 9800)]
        alerts = detect_structuring(transactions)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].rule_id, "TM-002")

    def test_rapid_movement_rule(self):
        transactions = [self.transaction("T1", "C1", 1, "incoming", 10000), self.transaction("T2", "C1", 2, "outgoing", 9000)]
        self.assertEqual(len(detect_rapid_movement(transactions)), 1)

    def test_case_consolidation_and_narrative(self):
        customer = Customer("C1", "Individual", "UAE", False, "Active", 10000, False, "Medium")
        alerts = [Alert("C1", "TM-001", "High-risk counterparty", 45, ("T1",), "Synthetic evidence")]
        cases = consolidate_cases({"C1": customer}, alerts)
        self.assertEqual(cases[0]["priority"], "Low" if cases[0]["score"] < 40 else "Medium")
        narrative = render_case(cases[0])
        self.assertIn("not a SAR/STR", narrative)
        self.assertIn("Synthetic evidence", narrative)


if __name__ == "__main__":
    unittest.main()
