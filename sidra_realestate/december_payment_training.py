"""Manual December 2026 training loader for the Sidra Homes test site.

From the bench root after placing this module in sidra_realestate/:
    bench --site SITE execute sidra_realestate.december_payment_training.run
    bench --site SITE execute sidra_realestate.december_payment_training.run --kwargs '{"finance_user":"TRAINING FINANCE USER","apply":true}'

Pass agreements=["SSC-..."] to restrict the run. Apply requires the existing
sidra_allow_demo_data, sidra_finance_demo_site and
sidra_allow_finance_demo_vouchers site flags.

Optional Sales/Finance workflow example (use an explicitly fictional PDF):
    bench --site SITE execute sidra_realestate.december_payment_training.seed_notice --kwargs '{"sales_user":"SALES","finance_user":"FINANCE","agreement":"SSC-...","invoice":"ACC-SINV-...","term":"Training SSC-... installment 09","amount":10,"mode":"Cash","evidence_pdf":"/path/to/training.pdf"}'
Use a term from the loader output and existing enabled test users. Omit
finance_user to leave the notice in the Finance queue. For GM agreement confirmation, use seed_gm_cases (see its command below).

 Existing posted invoices
requiring correction are reported for Finance; use native ERPNext review.
No Payment Entry is submitted. See run() output for December terms.
"""

from datetime import date
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

import frappe
from frappe.utils.file_manager import save_file
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.utils import cint, getdate, nowdate

from sidra_realestate.api import payment_notices as payment_api
from sidra_realestate.services import agreement_invoices as links
from sidra_realestate.services import payment_notices as notices

COMPANY = "Sidra Homes"
CONTRACT = links.AGREEMENTS["sale"]
ORDER = "Sales Order"
INVOICE = links.INVOICE
FLAGS = (
	"sidra_allow_demo_data",
	"sidra_finance_demo_site",
	"sidra_allow_finance_demo_vouchers",
)
START = date(2026, 12, 1)
END = date(2027, 1, 1)


def money(value):
	return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def december(due_date):
	return bool(due_date and START <= getdate(due_date) < END)


def approved_schedule(contract):
	rows = [(getdate(row.due_date), money(row.amount)) for row in contract.schedule if row.due_date]
	if (
		not contract.terms_approved_by
		or not contract.terms_approved_on
		or len(rows) != len(contract.schedule)
		or any(amount <= 0 for _, amount in rows)
		or sum(amount for _, amount in rows) != money(contract.schedule_total)
		or sum(amount for _, amount in rows) != money(contract.amount_due)
	):
		frappe.throw("Agreement needs Finance review of its approved schedule and total.")
	return rows


def native_total(doc):
	return money(doc.rounded_total if not doc.disable_rounded_total else doc.grand_total)


def assert_invoice(invoice, order, schedule, submitted=False):
	rows = invoice.payment_schedule
	expected = list(schedule)
	actual = [(getdate(row.due_date), money(row.payment_amount)) for row in rows]
	named = [row.payment_term for row in rows]
	if (
		invoice.company != COMPANY
		or invoice.customer != order.customer
		or invoice.currency != "USD"
		or invoice.party_account_currency != "USD"
		or invoice.update_stock
		or invoice.is_return
		or invoice.is_pos
		or not invoice.items
		or any(item.sales_order != order.name for item in invoice.items)
		or native_total(invoice) != native_total(order)
		or not invoice.payment_terms_template
		or not all(named)
		or len(set(named)) != len(named)
		or not frappe.get_cached_value(
			"Payment Terms Template", invoice.payment_terms_template,
			"allocate_payment_based_on_payment_terms",
		)
		or actual != expected
		or (submitted and (
			money(invoice.outstanding_amount) != native_total(order)
			or any(money(row.outstanding) != money(row.payment_amount) for row in rows)
		))
	):
		frappe.throw("ERPNext invoice differs from the approved order, schedule, or outstanding terms.")


def template_for(contract, schedule):
	# One native term per row so a Payment Entry can address the exact installment.
	key = f"Training {contract.name}"
	if frappe.db.exists("Payment Terms Template", key):
		frappe.throw("A training template already exists. Review it before retrying.")
	template = frappe.new_doc("Payment Terms Template")
	template.template_name = key
	template.allocate_payment_based_on_payment_terms = 1
	total = sum(amount for _, amount in schedule)
	remaining = Decimal("100")
	for idx, (_, amount) in enumerate(schedule, 1):
		name = f"{key} installment {idx:02}"
		if frappe.db.exists("Payment Term", name):
			frappe.throw(f"Payment Term {name} already exists. Review it before retrying.")
		portion = (
			remaining if idx == len(schedule)
			else (amount * 100 / total).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
		)
		remaining -= portion
		if portion <= 0:
			frappe.throw("Installment portion is below supported precision.")
		term = frappe.get_doc({
			"doctype": "Payment Term", "payment_term_name": name,
			"invoice_portion": float(portion), "due_date_based_on": "Day(s) after invoice date",
		}).insert()
		template.append("terms", {
			"payment_term": term.name, "invoice_portion": float(portion),
			"due_date_based_on": "Day(s) after invoice date",
		})
	return template.insert()


def existing_invoices(contract, order_names):
	verified = frappe.get_all(
		links.MAPPING,
		filters={"company": COMPANY, "agreement_doctype": CONTRACT, "agreement": contract.name},
		pluck="sales_invoice",
	)
	ordered = frappe.get_all(
		"Sales Invoice Item",
		filters={"sales_order": ["in", order_names], "docstatus": ["<", 2]},
		pluck="parent", distinct=True,
	) if order_names else []
	exact = set(verified) | set(ordered)
	# Existing active invoices for the same customer without an exact agreement or
	# order reference may be duplicates. Leave them for Finance to identify.
	ambiguous = []
	for name in frappe.get_all(
		INVOICE, filters={"company": COMPANY, "customer": contract.customer, "docstatus": ["<", 2]},
		pluck="name",
	):
		if name in exact or frappe.db.exists(links.MAPPING, {"sales_invoice": name}):
			continue
		if not frappe.db.exists("Sales Invoice Item", {"parent": name, "sales_order": ["is", "set"]}):
			ambiguous.append(name)
	return exact, ambiguous


def process(name, apply):
	if apply:
		frappe.get_doc(CONTRACT, name, for_update=True)
	contract = links.eligible_agreement(COMPANY, "sale", name)
	if not any(december(row.due_date) for row in contract.schedule):
		return {"status": "outside_month"}

	payable = notices.payable_terms(contract)
	open_december = [row for row in payable["terms"] if december(row["due_date"])]
	if open_december:
		return {"status": "ready", "terms": open_december}

	order_names = frappe.get_all(
		ORDER, filters={"company": COMPANY, "sidra_sale_contract": name, "docstatus": 1},
		pluck="name",
	)
	if len(order_names) == 1 and apply:
		frappe.get_doc(ORDER, order_names[0], for_update=True)
	exact, ambiguous = existing_invoices(contract, order_names)
	if exact or ambiguous:
		return {
			"status": "finance_review", "invoices": sorted(exact),
			"possible_duplicates": sorted(ambiguous),
			"reason": payable["reason"] or "Existing invoice has no open December term.",
		}
	if len(order_names) != 1:
		return {"status": "finance_review", "reason": "Expected one submitted order for this agreement."}

	schedule = approved_schedule(contract)
	order = frappe.get_doc(ORDER, order_names[0])
	order.check_permission("read")
	if (
		order.customer != contract.customer or order.currency != "USD"
		or native_total(order) != sum(amount for _, amount in schedule)
		or money(order.advance_paid) or money(order.per_billed)
	):
		return {"status": "finance_review", "reason": "Order identity, total, advance or billing differs."}
	if not apply:
		return {
			"status": "proposed", "sales_order": order.name,
			"december": [{"due_date": str(day), "amount": str(amount)}
				for day, amount in schedule if december(day)],
		}

	invoice = make_sales_invoice(order.name)
	invoice.posting_date = nowdate()
	invoice.due_date = max(getdate(invoice.posting_date), max(day for day, _ in schedule))
	template = template_for(contract, schedule)
	invoice.payment_terms_template = template.name
	invoice.set("payment_schedule", [])
	for (due_date, amount), term in zip(schedule, template.terms, strict=True):
		invoice.append("payment_schedule", {
			"payment_term": term.payment_term, "due_date": due_date,
			"payment_amount": float(amount),
		})
	invoice.insert()
	assert_invoice(invoice.reload(), order, schedule)
	invoice.submit()
	assert_invoice(invoice.reload(), order, schedule, submitted=True)
	links.verify_invoice(COMPANY, "sale", name, invoice.name)
	terms = [
		row for row in notices.payable_terms(contract)["terms"]
		if row["sales_invoice"] == invoice.name and december(row["due_date"])
	]
	if [(getdate(row["due_date"]), money(row["outstanding"])) for row in terms] != [
		row for row in sorted(schedule) if december(row[0])
	]:
		frappe.throw("Take payment did not expose the full approved December balance.")
	return {"status": "created", "invoice": invoice.name, "terms": terms}


def run(finance_user=None, apply=False, agreements=None):
	"""Inventory by default. Apply only on a flagged test site under an existing Finance user."""
	if frappe.session.user != "Administrator":
		frappe.throw("Run from a fresh Administrator bench command.")
	if not isinstance(apply, bool) or (agreements is not None and (
		not isinstance(agreements, list) or not agreements
		or not all(isinstance(name, str) and name for name in agreements)
	)):
		frappe.throw("Use a JSON boolean for apply and a nonempty JSON array for agreements.")
	if apply and not all(cint(frappe.conf.get(flag)) == 1 for flag in FLAGS):
		frappe.throw("Apply requires the three existing test-site finance demo flags.")
	if apply and not finance_user:
		frappe.throw("Provide an existing enabled Accounts Manager as finance_user.")
	if finance_user:
		if (
			finance_user in ("Administrator", "Guest")
			or not frappe.db.get_value("User", finance_user, "enabled")
			or "Accounts Manager" not in frappe.get_roles(finance_user)
		):
			frappe.throw("finance_user must be an existing enabled Accounts Manager.")
		frappe.set_user(finance_user)
	try:
		names = agreements or frappe.get_list(
			CONTRACT, filters={"company": COMPANY, "docstatus": 1}, pluck="name",
			order_by="name asc", limit_page_length=0,
		)
		results = []
		for name in dict.fromkeys(names):
			if apply:
				frappe.db.savepoint("training_agreement")
			try:
				result = process(name, apply)
			except frappe.ValidationError as exc:
				if apply:
					frappe.db.rollback(save_point="training_agreement")
				result = {"status": "finance_review", "reason": str(exc)}
			results.append({"agreement": name, **result})
		return {
			"site": frappe.local.site, "apply": apply,
			"counts": {status: sum(row["status"] == status for row in results)
				for status in sorted({row["status"] for row in results})},
			"agreements": results,
		}
	except Exception:
		if apply:
			frappe.db.rollback()
		raise
	finally:
		frappe.set_user("Administrator")


def seed_notice(sales_user, agreement, invoice, term, amount, mode, evidence_pdf, finance_user=None):
	"""Send one clearly fictional notice. Optionally prepare its native Finance draft."""
	if frappe.session.user != "Administrator" or not all(
		cint(frappe.conf.get(flag)) == 1 for flag in FLAGS
	):
		frappe.throw("Run from an Administrator bench command on the flagged test site.")
	if (
		sales_user in ("Administrator", "Guest")
		or not frappe.db.get_value("User", sales_user, "enabled")
		or not notices.is_sales(sales_user)
		or notices.is_finance(sales_user)
	):
		frappe.throw("Supply a dedicated enabled Sales user.")
	if finance_user and (
		finance_user in ("Administrator", "Guest", sales_user)
		or not frappe.db.get_value("User", finance_user, "enabled")
		or not notices.is_finance(finance_user)
	):
		frappe.throw("Supply a separate enabled Finance user.")
	pdf = Path(evidence_pdf)
	if pdf.suffix.lower() != ".pdf" or not pdf.is_file() or pdf.stat().st_size > 5_000_000:
		frappe.throw("Provide a local fictional training evidence PDF under 5 MB.")
	content = pdf.read_bytes()
	if not content.startswith(b"%PDF-"):
		frappe.throw("Evidence must be a PDF.")

	try:
		contract = frappe.get_doc(CONTRACT, agreement, for_update=True)
		if contract.company != COMPANY:
			frappe.throw("Only Sidra Homes is in scope.")
		frappe.set_user(sales_user)
		matches = payment_api.find_agreements(agreement)["rows"]
		if not any(row["agreement"] == agreement and row["agreement_doctype"] == CONTRACT
			for row in matches):
			frappe.throw("The Sales user cannot find this agreement in Take payment.")
		payable = payment_api.get_payable_terms(CONTRACT, agreement)
		row = notices.find_term(payable, invoice, term)
		if not row or not december(row["due_date"]):
			frappe.throw("Choose an outstanding December term visible to this Sales user.")
		ref = f"FICTIONAL DEC 2026 TRAINING {agreement}"
		if frappe.db.exists(notices.NOTICE, {"agreement": agreement, "payer_reference": ref}):
			frappe.throw("A training notice for this agreement already exists.")
		report = payment_api.report_payment(
			CONTRACT, agreement, invoice, term, amount, mode, ref, str(notices.today_local()),
		)
		name = report["name"]
		save_file(
			"fictional-training-evidence.pdf", content, notices.NOTICE, name,
			is_private=1, df="evidence",
		)
		result = payment_api.submit_report(name)
		if finance_user:
			frappe.set_user(finance_user)
			queued = payment_api.get_notices(scope="queue", company=COMPANY)["rows"]
			if not any(row["name"] == name for row in queued):
				frappe.throw("The Finance user cannot see the submitted notice in the queue.")
			result["draft"] = payment_api.prepare_draft_payment(name)
		return result
	except Exception:
		frappe.db.rollback()
		raise
	finally:
		frappe.set_user("Administrator")


def seed_gm_cases(sales_user, gm_user, cases, apply=False):
	"""Stage fictional External sale drafts for the GM to confirm in Berjaya.

	From the bench root, pass one or more cases as JSON kwargs:
	    bench --site SITE execute sidra_realestate.december_payment_training.seed_gm_cases --kwargs '{"sales_user":"SALES","gm_user":"GM","cases":[{"source":"SSC-...","unit":"TRAINING-UNIT","signed_pdf":"/path/to/case.pdf"}]}'

	Review the preview, then repeat with "apply":true. Each case uses an approved
	fictional contract as its schedule source, a different available fictional
	unit, and its own private signed scenario PDF marked fictional. The PDF
	must describe the selected training unit and terms. The command saves drafts
	only. The GM reviews and confirms them using the normal action.
	"""
	if frappe.session.user != "Administrator" or not all(
		cint(frappe.conf.get(flag)) == 1 for flag in FLAGS
	):
		frappe.throw("Run from an Administrator bench command on the flagged test site.")
	if (
		not isinstance(apply, bool) or not isinstance(cases, list) or not cases
		or not all(
			isinstance(case, dict)
			and all(isinstance(case.get(key), str) and case[key].strip()
				for key in ("source", "unit", "signed_pdf"))
			for case in cases
		)
		or len({case["unit"] for case in cases}) != len(cases)
	):
		frappe.throw("Provide distinct training units and a source contract and PDF per case.")
	if (
		sales_user in ("Administrator", "Guest") or gm_user in ("Administrator", "Guest", sales_user)
		or not frappe.db.get_value("User", sales_user, "enabled")
		or not frappe.db.get_value("User", gm_user, "enabled")
		or not notices.is_sales(sales_user) or notices.is_general_manager(sales_user)
		or not notices.is_general_manager(gm_user)
	):
		frappe.throw("Supply separate enabled Sales and General Manager users.")
	try:
		frappe.set_user(sales_user)
		results = []
		for case in sorted(cases, key=lambda row: row["unit"]):
			unit = frappe.get_doc("Sidra Unit", case["unit"], for_update=apply)
			unit.check_permission("read")
			source = links.eligible_agreement(COMPANY, "sale", case["source"])
			if (
				source.contract_type != "Installment"
				or source.down_payment_mode not in (None, "", "None")
				or money(source.down_payment)
				or not any(december(row.due_date) for row in source.schedule)
			):
				frappe.throw("Choose an approved December installment source without a down payment.")
			schedule = approved_schedule(source)
			price = sum(amount for _, amount in schedule)
			if price != money(source.agreed_price):
				frappe.throw("The source schedule does not match the agreed price.")
			ref = f"FICTIONAL GM TRAINING {unit.name}".upper()
			existing = frappe.db.get_value(CONTRACT, {"company": COMPANY, "external_reference": ref}, "name")
			if existing:
				frappe.get_doc(CONTRACT, existing).check_permission("read")
				results.append({"unit": unit.name, "agreement": existing, "status": "existing"})
				continue
			if unit.company != COMPANY or unit.status != "Available":
				frappe.throw(f"Training unit {unit.name} must be Available under Sidra Homes.")
			unit_rows = frappe.get_meta(CONTRACT).get_field("units").options
			if frappe.db.exists(unit_rows, {"parenttype": CONTRACT, "unit": unit.name, "docstatus": 0}):
				frappe.throw(f"Training unit {unit.name} already has a draft contract.")
			pdf = Path(case["signed_pdf"])
			if pdf.suffix.lower() != ".pdf" or not pdf.is_file() or pdf.stat().st_size > 5_000_000:
				frappe.throw("Provide a private fictional signed scenario PDF under 5 MB per case.")
			content = pdf.read_bytes()
			if not content.startswith(b"%PDF-"):
				frappe.throw("Signed scenario evidence must be a PDF.")
			if not apply:
				results.append({"unit": unit.name, "reference": ref, "status": "proposed"})
				continue

			draft = frappe.get_doc({
				"doctype": CONTRACT, "company": COMPANY, "customer": source.customer,
				"contract_type": "Installment", "source": "External (registered)",
				"external_reference": ref, "signed_on": nowdate(),
				"agreed_price": float(price), "down_payment_mode": "None",
			})
			draft.append("units", {"unit": unit.name, "allocated_price": float(price)})
			for idx, (due_date, amount) in enumerate(schedule, 1):
				draft.append("schedule", {
					"seq": idx, "row_type": "Installment", "due_date": due_date, "amount": float(amount),
				})
			draft.insert()
			attachment = save_file(
				f"{draft.name}-fictional-gm-approval.pdf", content, CONTRACT, draft.name,
				is_private=1, df="signed_copy",
			)
			draft.signed_copy = attachment.file_url
			draft.save()
			frappe.set_user(gm_user)
			try:
				draft.reload()
				draft.check_permission("read")
				draft.check_permission("submit")
				draft.check_external_confirmation()
			finally:
				frappe.set_user(sales_user)
			results.append({"unit": unit.name, "agreement": draft.name, "status": "awaiting_gm"})
		return {"site": frappe.local.site, "apply": apply, "cases": results}
	except Exception:
		if apply:
			frappe.db.rollback()
		raise
	finally:
		frappe.set_user("Administrator")
