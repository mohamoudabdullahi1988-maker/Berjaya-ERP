# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Customer answer card (docs/CUSTOMER-CARD_v0.1.md). Synthetic names and numbers only."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from sidra_realestate.api.customer_card import NOT_LINKED, get_customer_card
from sidra_realestate.sidra_construction.doctype.sidra_construction_job.sidra_construction_job import (
	certify_stage,
)
from sidra_realestate.tests.helpers import (
	COMPANY,
	OUTSIDER,
	PROJECT_MANAGER,
	SALES_USER,
	as_user,
	ensure_base_records,
	ensure_customer,
	ensure_verified_kyc,
	make_confirmed_contract,
	unique,
)


class TestCustomerCard(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()

	def buyer(self):
		# A fresh buyer per test, so agreements from other tests never crowd the card.
		customer = ensure_customer(unique("_Test Card Buyer"))
		ensure_verified_kyc(customer)
		return customer

	def card_row(self, card, name):
		return next(row for row in card["agreements"] if row["name"] == name)

	def test_customer_read_is_required(self):
		customer = self.buyer()
		with as_user(OUTSIDER), self.assertRaises(frappe.PermissionError):
			get_customer_card(customer)

	def test_next_due_is_first_row_on_or_after_today(self):
		customer = self.buyer()
		with as_user("Administrator"):
			contract = make_confirmed_contract(unique("_T-CCA"), customer=customer)
		rows = sorted(contract.schedule, key=lambda r: (str(r.due_date), r.idx))
		self.assertGreaterEqual(len(rows), 3)
		pinned = getdate(rows[1].due_date)  # "today" is the second row's own due date
		with (
			as_user("Administrator"),
			patch("sidra_realestate.api.customer_card._today", return_value=pinned),
		):
			card = get_customer_card(customer)
		row = self.card_row(card, contract.name)
		self.assertEqual((row["status"], row["type"]), ("Confirmed", "Installment"))
		self.assertEqual(row["unit_label"].split()[-1], contract.units[0].unit)
		self.assertEqual(row["agreed_value"], "10000.00")
		self.assertEqual(row["next_due"]["due_date"], str(rows[1].due_date))
		self.assertEqual(row["next_due"]["amount"], f"{rows[1].amount:.2f}")
		earlier = [r for r in rows if getdate(r.due_date) < pinned]
		# Rows before today are reported as scheduled, never as unpaid.
		self.assertEqual(row["scheduled_before_today"]["count"], len(earlier))
		self.assertNotIn("overdue", row)
		self.assertNotIn("unpaid", row)

		with (
			as_user("Administrator"),
			patch(
				"sidra_realestate.api.customer_card._today",
				return_value=getdate(add_days(rows[-1].due_date, 1)),
			),
		):
			late = self.card_row(get_customer_card(customer), contract.name)
		self.assertIsNone(late["next_due"])
		self.assertTrue(late["next_due_reason"])

	def test_balance_is_null_without_a_verified_invoice_link(self):
		customer = self.buyer()
		with as_user("Administrator"):
			contract = make_confirmed_contract(unique("_T-CCB"), customer=customer)
			row = self.card_row(get_customer_card(customer), contract.name)
		self.assertIsNone(row["balance"])
		self.assertEqual(row["balance_reason"], NOT_LINKED)
		self.assertIsNone(row["last_receipt"])
		self.assertTrue(row["last_receipt_reason"])
		with as_user(SALES_USER):
			row = self.card_row(get_customer_card(customer), contract.name)
		self.assertIsNone(row["balance"])  # unknown is never zero
		# G51: Sales reads the agreement's own links even without Sales Invoice read.
		self.assertEqual(row["balance_reason"], NOT_LINKED)

	def test_balance_and_last_receipt_come_from_the_account_statement(self):
		customer = self.buyer()
		with as_user("Administrator"):
			contract = make_confirmed_contract(unique("_T-CCC"), customer=customer)
		statement = {
			"can_verify": False,
			"can_read_invoices": True,
			"can_read_receipts": True,
			"invoices": [{"name": "SYN-INV-1"}],
			"balances": [{"currency": "USD", "amount": "4500.00"}],
			"receipts": [
				{
					"id": "a",
					"receipt": "SYN-PE-1",
					"posting_date": "2026-11-06",
					"currency": "USD",
					"invoice": "SYN-INV-1",
					"term": None,
					"amount": 300,
				},
				{
					"id": "b",
					"receipt": "SYN-PE-2",
					"posting_date": "2026-11-20",
					"currency": "USD",
					"invoice": "SYN-INV-1",
					"term": "T1",
					"amount": 150,
				},
				{
					"id": "c",
					"receipt": "SYN-PE-2",
					"posting_date": "2026-11-20",
					"currency": "USD",
					"invoice": "SYN-INV-1",
					"term": "T2",
					"amount": 50,
				},
			],
		}
		with (
			as_user("Administrator"),
			patch("sidra_realestate.api.customer_card.account_statement", return_value=statement),
		):
			row = self.card_row(get_customer_card(customer), contract.name)
		self.assertEqual(row["balance"], {"amount": "4500.00", "currency": "USD"})
		self.assertEqual(
			row["last_receipt"],
			{"receipt": "SYN-PE-2", "posting_date": "2026-11-20", "currency": "USD", "amount": "200.00"},
		)

	def test_unreadable_contract_is_left_out(self):
		customer = self.buyer()
		with as_user("Administrator"):
			shown = make_confirmed_contract(unique("_T-CCD"), customer=customer)
			hidden = make_confirmed_contract(unique("_T-CCE"), customer=customer)
		permission = frappe.get_doc(
			{
				"doctype": "User Permission",
				"user": SALES_USER,
				"allow": "Sidra Sale Contract",
				"for_value": shown.name,
				"apply_to_all_doctypes": 1,
			}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=SALES_USER)
		try:
			with as_user(SALES_USER):
				card = get_customer_card(customer)
		finally:
			frappe.delete_doc("User Permission", permission.name, ignore_permissions=True)
			frappe.clear_cache(user=SALES_USER)
		names = [row["name"] for row in card["agreements"]]
		self.assertIn(shown.name, names)
		self.assertNotIn(hidden.name, names)
		# A Sales User cannot read construction jobs: the group is unavailable, not empty.
		self.assertIn("construction", [row["kind"] for row in card["unavailable"]])

	def test_construction_job_shows_stage_progress_and_latest_certificate(self):
		customer = self.buyer()
		job = frappe.get_doc(
			{
				"doctype": "Sidra Construction Job",
				"customer": customer,
				"company": COMPANY,
				"service_type": "Full Construction",
				"status": "In Progress",
				"plot_number": "_T-112",
				"stages": [
					{
						"stage_name": "Foundation",
						"status": "Completed",
						"completion_pct": 100,
						"actual_start": add_days(today(), -20),
						"actual_end": add_days(today(), -1),
					},
					{"stage_name": "Structure", "status": "In Progress", "completion_pct": 40},
				],
			}
		).insert(ignore_permissions=True)
		with as_user(PROJECT_MANAGER):
			certify_stage(job.name, job.stages[0].name)
		with as_user("Administrator"):
			row = self.card_row(get_customer_card(customer), job.name)
		self.assertEqual(row["unit_label"], "Plot _T-112")
		self.assertIsNone(row["agreed_value"])  # no approved quotation yet
		self.assertIsNone(row["balance"])
		build = row["construction"]
		self.assertEqual((build["current_stage"], build["progress"]), ("Structure", 70))
		self.assertEqual(build["latest_certified"]["stage"], "Foundation")
		self.assertTrue(build["latest_certified"]["certified_on"])

	def test_primary_contact_numbers_need_contact_read(self):
		customer = self.buyer()
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": unique("_Test Card Contact"),
				"phone_nos": [{"phone": "+252630000123", "is_primary_mobile_no": 1}],
				"links": [{"link_doctype": "Customer", "link_name": customer}],
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Customer", customer, "customer_primary_contact", contact.name)
		with as_user("Administrator"):
			card = get_customer_card(customer)
		self.assertEqual(card["contact"]["mobile_no"], "+252630000123")
		self.assertIsNone(card["contact_reason"])
