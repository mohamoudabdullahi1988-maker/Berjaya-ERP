# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Payment notices in Berjaya (decision G50; docs/PAYMENT-NOTICE_v0.1.md).

Sales reports a payment the customer says they made; Finance prepares a DRAFT ERPNext Payment
Entry from it and submits it in ERPNext; Sales then gives the receipt. Every call runs under the
signed-in user's own permissions. The one documented exception is `download_receipt`, which renders
the single confirmed Payment Entry of a notice the user can read with ERPNext's standard print
format, even when the user's role cannot open Payment Entries.
"""

from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import now_datetime

from sidra_realestate.api.staff_dashboard import _staff_only
from sidra_realestate.services import payment_notice_rules as rules
from sidra_realestate.services import payment_notices as service
from sidra_realestate.services.agreement_invoices import AGREEMENTS, APPROVED_JOB_STATES

CONTRACT = AGREEMENTS["sale"]
JOB = AGREEMENTS["construction"]
FIND_LIMIT = 20
LIST_LIMIT = 500
SCOPES = ("mine", "queue", "all")
SUMMARY_FIELDS = (
	"name",
	"agreement_doctype",
	"agreement",
	"unit_label",
	"customer",
	"company",
	"sales_invoice",
	"payment_term",
	"amount",
	"currency",
	"mode_of_payment",
	"payer_reference",
	"received_on",
	"status",
	"reported_by",
	"reported_on",
	"payment_entry",
	"return_reason",
	"owner",
	"creation",
)
PRINT_FORMAT = "Standard"  # P7: ERPNext's standard Payment Entry print format until Sidra supplies its own


def _notice(name, ptype="read"):
	_staff_only()
	if not name or not frappe.db.exists(service.NOTICE, name):
		frappe.throw(_("Payment notice not found"), frappe.DoesNotExistError)
	doc = frappe.get_doc(service.NOTICE, name)
	doc.check_permission(ptype)
	return doc


def _customer_names(customers):
	customers = sorted({c for c in customers if c})
	if not customers or not frappe.has_permission("Customer", "read"):
		return {}
	fields = frappe.get_meta("Customer").get_permitted_fieldnames(user=frappe.session.user)
	if "customer_name" not in fields:
		return {}
	return dict(
		frappe.get_list(
			"Customer",
			filters={"name": ["in", customers]},
			fields=["name", "customer_name"],
			as_list=True,
			limit_page_length=0,
		)
	)


# ---------------------------------------------------------------- Sales: find and report


@frappe.whitelist(methods=["GET"])
def find_agreements(query):
	"""Readable confirmed contracts and approved jobs matching a customer's name, ID or phone, a
	plot / house number, or the contract / job number. At most 20."""
	_staff_only()
	text = (query or "").strip()
	if not 2 <= len(text) <= 100:
		frappe.throw(_("Enter between 2 and 100 characters"))
	escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
	pattern = f"%{escaped}%"
	user = frappe.session.user

	customers = []
	if frappe.has_permission("Customer", "read"):
		fields = frappe.get_meta("Customer").get_permitted_fieldnames(user=user)
		matches = [["name", "like", pattern]]
		matches.extend(
			[field, "like", pattern] for field in ("customer_name", "mobile_no") if field in fields
		)
		customers = frappe.get_list("Customer", or_filters=matches, pluck="name", limit_page_length=200)

	def search(doctype, filters, references, extra=None):
		if not frappe.has_permission(doctype, "read"):
			return []
		permitted = frappe.get_meta(doctype).get_permitted_fieldnames(user=user)
		match = [["name", "like", pattern]]
		match.extend([field, "like", pattern] for field in references if field in permitted)
		if customers and "customer" in permitted:
			match.append(["customer", "in", customers])
		if extra:
			match.append(extra)
		return frappe.get_list(
			doctype,
			filters=filters,
			or_filters=match,
			pluck="name",
			order_by="modified desc",
			limit_page_length=FIND_LIMIT,
		)

	unit_parents = None
	meta = frappe.get_meta(CONTRACT)
	if (
		frappe.has_permission(CONTRACT, "read")
		and meta.get_field("units").permlevel in meta.get_permlevel_access("read", user=user)
		and "unit"
		in frappe.get_meta("Sidra Contract Unit").get_permitted_fieldnames(parenttype=CONTRACT, user=user)
	):
		# Parents only; Frappe applies the contracts' own permissions in `search` below.
		parents = frappe.get_all(
			"Sidra Contract Unit",
			filters={"parenttype": CONTRACT, "parentfield": "units", "unit": ["like", pattern]},
			pluck="parent",
			distinct=True,
			limit=200,
		)
		if parents:
			unit_parents = ["name", "in", parents]

	found = [
		(CONTRACT, name) for name in search(CONTRACT, {"docstatus": 1}, ("external_reference",), unit_parents)
	]
	found += [
		(JOB, name)
		for name in search(
			JOB,
			{"status": ["in", APPROVED_JOB_STATES], "docstatus": ["<", 2]},
			("plot_number", "project", "site_location"),
		)
	]
	rows = []
	for doctype, name in found[: FIND_LIMIT * 2]:
		doc = frappe.get_doc(doctype, name)
		if not doc.has_permission("read"):
			continue
		rows.append(
			{
				"agreement_doctype": doctype,
				"agreement": doc.name,
				"unit_label": service.unit_label(doc),
				"customer": doc.customer,
				"customer_name": None,
				"company": doc.company,
				"status": "Confirmed" if doctype == CONTRACT else doc.status,
			}
		)
		if len(rows) >= FIND_LIMIT:
			break
	names = _customer_names(row["customer"] for row in rows)
	for row in rows:
		row["customer_name"] = names.get(row["customer"])
	return {"rows": rows}


@frappe.whitelist(methods=["GET"])
def get_payable_terms(agreement_doctype, agreement):
	_staff_only()
	doc = service.agreement(agreement_doctype, agreement)
	return service.payable_terms(doc)


@frappe.whitelist(methods=["POST"])
def report_payment(
	agreement_doctype,
	agreement,
	sales_invoice,
	payment_term=None,
	amount=None,
	mode_of_payment=None,
	payer_reference=None,
	received_on=None,
):
	"""Sales records the notice (not yet sent to Finance; see `submit_report`)."""
	_staff_only()
	service.require_sales()
	frappe.has_permission(service.NOTICE, "create", throw=True)
	doc = frappe.new_doc(service.NOTICE)
	doc.update(
		{
			"agreement_doctype": agreement_doctype,
			"agreement": agreement,
			"sales_invoice": sales_invoice,
			"payment_term": payment_term or None,
			"amount": amount,
			"mode_of_payment": mode_of_payment,
			"payer_reference": payer_reference,
			"received_on": received_on,
		}
	)
	doc.insert()
	return {"name": doc.name}


def _latest_evidence(doc):
	files = frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": service.NOTICE,
			"attached_to_name": doc.name,
			"attached_to_field": "evidence",
			"is_folder": 0,
		},
		fields=["file_url", "is_private"],
		order_by="creation desc",
		limit=1,
	)
	if not files and doc.evidence:
		files = frappe.get_all(
			"File",
			filters={
				"attached_to_doctype": service.NOTICE,
				"attached_to_name": doc.name,
				"file_url": doc.evidence,
			},
			fields=["file_url", "is_private"],
			limit=1,
		)
	return files[0] if files else None


@frappe.whitelist(methods=["POST"])
def submit_report(name):
	"""Send the notice to Finance once its evidence is attached (or send a Returned one again)."""
	doc = _notice(name, "write")
	service.require_sales()
	if doc.status == "Confirmed":
		frappe.throw(_("A confirmed payment notice cannot be sent again"))
	evidence = _latest_evidence(doc)
	if not evidence:
		frappe.throw(_("Attach the evidence of the payment (photo, screenshot or PDF) first"))
	if not evidence.is_private:
		frappe.throw(_("The evidence must be a private file"))
	if doc.status == "Reported" and doc.reported_on:
		if doc.evidence != evidence.file_url:
			doc.evidence = evidence.file_url
			doc.save()
		return {"name": doc.name, "status": doc.status}
	doc.evidence = evidence.file_url
	if doc.status == "Returned":
		doc.add_event("Re-reported", note=doc.return_reason)
		doc.return_reason = None
	else:
		doc.add_event("Reported")
	doc.status = "Reported"
	doc.reported_on = now_datetime()
	doc.flags.reporting = True
	doc.save()
	return {"name": doc.name, "status": doc.status}


# ---------------------------------------------------------------- lists and one notice


def _visible(rows):
	"""Only notices whose agreement the user can read (list permissions cannot see the agreement)."""
	readable = {}
	for doctype in {row.agreement_doctype for row in rows}:
		names = sorted({row.agreement for row in rows if row.agreement_doctype == doctype})
		readable[doctype] = (
			set(frappe.get_list(doctype, filters={"name": ["in", names]}, pluck="name", limit_page_length=0))
			if doctype in service.KINDS and frappe.has_permission(doctype, "read")
			else set()
		)
	return [row for row in rows if row.agreement in readable.get(row.agreement_doctype, set())]


def _summary(row, names, today, calendars):
	waiting = service.waiting_business_days(row, today, calendars)
	return {
		"name": row.name,
		"agreement_doctype": row.agreement_doctype,
		"agreement": row.agreement,
		"unit_label": row.unit_label,
		"customer": row.customer,
		"customer_name": names.get(row.customer),
		"company": row.company,
		"sales_invoice": row.sales_invoice,
		"payment_term": row.payment_term,
		"amount": service.money(row.amount),
		"currency": row.currency,
		"mode_of_payment": row.mode_of_payment,
		"payer_reference": row.payer_reference,
		"received_on": str(row.received_on) if row.received_on else None,
		"status": row.status,
		"submitted": bool(row.reported_on),
		"reported_by": row.reported_by,
		"reported_on": str(row.reported_on) if row.reported_on else None,
		"payment_entry": row.payment_entry,
		"return_reason": row.return_reason,
		"is_batch": rules.is_wallet(row.mode_of_payment),
		"waiting_business_days": waiting,
		"needs_attention": rules.needs_attention(waiting),
	}


def notice_rows(scope, company=None, status=None):
	"""Summaries for a scope, already permission-filtered; shared with Needs attention."""
	if scope not in SCOPES:
		frappe.throw(_("Choose mine, queue or all"))
	filters = {}
	order_by = "modified desc"
	if scope == "mine":
		filters["owner"] = frappe.session.user
	elif scope == "queue":
		service.require_finance()
		filters.update(status="Reported", reported_on=["is", "set"])
		order_by = "reported_on asc, name asc"
	if company:
		filters["company"] = company
	if status and scope != "queue":
		if status not in rules.STATUSES:
			frappe.throw(_("Unknown payment notice status"))
		filters["status"] = status
	rows = frappe.get_list(
		service.NOTICE,
		filters=filters,
		fields=list(SUMMARY_FIELDS),
		order_by=order_by,
		limit_page_length=LIST_LIMIT,
	)
	rows = _visible(rows)
	names = _customer_names(row.customer for row in rows)
	today, calendars = service.today_local(), {}
	return [_summary(row, names, today, calendars) for row in rows]


@frappe.whitelist(methods=["GET"])
def get_notices(scope="mine", company=None, status=None):
	_staff_only()
	rows = notice_rows(scope, company, status)
	return {"rows": rows, "groups": rules.queue_groups(rows) if scope == "queue" else []}


def _actions(doc, summary):
	actions = []
	draft = service.open_draft(doc.name)
	sent = bool(doc.reported_on)
	if (
		service.is_sales()
		and doc.status in ("Reported", "Returned")
		and not draft
		and doc.has_permission("write")
	):
		actions.append({"action": "edit"})
		if doc.status == "Returned" or not sent:
			actions.append({"action": "submit"})
	if service.is_finance() and doc.status == "Reported" and sent:
		if draft:
			if frappe.has_permission("Payment Entry", "read", doc=draft):
				actions.append(
					{
						"action": "open_draft",
						"payment_entry": draft,
						"desk_url": service.desk_url("Payment Entry", draft),
					}
				)
		else:
			if frappe.has_permission("Payment Entry", "create"):
				actions.append({"action": "prepare_draft"})
			if doc.has_permission("write"):
				actions.append({"action": "return"})
	if doc.status == "Confirmed" and doc.payment_entry:
		actions.append({"action": "receipt", "url": _receipt_url(doc.name)})
		phone = service.customer_phone(doc.customer)
		digits = rules.whatsapp_digits(phone)
		if digits:
			text = rules.receipt_message(
				summary.get("customer_name"),
				doc.amount,
				doc.currency,
				doc.agreement,
				doc.unit_label,
				doc.payment_entry,
			)
			actions.append(
				{
					"action": "whatsapp",
					"phone": "+" + digits,
					"text": text,
					"url": f"https://wa.me/{digits}?text={quote(text, safe='')}",
				}
			)
	return actions


def _receipt_url(name):
	return f"/api/method/sidra_realestate.api.payment_notices.download_receipt?name={quote(name, safe='')}"


@frappe.whitelist(methods=["GET"])
def get_notice(name):
	doc = _notice(name)
	names = _customer_names([doc.customer])
	summary = _summary(doc, names, service.today_local(), {})
	return {
		**summary,
		"evidence": doc.evidence,
		"confirmed_by": doc.confirmed_by,
		"confirmed_on": str(doc.confirmed_on) if doc.confirmed_on else None,
		"owner": doc.owner,
		"modified": str(doc.modified),
		"events": [
			{
				"event": row.event,
				"user": row.user,
				"at": str(row.at) if row.at else None,
				"payment_entry": row.payment_entry,
				"note": row.note,
			}
			for row in doc.events
		],
		"actions": _actions(doc, summary),
	}


# ---------------------------------------------------------------- Finance


@frappe.whitelist(methods=["POST"])
def prepare_draft_payment(name):
	"""A DRAFT Payment Entry from the notice, under Finance's own permissions. Never submitted."""
	doc = _notice(name, "write")
	service.require_finance()
	entry = service.prepare_draft(doc)
	return {"payment_entry": entry, "desk_url": service.desk_url("Payment Entry", entry)}


@frappe.whitelist(methods=["POST"])
def return_notice(name, reason):
	doc = _notice(name, "write")
	service.require_finance()
	service.return_to_sales(doc, reason)
	return {"name": doc.name, "status": doc.status}


# ---------------------------------------------------------------- receipt


@frappe.whitelist(methods=["GET"])
def download_receipt(name):
	"""PDF of the notice's confirmed Payment Entry in ERPNext's standard print format (P7).

	Narrow exception to "the user's own permissions": anyone who can read a Confirmed notice may
	download the receipt of that one submitted entry, even without Payment Entry read. Nothing else
	about the entry is returned, and no other entry can be printed this way."""
	doc = _notice(name)
	if doc.status != "Confirmed" or not doc.payment_entry:
		frappe.throw(_("The receipt is available once Finance has confirmed the payment"))
	entry = frappe.db.get_value(
		"Payment Entry",
		doc.payment_entry,
		["name", "docstatus", service.FIELD],
		as_dict=True,
	)
	if not entry or entry.docstatus != 1 or entry.get(service.FIELD) != doc.name:
		frappe.throw(_("The confirmed Payment Entry of this notice is not available"))
	previous = frappe.flags.ignore_print_permissions
	frappe.flags.ignore_print_permissions = True
	try:
		pdf = frappe.get_print("Payment Entry", entry.name, print_format=PRINT_FORMAT, as_pdf=True)
	finally:
		frappe.flags.ignore_print_permissions = previous
	frappe.local.response.filename = f"Receipt {entry.name}.pdf"
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"
