# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Controller rules of Sidra Payment Notice: what a form save may and may not change (G50)."""

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.api.test_payment_notices import (
	FINANCE,
	NOTICE,
	OTHER_REPORTER,
	REPORTER,
	PaymentNoticeFixtures,
)
from sidra_realestate.tests.helpers import SALES_MANAGER, as_user, make_confirmed_contract, unique

IGNORE_TEST_RECORD_DEPENDENCIES = [
	"Company",
	"Customer",
	"User",
	"Currency",
	"Mode of Payment",
	"Sales Invoice",
	"Payment Entry",
	"Sidra Payment Notice Event",
]


class TestSidraPaymentNotice(PaymentNoticeFixtures, IntegrationTestCase):
	def test_server_fields_cannot_be_set_from_a_form(self):
		name = self.report()
		with as_user(REPORTER):
			doc = frappe.get_doc(NOTICE, name)
			doc.status = "Confirmed"
			doc.reported_by = SALES_MANAGER
			doc.return_reason = "_Test forged"
			doc.payer_reference = "ZAAD-TX-0003"
			doc.save()
		doc.reload()
		self.assertEqual((doc.status, doc.reported_by, doc.return_reason), ("Reported", REPORTER, None))
		self.assertEqual(doc.payer_reference, "ZAAD-TX-0003")  # Sales may still correct the report

	def test_history_cannot_be_changed(self):
		name = self.report()
		with as_user(REPORTER):
			doc = frappe.get_doc(NOTICE, name)
			doc.append("events", {"event": "Confirmed", "user": REPORTER})
			with self.assertRaisesRegex(frappe.ValidationError, "history"):
				doc.save()

	def test_a_new_notice_starts_reported_and_unsent(self):
		with as_user(REPORTER):
			doc = frappe.get_doc(
				{
					"doctype": NOTICE,
					"agreement_doctype": "Sidra Sale Contract",
					"agreement": self.contract.name,
					"sales_invoice": self.invoice.name,
					"payment_term": self.term,
					"amount": 25,
					"mode_of_payment": "ZAAD",
					"received_on": self.day,
					"status": "Confirmed",
					"reported_on": frappe.utils.now_datetime(),
					"events": [{"event": "Confirmed", "user": REPORTER}],
				}
			).insert()
		self.assertEqual((doc.status, doc.reported_on, doc.events), ("Reported", None, []))
		self.assertEqual(
			(doc.customer, doc.company, doc.currency), (self.contract.customer, self.contract.company, "USD")
		)

	def test_agreement_is_set_once(self):
		name = self.report()
		with as_user("Administrator"):
			other = make_confirmed_contract(unique("_T-PNC"))
		with as_user(REPORTER):
			doc = frappe.get_doc(NOTICE, name)
			doc.agreement = other.name
			with self.assertRaises(frappe.ValidationError):
				doc.save()

	def test_only_sales_saves_and_nobody_deletes(self):
		name = self.report()
		with as_user(FINANCE):
			doc = frappe.get_doc(NOTICE, name)
			doc.payer_reference = "_Test Finance edit"
			with self.assertRaises(frappe.PermissionError):
				doc.save()
		with as_user(OTHER_REPORTER), self.assertRaises(frappe.PermissionError):
			frappe.get_doc(NOTICE, name).check_permission("write")
		with as_user("Administrator"), self.assertRaises(frappe.PermissionError):
			frappe.delete_doc(NOTICE, name)

	def test_a_prepared_draft_freezes_the_report(self):
		name = self.report()
		self.prepared(name)
		with as_user(REPORTER):
			doc = frappe.get_doc(NOTICE, name)
			doc.amount = 70
			with self.assertRaisesRegex(frappe.ValidationError, "draft Payment Entry"):
				doc.save()
