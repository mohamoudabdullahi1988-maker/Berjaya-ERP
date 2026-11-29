"""Due-today windows, exact amounts and contact choice, without Frappe."""

import unittest
from datetime import date

from sidra_realestate.services.due_today import (
	choose_contact,
	date_state,
	exact_amount,
	parse_day,
	total,
	window_bounds,
)

DAY = date(2026, 11, 29)


class TestDueToday(unittest.TestCase):
	def test_windows_are_inclusive_and_do_not_overlap(self):
		self.assertEqual(window_bounds("today", DAY), (DAY, DAY))
		self.assertEqual(window_bounds("overdue_7", DAY), (date(2026, 11, 22), date(2026, 11, 28)))
		self.assertEqual(window_bounds("next_7", DAY), (date(2026, 11, 30), date(2026, 12, 6)))
		with self.assertRaises(ValueError):
			window_bounds("overdue", DAY)

	def test_windows_cross_month_and_year_ends(self):
		self.assertEqual(window_bounds("next_7", date(2026, 12, 28))[1], date(2027, 1, 4))
		self.assertEqual(window_bounds("overdue_7", date(2027, 1, 3))[0], date(2026, 12, 27))
		self.assertEqual(window_bounds("next_7", date(2028, 2, 25))[1], date(2028, 3, 3))

	def test_day_defaults_to_today_and_rejects_loose_input(self):
		self.assertEqual(parse_day(None, DAY), DAY)
		self.assertEqual(parse_day("", DAY), DAY)
		self.assertEqual(parse_day("2026-11-30", DAY), date(2026, 11, 30))
		for value in ("2026-11-31", "29/11/2026", "2026-11-29T00:00", "1899-12-31", 20261129):
			with self.subTest(value=value), self.assertRaises(ValueError):
				parse_day(value, DAY)

	def test_date_state(self):
		self.assertEqual(date_state(date(2026, 11, 28), DAY), "past_due")
		self.assertEqual(date_state(DAY, DAY), "today")
		self.assertEqual(date_state(date(2026, 11, 30), DAY), "upcoming")

	def test_amounts_are_exact_and_unknown_is_not_zero(self):
		self.assertEqual(exact_amount("250"), "250.00")
		self.assertEqual(exact_amount(0.1), "0.10")
		for value in (None, "", "NaN", "Infinity", "-1", True):
			with self.subTest(value=value):
				self.assertIsNone(exact_amount(value))
		self.assertEqual(total(["0.10", "0.20"]), "0.30")
		self.assertEqual(total([]), "0.00")
		self.assertIsNone(total(["1.00", None]))

	def test_contact_choice_never_guesses(self):
		self.assertEqual(choose_contact("C-1", ["C-2", "C-3"]), "C-1")
		self.assertEqual(choose_contact(None, ["C-2"]), "C-2")
		self.assertEqual(choose_contact(None, ["C-2", "C-2"]), "C-2")
		self.assertIsNone(choose_contact(None, ["C-2", "C-3"]))
		self.assertIsNone(choose_contact(None, []))


if __name__ == "__main__":
	unittest.main()
