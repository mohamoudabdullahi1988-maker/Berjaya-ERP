# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Payment notices (G50) against real ERPNext invoices and Payment Entries on a test site.

Fictional customers and amounts only. Berjaya creates draft Payment Entries only: the GL count does
not move from report to prepared draft; the submissions and cancellations below are Finance's and
the General Manager's own actions in ERPNext.
"""

from datetime import datetime, time, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import get_system_timezone

from sidra_realestate.api import attention
from sidra_realestate.api.delivery_dashboard import verify_agreement_invoice
from sidra_realestate.api.payment_notices import (
	download_receipt,
	find_agreements,
	get_notice,
	get_notices,
	get_payable_terms,
	prepare_draft_payment,
	report_payment,
	return_notice,
	submit_report,
)
from sidra_realestate.services import payment_notices as service
from sidra_realestate.tests.helpers import (
	BUYER,
	COMPANY,
	SALES_MANAGER,
	SALES_USER,
	as_user,
	ensure_base_records,
	ensure_fiscal_year,
	ensure_user,
	make_confirmed_contract,
	private_file,
	unique,
)

NOTICE = "Sidra Payment Notice"
CONTRACT = "Sidra Sale Contract"
REPORTER = "paynotice.sales@example.com"
OTHER_REPORTER = "paynotice.sales2@example.com"
FINANCE = "paynotice.finance@example.com"
GM = "paynotice.gm@example.com"
ACCOUNTS_ONLY = "paynotice.accounts@example.com"
WALLET = "ZAAD"
OTHER_MODE = "Wire Transfer"


def mogadishu_noon(day):
	"""A stored (system time zone) datetime that is noon of `day` in Mogadishu."""
	moment = datetime.combine(day, time(12)).replace(tzinfo=ZoneInfo(service.TIME_ZONE))
	return moment.astimezone(ZoneInfo(get_system_timezone())).replace(tzinfo=None)


class PaymentNoticeFixtures:
	"""Shared set-up (also used by the controller tests): one confirmed contract with a verified
	two-term invoice of USD 300, Sales / Finance / General Manager users and a ZAAD account."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		ensure_base_records()
		# G51: Sales reads an agreement's verified invoice terms without Sales Invoice read.
		ensure_user(REPORTER, ["Sidra Sales User", "Sales User"])
		ensure_user(OTHER_REPORTER, ["Sidra Sales User", "Sales User"])
		ensure_user(FINANCE, ["Sidra Finance Reviewer", "Accounts Manager", "Accounts User"])
		ensure_user(GM, ["Sidra General Manager", "Accounts Manager"])
		ensure_user(ACCOUNTS_ONLY, ["Accounts Manager"])
		service.ensure_payment_notice_fields()
		frappe.clear_cache()
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		self.day = service.today_local()
		self.company = frappe.get_doc("Company", COMPANY)
		ensure_fiscal_year(self.day)
		self.account = self._bank_account()
		self._mode(WALLET)
		self._mode(OTHER_MODE)
		with as_user("Administrator"):
			self.contract = make_confirmed_contract(unique("_T-PN"))
		self.invoice = self._invoice("A", two_terms=True)
		with as_user(FINANCE):
			verify_agreement_invoice(COMPANY, "sale", self.contract.name, self.invoice.name)
		self.term = self.invoice.payment_schedule[1].payment_term  # the customer's chosen term (150)

	# ------------------------------------------------------------ fixtures

	def _bank_account(self):
		name = frappe.db.get_value("Account", {"company": COMPANY, "account_name": "_Test Payment Notices"})
		if name:
			return name
		parent = frappe.db.get_value(
			"Account", {"company": COMPANY, "root_type": "Asset", "parent_account": ["is", "not set"]}
		)
		with as_user("Administrator"):
			return (
				frappe.get_doc(
					{
						"doctype": "Account",
						"account_name": "_Test Payment Notices",
						"company": COMPANY,
						"parent_account": parent,
						"account_type": "Bank",
						"account_currency": "USD",
					}
				)
				.insert()
				.name
			)

	def _mode(self, name):
		with as_user("Administrator"):
			mode = (
				frappe.get_doc("Mode of Payment", name)
				if frappe.db.exists("Mode of Payment", name)
				else frappe.get_doc({"doctype": "Mode of Payment", "mode_of_payment": name, "type": "Bank"})
			)
			if not any(row.company == COMPANY for row in mode.accounts):
				mode.append("accounts", {"company": COMPANY, "default_account": self.account})
			mode.enabled = 1
			if mode.is_new():
				mode.insert()
			else:
				mode.save()

	def _invoice(self, reference, two_terms=False):
		"""A submitted fictional invoice of USD 300 for the buyer; two 50 % terms when asked."""
		reference = f"{reference}-{frappe.generate_hash(length=6)}"
		with as_user("Administrator"):
			terms = []
			for days in (0, 30) if two_terms else (0,):
				term = frappe.get_doc(
					{
						"doctype": "Payment Term",
						"payment_term_name": f"_Test PN Term {reference} {days}",
						"invoice_portion": 50 if two_terms else 100,
						"due_date_based_on": "Day(s) after invoice date",
						"credit_days": days,
					}
				).insert()
				terms.append(
					{
						"payment_term": term.name,
						"invoice_portion": term.invoice_portion,
						"due_date_based_on": term.due_date_based_on,
						"credit_days": days,
					}
				)
			template = frappe.get_doc(
				{
					"doctype": "Payment Terms Template",
					"template_name": f"_Test PN Terms {reference}",
					"allocate_payment_based_on_payment_terms": 1,
					"terms": terms,
				}
			).insert()
			item = frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": f"_Test PN Service {reference}",
					"item_group": "All Item Groups",
					"stock_uom": "Nos",
					"is_stock_item": 0,
				}
			).insert()
		with as_user(FINANCE):
			return (
				frappe.get_doc(
					{
						"doctype": "Sales Invoice",
						"company": COMPANY,
						"customer": BUYER,
						# Keep the Mogadishu business date: without set_posting_time ERPNext resets
						# posting_date to the server's date, which can fall after due_date.
						"set_posting_time": 1,
						"posting_date": self.day,
						"due_date": self.day,
						"currency": "USD",
						"payment_terms_template": template.name,
						"debit_to": self.company.default_receivable_account,
						"items": [
							{
								"item_code": item.name,
								"qty": 1,
								"rate": 300,
								"income_account": self.company.default_income_account,
								"cost_center": self.company.cost_center,
							}
						],
					}
				)
				.insert()
				.submit()
			)

	def report(
		self, user=REPORTER, amount="80", term=None, mode=WALLET, contract=None, invoice=None, send=True
	):
		with as_user(user):
			name = report_payment(
				CONTRACT,
				(contract or self.contract).name,
				(invoice or self.invoice).name,
				payment_term=term or self.term,
				amount=amount,
				mode_of_payment=mode,
				payer_reference="ZAAD-TX-0001",
				received_on=str(self.day),
			)["name"]
			if send:
				private_file(
					name="zaad-receipt.pdf", attached_to=frappe.get_doc(NOTICE, name), field="evidence"
				)
				submit_report(name)
		return name

	def prepared(self, name):
		with as_user(FINANCE):
			return prepare_draft_payment(name)["payment_entry"]

	def gl_count(self):
		return frappe.db.count("GL Entry")

	def events(self, name):
		return [row.event for row in frappe.get_doc(NOTICE, name).events]


class TestPaymentNotices(PaymentNoticeFixtures, IntegrationTestCase):
	# ------------------------------------------------------------ the flow

	def test_report_and_prepare_draft_post_nothing(self):
		before = self.gl_count()
		payments = frappe.db.count("Payment Entry", {"docstatus": 1})
		name = self.report()
		notice = frappe.get_doc(NOTICE, name)
		self.assertEqual((notice.status, notice.customer, notice.company), ("Reported", BUYER, COMPANY))
		self.assertEqual(
			(notice.payment_term, notice.currency, notice.reported_by), (self.term, "USD", REPORTER)
		)
		self.assertTrue(notice.unit_label)
		entry_name = self.prepared(name)
		self.assertEqual(self.prepared(name), entry_name)  # a second call returns the same draft
		entry = frappe.get_doc("Payment Entry", entry_name)
		self.assertEqual(entry.docstatus, 0)
		self.assertEqual(entry.get(service.FIELD), name)
		self.assertEqual((entry.party, entry.mode_of_payment, entry.paid_amount), (BUYER, WALLET, 80))
		self.assertEqual((entry.reference_no, str(entry.reference_date)), ("ZAAD-TX-0001", str(self.day)))
		self.assertEqual(
			[(r.reference_name, r.payment_term, r.allocated_amount) for r in entry.references],
			[(self.invoice.name, self.term, 80)],
		)
		self.assertEqual(entry.owner, FINANCE)
		self.assertEqual(self.gl_count(), before)
		self.assertEqual(frappe.db.count("Payment Entry", {"docstatus": 1}), payments)
		self.assertEqual(self.events(name), ["Reported", "Draft prepared"])
		with as_user(FINANCE):
			actions = {a["action"]: a for a in get_notice(name)["actions"]}
		self.assertIn("open_draft", actions)
		self.assertTrue(actions["open_draft"]["desk_url"].startswith("/desk/payment-entry/"))
		self.assertNotIn("return", actions)

	def test_submission_confirms_and_the_notice_is_frozen(self):
		name = self.report()
		entry_name = self.prepared(name)
		with as_user(FINANCE):
			frappe.get_doc("Payment Entry", entry_name).submit()
		notice = frappe.get_doc(NOTICE, name)
		self.assertEqual(
			(notice.status, notice.payment_entry, notice.confirmed_by), ("Confirmed", entry_name, FINANCE)
		)
		self.assertEqual(self.events(name)[-1], "Confirmed")
		self.assertEqual(
			[row.outstanding for row in frappe.get_doc("Sales Invoice", self.invoice.name).payment_schedule],
			[150, 70],
		)
		with as_user(REPORTER):
			doc = frappe.get_doc(NOTICE, name)
			doc.amount = 70
			with self.assertRaises(frappe.ValidationError):
				doc.save()
			actions = {a["action"]: a for a in get_notice(name)["actions"]}
		self.assertIn("receipt", actions)
		self.assertNotIn("edit", actions)
		with as_user(FINANCE):
			doc = frappe.get_doc(NOTICE, name)
			doc.payer_reference = "CHANGED"
			with self.assertRaises(frappe.PermissionError):
				doc.save()  # Finance never edits a notice

	def test_receipt_is_the_one_confirmed_entry_in_the_standard_format(self):
		name = self.report()
		with as_user(REPORTER), self.assertRaises(frappe.ValidationError):
			download_receipt(name)  # not confirmed yet
		entry_name = self.prepared(name)
		with as_user(FINANCE):
			frappe.get_doc("Payment Entry", entry_name).submit()
		seen = {}

		def fake_print(doctype, docname, print_format=None, as_pdf=False, **kwargs):
			seen.update(
				doctype=doctype,
				name=docname,
				format=print_format,
				as_pdf=as_pdf,
				ignore=frappe.flags.ignore_print_permissions,
			)
			return b"%PDF-1.4 fictional"

		with as_user(REPORTER):
			self.assertFalse(frappe.has_permission("Payment Entry", "read", doc=entry_name))
			with patch("sidra_realestate.api.payment_notices.frappe.get_print", side_effect=fake_print):
				download_receipt(name)
			self.assertEqual(frappe.local.response.type, "pdf")
			self.assertTrue(frappe.local.response.filecontent.startswith(b"%PDF"))
		self.assertEqual(
			seen,
			{
				"doctype": "Payment Entry",
				"name": entry_name,
				"format": "Standard",
				"as_pdf": True,
				"ignore": True,
			},
		)
		self.assertFalse(frappe.flags.ignore_print_permissions)
		with as_user(SALES_USER), self.assertRaises(frappe.PermissionError):
			download_receipt(name)  # another Sales User cannot read this reporter's notice

	def test_mismatched_entry_is_refused(self):
		name = self.report()
		entry_name = self.prepared(name)
		with as_user(FINANCE):
			entry = frappe.get_doc("Payment Entry", entry_name)
			entry.paid_amount = entry.received_amount = 70
			entry.references[0].allocated_amount = 70
			entry.save()
			with self.assertRaisesRegex(frappe.ValidationError, "does not match"):
				entry.submit()

			entry = frappe.get_doc("Payment Entry", entry_name)
			entry.paid_amount = entry.received_amount = 80
			entry.references[0].allocated_amount = 80
			entry.mode_of_payment = OTHER_MODE
			entry.save()
			with self.assertRaisesRegex(frappe.ValidationError, "does not match"):
				entry.submit()
		self.assertEqual(frappe.get_doc("Payment Entry", entry_name).docstatus, 0)
		self.assertEqual(frappe.get_doc(NOTICE, name).status, "Reported")

	def test_only_the_general_manager_cancels_a_linked_entry(self):
		name = self.report()
		first = self.prepared(name)
		with as_user(FINANCE):
			frappe.get_doc("Payment Entry", first).submit()
		for user in (FINANCE, ACCOUNTS_ONLY):
			with as_user(user), self.subTest(user=user), self.assertRaises(frappe.PermissionError):
				frappe.get_doc("Payment Entry", first).cancel()
		with as_user(GM):
			frappe.get_doc("Payment Entry", first).cancel()
		notice = frappe.get_doc(NOTICE, name)
		self.assertEqual((notice.status, notice.payment_entry, notice.confirmed_by), ("Reported", None, None))
		self.assertEqual(notice.events[-1].event, "Entry cancelled")
		self.assertEqual(notice.events[-1].payment_entry, first)
		second = self.prepared(name)
		self.assertNotEqual(second, first)
		with as_user(FINANCE):
			frappe.get_doc("Payment Entry", second).submit()
		self.assertEqual(frappe.get_doc(NOTICE, name).payment_entry, second)

	def test_one_payment_entry_per_notice(self):
		name = self.report()
		self.prepared(name)
		with as_user(FINANCE):
			from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

			extra = get_payment_entry("Sales Invoice", self.invoice.name, bank_account=self.account)
			extra.reference_no, extra.reference_date = "EXTRA", self.day
			extra.set(service.FIELD, name)
			with self.assertRaisesRegex(frappe.ValidationError, "only one"):
				extra.insert()

	# ------------------------------------------------------------ roles

	def test_sales_cannot_prepare_or_return_and_finance_cannot_report(self):
		name = self.report()
		with as_user(REPORTER):
			with self.assertRaises(frappe.PermissionError):
				prepare_draft_payment(name)
			with self.assertRaises(frappe.PermissionError):
				return_notice(name, "Not found")
			with self.assertRaises(frappe.PermissionError):
				get_notices("queue")
		with as_user(FINANCE), self.assertRaises(frappe.PermissionError):
			report_payment(
				CONTRACT,
				self.contract.name,
				self.invoice.name,
				payment_term=self.term,
				amount="10",
				mode_of_payment=WALLET,
				received_on=str(self.day),
			)
		# G51: a Sales role without Sales Invoice read still sees this agreement's verified terms,
		# but not the invoice itself.
		self.assertFalse(frappe.has_permission("Sales Invoice", "read", user=REPORTER))
		with as_user(REPORTER):
			terms = get_payable_terms(CONTRACT, self.contract.name)
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc("Sales Invoice", self.invoice.name).check_permission("read")
		self.assertTrue(terms["available"])
		self.assertEqual({row["sales_invoice"] for row in terms["terms"]}, {self.invoice.name})

	def test_who_can_read_a_notice(self):
		name = self.report()
		for user, allowed in (
			(REPORTER, True),
			(SALES_MANAGER, True),
			(FINANCE, True),
			(GM, True),
			(OTHER_REPORTER, False),  # a Sales User reads only their own notices
			(ACCOUNTS_ONLY, False),  # cannot read the agreement, so cannot read its notices
		):
			with self.subTest(user=user):
				self.assertEqual(bool(frappe.has_permission(NOTICE, "read", doc=name, user=user)), allowed)
		with as_user(ACCOUNTS_ONLY):
			self.assertNotIn(name, frappe.get_list(NOTICE, pluck="name", limit_page_length=0))

	# ------------------------------------------------------------ report rules

	def test_evidence_is_required_and_private(self):
		name = self.report(send=False)
		with as_user(REPORTER):
			with self.assertRaisesRegex(frappe.ValidationError, "evidence"):
				submit_report(name)
			private_file(
				name="public.pdf", attached_to=frappe.get_doc(NOTICE, name), field="evidence", is_private=0
			)
			with self.assertRaisesRegex(frappe.ValidationError, "private"):
				submit_report(name)
		with as_user(FINANCE):
			self.assertNotIn(name, [row["name"] for row in get_notices("queue")["rows"]])

	def test_amount_date_and_term_are_checked(self):
		for amount in ("150.01", "0", "-5"):
			with self.subTest(amount=amount), self.assertRaises(frappe.ValidationError):
				self.report(amount=amount, send=False)
		with as_user(REPORTER), self.assertRaisesRegex(frappe.ValidationError, "future"):
			report_payment(
				CONTRACT,
				self.contract.name,
				self.invoice.name,
				payment_term=self.term,
				amount="10",
				mode_of_payment=WALLET,
				received_on=str(self.day + timedelta(days=1)),
			)
		with self.assertRaises(frappe.ValidationError):
			self.report(term="_Test PN not a term", send=False)
		self.assertTrue(self.report(amount="150", send=False))  # the whole term is fine

	def test_return_and_send_again(self):
		name = self.report()
		draft = self.prepared(name)
		with as_user(FINANCE):
			with self.assertRaisesRegex(frappe.ValidationError, "Delete the draft"):
				return_notice(name, "No such ZAAD transaction")
			frappe.delete_doc("Payment Entry", draft)
			with self.assertRaises(frappe.ValidationError):
				return_notice(name, "  ")
			self.assertEqual(return_notice(name, "No such ZAAD transaction")["status"], "Returned")
		with as_user(REPORTER):
			row = next(r for r in get_notices("mine")["rows"] if r["name"] == name)
			self.assertEqual((row["status"], row["return_reason"]), ("Returned", "No such ZAAD transaction"))
			self.assertIn("edit", {a["action"] for a in get_notice(name)["actions"]})
			frappe.client.set_value(NOTICE, name, {"amount": 70, "payer_reference": "ZAAD-TX-0002"})
			submit_report(name)
		notice = frappe.get_doc(NOTICE, name)
		self.assertEqual((notice.status, notice.amount, notice.return_reason), ("Reported", 70, None))
		self.assertEqual(self.events(name), ["Reported", "Draft prepared", "Returned", "Re-reported"])

	def test_two_agreements_of_one_customer_stay_separate(self):
		with as_user("Administrator"):
			second = make_confirmed_contract(unique("_T-PN2"))
		other_invoice = self._invoice("B")
		with as_user(FINANCE):
			verify_agreement_invoice(COMPANY, "sale", second.name, other_invoice.name)
		with as_user(REPORTER):
			first_terms = get_payable_terms(CONTRACT, self.contract.name)
			second_terms = get_payable_terms(CONTRACT, second.name)
		self.assertEqual({t["sales_invoice"] for t in first_terms["terms"]}, {self.invoice.name})
		self.assertEqual(
			[(t["sales_invoice"], t["payment_term"], t["outstanding"]) for t in second_terms["terms"]],
			[(other_invoice.name, other_invoice.payment_schedule[0].payment_term, "300.00")],
		)
		with self.assertRaisesRegex(frappe.ValidationError, "open term"):
			self.report(
				invoice=other_invoice, term=other_invoice.payment_schedule[0].payment_term, send=False
			)
		a = self.report()
		b = self.report(
			contract=second,
			invoice=other_invoice,
			term=other_invoice.payment_schedule[0].payment_term,
			amount="300",
		)
		with as_user(FINANCE):
			rows = {r["name"]: r for r in get_notices("queue")["rows"]}
		self.assertEqual(
			(rows[a]["agreement"], rows[a]["sales_invoice"]), (self.contract.name, self.invoice.name)
		)
		self.assertEqual((rows[b]["agreement"], rows[b]["sales_invoice"]), (second.name, other_invoice.name))
		with as_user(REPORTER):
			found = find_agreements(BUYER)["rows"]
		self.assertTrue({self.contract.name, second.name} <= {r["agreement"] for r in found})

	# ------------------------------------------------------------ Needs attention (P5)

	def _reported_days_ago(self, name, days):
		frappe.db.set_value(NOTICE, name, "reported_on", mogadishu_noon(self.day - timedelta(days=days)))

	def _attention(self, user=FINANCE):
		with as_user(user):
			items, _snoozed = attention.payment_notice_items(COMPANY)
		return {item["reference"]: item for item in items}

	def test_attention_after_one_business_day_without_a_holiday_list(self):
		previous = frappe.db.get_value("Company", COMPANY, "default_holiday_list")
		frappe.db.set_value("Company", COMPANY, "default_holiday_list", None)
		self.addCleanup(frappe.clear_document_cache, "Company", COMPANY)  # runs last
		self.addCleanup(frappe.db.set_value, "Company", COMPANY, "default_holiday_list", previous)
		frappe.clear_document_cache("Company", COMPANY)
		late, recent = self.report(), self.report(amount="10")
		self._reported_days_ago(late, 2)
		self._reported_days_ago(recent, 1)
		items = self._attention()
		self.assertIn(late, items)
		self.assertNotIn(recent, items)
		self.assertEqual(items[late]["doctype"], NOTICE)
		self.assertEqual(items[late]["priority"], "attention")
		self.assertEqual(items[late]["drilldown"]["path"], f"/berjaya/payments/{late}")
		with as_user(FINANCE):
			row = next(r for r in get_notices("queue")["rows"] if r["name"] == late)
		self.assertEqual((row["waiting_business_days"], row["needs_attention"]), (2, True))
		self.assertEqual(self._attention(REPORTER), {})  # Finance roles only
		with as_user(FINANCE):
			attention.snooze(NOTICE, late, str(self.day + timedelta(days=2)))
		self.assertNotIn(late, self._attention())
		with as_user(FINANCE):
			attention.unsnooze(NOTICE, late)

	def test_holidays_do_not_count(self):
		holiday_list = frappe.get_doc(
			{
				"doctype": "Holiday List",
				"holiday_list_name": unique("_Test PN Holidays"),
				"from_date": self.day - timedelta(days=30),
				"to_date": self.day + timedelta(days=30),
				"holidays": [
					{"holiday_date": self.day - timedelta(days=1), "description": "_Test day off"},
					{"holiday_date": self.day, "description": "_Test day off"},
				],
			}
		).insert(ignore_permissions=True)
		previous = frappe.db.get_value("Company", COMPANY, "default_holiday_list")
		frappe.db.set_value("Company", COMPANY, "default_holiday_list", holiday_list.name)
		self.addCleanup(frappe.clear_document_cache, "Company", COMPANY)  # runs last
		self.addCleanup(frappe.db.set_value, "Company", COMPANY, "default_holiday_list", previous)
		frappe.clear_document_cache("Company", COMPANY)
		name = self.report()
		self._reported_days_ago(name, 2)  # the two days since were both off
		self.assertNotIn(name, self._attention())
		self._reported_days_ago(name, 4)  # two business days, then two days off
		self.assertIn(name, self._attention())

	def test_today_counts_payments_for_finance_and_returns_for_sales(self):
		from sidra_realestate.api.today import get_today

		def items(user, panel):
			with as_user(user):
				panels = {p["key"]: p for p in get_today(company=COMPANY)["panels"]}
			return {row["key"]: row for row in (panels.get(panel) or {}).get("items", []) if row}

		name = self.report()
		waiting = items(FINANCE, "finance")["payments_to_confirm"]
		self.assertGreaterEqual(waiting["count"], 1)
		self.assertEqual(waiting["href"], "/berjaya/payments?tab=queue")
		self.assertNotIn("payments_to_confirm", items(REPORTER, "finance"))
		before = items(REPORTER, "sales")["returned_payments"]["count"]
		with as_user(FINANCE):
			return_notice(name, "No such ZAAD transaction")
		self.assertEqual(items(REPORTER, "sales")["returned_payments"]["count"], before + 1)

	def test_attention_item_names_the_reporter(self):
		name = self.report()
		self._reported_days_ago(name, 3)
		with patch.object(service, "holidays", return_value=None):  # every day counts
			item = self._attention().get(name)
		self.assertIsNotNone(item)
		self.assertEqual((item["owner"], item["owner_role"]), (REPORTER, "Reported by"))
