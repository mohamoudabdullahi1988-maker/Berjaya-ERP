# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Payment notice rules without Frappe (G50; docs/PAYMENT-NOTICE_v0.1.md).

Pure functions, tested by `services/tests/test_engine_payment_notices.py` without a site:
business days waited, the Finance queue's grouping, the checks a notice and a Payment Entry must
pass, and the receipt's WhatsApp number. Nothing here reads or writes a record.
"""

import re
from collections import OrderedDict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

STATUSES = ("Reported", "Confirmed", "Returned")
EVENTS = ("Reported", "Draft prepared", "Confirmed", "Returned", "Re-reported", "Entry cancelled")
# P5: a notice needs attention once it has waited more than this many business days in Reported.
ATTENTION_AFTER_BUSINESS_DAYS = 1
# ZAAD and eDahab are reconciled in daily batches; Bank and Cash one by one (survey, 21 Nov 2026).
WALLETS = ("zaad", "edahab")


def _key(text):
	return "".join(ch for ch in str(text or "").lower() if ch.isalnum())


def is_wallet(mode_of_payment):
	"""True for a ZAAD or eDahab Mode of Payment ("ZAAD", "eDahab", "E-Dahab USD", ...)."""
	key = _key(mode_of_payment)
	return any(key.startswith(wallet) for wallet in WALLETS)


def amount(value):
	"""A Decimal from a number or text; None when it is missing or not a finite number."""
	if value is None or str(value).strip() == "":
		return None
	try:
		number = Decimal(str(value).strip().replace(",", ""))
	except InvalidOperation:
		return None
	return number if number.is_finite() else None


def same_amount(first, second, places=2):
	a, b = amount(first), amount(second)
	if a is None or b is None:
		return False
	quantum = Decimal(1).scaleb(-places)
	return a.quantize(quantum) == b.quantize(quantum)


def business_days_waiting(reported_day, today, holidays=None):
	"""Business days that have passed since the day the notice was reported (that day excluded).

	A business day is a day that is not in `holidays` (the Company's default Holiday List, which
	carries its weekly offs too). With no Holiday List every day counts (P5).
	"""
	if not isinstance(reported_day, date) or not isinstance(today, date) or today <= reported_day:
		return 0
	off = set(holidays or ())
	count, day = 0, reported_day + timedelta(days=1)
	while day <= today:
		if day not in off:
			count += 1
		day += timedelta(days=1)
	return count


def needs_attention(waiting_business_days):
	return isinstance(waiting_business_days, int) and waiting_business_days > ATTENTION_AFTER_BUSINESS_DAYS


def report_problems(value, outstanding, received_on, today, mode_of_payment):
	"""Every plain reason a reported payment cannot be saved; empty when it can."""
	problems = []
	paid = amount(value)
	if paid is None or paid <= 0:
		problems.append("Enter an amount above zero.")
	limit = amount(outstanding)
	if limit is None or limit <= 0:
		problems.append("The chosen term has nothing outstanding; choose another term.")
	elif paid is not None and paid > limit:
		problems.append(f"The amount is above what the chosen term still owes ({limit:.2f}).")
	if not mode_of_payment:
		problems.append("Choose how the customer paid.")
	if not isinstance(received_on, date):
		problems.append("Enter the date the money was received.")
	elif isinstance(today, date) and received_on > today:
		problems.append("The date received cannot be in the future.")
	return problems


def entry_problems(notice, entry, references, places=2):
	"""Why a Payment Entry cannot confirm the notice; empty when it matches.

	notice: company, customer, amount, currency, mode_of_payment, sales_invoice, payment_term.
	entry: payment_type, company, party_type, party, paid_amount, mode_of_payment,
	paid_from_account_currency. references: reference_doctype, reference_name, payment_term,
	allocated_amount (rows allocating nothing are ignored).
	"""
	problems = []
	if entry.get("payment_type") != "Receive":
		problems.append("it must be a Receive payment")
	if entry.get("company") != notice.get("company"):
		problems.append(f"its Company must be {notice.get('company')}")
	if entry.get("party_type") != "Customer" or entry.get("party") != notice.get("customer"):
		problems.append(f"its party must be the customer {notice.get('customer')}")
	if not same_amount(entry.get("paid_amount"), notice.get("amount"), places):
		problems.append(f"its paid amount must be {amount(notice.get('amount')) or 0:.2f}")
	currency = entry.get("paid_from_account_currency")
	if notice.get("currency") and currency and currency != notice.get("currency"):
		problems.append(f"it must be in {notice.get('currency')}")
	if (entry.get("mode_of_payment") or "") != (notice.get("mode_of_payment") or ""):
		problems.append(f"its mode of payment must be {notice.get('mode_of_payment')}")
	allocated = [row for row in references or [] if (amount(row.get("allocated_amount")) or 0) != 0]
	term = notice.get("payment_term") or ""
	matching = [
		row
		for row in allocated
		if row.get("reference_doctype") == "Sales Invoice"
		and row.get("reference_name") == notice.get("sales_invoice")
		and (row.get("payment_term") or "") == term
	]
	target = f"invoice {notice.get('sales_invoice')}" + (f", term {term}" if term else "")
	if len(allocated) != 1 or len(matching) != 1:
		problems.append(f"it must allocate the whole amount to {target} and nothing else")
	elif not same_amount(matching[0].get("allocated_amount"), notice.get("amount"), places):
		problems.append(f"its allocation to {target} must be {amount(notice.get('amount')) or 0:.2f}")
	return problems


def queue_groups(rows):
	"""ZAAD / eDahab notices grouped by method, day received and currency, oldest day first.

	rows: dicts with name, mode_of_payment, received_on (date or "YYYY-MM-DD"), amount, currency,
	in queue order. Bank and Cash notices are not grouped. Totals are exact decimal strings.
	"""
	groups = OrderedDict()
	for row in rows:
		if not is_wallet(row.get("mode_of_payment")):
			continue
		day = str(row.get("received_on") or "")
		key = (row.get("mode_of_payment"), day, row.get("currency"))
		group = groups.setdefault(
			key,
			{
				"mode_of_payment": row.get("mode_of_payment"),
				"day": day,
				"currency": row.get("currency"),
				"count": 0,
				"total": Decimal(0),
				"names": [],
			},
		)
		group["count"] += 1
		value = amount(row.get("amount"))
		group["total"] = None if value is None or group["total"] is None else group["total"] + value
		group["names"].append(row.get("name"))
	result = []
	for group in sorted(groups.values(), key=lambda g: (g["day"], str(g["mode_of_payment"]))):
		total = group["total"]
		result.append({**group, "total": None if total is None else f"{total.quantize(Decimal('0.01'))}"})
	return result


_PHONE_NOISE = re.compile(r"[\s\-().]")


def whatsapp_digits(phone):
	"""Digits for wa.me from a number already in +252 international form (G49); else None.

	Never guesses a country code: a local number ("063 …") gets no WhatsApp link.
	"""
	text = _PHONE_NOISE.sub("", str(phone or ""))
	if text.startswith("00"):
		text = "+" + text[2:]
	if not re.fullmatch(r"\+252\d{7,9}", text):
		return None
	return text[1:]


def receipt_message(customer_name, paid, currency, agreement, unit_label, payment_entry, balance=None):
	"""English receipt text for WhatsApp (Somali deferred, G50). Amounts come from the records."""
	reference = agreement + (f" ({unit_label})" if unit_label else "")
	lines = [
		f"Dear {customer_name}," if customer_name else "Hello,",
		f"We confirm your payment of {currency} {amount(paid) or 0:,.2f} for {reference}.",
		f"Receipt number: {payment_entry}.",
	]
	if balance is not None and amount(balance) is not None:
		lines.append(f"Remaining balance: {currency} {amount(balance):,.2f}.")
	lines.append("Thank you.")
	return "\n".join(lines)
