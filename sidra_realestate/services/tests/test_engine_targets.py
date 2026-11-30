"""Pure tests for headline figure targets (UX-10). No Frappe needed."""

import unittest
from decimal import Decimal

from sidra_realestate.services.targets import DRAFT, rag


class TestRag(unittest.TestCase):
	def test_at_least_targets(self):
		self.assertEqual(rag("150000.00", 150000, "at_least"), "green")
		self.assertEqual(rag("136000.00", 150000, "at_least"), "amber")  # within 10 %
		self.assertEqual(rag("134999.99", 150000, "at_least"), "red")

	def test_at_most_limits(self):
		self.assertEqual(rag(5, 5, "at_most"), "green")
		self.assertEqual(rag("21900", 20000, "at_most"), "amber")
		self.assertEqual(rag("22001", 20000, "at_most"), "red")
		self.assertEqual(rag(1, 0, "at_most"), "red")  # a zero limit has no amber band

	def test_band_and_missing_values(self):
		self.assertEqual(rag(80, 100, "at_least", band_pct=25), "amber")
		self.assertIsNone(rag(None, 100, "at_least"))
		self.assertIsNone(rag(100, None, "at_least"))
		with self.assertRaises(ValueError):
			rag(1, 1, "sideways")

	def test_draft_numbers_cover_the_four_figures(self):
		self.assertEqual(set(DRAFT), {"sales_value", "cash_collected", "overdue_balance", "overdue_milestones"})
		self.assertTrue(all(isinstance(target, Decimal) for _kind, target in DRAFT.values()))


if __name__ == "__main__":
	unittest.main()
