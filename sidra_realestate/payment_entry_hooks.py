# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Payment Entry events for payment notices (decision G50; docs/PAYMENT-NOTICE_v0.1.md).

Berjaya never submits or cancels a Payment Entry. These hooks only react when Finance submits, or
the General Manager cancels, an entry linked to a notice in ERPNext:
- validate: one notice has at most one Payment Entry that is not cancelled;
- before_submit: the entry must match the notice (Company, customer, amount, method, currency and
  a single allocation of the whole amount to the notice's invoice and term), else it is refused;
- on_submit: the notice becomes Confirmed;
- before_cancel: only the General Manager may cancel a linked entry (P4, G48);
- on_cancel: the notice goes back to Reported and keeps the cancelled entry in its history.
The notice is changed under the acting user's own permissions.
"""

import frappe
from frappe import _

from sidra_realestate.services import payment_notice_rules as rules
from sidra_realestate.services import payment_notices as service


def _notice(entry):
	name = entry.get(service.FIELD)
	return frappe.get_doc(service.NOTICE, name) if name else None


def validate(doc, method=None):
	name = doc.get(service.FIELD)
	if not name:
		return
	if not frappe.db.exists(service.NOTICE, name):
		frappe.throw(_("Payment notice {0} does not exist").format(name))
	others = [
		other
		for other in frappe.get_all(
			"Payment Entry", filters={service.FIELD: name, "docstatus": ["<", 2]}, pluck="name"
		)
		if other != doc.name
	]
	if others:
		frappe.throw(
			_("Payment notice {0} already has Payment Entry {1}; a notice has only one.").format(
				name, others[0]
			)
		)


def before_submit(doc, method=None):
	notice = _notice(doc)
	if notice is None:
		return
	if not notice.has_permission("write"):
		frappe.throw(
			_("You cannot confirm payment notice {0}: your role cannot open it or its agreement").format(
				notice.name
			),
			frappe.PermissionError,
		)
	if notice.status != "Reported" or not notice.reported_on:
		frappe.throw(
			_("Payment notice {0} is not waiting for Finance (status {1}); it cannot be confirmed").format(
				notice.name, _(notice.status)
			)
		)
	entry, references = service.entry_as_match(doc)
	problems = rules.entry_problems(
		service.notice_as_match(notice), entry, references, doc.precision("paid_amount") or 2
	)
	if problems:
		frappe.throw(
			_("This Payment Entry does not match payment notice {0}: {1}.").format(
				notice.name, "; ".join(problems)
			),
			title=_("Does not match the payment notice"),
		)


def on_submit(doc, method=None):
	notice = _notice(doc)
	if notice is not None:
		service.confirm(notice, doc)


def before_cancel(doc, method=None):
	if doc.get(service.FIELD) and not service.is_general_manager():
		frappe.throw(
			_("Only the General Manager can cancel a Payment Entry linked to a payment notice (G48)"),
			frappe.PermissionError,
		)


def on_cancel(doc, method=None):
	notice = _notice(doc)
	if notice is not None:
		service.entry_cancelled(notice, doc)
