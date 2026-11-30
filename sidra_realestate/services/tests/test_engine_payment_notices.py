from datetime import date
from unittest import TestCase

from sidra_realestate.services.payment_notice_rules import (
	business_days_waiting,
	entry_problems,
	is_wallet,
	needs_attention,
	queue_groups,
	receipt_message,
	report_problems,
	same_amount,
	whatsapp_digits,
)

NOTICE = {
	"company": "_Test Sidra Homes",
	"customer": "_Test Buyer Amina",
	"amount": "80",
	"currency": "USD",
	"mode_of_payment": "ZAAD",
	"sales_invoice": "ACC-SINV-0001",
	"payment_term": "_Test Installment 30",
}
ENTRY = {
	"payment_type": "Receive",
	"company": "_Test Sidra Homes",
	"party_type": "Customer",
	"party": "_Test Buyer Amina",
	"paid_amount": 80.0,
	"mode_of_payment": "ZAAD",
	"paid_from_account_currency": "USD",
}
REFERENCE = {
	"reference_doctype": "Sales Invoice",
	"reference_name": "ACC-SINV-0001",
	"payment_term": "_Test Installment 30",
	"allocated_amount": 80.0,
}


class TestBusinessDays(TestCase):
	def test_every_day_counts_without_a_holiday_list(self):
		monday = date(2026, 11, 23)
		self.assertEqual(business_days_waiting(monday, monday), 0)
		self.assertEqual(business_days_waiting(monday, date(2026, 11, 24)), 1)
		self.assertEqual(business_days_waiting(monday, date(2026, 11, 25)), 2)
		self.assertEqual(business_days_waiting(monday, date(2026, 11, 22)), 0)

	def test_holidays_and_weekly_offs_do_not_count(self):
		wednesday = date(2026, 11, 25)
		# Thursday and Friday off (a Somaliland weekend), Saturday is the next business day.
		off = {date(2026, 11, 26), date(2026, 11, 27)}
		self.assertEqual(business_days_waiting(wednesday, date(2026, 11, 27), off), 0)
		self.assertEqual(business_days_waiting(wednesday, date(2026, 11, 28), off), 1)
		self.assertEqual(business_days_waiting(wednesday, date(2026, 11, 29), off), 2)

	def test_attention_after_more_than_one_business_day(self):
		self.assertFalse(needs_attention(0))
		self.assertFalse(needs_attention(1))
		self.assertTrue(needs_attention(2))
		self.assertFalse(needs_attention(None))


class TestReportChecks(TestCase):
	def test_valid_report(self):
		self.assertEqual(report_problems("80", "150.00", date(2026, 11, 28), date(2026, 11, 29), "Cash"), [])
		self.assertEqual(report_problems("150", "150.00", date(2026, 11, 29), date(2026, 11, 29), "Cash"), [])

	def test_amount_must_be_positive_and_within_the_term(self):
		today = date(2026, 11, 29)
		for value in ("0", "-5", "", None, "abc"):
			with self.subTest(value=value):
				self.assertIn(
					"Enter an amount above zero.", report_problems(value, "150", today, today, "Cash")
				)
		self.assertTrue(
			any(
				"above what the chosen term" in p
				for p in report_problems("150.01", "150", today, today, "Cash")
			)
		)
		self.assertTrue(
			any("nothing outstanding" in p for p in report_problems("10", "0", today, today, "Cash"))
		)
		self.assertTrue(
			any("nothing outstanding" in p for p in report_problems("10", None, today, today, "Cash"))
		)

	def test_date_and_method(self):
		today = date(2026, 11, 29)
		self.assertIn(
			"The date received cannot be in the future.",
			report_problems("10", "150", date(2026, 11, 30), today, "Cash"),
		)
		self.assertIn(
			"Enter the date the money was received.", report_problems("10", "150", None, today, "Cash")
		)
		self.assertIn("Choose how the customer paid.", report_problems("10", "150", today, today, ""))


class TestEntryMatch(TestCase):
	def test_matching_entry(self):
		self.assertEqual(entry_problems(NOTICE, ENTRY, [REFERENCE]), [])
		# A row allocating nothing is ignored.
		self.assertEqual(entry_problems(NOTICE, ENTRY, [REFERENCE, {**REFERENCE, "allocated_amount": 0}]), [])

	def test_each_mismatch_is_named(self):
		cases = {
			"Receive": ({**ENTRY, "payment_type": "Pay"}, [REFERENCE]),
			"Company": ({**ENTRY, "company": "_Test Sidra Other"}, [REFERENCE]),
			"party": ({**ENTRY, "party": "_Test Buyer Hodan"}, [REFERENCE]),
			"paid amount": ({**ENTRY, "paid_amount": 79.99}, [REFERENCE]),
			"mode of payment": ({**ENTRY, "mode_of_payment": "Bank"}, [REFERENCE]),
			"in USD": ({**ENTRY, "paid_from_account_currency": "SLS"}, [REFERENCE]),
			"nothing else": (ENTRY, [{**REFERENCE, "payment_term": "_Test Installment 0"}]),
		}
		for word, (entry, references) in cases.items():
			with self.subTest(word=word):
				self.assertTrue(any(word in p for p in entry_problems(NOTICE, entry, references)))

	def test_allocation_must_be_the_notice_amount_on_one_row(self):
		self.assertTrue(
			any(
				"allocation" in p
				for p in entry_problems(NOTICE, ENTRY, [{**REFERENCE, "allocated_amount": 70}])
			)
		)
		other = {**REFERENCE, "reference_name": "ACC-SINV-0002"}
		self.assertTrue(any("nothing else" in p for p in entry_problems(NOTICE, ENTRY, [REFERENCE, other])))
		self.assertTrue(any("nothing else" in p for p in entry_problems(NOTICE, ENTRY, [])))

	def test_whole_invoice_without_terms(self):
		notice = {**NOTICE, "payment_term": None}
		self.assertEqual(entry_problems(notice, ENTRY, [{**REFERENCE, "payment_term": None}]), [])
		self.assertTrue(entry_problems(notice, ENTRY, [REFERENCE]))

	def test_same_amount(self):
		self.assertTrue(same_amount("80", 80.0))
		self.assertTrue(same_amount("80.001", "80"))
		self.assertFalse(same_amount("80", None))


class TestQueue(TestCase):
	def test_wallet_methods(self):
		for mode in ("ZAAD", "zaad", "eDahab", "E-Dahab", "eDahab USD"):
			self.assertTrue(is_wallet(mode), mode)
		for mode in ("Cash", "Bank", "Bank Draft", "", None):
			self.assertFalse(is_wallet(mode), mode)

	def test_wallets_grouped_by_method_day_and_currency(self):
		rows = [
			{
				"name": "N1",
				"mode_of_payment": "Bank",
				"received_on": "2026-11-27",
				"amount": "500",
				"currency": "USD",
			},
			{
				"name": "N2",
				"mode_of_payment": "ZAAD",
				"received_on": "2026-11-28",
				"amount": "20",
				"currency": "USD",
			},
			{
				"name": "N3",
				"mode_of_payment": "ZAAD",
				"received_on": date(2026, 11, 28),
				"amount": "30.5",
				"currency": "USD",
			},
			{
				"name": "N4",
				"mode_of_payment": "eDahab",
				"received_on": "2026-11-27",
				"amount": "10",
				"currency": "USD",
			},
			{
				"name": "N5",
				"mode_of_payment": "ZAAD",
				"received_on": "2026-11-29",
				"amount": "5",
				"currency": "USD",
			},
			{
				"name": "N6",
				"mode_of_payment": "Cash",
				"received_on": "2026-11-28",
				"amount": "5",
				"currency": "USD",
			},
		]
		groups = queue_groups(rows)
		self.assertEqual(
			[(g["mode_of_payment"], g["day"], g["count"], g["total"], g["names"]) for g in groups],
			[
				("eDahab", "2026-11-27", 1, "10.00", ["N4"]),
				("ZAAD", "2026-11-28", 2, "50.50", ["N2", "N3"]),
				("ZAAD", "2026-11-29", 1, "5.00", ["N5"]),
			],
		)

	def test_missing_amount_makes_the_total_unknown(self):
		rows = [
			{
				"name": "N1",
				"mode_of_payment": "ZAAD",
				"received_on": "2026-11-28",
				"amount": None,
				"currency": "USD",
			},
			{
				"name": "N2",
				"mode_of_payment": "ZAAD",
				"received_on": "2026-11-28",
				"amount": "5",
				"currency": "USD",
			},
		]
		self.assertIsNone(queue_groups(rows)[0]["total"])


class TestWhatsApp(TestCase):
	def test_only_international_somaliland_numbers(self):
		self.assertEqual(whatsapp_digits("+252 63 000 0001"), "252630000001")
		self.assertEqual(whatsapp_digits("00252-63-000-0001"), "252630000001")
		self.assertEqual(whatsapp_digits("(+252) 63.000.0001"), "252630000001")
		for phone in (
			"063 000 0001",
			"630000001",
			"+254 712 000000",
			"+252 63",
			"",
			None,
			"+252 63 000 0001 ext 2",
		):
			with self.subTest(phone=phone):
				self.assertIsNone(whatsapp_digits(phone))

	def test_message(self):
		text = receipt_message(
			"_Test Buyer Amina", "80", "USD", "SSC-2026-00001", "Plot H-112", "ACC-PAY-1", "220"
		)
		self.assertIn("Dear _Test Buyer Amina,", text)
		self.assertIn("USD 80.00 for SSC-2026-00001 (Plot H-112)", text)
		self.assertIn("Receipt number: ACC-PAY-1.", text)
		self.assertIn("Remaining balance: USD 220.00.", text)
		self.assertNotIn("Remaining", receipt_message(None, "80", "USD", "SCJ-1", None, "ACC-PAY-1"))
