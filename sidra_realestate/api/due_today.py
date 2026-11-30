"""Due today: installment rows by date window, with the buyer's phone for a reminder by hand.

Read-only. Nothing here sends a message, posts, allocates or changes a record; staff open
WhatsApp or the phone themselves from the list (docs/DUE-TODAY_v0.1.md).

Scope and permissions are those of `staff_dashboard.get_installment_calendar`: Sidra staff
only, one Company the user can see, readable submitted Installment contracts in that
Company's currency signed on or before today in Africa/Mogadishu, and schedule rows only of
those contracts. Customer names and Contact numbers are read through `frappe.get_list`, so a
user who cannot read the Customer or its Contact gets no name or number, with a reason.

Amounts are agreed schedule amounts (basis gross_schedule). Payments are not allocated to
installments yet, so a row is never called unpaid; `allocation_available` is false.
"""

import frappe
from frappe import _

from sidra_realestate.api.executive_dashboard import snapshot_time
from sidra_realestate.api.staff_dashboard import NO_CONTRACT_ACCESS, _can_read, _companies, _staff_only
from sidra_realestate.services.due_today import (
	choose_contact,
	date_state,
	exact_amount,
	parse_day,
	total,
	window_bounds,
)

NOTICE = (
	"Agreed schedule amounts before payment reconciliation. A passed due date does not mean the "
	"amount is unpaid; check with Finance before asking a buyer to pay."
)
NO_CUSTOMER_ACCESS = "Your role cannot read this customer."
NO_CONTACT = "No primary contact is recorded for this customer."
NO_CONTACT_ACCESS = "Your role cannot read this customer's contact."
UNSUBSCRIBED = "This contact has asked not to be contacted."


@frappe.whitelist(methods=["GET"])
def get_due_list(company: str, day: str | None = None, window: str = "today") -> dict:
	"""Schedule rows of one Company due in one window around `day` (default: today)."""
	_staff_only()
	permitted = {row.name: row for row in _companies()}
	if company not in permitted:
		frappe.throw(_("Company is not available to you"), frappe.PermissionError)
	today = snapshot_time().date()
	try:
		anchor = parse_day(day, today)
		start, end = window_bounds(window, anchor)
	except ValueError as exc:
		frappe.throw(str(exc))
	scope = permitted[company]
	if not _can_read("Sidra Sale Contract"):
		return {"available": False, "reason": NO_CONTRACT_ACCESS, "rows": []}
	if not scope.default_currency:
		frappe.throw(_("Company currency metadata is unavailable"))

	# The calendar's parent rule (staff_dashboard.get_installment_calendar), kept identical;
	# test_due_today checks that both list the same rows for today.
	parents = {
		row.name: row
		for row in frappe.get_list(
			"Sidra Sale Contract",
			filters={
				"company": company,
				"currency": scope.default_currency,
				"docstatus": 1,
				"contract_type": "Installment",
				"signed_on": ["<=", today],
			},
			fields=["name", "external_reference", "customer"],
			limit_page_length=0,
		)
	}
	lines = (
		frappe.get_all(  # child rows of contracts the user may read (checked above)
			"Sidra Installment Line",
			filters={
				"parenttype": "Sidra Sale Contract",
				"parentfield": "schedule",
				"parent": ["in", list(parents)],
				"due_date": ["between", [start, end]],
			},
			fields=["name", "parent", "due_date", "amount", "row_type"],
			order_by="due_date asc, parent asc, idx asc",
			limit_page_length=0,
		)
		if parents
		else []
	)
	shown = sorted({line.parent for line in lines})
	units = _units(shown)
	customers = _customers({parents[name].customer for name in shown if parents[name].customer})
	contacts = _contacts(customers)

	rows = []
	for line in lines:
		parent = parents[line.parent]
		buyer = customers.get(parent.customer)
		due = frappe.utils.getdate(line.due_date)
		rows.append(
			{
				"id": line.name,
				"contract_id": line.parent,
				"external_reference": parent.external_reference,
				"customer": parent.customer,
				"customer_display": (buyer.customer_name or parent.customer) if buyer else parent.customer,
				"units": units.get(line.parent, []),
				"unit_label": ", ".join(u["unit"] for u in units.get(line.parent, [])),
				"due_date": due.isoformat(),
				"date_state": date_state(due, anchor),
				"amount": exact_amount(line.amount),
				"currency": scope.default_currency,
				"row_type": line.row_type or "Installment",
				"contact": contacts.get(parent.customer)
				or {"available": False, "reason": NO_CUSTOMER_ACCESS},
			}
		)
	return {
		"available": True,
		"company_id": company,
		"company_display": scope.company_name or company,
		"currency": scope.default_currency,
		"window": window,
		"day": anchor.isoformat(),
		"today": today.isoformat(),
		"start": start.isoformat(),
		"end": end.isoformat(),
		"basis": "gross_schedule",
		"allocation_available": False,
		"notice": NOTICE,
		"summary": {"count": len(rows), "amount": total([row["amount"] for row in rows])},
		"rows": rows,
	}


def _units(contracts):
	"""Unit (plot or house) numbers of each contract, in contract order."""
	out = {}
	if not contracts:
		return out
	for row in frappe.get_all(  # child rows of readable contracts only
		"Sidra Contract Unit",
		filters={"parenttype": "Sidra Sale Contract", "parent": ["in", contracts]},
		fields=["parent", "unit", "unit_type"],
		order_by="parent asc, idx asc",
		limit_page_length=0,
	):
		if row.unit:
			out.setdefault(row.parent, []).append({"unit": row.unit, "unit_type": row.unit_type})
	return out


def _customers(names):
	"""Readable Customers by name; an unreadable one is simply absent."""
	if not names or not _can_read("Customer"):
		return {}
	return {
		row.name: row
		for row in frappe.get_list(
			"Customer",
			filters={"name": ["in", sorted(names)]},
			fields=["name", "customer_name", "customer_primary_contact"],
			limit_page_length=0,
		)
	}


def _contacts(customers):
	"""Each readable Customer's chosen Contact, only when the user may read that Contact."""
	if not customers:
		return {}
	linked = {}
	for link in frappe.get_all(  # link metadata only; the Contact itself is read below
		"Dynamic Link",
		filters={
			"parenttype": "Contact",
			"parentfield": "links",
			"link_doctype": "Customer",
			"link_name": ["in", sorted(customers)],
		},
		fields=["parent", "link_name"],
		limit_page_length=0,
	):
		linked.setdefault(link.link_name, []).append(link.parent)
	chosen = {
		name: choose_contact(row.customer_primary_contact, linked.get(name))
		for name, row in customers.items()
	}
	wanted = sorted({contact for contact in chosen.values() if contact})
	readable = {}
	if wanted and _can_read("Contact"):
		readable = {
			row.name: row
			for row in frappe.get_list(
				"Contact",
				filters={"name": ["in", wanted]},
				fields=["name", "mobile_no", "phone", "unsubscribed"],
				limit_page_length=0,
			)
		}
	out = {}
	for customer, contact in chosen.items():
		if not contact:
			out[customer] = {"available": False, "reason": NO_CONTACT}
		elif contact not in readable:
			out[customer] = {"available": False, "reason": NO_CONTACT_ACCESS}
		elif readable[contact].unsubscribed:
			out[customer] = {"available": False, "reason": UNSUBSCRIBED, "unsubscribed": True}
		else:
			row = readable[contact]
			out[customer] = {
				"available": True,
				"name": row.name,
				"mobile_no": row.mobile_no or None,
				"phone": row.phone or None,
			}
	return out
