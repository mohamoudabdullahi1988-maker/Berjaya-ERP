"""Pure tests for the order of sale contracts in lists (UX-03). No Frappe needed."""

import unittest
from datetime import date

from sidra_realestate.services.contract_order import signed_first


def row(name, docstatus, signed_on):
	return {"name": name, "docstatus": docstatus, "signed_on": signed_on}


class TestSignedFirst(unittest.TestCase):
	def test_newest_signing_first_not_last_modified(self):
		# The benchmark case: SSC-00064 (signed 13 Feb) showed above SSC-00057 (13 Sep).
		rows = [row("SSC-2026-00064", 1, date(2026, 2, 13)), row("SSC-2026-00057", 1, date(2026, 9, 13))]
		self.assertEqual([r["name"] for r in signed_first(rows)], ["SSC-2026-00057", "SSC-2026-00064"])

	def test_drafts_after_confirmed_and_cancelled_last(self):
		rows = [
			row("SSC-3", 0, None),
			row("SSC-1", 2, "2026-11-01"),
			row("SSC-2", 1, "2026-01-05"),
			row("SSC-4", 0, "2026-11-20"),
		]
		self.assertEqual([r["name"] for r in signed_first(rows)], ["SSC-2", "SSC-4", "SSC-3", "SSC-1"])

	def test_same_day_by_reference_newest_first_and_text_dates(self):
		rows = [row("SSC-10", 1, "2026-11-28"), row("SSC-11", 1, "2026-11-28 00:00:00"), row("SSC-9", 1, "bad")]
		self.assertEqual([r["name"] for r in signed_first(rows)], ["SSC-11", "SSC-10", "SSC-9"])

	def test_input_is_not_changed(self):
		rows = [row("A", 1, "2026-01-01"), row("B", 1, "2026-02-01")]
		signed_first(rows)
		self.assertEqual([r["name"] for r in rows], ["A", "B"])


if __name__ == "__main__":
	unittest.main()
