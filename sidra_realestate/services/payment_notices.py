# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Payment notices (decision G50; docs/PAYMENT-CAPTURE_v0.2.md, docs/PAYMENT-NOTICE_v0.1.md).

Sales reports what a customer says they paid; Finance prepares a DRAFT ERPNext Payment Entry from
it and submits it in ERPNext; a matching submission confirms the notice. Berjaya never submits a
Payment Entry and posts nothing itself.

Every read and write here runs under the signed-in user's own permissions. The pure rules
(business days, matching, grouping) are in `payment_notice_rules.py`.
"""

from datetime import datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, getdate, now_datetime

from sidra_realestate.services import payment_notice_rules as rules
from sidra_realestate.services.agreement_invoices import (
	AGREEMENTS,
	INVOICE,
	MAPPING,
	RECEIPT,
	eligible_agreement,
)
from sidra_realestate.services.executive_metrics import money as exact_money

NOTICE = "Sidra Payment Notice"
FIELD = "sidra_payment_notice"  # Custom Field on Payment Entry
SALES_ROLES = ("Sidra Sales User", "Sidra Sales Manager")
FINANCE_ROLES = ("Sidra Finance Reviewer", "Accounts User", "Accounts Manager")
GM_ROLE = "Sidra General Manager"
KINDS = {doctype: kind for kind, doctype in AGREEMENTS.items()}
TIME_ZONE = "Africa/Mogadishu"


def money(value):
	"""Exact two-place decimal string; None when no amount is recorded (as staff_dashboard.money)."""
	if value is None or str(value).strip() == "":
		return None
	return exact_money(value)


NOT_LINKED = _("No Finance-verified invoice is linked to this agreement yet.")

CUSTOM_FIELDS = {
	RECEIPT: [
		{
			"fieldname": FIELD,
			"label": "Payment Notice",
			"fieldtype": "Link",
			"options": NOTICE,
			"insert_after": "party_name",
			"read_only": 1,
			"no_copy": 1,
			"search_index": 1,
			"description": "The Berjaya payment notice this entry confirms (G50)",
		}
	]
}


def ensure_payment_notice_fields():
	"""after_install / after_migrate: the Payment Entry link to its notice (idempotent)."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	if frappe.db.exists("DocType", NOTICE):
		create_custom_fields(CUSTOM_FIELDS, ignore_validate=True, update=True)


# ---------------------------------------------------------------- roles and time


def has_role(roles, user=None):
	return bool(set(roles) & set(frappe.get_roles(user or frappe.session.user)))


def is_sales(user=None):
	return has_role(SALES_ROLES, user)


def is_finance(user=None):
	return has_role(FINANCE_ROLES, user)


def is_general_manager(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or GM_ROLE in frappe.get_roles(user)


def require_sales():
	if not is_sales():
		frappe.throw(_("Only Sales can report or change a payment notice (G50)"), frappe.PermissionError)


def require_finance():
	if not is_finance():
		frappe.throw(_("Only Finance can prepare or return a payment notice (G50)"), frappe.PermissionError)


def now_local():
	return datetime.now(ZoneInfo(TIME_ZONE))


def today_local():
	"""Today in Somaliland, as on the dashboards."""
	return now_local().date()


def local_date(value):
	"""The Mogadishu date of a stored (system time zone) datetime."""
	if not value:
		return None
	moment = get_datetime(value)
	if moment.tzinfo is None:
		from frappe.utils import get_system_timezone

		moment = moment.replace(tzinfo=ZoneInfo(get_system_timezone()))
	return moment.astimezone(ZoneInfo(TIME_ZONE)).date()


def holidays(company):
	"""Dates off in the Company's default Holiday List; None when it has none (every day counts).

	Calendar settings only, read to count days; nothing from them is shown."""
	name = frappe.get_cached_value("Company", company, "default_holiday_list") if company else None
	if not name:
		return None
	return {
		getdate(day)
		for day in frappe.get_all(
			"Holiday", filters={"parenttype": "Holiday List", "parent": name}, pluck="holiday_date"
		)
	}


def waiting_business_days(notice, today=None, calendars=None):
	"""Business days a sent, Reported notice has waited for Finance; None for any other notice.

	`calendars` ({company: holidays}) lets a list compute each Company's Holiday List once."""
	if notice.get("status") != "Reported" or not notice.get("reported_on"):
		return None
	company = notice.get("company")
	if calendars is None:
		off = holidays(company)
	else:
		if company not in calendars:
			calendars[company] = holidays(company)
		off = calendars[company]
	return rules.business_days_waiting(local_date(notice.get("reported_on")), today or today_local(), off)


# ---------------------------------------------------------------- agreements


def agreement(agreement_doctype, name):
	"""The confirmed contract or approved job, read under the user's permissions."""
	kind = KINDS.get(agreement_doctype)
	if not kind or not name:
		frappe.throw(_("Choose a sale contract or construction job"))
	if not frappe.has_permission(agreement_doctype, "read"):
		frappe.throw(_("Agreement is not available to you"), frappe.PermissionError)
	rows = frappe.get_list(agreement_doctype, filters={"name": name}, fields=["company"], limit=1)
	if not rows:
		frappe.throw(_("Agreement is not available to you"), frappe.PermissionError)
	return eligible_agreement(rows[0].company, kind, name)


def field_readable(doc, fieldname):
	df = doc.meta.get_field(fieldname)
	if not df:
		return False
	return df.permlevel == 0 or df.permlevel in doc.meta.get_permlevel_access(
		"read", user=frappe.session.user
	)


def unit_label(doc):
	"""'Plot H-112' / 'Plot H-112, House H-113' (contract units) or 'Plot 45' (job plot number)."""
	if doc.doctype == AGREEMENTS["sale"]:
		if not field_readable(doc, "units"):
			return None
		parts = [
			" ".join(filter(None, (row.get("unit_type"), row.unit)))
			for row in doc.get("units") or []
			if row.unit
		]
		return ", ".join(parts) or None
	if field_readable(doc, "plot_number") and doc.get("plot_number"):
		return f"Plot {doc.plot_number}"
	return (doc.get("site_location") or None) if field_readable(doc, "site_location") else None


def payable_terms(doc):
	"""Open terms of the agreement's Finance-verified invoices.

	Decision G51 (29 Nov 2026): Sales sees the terms and outstanding amounts of invoices Finance
	has linked to an agreement the user can already read, without read access to Sales Invoice
	itself. `doc` must therefore come from `agreement()` (or a controller that checked it); the
	invoices read here are only that agreement's verified links, for its Company and customer.

	Term-based invoices (G43) give one row per named ERPNext payment term with an outstanding
	amount; an invoice without term-based allocation and a single schedule row gives one row for
	the whole invoice (payment_term None).
	"""
	result = {"available": False, "reason": None, "currency": None, "terms": []}
	names = frappe.get_all(
		MAPPING,
		filters={"company": doc.company, "agreement_doctype": doc.doctype, "agreement": doc.name},
		pluck="sales_invoice",
	)
	invoices = (
		frappe.get_all(  # G51: only this readable agreement's verified links
			INVOICE,
			filters={
				"name": ["in", names],
				"company": doc.company,
				"customer": doc.customer,
				"docstatus": 1,
				"is_return": 0,
			},
			pluck="name",
			order_by="posting_date asc, name asc",
			limit=0,
		)
		if names
		else []
	)
	if not invoices:
		return {**result, "reason": NOT_LINKED}
	terms, currencies, problems = [], set(), []
	for name in invoices:
		invoice = frappe.get_doc(INVOICE, name)  # G51: a verified link of a readable agreement
		if flt(invoice.outstanding_amount) <= 0:
			continue
		if invoice.currency != invoice.party_account_currency:
			problems.append(
				_(
					"Invoice {0} is not in the customer's account currency; record its payments in ERPNext."
				).format(name)
			)
			continue
		schedule = list(invoice.get("payment_schedule") or [])
		named = [row.payment_term for row in schedule]
		use_terms = bool(
			invoice.payment_terms_template
			and frappe.get_cached_value(
				"Payment Terms Template",
				invoice.payment_terms_template,
				"allocate_payment_based_on_payment_terms",
			)
		)
		if use_terms and all(named) and len(set(named)) == len(named):
			for row in schedule:
				if flt(row.outstanding) > 0:
					terms.append(
						{
							"sales_invoice": name,
							"payment_term": row.payment_term,
							"due_date": str(row.due_date) if row.due_date else None,
							"outstanding": money(row.outstanding),
							"invoice_outstanding": money(invoice.outstanding_amount),
						}
					)
		elif len(schedule) <= 1:
			terms.append(
				{
					"sales_invoice": name,
					"payment_term": None,
					"due_date": str(invoice.due_date) if invoice.due_date else None,
					"outstanding": money(invoice.outstanding_amount),
					"invoice_outstanding": money(invoice.outstanding_amount),
				}
			)
		else:
			problems.append(
				_(
					"Invoice {0} has several terms without term-based allocation; Finance must set its terms in ERPNext (G43)."
				).format(name)
			)
			continue
		currencies.add(invoice.currency)
	if len(currencies) > 1:
		return {**result, "reason": _("The linked invoices are in more than one currency.")}
	if not terms:
		return {**result, "reason": " ".join(problems) or _("Nothing is outstanding on the linked invoices.")}
	terms.sort(key=lambda row: (row["due_date"] or "9999", row["sales_invoice"], row["payment_term"] or ""))
	return {
		"available": True,
		"reason": " ".join(problems) or None,
		"currency": currencies.pop(),
		"terms": terms,
	}


def find_term(terms, sales_invoice, payment_term):
	return next(
		(
			row
			for row in terms.get("terms") or []
			if row["sales_invoice"] == sales_invoice and (row["payment_term"] or "") == (payment_term or "")
		),
		None,
	)


def customer_phone(customer):
	"""The customer's mobile number when the user may read it: Customer mobile, else primary Contact."""
	if not customer or not frappe.has_permission("Customer", "read", doc=customer):
		return None
	buyer = frappe.get_doc("Customer", customer)
	if field_readable(buyer, "mobile_no") and buyer.get("mobile_no"):
		return buyer.mobile_no
	contact = (
		buyer.get("customer_primary_contact") if field_readable(buyer, "customer_primary_contact") else None
	)
	if contact and frappe.has_permission("Contact", "read", doc=contact):
		doc = frappe.get_doc("Contact", contact)
		if field_readable(doc, "mobile_no"):
			return doc.get("mobile_no") or None
	return None


# ---------------------------------------------------------------- permissions (hooks.py)


def has_permission(doc, ptype=None, user=None, debug=False):
	"""A user who cannot read the agreement cannot read or change its notices.

	Frappe v16 treats any falsy answer (None included) as a refusal, so this returns True when it
	has no objection; it can only take away what the role permissions grant."""
	user = user or frappe.session.user
	if user == "Administrator" or not doc.get("agreement_doctype") or not doc.get("agreement"):
		return True
	if doc.agreement_doctype not in KINDS:
		return False
	return bool(frappe.has_permission(doc.agreement_doctype, "read", doc=doc.agreement, user=user))


def query_conditions(user=None, doctype=None):
	"""List views leave out notices of agreement types the user's roles cannot read at all."""
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	hidden = [doctype for doctype in KINDS if not frappe.has_permission(doctype, "read", user=user)]
	if not hidden:
		return ""
	values = ", ".join(frappe.db.escape(doctype) for doctype in hidden)
	return f"`tab{NOTICE}`.`agreement_doctype` not in ({values})"


# ---------------------------------------------------------------- Payment Entries of a notice


def entries(notice_name, docstatus):
	"""Payment Entries linked to the notice; names only, for integrity checks."""
	return frappe.get_all(RECEIPT, filters={FIELD: notice_name, "docstatus": docstatus}, pluck="name")


def open_draft(notice_name):
	drafts = entries(notice_name, 0)
	return drafts[0] if drafts else None


def desk_url(doctype, name):
	return f"/desk/{frappe.scrub(doctype).replace('_', '-')}/{quote(name, safe='')}"


def prepare_draft(notice):
	"""A DRAFT Payment Entry for the notice, made under Finance's own permissions. Never submitted."""
	from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry

	existing = open_draft(notice.name)
	if existing:
		return existing
	if notice.status != "Reported" or not notice.reported_on:
		frappe.throw(_("Only a payment notice sent to Finance and still Reported can be prepared"))
	if entries(notice.name, 1):
		frappe.throw(_("This payment notice already has a submitted Payment Entry"))
	frappe.has_permission(RECEIPT, "create", throw=True)
	account = frappe.db.get_value(
		"Mode of Payment Account",
		{"parent": notice.mode_of_payment, "company": notice.company},
		"default_account",
	)
	entry = get_payment_entry(
		INVOICE, notice.sales_invoice, bank_account=account, reference_date=notice.received_on
	)
	term = notice.payment_term or ""
	rows = [row for row in entry.references if (row.payment_term or "") == term]
	if not rows:
		frappe.throw(
			_("Invoice {0} has nothing outstanding on term {1} any more; return the notice to Sales.").format(
				notice.sales_invoice, notice.payment_term or _("(whole invoice)")
			)
		)
	selected = rows[0].as_dict()
	limit = selected.get("payment_term_outstanding") if term else selected.get("outstanding_amount")
	if flt(notice.amount) > flt(limit):
		frappe.throw(
			_(
				"The notice amount is above what the term still owes ({0}); return the notice to Sales."
			).format(money(limit))
		)
	if entry.paid_from_account_currency != entry.paid_to_account_currency:
		frappe.throw(
			_("The {0} account for {1} is in another currency; record this payment in ERPNext.").format(
				notice.mode_of_payment, notice.company
			)
		)
	selected["allocated_amount"] = flt(notice.amount)
	entry.set("references", [selected])
	entry.mode_of_payment = notice.mode_of_payment
	entry.paid_amount = entry.received_amount = flt(notice.amount)
	entry.reference_no = notice.payer_reference or notice.name
	entry.reference_date = notice.received_on
	entry.set(FIELD, notice.name)
	entry.insert()  # Finance's own Payment Entry create permission; stays a draft
	notice.add_event("Draft prepared", payment_entry=entry.name)
	notice.flags.payment_notice_system = True
	notice.save()
	return entry.name


def return_to_sales(notice, reason):
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Give Sales the reason for returning the notice"))
	if notice.status != "Reported" or not notice.reported_on:
		frappe.throw(_("Only a payment notice sent to Finance and still Reported can be returned"))
	draft = open_draft(notice.name)
	if draft:
		frappe.throw(
			_("Delete the draft Payment Entry {0} in ERPNext before returning this notice").format(draft)
		)
	notice.status = "Returned"
	notice.return_reason = reason
	notice.add_event("Returned", note=reason)
	notice.flags.payment_notice_system = True
	notice.save()


def confirm(notice, entry):
	notice.status = "Confirmed"
	notice.payment_entry = entry.name
	notice.confirmed_by = frappe.session.user
	notice.confirmed_on = now_datetime()
	notice.return_reason = None
	notice.add_event("Confirmed", payment_entry=entry.name)
	notice.flags.payment_notice_system = True
	notice.save()


def entry_cancelled(notice, entry):
	"""Back to Reported (P4): the cancelled entry stays in the history; a new one can confirm it."""
	notice.status = "Reported"
	notice.payment_entry = None
	notice.confirmed_by = None
	notice.confirmed_on = None
	notice.reported_on = now_datetime()  # waiting for Finance starts again
	notice.add_event("Entry cancelled", payment_entry=entry.name)
	notice.flags.payment_notice_system = True
	notice.save()


def notice_as_match(notice):
	return {
		"company": notice.company,
		"customer": notice.customer,
		"amount": notice.amount,
		"currency": notice.currency,
		"mode_of_payment": notice.mode_of_payment,
		"sales_invoice": notice.sales_invoice,
		"payment_term": notice.payment_term,
	}


def entry_as_match(entry):
	fields = (
		"payment_type",
		"company",
		"party_type",
		"party",
		"paid_amount",
		"mode_of_payment",
		"paid_from_account_currency",
	)
	references = [
		{
			"reference_doctype": row.reference_doctype,
			"reference_name": row.reference_name,
			"payment_term": row.payment_term,
			"allocated_amount": row.allocated_amount,
		}
		for row in entry.get("references") or []
	]
	return {field: entry.get(field) for field in fields}, references
