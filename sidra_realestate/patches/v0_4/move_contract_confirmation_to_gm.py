"""Decision G48 (29 Nov 2026): the Sidra General Manager confirms sale contracts (D7 as amended).

The DocType JSON already moves `submit` on Sidra Sale Contract from the Sidra Sales Manager to
the Sidra General Manager, and the GM gains `write` because Frappe checks write when a document
is submitted. That reaches a site through the normal DocType sync on migrate.

A site where someone customised this DocType's permissions in Role Permission Manager keeps
Custom DocPerm rows instead, and Frappe then ignores the JSON rules. This patch applies the same
move to those rows only: the Sales Manager loses `submit`; the General Manager gets read, write
and submit. Nothing else is changed. Idempotent; does nothing where there are no custom rules.
"""

import frappe

DOCTYPE = "Sidra Sale Contract"
SALES_MANAGER = "Sidra Sales Manager"
GENERAL_MANAGER = "Sidra General Manager"
GM_RIGHTS = ("read", "write", "submit")


def execute():
	if not frappe.db.exists("DocType", DOCTYPE):
		return
	if not frappe.db.exists("Custom DocPerm", {"parent": DOCTYPE}):
		return  # the DocType's own permissions apply; the JSON sync already moved them

	from frappe.permissions import add_permission, update_permission_property

	for name in frappe.get_all(
		"Custom DocPerm", filters={"parent": DOCTYPE, "role": SALES_MANAGER, "submit": 1}, pluck="name"
	):
		frappe.db.set_value("Custom DocPerm", name, "submit", 0)

	if frappe.db.exists("Role", GENERAL_MANAGER):
		where = {"parent": DOCTYPE, "role": GENERAL_MANAGER, "permlevel": 0, "if_owner": 0}
		if not frappe.db.exists("Custom DocPerm", where):
			add_permission(DOCTYPE, GENERAL_MANAGER, 0, "read")
		for right in GM_RIGHTS:
			if not frappe.db.get_value("Custom DocPerm", where, right):
				update_permission_property(DOCTYPE, GENERAL_MANAGER, 0, right, 1, validate=False)

	frappe.clear_cache(doctype=DOCTYPE)
