"""Checks that every problem planted in the sample data is found.
Run: python -m unittest test_reconcile.py
"""
import os
import tempfile
import unittest

import reconcile

HERE = os.path.dirname(os.path.abspath(__file__))


class PlantedProblems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = os.path.join(tempfile.mkdtemp(), "exceptions.csv")
        cls.pairs, cls.exc = reconcile.main(
            os.path.join(HERE, "data", "bank.csv"), os.path.join(HERE, "data", "ledger.csv"), out)
        cls.by_ref = {}
        for side, x, reason in cls.exc:
            cls.by_ref.setdefault(x["ref"], []).append((side, reason))

    def reasons(self, ref):
        return " | ".join(r for _, r in self.by_ref.get(ref, []))

    def test_bank_charge_not_in_books(self):
        self.assertIn("bank charge", self.reasons("CHG"))

    def test_transposed_digits(self):
        self.assertIn("two digits swapped", self.reasons("INV1102"))

    def test_unpresented_cheque(self):
        self.assertIn("unpresented payment", self.reasons("CHQ0451"))

    def test_outstanding_lodgement(self):
        self.assertIn("outstanding lodgement", self.reasons("INV1103"))

    def test_duplicate_entry(self):
        self.assertIn("duplicate", self.reasons("PO351"))

    def test_receipt_missing_from_books(self):
        self.assertIn("unrecorded receipt", self.reasons("DD"))

    def test_cut_off(self):
        self.assertIn("cut off", self.reasons("DD552"))

    def test_timing_lags_are_matched_not_flagged(self):
        for ref in ("INV1100", "PO350", "INV1101"):
            self.assertNotIn(ref, self.by_ref)

    def test_exceptions_explain_the_whole_difference(self):
        bank = reconcile.read_lines(os.path.join(HERE, "data", "bank.csv"))
        ledger = reconcile.read_lines(os.path.join(HERE, "data", "ledger.csv"))
        difference = sum(b["amount"] for b in bank) - sum(l["amount"] for l in ledger)
        explained = sum(x["amount"] if side == "bank" else -x["amount"] for side, x, _ in self.exc)
        self.assertEqual(difference, explained)


if __name__ == "__main__":
    unittest.main()
