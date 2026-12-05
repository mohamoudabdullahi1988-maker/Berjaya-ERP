# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Due today list (docs/DUE-TODAY_v0.1.md): calendar scope, Mogadishu windows, contact privacy."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days

from sidra_realestate.api.due_today import get_due_list
from sidra_realestate.api.executive_dashboard import snapshot_time
from sidra_realestate.api.staff_dashboard import get_installment_calendar
from sidra_realestate.install import ensure_contract_profiles
from sidra_realestate.tests.helpers import (
	COMPANY,
	OTHER_COMPANY,
	OUTSIDER,
	SALES_MANAGER,
	as_user,
	attach_signed_copy,
	ensure_base_records,
	ensure_customer,
	ensure_user,
	ensure_verified_kyc,
	make_job,
	make_scheme,
	make_unit,
	unique,
)

PROJECT_MANAGER = "sidra.projects@example.com"
# Offsets from today (Africa/Mogadishu) and a distinct amount for each, so a row is identified
# by its amount: two days just outside each window and every window edge.
OFFSETS = {-8: 8, -7: 7, -1: 1, 0: 100, 1: 11, 7: 17, 8: 18}


class TestDueToday(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()
		ensure_contract_profiles()
		cls.scheme = make_scheme("_TEST-DUE")
		ensure_user(PROJECT_MANAGER, ["Sidra Project Manager"])
		frappe.db.commit()

	def setUp(self):
		frappe.db.savepoint("due_today")
		self.today = snapshot_time().date()  # windows use Mogadishu, not the site's calendar
		self.buyer = ensure_customer(unique("_Test Buyer Due"))
		ensure_verified_kyc(self.buyer)

	def tearDown(self):
		frappe.db.rollback(save_point="due_today")

	def contract(self, offsets=None, submit=True, customer=None):
		offsets = OFFSETS if offsets is None else offsets
		signed = add_days(self.today, -10)
		unit = make_unit(unique("_T-DUE"), self.scheme).name
		price = sum(offsets.values())
		doc = frappe.get_doc(
			{
				"doctype": "Sidra Sale Contract",
				"contract_type": "Installment",
				"source": "External (registered)",
				"external_reference": unique("EXT-DUE"),
				"customer": customer or self.buyer,
				"company": COMPANY,
				"signed_on": signed,
				"agreed_price": price,
				"units": [{"unit": unit, "allocated_price": price}],
				"schedule": [
					{"row_type": "Installment", "due_date": add_days(self.today, days), "amount": amount}
					for days, amount in offsets.items()
				],
			}
		).insert(ignore_permissions=True)
		attach_signed_copy(doc)
		if submit:
			doc.submit()
		self.unit = unit
		return doc

	def mine(self, data, doc):
		return [row for row in data["rows"] if row["contract_id"] == doc.name]

	def test_windows_follow_mogadishu_today_and_edges(self):
		doc = self.contract()
		with as_user(SALES_MANAGER):
			today = get_due_list(COMPANY)
			past = get_due_list(COMPANY, window="overdue_7")
			upcoming = get_due_list(COMPANY, window="next_7")
			tomorrow = get_due_list(COMPANY, day=str(add_days(self.today, 1)), window="today")
			with self.assertRaises(frappe.ValidationError):
				get_due_list(COMPANY, window="overdue")
			with self.assertRaises(frappe.ValidationError):
				get_due_list(COMPANY, day="29/11/2026")
		self.assertEqual(today["day"], self.today.isoformat())
		self.assertEqual([r["amount"] for r in self.mine(today, doc)], ["100.00"])
		self.assertEqual([r["amount"] for r in self.mine(past, doc)], ["7.00", "1.00"])
		self.assertEqual([r["amount"] for r in self.mine(upcoming, doc)], ["11.00", "17.00"])
		self.assertEqual([r["amount"] for r in self.mine(tomorrow, doc)], ["11.00"])
		self.assertEqual(
			(past["start"], past["end"]), (str(add_days(self.today, -7)), str(add_days(self.today, -1)))
		)
		self.assertEqual({r["date_state"] for r in self.mine(past, doc)}, {"past_due"})
		row = self.mine(today, doc)[0]
		self.assertEqual(row["unit_label"], self.unit)
		self.assertEqual(row["units"][0]["unit"], self.unit)
		self.assertEqual(row["customer"], self.buyer)
		self.assertEqual(row["currency"], today["currency"])
		self.assertEqual(today["basis"], "gross_schedule")
		self.assertFalse(today["allocation_available"])  # never claims a row is unpaid
		self.assertTrue(today["notice"])

	def test_matches_the_calendar_for_today(self):
		doc = self.contract()
		with as_user(SALES_MANAGER):
			due = get_due_list(COMPANY)
			calendar = get_installment_calendar(COMPANY, self.today.strftime("%Y-%m"))
		day = self.today.isoformat()
		self.assertEqual(
			sorted(r["id"] for r in due["rows"]),
			sorted(e["id"] for e in calendar["events"] if e["due_date"] == day),
		)
		self.assertTrue(self.mine(due, doc))

	def test_draft_cancelled_and_future_signed_contracts_are_excluded(self):
		draft = self.contract({0: 5}, submit=False)
		cancelled = self.contract({0: 6})
		frappe.db.set_value("Sidra Sale Contract", cancelled.name, "docstatus", 2)
		future = self.contract({0: 9})
		frappe.db.set_value("Sidra Sale Contract", future.name, "signed_on", add_days(self.today, 1))
		with as_user(SALES_MANAGER):
			shown = {row["contract_id"] for row in get_due_list(COMPANY)["rows"]}
		self.assertFalse({draft.name, cancelled.name, future.name} & shown)

	def test_other_companies_and_roles_are_refused(self):
		with as_user(SALES_MANAGER), self.assertRaises(frappe.PermissionError):
			get_due_list("_No Such Company")
		with as_user(OUTSIDER), self.assertRaises(frappe.PermissionError):
			get_due_list(COMPANY)
		self.contract()
		with as_user(PROJECT_MANAGER):
			# The company selector can establish scope from a readable construction job.
			make_job(plot_number=unique("_T-DUE-JOB"))
			data = get_due_list(COMPANY)
			self.assertFalse(data["available"])
			self.assertEqual(data["rows"], [])
		permission = frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": SALES_MANAGER,
				"allow": "Company",
				"for_value": COMPANY,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=SALES_MANAGER)
		try:
			with as_user(SALES_MANAGER), self.assertRaises(frappe.PermissionError):
				get_due_list(OTHER_COMPANY)
		finally:
			frappe.delete_doc("User Permission", permission.name, ignore_permissions=True)
			frappe.clear_cache(user=SALES_MANAGER)

	def primary_contact(self, mobile):
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": unique("_Test Due Contact"),
				"phone_nos": [{"phone": mobile, "is_primary_mobile_no": 1}],
				"links": [{"link_doctype": "Customer", "link_name": self.buyer}],
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Customer", self.buyer, "customer_primary_contact", contact.name)
		return contact

	def test_contact_number_only_when_the_contact_is_readable(self):
		contact = self.primary_contact("+252630000199")  # synthetic number
		other = frappe.get_doc({"doctype": "Contact", "first_name": unique("_Test Other Contact")}).insert(
			ignore_permissions=True
		)
		doc = self.contract({0: 3})
		data = get_due_list(COMPANY)  # Administrator may read the Contact
		self.assertEqual(
			self.mine(data, doc)[0]["contact"],
			{"available": True, "name": contact.name, "mobile_no": "+252630000199", "phone": None},
		)
		permission = frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": SALES_MANAGER,
				"allow": "Contact",
				"for_value": other.name,
				"apply_to_all_doctypes": 0,
				"applicable_for": "Contact",
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=SALES_MANAGER)
		try:
			with as_user(SALES_MANAGER):
				row = self.mine(get_due_list(COMPANY), doc)[0]
		finally:
			frappe.delete_doc("User Permission", permission.name, ignore_permissions=True)
			frappe.clear_cache(user=SALES_MANAGER)
		self.assertFalse(row["contact"]["available"])
		self.assertTrue(row["contact"]["reason"])
		self.assertNotIn("mobile_no", row["contact"])
		self.assertNotIn("phone", row["contact"])

	def test_unsubscribed_or_ambiguous_contacts_give_no_number(self):
		contact = self.primary_contact("+252630000198")
		frappe.db.set_value("Contact", contact.name, "unsubscribed", 1)
		doc = self.contract({0: 4})
		row = self.mine(get_due_list(COMPANY), doc)[0]
		self.assertEqual(row["contact"]["available"], False)
		self.assertNotIn("mobile_no", row["contact"])

		frappe.db.set_value("Customer", self.buyer, "customer_primary_contact", None)
		frappe.db.set_value("Contact", contact.name, "unsubscribed", 0)
		frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": unique("_Test Second Contact"),
				"links": [{"link_doctype": "Customer", "link_name": self.buyer}],
			}
		).insert(ignore_permissions=True)
		row = self.mine(get_due_list(COMPANY), doc)[0]
		self.assertEqual(row["contact"]["available"], False)  # two contacts, no primary: no guess
