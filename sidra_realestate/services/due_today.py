"""Due-today list rules without Frappe: date windows, exact amounts and contact choice.

Read-only. Rows are agreed schedule rows (gross_schedule); nothing here establishes that a
row is unpaid, and nothing here sends a message.
"""

import re
from datetime import date, timedelta
from decimal import Decimal

from sidra_realestate.services.executive_metrics import decimal_amount, money

WINDOWS = ("today", "overdue_7", "next_7")
WINDOW_DAYS = 7


def parse_day(value, today):
	"""The anchor day: today in Africa/Mogadishu unless an ISO date (YYYY-MM-DD) is given."""
	if value in (None, ""):
		return today
	if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
		raise ValueError("Choose a day in YYYY-MM-DD format")
	try:
		day = date.fromisoformat(value)
	except ValueError as exc:
		raise ValueError("Choose a day in YYYY-MM-DD format") from exc
	if not 1900 <= day.year <= 2200:
		raise ValueError("Choose a day between 1900 and 2200")
	return day


def window_bounds(window, day):
	"""Inclusive (start, end). `overdue_7` is the seven days before `day`, not `day` itself;
	`next_7` is the seven days after it. The name is the API's; a passed date is not proof of
	an unpaid amount."""
	if window == "today":
		return day, day
	if window == "overdue_7":
		return day - timedelta(days=WINDOW_DAYS), day - timedelta(days=1)
	if window == "next_7":
		return day + timedelta(days=1), day + timedelta(days=WINDOW_DAYS)
	raise ValueError("Choose one of: " + ", ".join(WINDOWS))


def date_state(due, day):
	return "past_due" if due < day else "today" if due == day else "upcoming"


def exact_amount(value):
	"""Exact two-place string, or None when the recorded amount is missing or invalid."""
	try:
		amount = decimal_amount(value)
	except ValueError:
		return None
	return money(amount) if amount >= 0 else None


def total(amounts):
	"""Sum of exact strings; None when any is unknown (unknown is never zero)."""
	if any(value is None for value in amounts):
		return None
	return money(sum((Decimal(value) for value in amounts), Decimal(0)))


def choose_contact(primary, linked):
	"""The Customer's primary Contact; otherwise its only linked Contact. Several linked
	Contacts and no primary is ambiguous, so none is chosen rather than guessing."""
	if primary:
		return primary
	linked = sorted(set(linked or ()))
	return linked[0] if len(linked) == 1 else None
