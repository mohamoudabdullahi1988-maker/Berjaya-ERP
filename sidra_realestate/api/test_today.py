# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""The Berjaya Today page (docs/TODAY-PAGE_v0.1.md): panels by role, no zero for unreadable."""

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.api.today import get_today
from sidra_realestate.services.reservations import reserve_unit
from sidra_realestate.tests.helpers import (
	BUYER,
	COMPANY,
	GENERAL_MANAGER,
	INSPECTOR,
	OTHER_COMPANY,
	OUTSIDER,
	PROJECT_MANAGER,
	SALES_MANAGER,
	SALES_USER,
	as_user,
	ensure_base_records,
	make_job,
	make_scheme,
	make_unit,
	unique,
)

IGNORE_TEST_RECORD_DEPENDENCIES = ["Sidra Unit", "Customer", "Company", "Sidra Sale Contract"]


def _panels(result):
	return {panel["key"]: panel for panel in result["panels"]}


def _items(panel):
	return {row["key"]: row for row in (panel or {}).get("items", [])}


def _all_items(result):
	return [row for panel in result["panels"] for row in panel["items"]]


class TestToday(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()
		cls.scheme = make_scheme("_TEST-TODAY")
		make_unit(unique("_T-TODAY"), cls.scheme)  # Company scope for sales roles
		make_job()  # and for construction roles (staff_dashboard._companies)
		frappe.db.commit()

	def test_staff_only_and_company_checked(self):
		with as_user(OUTSIDER), self.assertRaises(frappe.PermissionError):
			get_today(company=COMPANY)
		with as_user(SALES_MANAGER), self.assertRaises(frappe.PermissionError):
			get_today(company="_No Such Company")

	def test_counts_are_whole_numbers_never_placeholders(self):
		for user in (SALES_USER, SALES_MANAGER, GENERAL_MANAGER, PROJECT_MANAGER, INSPECTOR):
			with as_user(user):
				result = get_today(company=COMPANY)
			for row in _all_items(result):
				self.assertIsInstance(row["count"], int, (user, row["key"]))
				self.assertGreaterEqual(row["count"], 0, (user, row["key"]))
				self.assertTrue(row["href"].startswith("/"), (user, row["key"]))
			self.assertEqual(
				[panel["key"] for panel in result["panels"]],
				[key for key in ("tasks", "approvals", "sales", "finance") if key in _panels(result)],
				user,
			)

	def test_panels_follow_roles(self):
		with as_user(PROJECT_MANAGER):
			pm = _panels(get_today(company=COMPANY))
		self.assertIn("tasks", pm)
		self.assertNotIn("sales", pm, "a construction role sees no Sales panel")
		self.assertNotIn("finance", pm)
		self.assertLessEqual({"stages", "boq", "variations"}, set(_items(pm.get("approvals"))))
		self.assertFalse({"contracts", "discounts", "kyc", "kyc_access"} & set(_items(pm.get("approvals"))))

		with as_user(SALES_USER):
			sales_user = _panels(get_today(company=COMPANY))
		self.assertIn("sales", sales_user)
		self.assertNotIn("finance", sales_user)
		self.assertLessEqual(
			{"reservations", "quotations", "draft_contracts", "installments_today"},
			set(_items(sales_user["sales"])),
		)
		approvals = _items(sales_user.get("approvals"))
		self.assertNotIn("contracts", approvals, "a Sales User cannot confirm contracts")
		self.assertNotIn("discounts", approvals)

		with as_user(SALES_MANAGER):
			manager = _items(_panels(get_today(company=COMPANY))["approvals"])
		self.assertLessEqual({"contracts", "discounts", "kyc"}, set(manager))
		self.assertNotIn("kyc_access", manager, "KYC access is decided by the General Manager")

		with as_user(GENERAL_MANAGER):
			gm = _panels(get_today(company=COMPANY))
		self.assertIn("kyc_access", _items(gm["approvals"]))
		self.assertIn("discounts", _items(gm["approvals"]))
		self.assertNotIn("contracts", _items(gm["approvals"]), "the General Manager only reads contracts")
		self.assertNotIn("sales", gm)

	def test_unreadable_counts_are_left_out_not_zero(self):
		with as_user(INSPECTOR):
			result = get_today(company=COMPANY)
		keys = {row["key"] for row in _all_items(result)}
		for key in (
			"leads",
			"reservations",
			"quotations",
			"contracts",
			"installments_today",
			"overdue_terms",
		):
			self.assertNotIn(key, keys, key)
		self.assertIn("inspections", _items(_panels(result)["approvals"]))

	def test_reservation_count_is_company_scoped_and_read_only(self):
		def reservations(user, company):
			with as_user(user):
				return _items(_panels(get_today(company=company))["sales"])["reservations"]

		before = reservations(SALES_MANAGER, COMPANY)["count"]
		other_before = reservations("Administrator", OTHER_COMPANY)["count"]
		unit = make_unit(unique("_T-TODAY"), self.scheme)
		reserve_unit(unit.name, BUYER, days=2)
		modified = frappe.db.get_value("Sidra Unit", unit.name, "modified")
		after = reservations(SALES_MANAGER, COMPANY)
		self.assertEqual(after["count"], before + 1)
		self.assertEqual(reservations("Administrator", OTHER_COMPANY)["count"], other_before)
		self.assertIn("/desk/sidra-reservation?", after["href"])
		self.assertIn("company=", after["href"])
		self.assertEqual(frappe.db.get_value("Sidra Unit", unit.name, "modified"), modified, "read-only")

	def test_my_tasks_come_from_the_work_queue(self):
		with as_user("Administrator"):
			task = frappe.get_doc(
				{
					"doctype": "ToDo",
					"allocated_to": PROJECT_MANAGER,
					"description": "<p>_Test check the site diary</p>",
					"date": frappe.utils.add_days(frappe.utils.today(), -1),
				}
			).insert()
		with as_user(PROJECT_MANAGER):
			panel = _panels(get_today(company=COMPANY))["tasks"]
		self.assertGreaterEqual(_items(panel)["open_tasks"]["count"], 1)
		self.assertGreaterEqual(_items(panel)["due_tasks"]["count"], 1)
		self.assertEqual(_items(panel)["open_tasks"]["href"], "/berjaya/my-work")
		preview = {row["name"]: row for row in panel["tasks"]}
		if task.name in preview:  # the preview shows the earliest five
			self.assertEqual(preview[task.name]["description"], "_Test check the site diary")
		with as_user(SALES_MANAGER):
			others = _panels(get_today(company=COMPANY))["tasks"]["tasks"]
		self.assertNotIn(task.name, [row["name"] for row in others])
