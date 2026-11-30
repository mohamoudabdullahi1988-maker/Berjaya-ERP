# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""The Berjaya Today page at /berjaya/today (docs/TODAY-PAGE_v0.1.md).

A short list of what the signed-in person should do today, in four panels: My tasks, Approvals,
Sales and Finance. Read-only: it changes no record, posts nothing and creates no figure of its
own. Every count comes from an existing permission-checked source (`frappe.get_list`, the native
Accounts Receivable report, the installment calendar, the work queue), so role permissions and
Company User Permissions apply. A count the user cannot read is left out, never shown as zero; a
panel with nothing readable is left out.
"""

import frappe
from frappe import _
from frappe.utils import getdate, nowdate, strip_html_tags

from sidra_realestate.api.cashbook import can_open as can_open_cashbook
from sidra_realestate.api.executive_dashboard import snapshot_time
from sidra_realestate.api.shell import _can, _count, _list_url
from sidra_realestate.api.staff_dashboard import _companies, _staff_only
from sidra_realestate.services import today as rules
from sidra_realestate.services.construction import CLOSED_STATUSES
from sidra_realestate.services.quotation import GENERAL_MANAGER, SALES_MANAGER

BERJAYA = "/berjaya"
NOTICE = "Sidra Payment Notice"  # G50
CONTRACT = "Sidra Sale Contract"
JOB = "Sidra Construction Job"
STAGE = "Sidra Project Stage"
JOB_LINK_LIMIT = 100


@frappe.whitelist(methods=["GET"])
def get_today(company: str | None = None) -> dict:
	"""The signed-in user's Today page. `company` scopes every record that has a Company."""
	_staff_only()
	if company and company not in {row.name for row in _companies()}:
		frappe.throw(_("Company is not available to you"), frappe.PermissionError)
	user = frappe.session.user
	roles = set(frappe.get_roles())
	today = snapshot_time().date()  # dashboard dates use Mogadishu, as on Collections
	context = frappe._dict(company=company or None, user=user, roles=roles, today=today)
	return {
		"date": today.isoformat(),
		"company": context.company,
		"panels": rules.ordered([_tasks(context), _approvals(context), _sales(context), _finance(context)]),
	}


def _scoped(doctype, filters, company):
	"""Add the Company filter when the record type has a Company field."""
	if company and frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field("company"):
		return {**filters, "company": company}
	return filters


def _counted(key, label, hint, doctype, filters, company, href=None):
	filters = _scoped(doctype, filters, company)
	count = _count(doctype, filters)
	return rules.item(key, _(label), count, href or _list_url(doctype, filters), _(hint))


# ---- My tasks -------------------------------------------------------------------------------


def _tasks(c):
	from sidra_realestate.api.work_queue import get_queue

	try:
		tasks = get_queue()["tasks"]
	except frappe.PermissionError:
		return None
	preview = [
		{
			"name": task.name,
			"description": strip_html_tags(task.description or "").strip()[:200],
			"date": str(task.date) if task.date else None,
			"priority": task.priority,
			"reference_type": task.reference_type,
			"reference_name": task.reference_name,
		}
		for task in tasks[: rules.TASK_PREVIEW]
	]
	href = BERJAYA + "/my-work"
	return rules.panel(
		"tasks",
		_("My tasks"),
		_("Work assigned to you in ERPNext."),
		items=[
			rules.item("open_tasks", _("Open tasks assigned to you"), len(tasks), href),
			rules.item(
				"due_tasks",
				_("Due today or earlier"),
				rules.due_by(tasks, c.today),
				href,
				_("Tasks whose date has come"),
			),
		],
		tasks=preview,
	)


# ---- Approvals --------------------------------------------------------------------------------


def _can_submit(doctype):
	return _can(doctype) and bool(frappe.has_permission(doctype, "submit"))


def _stages_to_certify(c):
	"""Jobs with a completed stage not yet certified, for the Project Manager who certifies."""
	if rules.PROJECT_MANAGER not in c.roles or not _can(JOB):
		return None
	try:
		names = frappe.get_list(
			JOB,
			filters=[
				*([[JOB, "company", "=", c.company]] if c.company else []),
				[JOB, "status", "not in", list(CLOSED_STATUSES)],
				[STAGE, "status", "=", "Completed"],
				[STAGE, "certified", "=", 0],
			],
			pluck="name",
			distinct=True,
			order_by="name asc",
			limit_page_length=0,
		)
	except frappe.PermissionError:
		return None
	href = (
		_list_url(JOB, {"name": ("in", sorted(set(names))[:JOB_LINK_LIMIT])})
		if names
		else BERJAYA + "/construction"
	)
	return rules.item(
		"stages",
		_("Construction stages to certify"),
		len(set(names)),
		href,
		_("Completed stages waiting for your certification"),
	)


def _approvals(c):
	items = []
	if _can_submit(CONTRACT):
		items.append(
			_counted(
				"contracts",
				"Contracts awaiting confirmation",
				"Draft sale contracts to confirm",
				CONTRACT,
				{"docstatus": 0},
				c.company,
			)
		)
	levels = rules.discount_levels(c.roles)
	if levels:
		items.append(
			_counted(
				"discounts",
				"Quotation discounts to approve",
				"Draft quotations prepared by someone else",
				"Sidra Sale Quotation",
				{
					"docstatus": 0,
					"discount_approval": ("in", levels),
					"discount_approved_on": ("is", "not set"),
					"owner": ("!=", c.user),
				},
				c.company,
			)
		)
	items.append(_stages_to_certify(c))
	for key, label, doctype, extra in (
		("boq", "BOQ revisions to approve", "Sidra BOQ Revision", {}),
		# A second person approves a variation: the one who raised it cannot (G11).
		("variations", "Variation orders to approve", "Sidra Variation Order", {"owner": ("!=", c.user)}),
		("inspections", "Inspection reports to approve", "Sidra Inspection Report", {}),
	):
		if _can_submit(doctype):
			items.append(
				_counted(
					key, label, "Drafts waiting for approval", doctype, {"docstatus": 0, **extra}, c.company
				)
			)
	if SALES_MANAGER in c.roles:
		items.append(
			_counted(
				"kyc",
				"Buyer KYC to verify",
				"Identity records still in draft",
				"Sidra Customer KYC",
				{"status": "Draft"},
				c.company,
			)
		)
	if GENERAL_MANAGER in c.roles:
		items.append(
			_counted(
				"kyc_access",
				"KYC access requests",
				"Requests to see a buyer's identity record",
				"Sidra KYC Access Request",
				{"status": "Pending"},
				c.company,
			)
		)
	return rules.panel("approvals", _("Approvals"), _("Records waiting for your decision."), items=items)


# ---- Sales --------------------------------------------------------------------------------------


def _installments_due_today(c):
	"""Count of today's installment rows, from the same calendar the Collections page shows."""
	from sidra_realestate.api.staff_dashboard import get_installment_calendar

	if not c.company:
		return None
	try:
		data = get_installment_calendar(c.company, c.today.strftime("%Y-%m"))
	except frappe.PermissionError:
		return None
	if not data.get("available"):
		return None
	count = ((data.get("summary") or {}).get("today") or {}).get("count")
	return rules.item(
		"installments_today",
		_("Installments due today"),
		count,
		BERJAYA + "/collections",
		_("Agreed schedule dates, not verified unpaid amounts"),
	)


def _sales(c):
	if not rules.shows_sales(c.roles):
		return None
	soon = ("between", rules.soon_window(c.today))
	leads = {"lead_owner": c.user, "status": ("in", list(rules.OPEN_LEAD_STATUSES))}
	lead_label, lead_hint = "My open leads", "Enquiries you own that are not yet won or closed"
	if _can("Lead") and frappe.get_meta("Lead").has_field("contact_date"):
		leads["contact_date"] = ("<=", c.today.isoformat())
		lead_label, lead_hint = "My leads to follow up", "Next contact date is today or earlier"
	items = [
		_counted("leads", lead_label, lead_hint, "Lead", leads, c.company),
		_counted(
			"reservations",
			"Reservations expiring soon",
			"Active, expiring in the next 3 days",
			"Sidra Reservation",
			{"status": "Active", "expires_on": soon},
			c.company,
		),
		_counted(
			"quotations",
			"Quotations expiring soon",
			"Issued, valid until the next 3 days",
			"Sidra Sale Quotation",
			{"docstatus": 1, "status": "Issued", "valid_until": soon},
			c.company,
		),
		_counted(
			"draft_contracts",
			"My contracts waiting for confirmation",
			"Drafts you prepared, not yet confirmed",
			CONTRACT,
			{"docstatus": 0, "owner": c.user},
			c.company,
		),
		_installments_due_today(c),
		_counted(
			"returned_payments",
			"Payments returned to me",
			"Finance returned these payment notices with a reason",
			NOTICE,
			{"owner": c.user, "status": "Returned"},
			c.company,
			href=BERJAYA + "/payments?tab=mine",
		),
	]
	return rules.panel("sales", _("Sales"), _("Follow-ups and dates for today."), items=items)


# ---- Finance ------------------------------------------------------------------------------------


def _overdue_terms(c):
	from sidra_realestate.api.delivery_dashboard import overdue_term_rows

	if not c.company:
		return None
	try:
		# Same rows and date as the Overdue installments report it opens.
		count = len(overdue_term_rows(c.company, getdate(nowdate())))
	except frappe.PermissionError, frappe.DoesNotExistError:
		return None
	return rules.item(
		"overdue_terms",
		_("Overdue invoice terms"),
		count,
		BERJAYA + "/?view=overdue",
		_("Unpaid payment terms on posted invoices"),
	)


def _finance(c):
	if not rules.shows_finance(c.roles):
		return None
	items = [
		_overdue_terms(c),
		_counted(
			"payments_to_confirm",
			"Payments to confirm",
			"Payment notices from Sales waiting for Finance",
			NOTICE,
			{"status": "Reported", "reported_on": ("is", "set")},
			c.company,
			href=BERJAYA + "/payments?tab=queue",
		),
	]
	if can_open_cashbook() and _can("Bank Transaction"):
		items.append(
			_counted(
				"statement_lines",
				"Statement lines to match",
				"Bank statement lines not yet matched",
				"Bank Transaction",
				{"docstatus": 1, "unallocated_amount": (">", 0)},
				c.company,
				href=BERJAYA + "/finance/cashbook",
			)
		)
	links = []
	if _can(CONTRACT) and frappe.has_permission(CONTRACT, "report"):
		links.append(
			{
				"key": "statement",
				"label": _("Customer statement by contract"),
				"href": BERJAYA + "/?view=statement",
			}
		)
	if any(row and row["key"] == "overdue_terms" for row in items):
		links.append(
			{"key": "overdue", "label": _("Overdue installments"), "href": BERJAYA + "/?view=overdue"}
		)
	if _can("Payment Entry") and frappe.has_permission("Payment Entry", "report"):
		links.append(
			{"key": "suppliers", "label": _("Supplier balances"), "href": BERJAYA + "/?view=suppliers"}
		)
	return rules.panel(
		"finance", _("Finance"), _("Items to match and the first reports."), items=items, links=links
	)
