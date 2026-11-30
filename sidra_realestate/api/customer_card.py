# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Customer answer card (docs/CUSTOMER-CARD_v0.1.md): one read-only answer to "what do I owe,
when is the next payment, did you get my money, how is my house?".

Read only. It posts, allocates and changes nothing. The Customer must be readable; every
agreement is listed through `frappe.get_list` and re-checked with the record's own read
permission, so an agreement the user cannot read is left out. Balances and receipts come only
from the Finance-verified invoice links (services.agreement_invoices.account_statement); where
that source is not available the value is null with a short plain reason, never zero. Schedule
rows due before today are reported as scheduled, never as unpaid.
"""

import frappe
from frappe import _

from sidra_realestate.api.customer_connections import TYPES as PRIMARY_FIELDS
from sidra_realestate.api.executive_dashboard import snapshot_time
from sidra_realestate.api.record_extras import _record
from sidra_realestate.api.staff_dashboard import money, total
from sidra_realestate.services.agreement_invoices import (
	AGREEMENTS,
	APPROVED_JOB_STATES,
	account_statement,
)

CONTRACT = AGREEMENTS["sale"]
JOB = AGREEMENTS["construction"]
CONTRACT_STATUS = {0: "Draft", 1: "Confirmed", 2: "Cancelled"}
LIMIT = 50  # per agreement type; a customer has a handful, the card says when there are more

NO_INVOICES = _("Your role does not include sales invoices.")
NO_RECEIPTS = _("Your role does not include payment entries.")
NOT_LINKED = _("No Finance-verified invoice is linked to this agreement yet.")


def _today():
	return snapshot_time().date()  # the Mogadishu business date, as on the dashboards


def _field_readable(doc, fieldname):
	"""The field exists and its permission level is readable by the user (doc already read)."""
	df = doc.meta.get_field(fieldname)
	if not df:
		return False
	return df.permlevel == 0 or df.permlevel in doc.meta.get_permlevel_access(
		"read", user=frappe.session.user
	)


@frappe.whitelist(methods=["GET"])
def get_customer_card(customer: str) -> dict:
	buyer = _record("Customer", customer)
	today = _today()
	agreements, unavailable, truncated = [], [], []
	for kind, doctype, reader in (("sale", CONTRACT, _contracts), ("construction", JOB, _jobs)):
		if not frappe.has_permission(doctype, "read"):
			unavailable.append(
				{
					"kind": kind,
					"reason": _("Your role does not include sale contracts.")
					if kind == "sale"
					else _("Your role does not include construction jobs."),
				}
			)
			continue
		rows, more = reader(buyer.name, today)
		agreements.extend(rows)
		if more:
			truncated.append(kind)
	contact, contact_reason = _contact(buyer)
	return {
		"customer": buyer.name,
		"customer_name": buyer.get("customer_name") or buyer.name,
		"today": str(today),
		"contact": contact,
		"contact_reason": contact_reason,
		"agreements": agreements,
		"unavailable": unavailable,
		"truncated": truncated,  # kinds with more than LIMIT readable agreements
		"limit": LIMIT,
	}


def _readable_docs(doctype, filters, order_by):
	names = frappe.get_list(
		doctype, filters=filters, pluck="name", order_by=order_by, limit_page_length=LIMIT + 1
	)
	docs = []
	for name in names[:LIMIT]:
		doc = frappe.get_doc(doctype, name)
		if not doc.has_permission("read"):
			continue  # not readable after all: omitted, not shown as empty
		doc.apply_fieldlevel_read_permissions()
		docs.append(doc)
	return docs, len(names) > LIMIT


def _contracts(customer, today):
	docs, more = _readable_docs(
		CONTRACT,
		{"customer": customer, "docstatus": ["<", 2]},
		"docstatus desc, signed_on desc, name desc",
	)
	rows = []
	for doc in docs:
		units = (
			[{"unit": u.unit, "unit_type": u.get("unit_type") or None} for u in doc.get("units") or []]
			if _field_readable(doc, "units")
			else None
		)
		confirmed = doc.docstatus == 1
		rows.append(
			{
				"kind": "sale",
				"doctype": CONTRACT,
				"name": doc.name,
				"type": doc.get("contract_type") or None,
				"status": CONTRACT_STATUS[doc.docstatus],
				"company": doc.get("company"),
				"units": units,
				"unit_label": _unit_label(units),
				"currency": doc.get("currency"),
				"agreed_value": money(doc.get("agreed_price")),
				"agreed_value_reason": None
				if doc.get("agreed_price") is not None
				else _("No agreed price is recorded."),
				**_schedule(doc, today, confirmed),
				**_accounting(
					doc, confirmed, _("The contract is not confirmed yet, so nothing is invoiced.")
				),
				"construction": None,
			}
		)
	return rows, more


def _jobs(customer, today):
	docs, more = _readable_docs(
		JOB, {"customer": customer, "status": ["!=", "Cancelled"], "docstatus": ["<", 2]}, "modified desc"
	)
	rows = []
	for doc in docs:
		quoted = bool(doc.get("contract_quotation"))
		plot = doc.get("plot_number")
		rows.append(
			{
				"kind": "construction",
				"doctype": JOB,
				"name": doc.name,
				"type": doc.get("service_type") or None,
				"status": doc.get("status"),
				"company": doc.get("company"),
				"units": [{"unit": plot, "unit_type": "Plot"}] if plot else [],
				"unit_label": f"Plot {plot}" if plot else (doc.get("site_location") or None),
				"currency": doc.get("currency"),
				"agreed_value": money(doc.get("current_contract_value")) if quoted else None,
				"agreed_value_reason": None if quoted else _("No approved construction quotation yet."),
				"next_due": None,
				"next_due_reason": _("Construction payments follow stage milestones, not a schedule."),
				"scheduled_before_today": None,
				**_accounting(
					doc,
					doc.get("status") in APPROVED_JOB_STATES,
					_("No approved construction contract yet, so nothing is invoiced."),
				),
				"construction": _stages(doc),
			}
		)
	return rows, more


def _unit_label(units):
	"""'Plot H-112' or 'Plot H-112, House H-113'; None when the units are unreadable or absent."""
	if not units:
		return None
	return ", ".join(" ".join(filter(None, (u["unit_type"], u["unit"]))) for u in units if u["unit"]) or None


def _schedule(doc, today, confirmed):
	"""The next schedule row due on or after today; earlier rows are 'scheduled', not 'unpaid'."""
	empty = {"next_due": None, "scheduled_before_today": None}
	if not confirmed:
		return {**empty, "next_due_reason": _("The contract is not confirmed yet.")}
	if not _field_readable(doc, "schedule"):
		return {**empty, "next_due_reason": _("Your role cannot see the payment schedule.")}
	rows = sorted(
		(r for r in doc.get("schedule") or [] if r.due_date),
		key=lambda r: (str(r.due_date), r.idx),
	)
	upcoming = [r for r in rows if str(r.due_date) >= str(today)]
	earlier = [r for r in rows if str(r.due_date) < str(today)]
	nxt = upcoming[0] if upcoming else None
	return {
		"next_due": {
			"due_date": str(nxt.due_date),
			"amount": money(nxt.amount),
			"row_type": nxt.row_type or "Installment",
		}
		if nxt
		else None,
		"next_due_reason": None if nxt else _("No payment is scheduled from today onwards."),
		# Count and scheduled total only: whether they were paid is the balance's question.
		"scheduled_before_today": {"count": len(earlier), "amount": total(r.amount for r in earlier)}
		if earlier
		else None,
	}


def _accounting(doc, eligible, ineligible_reason):
	"""Remaining balance and last receipt from the Finance-verified invoice links only."""
	if not eligible:
		return {
			"balance": None,
			"balance_reason": ineligible_reason,
			"last_receipt": None,
			"last_receipt_reason": ineligible_reason,
		}
	# G51: `doc` passed the user's read check above, so its own verified links are read for it.
	statement = account_statement(doc, through_agreement=True)
	balance, balance_reason = _balance(doc, statement)
	receipt, receipt_reason = _last_receipt(statement)
	return {
		"balance": balance,
		"balance_reason": balance_reason,
		"last_receipt": receipt,
		"last_receipt_reason": receipt_reason,
	}


def _balance(doc, statement):
	if not statement["can_read_invoices"]:
		return None, NO_INVOICES
	if not statement["invoices"]:
		return None, NOT_LINKED
	balances = statement["balances"]
	if len(balances) != 1:
		return None, _("The linked invoices are in more than one currency.")
	row = balances[0]
	if row["amount"] is None:
		return None, _("A linked invoice has no outstanding amount recorded.")
	return {"amount": money(row["amount"]), "currency": row["currency"]}, None


def _last_receipt(statement):
	if not statement["can_read_invoices"]:
		return None, NO_INVOICES
	if not statement["invoices"]:
		return None, NOT_LINKED
	if not statement["can_read_receipts"]:
		return None, NO_RECEIPTS
	receipts = statement["receipts"]
	if not receipts:
		return None, _("No receipt is allocated to the linked invoices yet.")
	latest = max(receipts, key=lambda r: (str(r["posting_date"]), r["receipt"]))
	own = [r for r in receipts if r["receipt"] == latest["receipt"]]
	return {
		"receipt": latest["receipt"],
		"posting_date": str(latest["posting_date"]),
		"currency": latest["currency"],
		# What this receipt allocated to this agreement's invoices.
		"amount": total(r["amount"] for r in own),
	}, None


def _stages(doc):
	if not _field_readable(doc, "stages"):
		return {"available": False, "reason": _("Your role cannot see the construction stages.")}
	stages = list(doc.get("stages") or [])
	if not stages:
		return {"available": False, "reason": _("No stages are recorded for this job yet.")}
	current = next((s for s in stages if s.status != "Completed"), None)
	certified = [s for s in stages if s.certified]
	latest = max(certified, key=lambda s: (str(s.certified_on or ""), s.idx)) if certified else None
	return {
		"available": True,
		"reason": None,
		"current_stage": current.stage_name if current else None,
		"current_status": current.status if current else None,
		"all_completed": current is None,
		# Recorded stage completion only, averaged as on the Construction screens.
		"progress": round(sum(float(s.completion_pct or 0) for s in stages) / len(stages)),
		"stages": len(stages),
		"latest_certified": {
			"stage": latest.stage_name,
			"certified_on": str(latest.certified_on) if latest.certified_on else None,
		}
		if latest
		else None,
	}


def _contact(buyer):
	"""The customer's primary Contact numbers, when the user may read that Contact."""
	name = buyer.get(PRIMARY_FIELDS["Contact"])
	if not name:
		number = buyer.get("mobile_no") if _field_readable(buyer, "mobile_no") else None
		if number:
			return {"name": None, "mobile_no": number, "phone": None, "unsubscribed": False}, None
		return None, _("No primary contact is linked to this customer.")
	if not frappe.has_permission("Contact", "read", doc=name):
		return None, _("Your role cannot read this customer's contact.")
	contact = frappe.get_doc("Contact", name)
	contact.apply_fieldlevel_read_permissions()
	return {
		"name": contact.name,
		"mobile_no": contact.get("mobile_no") or None,
		"phone": contact.get("phone") or None,
		"unsubscribed": bool(contact.get("unsubscribed")),
	}, None
