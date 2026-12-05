"""Exercise rehearsal billing and collections with the site's normal role fixtures."""

import runpy
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from sidra_realestate.api.test_payment_notices import FINANCE, GM, REPORTER, WALLET, PaymentNoticeFixtures
from sidra_realestate.tests.helpers import BUYER, COMPANY, PROJECT_MANAGER, unique


class TestDecemberTrainingRelease(PaymentNoticeFixtures, IntegrationTestCase):
	def test_sale_stage_receipt_and_gm_draft(self):
		module = Path(__file__).resolve().parents[2] / "deploy/rehearsal_training/seed.py"
		api = runpy.run_path(str(module))
		api["document"].__globals__["COMPANY"] = COMPANY
		users = dict(sales=REPORTER, finance=FINANCE, gm=GM, pm=PROJECT_MANAGER, mode=WALLET)
		key = unique("_T-BJT")
		with api["as_user"]("Administrator"):
			scheme = api["document"](
				"Sidra Scheme", scheme_code=key, scheme_name=key, company=COMPANY,
			)
			template = api["make_terms"](self.day)
			house = api["house_contract"](key+"-H", BUYER, scheme.name, users, self.day)
			draft = api["house_contract"](key+"-GM", BUYER, scheme.name, users, self.day, pending=True)
			self.assertEqual(draft.docstatus, 0)
			job = api["construction"](key+"-C", BUYER, users, self.day)
			item = self.invoice.items[0].item_code
			with api["as_user"](FINANCE):
				sale = api["house_invoice"](house, template, self.day)
				phase = api["phase_invoice"](job, item, self.day, submit=True)
			self.assertEqual(len(sale.payment_schedule), 41)
			self.assertEqual(phase.grand_total, 6000)
			self.assertIsNone(api["intake"](house, sale, users, self.day, 3))
			notice = api["intake"](job, phase, users, self.day, 2)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", notice, "status"), "Confirmed")
			deposit = api["intake"](house, sale, users, self.day, 2)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", deposit, "status"), "Confirmed")
			installment = api["intake"](house, sale, users, self.day, 1, installment=True)
			self.assertEqual(frappe.db.get_value("Sidra Payment Notice", installment, "amount"), 300)
