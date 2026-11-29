# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Act on "Needs attention" items from Berjaya Home (UX-12; Mohamoud, 29 Nov 2026).

- Assign: ERPNext's own assignment (a ToDo and a notification) to an enabled staff user who can
  already read the record. Nothing is shared to make that possible.
- Snooze: hides the item from the current user's Home until a date, then it comes back if it is
  still late. Kept as that user's own setting, not as a ToDo, so it never shows as an assignment.
- Resolve: closes the open assignment ToDos on the record. It changes no business record: a late
  stage leaves Needs attention only when its dates or progress are updated on the job.
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, getdate

from sidra_realestate.api import executive_dashboard

ALLOWED = {"Sidra Construction Job", "Sidra Reservation"}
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
