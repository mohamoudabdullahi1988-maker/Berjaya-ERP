# Copyright (c) 2026, Mohamoud Abdullahi Sheikh
"""Sidra Payment Notice: what a customer says they paid, reported by Sales (decision G50).

- Sales (Sidra Sales User, own notices; Sidra Sales Manager) reports it against a confirmed
  contract or approved job, one term of a Finance-verified invoice (G43), with private evidence.
  It stays editable by Sales while Reported or Returned; once Confirmed it never changes.
- Status, history and the Finance fields are set by the server only: `submit_report` (Sales sends
  it), `prepare_draft_payment` / `return_notice` (Finance) and the Payment Entry hooks (a matching
  submission confirms it; a General Manager's cancellation sends it back to Reported).
- It is a working record, not money: balances come only from ERPNext.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime

from sidra_realestate.services import payment_notice_rules as rules
from sidra_realestate.services import payment_notices as service

# Set by the server, never by a form.
SERVER_FIELDS = (
	"status",
	"reported_by",
	"reported_on",
	"payment_entry",
	"confirmed_by",
	"confirmed_on",
	"return_reason",
)
# What Sales reports; a draft Payment Entry is made from these.
REPORT_FIELDS = (
	"sales_invoice",
	"payment_term",
	"amount",
	"mode_of_payment",
	"payer_reference",
	"received_on",
	"evidence",
)


def _history(doc):
	return [
		(row.name, row.event, row.user, str(row.at), row.payment_entry, row.note)
		for row in doc.get("events") or []
	]


class SidraPaymentNotice(Document):
	def validate(self):
		if self.flags.payment_notice_system:
			# A Finance or Payment Entry transition made by services/payment_notices.py.
			return
		service.require_sales()
		before = None if self.is_new() else self.get_doc_before_save()
		if before is not None and before.status == "Confirmed":
			frappe.throw(_("A confirmed payment notice cannot be changed"))
		if before is None:
			for field in SERVER_FIELDS:
				self.set(field, None)
			self.status = "Reported"
			self.reported_by = frappe.session.user
			self.set("events", [])
		elif not self.flags.reporting:
			for field in SERVER_FIELDS:
				self.set(field, before.get(field))
			if _history(self) != _history(before):
				frappe.throw(_("The history of a payment notice cannot be changed"))
		if before is not None and any(self.get(f) != before.get(f) for f in REPORT_FIELDS):
			draft = service.open_draft(self.name)
			if draft:
				frappe.throw(
					_(
						"Finance has prepared draft Payment Entry {0} from this notice. Ask Finance to delete it and return the notice before changing it."
					).format(draft)
				)
		if self.reported_on and not self.evidence:
			frappe.throw(_("Attach the evidence of the payment"))
		self.check_report()

	def check_report(self):
		"""Agreement, invoice term and amount, checked under the reporter's own permissions."""
		agreement = service.agreement(self.agreement_doctype, self.agreement)
		self.company = agreement.company
		self.customer = agreement.customer
		self.unit_label = service.unit_label(agreement)
		terms = service.payable_terms(agreement)
		if not terms["available"]:
			frappe.throw(terms["reason"])
		term = service.find_term(terms, self.sales_invoice, self.payment_term)
		if not term:
			frappe.throw(_("Choose an open term of a Finance-verified invoice of this agreement"))
		self.payment_term = term["payment_term"]
		self.currency = terms["currency"]
		self.payer_reference = (self.payer_reference or "").strip() or None
		problems = rules.report_problems(
			self.amount,
			term["outstanding"],
			getdate(self.received_on) if self.received_on else None,
			service.today_local(),
			self.mode_of_payment,
		)
		if problems:
			frappe.throw(" ".join(problems))

	def add_event(self, event, payment_entry=None, note=None):
		self.append(
			"events",
			{
				"event": event,
				"user": frappe.session.user,
				"at": now_datetime(),
				"payment_entry": payment_entry,
				"note": note,
			},
		)

	def on_trash(self):
		frappe.throw(
			_("A payment notice is kept as the record and cannot be deleted"), frappe.PermissionError
		)
