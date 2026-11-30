# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Act on "Needs attention" items from Berjaya Home (UX-12; Mohamoud, 29 Nov 2026).

- Assign: ERPNext's own assignment (a ToDo and a notification) to an enabled staff user who can
  already read the record. Nothing is shared to make that possible.
- Snooze: hides the item from the current user's Home until a date, then it comes back if it is
  still late. Kept as that user's own setting, not as a ToDo, so it never shows as an assignment.
- Resolve: closes the open assignment ToDos on the record. It changes no business record: a late
  stage leaves Needs attention only when its dates or progress are updated on the job.

Payment notices (G50, P5): a notice sent to Finance that has waited more than one business day in
Reported is a Needs attention item for Finance roles (`payment_notice_items`). It leaves the list
when Finance confirms it in ERPNext or returns it.
"""

import json
from urllib.parse import quote

import frappe
from frappe import _
from frappe.utils import add_days, getdate

from sidra_realestate.api import executive_dashboard

NOTICE = "Sidra Payment Notice"
ALLOWED = {"Sidra Construction Job", "Sidra Reservation", NOTICE}
SNOOZE_KEY = "berjaya_attention_snoozed"
MAX_SNOOZE_DAYS = 90


def _doc(doctype, name, ptype="read"):
	if doctype not in ALLOWED:
		frappe.throw(_("This record cannot be acted on from Needs attention"))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission(ptype)
	return doc


def _today():
	return executive_dashboard.snapshot_time().date()  # the dashboard's Mogadishu date


def _key(doctype, name):
	return f"{doctype}::{name}"


def snoozed(user=None):
	"""{"<doctype>::<name>": "YYYY-MM-DD"} still in force for the user; expired ones dropped."""
	raw = frappe.defaults.get_user_default(SNOOZE_KEY, user=user or frappe.session.user)
	try:
		data = json.loads(raw) if raw else {}
	except (TypeError, ValueError):
		data = {}
	today = _today()
	return {k: v for k, v in data.items() if isinstance(v, str) and getdate(v) > today}


def open_assignees(doctype, names):
	"""{name: [user, ...]} of open native assignments on these records."""
	out = {}
	if names:
		for t in frappe.get_all(
			"ToDo",
			filters={"reference_type": doctype, "reference_name": ["in", list(names)], "status": "Open"},
			fields=["reference_name", "allocated_to"],
			order_by="creation asc",
		):
			if t.allocated_to and t.allocated_to not in out.setdefault(t.reference_name, []):
				out[t.reference_name].append(t.allocated_to)
	return out


def _staff(user):
	return frappe.db.exists("User", {"name": user, "enabled": 1, "user_type": "System User"}) and user not in (
		"Administrator",
		"Guest",
	)


@frappe.whitelist(methods=["GET"])
def assignable_users(doctype, name):
	"""Enabled staff who can already read the record, for the Assign picker."""
	doc = _doc(doctype, name, "write")
	users = frappe.get_all(
		"User",
		filters={"enabled": 1, "user_type": "System User", "name": ["not in", ["Administrator", "Guest"]]},
		fields=["name", "full_name"],
		order_by="full_name asc",
		limit_page_length=500,
	)
	return [
		{"user": u.name, "full_name": u.full_name or u.name}
		for u in users
		if frappe.has_permission(doctype, "read", doc, user=u.name)
	]


@frappe.whitelist(methods=["POST"])
def assign(doctype, name, user):
	from frappe.desk.form.assign_to import add

	doc = _doc(doctype, name, "write")
	if not _staff(user):
		frappe.throw(_("Choose an enabled staff user"))
	if not frappe.has_permission(doctype, "read", doc, user=user):
		frappe.throw(_("{0} cannot open this record; choose someone who can").format(user))
	add(
		{
			"doctype": doctype,
			"name": name,
			"assign_to": [user],
			"description": _("Needs attention on Berjaya Home: {0}").format(name),
			"notify": 1,
		}
	)
	return {"assigned_to": open_assignees(doctype, [name]).get(name, [])}


@frappe.whitelist(methods=["POST"])
def snooze(doctype, name, until):
	_doc(doctype, name, "read")
	today, day = _today(), getdate(until)
	if not today < day <= add_days(today, MAX_SNOOZE_DAYS):
		frappe.throw(_("Choose a date after today and within {0} days").format(MAX_SNOOZE_DAYS))
	data = snoozed()
	data[_key(doctype, name)] = str(day)
	frappe.defaults.set_user_default(SNOOZE_KEY, json.dumps(data, sort_keys=True))
	return {"snoozed_until": str(day)}


@frappe.whitelist(methods=["POST"])
def unsnooze(doctype, name):
	_doc(doctype, name, "read")
	data = snoozed()
	data.pop(_key(doctype, name), None)
	frappe.defaults.set_user_default(SNOOZE_KEY, json.dumps(data, sort_keys=True))
	return {"snoozed_until": None}


@frappe.whitelist(methods=["POST"])
def resolve(doctype, name):
	"""Close open assignment ToDos on the record: your own, or everyone's if you can edit it."""
	doc = _doc(doctype, name, "read")
	can_edit = bool(doc.has_permission("write"))
	filters = {"reference_type": doctype, "reference_name": name, "status": "Open"}
	if not can_edit:
		filters["allocated_to"] = frappe.session.user
	closed = 0
	for todo in frappe.get_all("ToDo", filters=filters, pluck="name"):
		t = frappe.get_doc("ToDo", todo)
		t.status = "Closed"
		t.save(ignore_permissions=True)  # checked above: own ToDo, or write access to the record
		closed += 1
	if not closed:
		frappe.throw(_("There is no open assignment on this record for you to close"))
	return {"closed": closed, "assigned_to": open_assignees(doctype, [name]).get(name, [])}


def payment_notice_items(company=None):
	"""UX-12 items for notices waiting more than one business day; Finance roles only.

	Same shape as the dashboard's decision items; the current user's snoozed notices are left out.
	Returns (items, snoozed_count)."""
	from sidra_realestate.api.payment_notices import notice_rows
	from sidra_realestate.services.payment_notices import is_finance, local_date

	if not is_finance():
		return [], 0
	rows = [row for row in notice_rows("queue", company) if row["needs_attention"]]
	hidden = snoozed()
	snoozed_count = sum(1 for row in rows if _key(NOTICE, row["name"]) in hidden)
	rows = [row for row in rows if _key(NOTICE, row["name"]) not in hidden]
	assignees = open_assignees(NOTICE, {row["name"] for row in rows})
	people = {u for row in rows for u in assignees.get(row["name"], []) + [row["reported_by"]] if u}
	names = dict(
		frappe.get_all("User", filters={"name": ["in", list(people)]}, fields=["name", "full_name"], as_list=True)
		if people
		else []
	)
	items = []
	for row in rows:
		days = row["waiting_business_days"]
		reference = " · ".join(filter(None, (row["unit_label"], row["agreement"], row["customer_name"])))
		assigned = assignees.get(row["name"], [])
		paid = " ".join(filter(None, (row["currency"], row["amount"])))
		items.append(
			{
				"id": row["name"],
				"reference": row["name"],
				"doctype": NOTICE,
				"title": "Confirm or return a reported payment",
				"stage_count": None,
				"priority": "attention",
				"priority_label": f"Waiting {days} business days",
				"impact": {
					"description": f"{reference}: {paid} by {row['mode_of_payment']}, "
					f"received {row['received_on']}."
				},
				"owner": row["reported_by"],
				"owner_role": "Reported by",
				"owner_name": names.get(row["reported_by"]) or row["reported_by"],
				"due_date": str(local_date(row["reported_on"])),
				"next_action": "Prepare the draft payment and submit it in ERPNext, or return the notice with a reason.",
				"drilldown": {"path": "/berjaya/payments/" + quote(row["name"], safe="")},
				"assigned_to": assigned,
				"assigned_names": [names.get(u) or u for u in assigned],
			}
		)
	items.sort(key=lambda item: (item["due_date"], item["reference"]))
	return items, snoozed_count


@frappe.whitelist(methods=["GET"])
def get_payment_notice_attention(company=None):
	"""Payment notices that need attention, for Home's Needs attention (Finance roles)."""
	from sidra_realestate.api.staff_dashboard import _staff_only
	from sidra_realestate.services.payment_notices import is_finance

	_staff_only()
	if not is_finance():
		return {"available": False, "reason": _("Only Finance confirms payment notices."), "items": []}
	items, snoozed_count = payment_notice_items(company)
	return {"available": True, "total": len(items), "snoozed": snoozed_count, "items": items}
