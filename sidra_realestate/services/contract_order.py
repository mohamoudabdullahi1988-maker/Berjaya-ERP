# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Order of sale contracts in dashboard and Real Estate lists (UX-03, 29 Nov 2026). No Frappe needed.

Newest signing first: confirmed contracts by signed date, newest first, then drafts, then
cancelled ones; equal dates by reference, newest first. "Last modified" is not used: a contract
edited today after signing in February would otherwise show above one signed in September.
"""

from datetime import date

RANK = {1: 0, 0: 1, 2: 2}  # confirmed, draft, cancelled


def _signed(row):
	value = row.get("signed_on")
	if isinstance(value, date):
		return value
	try:
		return date.fromisoformat(str(value)[:10]) if value else date.min
	except ValueError:
		return date.min


def signed_first(rows):
	"""The rows (dicts with docstatus, signed_on, name) in display order, as a new list."""
	ordered = sorted(rows, key=lambda r: str(r.get("name") or ""), reverse=True)
	ordered.sort(key=_signed, reverse=True)
	ordered.sort(key=lambda r: RANK.get(r.get("docstatus"), 3))
	return ordered
