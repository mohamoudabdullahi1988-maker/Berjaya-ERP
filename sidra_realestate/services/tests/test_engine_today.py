import unittest
from datetime import date

from sidra_realestate.services import today as rules


class TestTodayRules(unittest.TestCase):
	def test_unreadable_count_is_left_out_but_zero_is_kept(self):
		self.assertIsNone(rules.item("a", "A", None, "/x"))
		self.assertIsNone(rules.item("a", "A", True, "/x"), "a boolean is not a count")
		self.assertIsNone(rules.item("a", "A", -1, "/x"))
		self.assertEqual(rules.item("a", "A", 0, "/x")["count"], 0)

	def test_panel_with_nothing_readable_is_left_out(self):
		self.assertIsNone(rules.panel("sales", "Sales", "", items=[None, None]))
		self.assertIsNone(rules.panel("finance", "Finance", "", items=[None], links=[]))
		kept = rules.panel("sales", "Sales", "", items=[None, rules.item("a", "A", 0, "/x")])
		self.assertEqual([row["key"] for row in kept["items"]], ["a"])
		only_links = rules.panel("finance", "Finance", "", links=[{"key": "s", "label": "S", "href": "/s"}])
		self.assertEqual(only_links["items"], [])
		tasks = rules.panel("tasks", "My tasks", "", tasks=[])
		self.assertEqual(tasks["tasks"], [])

	def test_panel_order(self):
		panels = [{"key": key} for key in ("finance", "sales", "tasks", "approvals", "other")]
		self.assertEqual(
			[row["key"] for row in rules.ordered([None, *panels])],
			["tasks", "approvals", "sales", "finance", "other"],
		)

	def test_discount_levels_follow_the_approval_rule(self):
		self.assertEqual(rules.discount_levels({"Sidra Sales User"}), [])
		self.assertEqual(rules.discount_levels({"Sidra Sales Manager"}), ["Sidra Sales Manager"])
		self.assertEqual(
			rules.discount_levels({"Sidra General Manager"}), ["Sidra Sales Manager", "Sidra General Manager"]
		)

	def test_role_gates(self):
		self.assertTrue(rules.shows_sales({"Sidra Sales User"}))
		self.assertFalse(rules.shows_sales({"Sidra Finance Reviewer", "Sidra Project Manager"}))
		self.assertTrue(rules.shows_finance({"Accounts User"}))
		self.assertFalse(rules.shows_finance({"Sidra Sales Manager"}))

	def test_soon_window_and_due_tasks(self):
		day = date(2026, 11, 29)
		self.assertEqual(rules.soon_window(day), ["2026-11-29", "2026-12-02"])
		tasks = [{"date": "2026-11-28"}, {"date": date(2026, 11, 29)}, {"date": "2026-11-30"}, {"date": None}]
		self.assertEqual(rules.due_by(tasks, day), 2)


if __name__ == "__main__":
	unittest.main()
