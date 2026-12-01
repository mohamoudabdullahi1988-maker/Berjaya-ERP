"""Browser checks of the Berjaya screens against synthetic server answers.

Run from the repository root with the Vite dev server on 127.0.0.1:8080:
    (cd frontend && yarn dev --port 8080 --host 127.0.0.1) &
    python3 frontend/tests/browser.py

Every response below is synthetic and lives only in this test: the app itself has no demo or
in-memory data. Screenshots are written to frontend/.verify/ (not committed).
"""

import json
import re
import shutil
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8080/berjaya"
OUT = Path(__file__).resolve().parent.parent / ".verify"
COMPANY = "Synthetic Homes"
BOOT = {
	"product_name": "Berjaya",
	"can_open_projects": True,
	"user": {"name": "synthetic@example.test", "full_name": "Synthetic Reviewer"},
	"company": COMPANY,
	"nav": [
		{"key": key, "label": key.title()}
		for key in (
			"dashboard",
			"properties",
			"customers",
			"sales",
			"contracts",
			"collections",
			"construction",
			"finance",
		)
	],
	"lists": {
		key: {
			"read": True,
			"create": key in ("contracts", "jobs", "sale_quotations"),
			**({"reserve": True} if key == "reservations" else {}),
		}
		for key in (
			"units",
			"price_history",
			"customers",
			"kyc",
			"reservations",
			"sale_quotations",
			"contracts",
			"title_transfers",
			"jobs",
			"construction_quotations",
			"boq_revisions",
			"variations",
			"inspections",
		)
	},
	"properties": {"readable_fields": []},
	"currencies": {COMPANY: "USD"},
}

CONTRACTS = {
	"SYN-2026-00055": {
		"name": "SYN-2026-00055",
		"customer": "Synthetic Buyer One",
		"docstatus": 1,
		"currency": "USD",
		"company": COMPANY,
		"source": "External (registered)",
		"contract_type": "Installment",
		"external_reference": "SYN-EXT-0036",
		"signed_on": "2026-01-15",
		"signed_copy": "/private/files/synthetic-agreement.pdf",
		"agreed_price": 10000,
		"down_payment": 800,
		"amount_due": 9200,
		"schedule_total": 9200,
		"units": [{"name": "u1", "unit": "SYN-A-014", "scheme": "Synthetic Gardens"}],
		"schedule": [
			{
				"name": f"s{i}",
				"seq": i,
				"row_type": "Installment",
				"due_date": f"2026-{i:02d}-10",
				"amount": 2300,
			}
			for i in range(2, 6)
		],
	},
	"SYN-2026-00061": {
		"name": "SYN-2026-00061",
		"customer": "Synthetic Buyer Two",
		"docstatus": 0,
		"currency": "USD",
		"company": COMPANY,
		"source": "External (registered)",
		"contract_type": "Installment",
		"external_reference": "SYN-EXT-0041",
		"signed_on": "2026-03-02",
		"signed_copy": "/private/files/synthetic-agreement-2.pdf",
		"agreed_price": 10000,
		"down_payment": 0,
		"amount_due": 10000,
		"schedule_total": 9000,
		"units": [{"name": "u2", "unit": "SYN-B-003", "scheme": "Synthetic Heights"}],
		"schedule": [
			{"name": "t1", "seq": 1, "row_type": "Installment", "due_date": "2026-04-10", "amount": 9000}
		],
	},
	"SYN-2026-00070": {
		"name": "SYN-2026-00070",
		"customer": "Synthetic Buyer Three",
		"docstatus": 1,
		"currency": "USD",
		"company": COMPANY,
		"source": "Generated from profile",
		"contract_type": "Installment",
		"external_reference": None,
		"signed_on": "2026-05-20",
		"signed_copy": None,
		"agreed_price": 24000,
		"down_payment": 4000,
		"amount_due": 20000,
		"schedule_total": 20000,
		"units": [{"name": "u3", "unit": "SYN-C-021", "scheme": "Synthetic Gardens"}],
		"schedule": [],
	},
}
LABELS = [
	("buyer_verified", "Buyer details verified"),
	("property_allocation", "Property allocation checked"),
	("agreement_attached", "External agreement attached"),
	("schedule_validated", "Installment schedule validated"),
	("terms_approval", "Terms approval (General Manager)"),
	("registration_finalized", "Registration finalized"),
]
BLOCK_REASON = (
	"The schedule total $ 9,000.00 differs from the amount due $ 10,000.00 by $ 1,000.00; the limit is $ 5.00"
)


def stage(key, label, state, **extra):
	base = {
		"key": key,
		"label": label,
		"state": state,
		"detail": None,
		"responsible": None,
		"timestamp": None,
		"record": None,
		"blocker": None,
		"next_action": None,
		"allowed_actions": [],
		"figures": None,
		"skipped": False,
		"unavailable": False,
	}
	return {**base, **extra}


def timeline(name):
	doc = CONTRACTS[name]
	transaction = {
		"doctype": "Sidra Sale Contract",
		"name": name,
		"status": "Confirmed" if doc["docstatus"] else "Draft",
	}
	if doc["source"] == "Generated from profile":
		return {
			"record": {"doctype": "Sidra Sale Contract", "name": name},
			"supported": True,
			"stages": [
				stage("saved", "Record created", "completed"),
				stage("submission", "Submitted", "completed"),
			],
			"actions": [],
		}
	if name == "SYN-2026-00055":
		stages = [
			stage(k, label, "completed", responsible="Synthetic Manager", timestamp="2026-01-15 10:30:00")
			for k, label in LABELS
		]
	else:
		states = ["completed", "completed", "completed", "blocked", "pending", "pending"]
		stages = [stage(k, label, s) for (k, label), s in zip(LABELS, states, strict=True)]
		stages[0].update(
			skipped=True, detail="Not required for registered contracts. No buyer KYC is on record."
		)
		stages[3]["blocker"] = {"reason": BLOCK_REASON, "action_key": "edit_schedule"}
		stages[4]["detail"] = stages[5]["detail"] = "After: Installment schedule validated"
	return {"transaction": transaction, "supported": True, "reason": None, "stages": stages}


JOB = {
	"name": "SCJ-2026-00007",
	"customer": "Synthetic Client",
	"company": COMPANY,
	"currency": "USD",
	"service_type": "Full Construction",
	"status": "In Progress",
	"site_location": "Synthetic Road, Block 4",
	"plot_number": "SYN-88",
	"project": "SYN-PROJ-001",
	"engineer": "engineer@example.test",
	"contract_quotation": "SCQ-2026-00003",
	"contract_value": 180000,
	"approved_variations": 6500,
	"current_contract_value": 186500,
	"boq_total": 186500,
	"boq_revision_no": 2,
	"boq": [{"name": "b1"}, {"name": "b2"}],
	"contract_start_date": "2026-02-01",
	"contract_end_date": "2026-12-20",
	"retention_pct": 5,
	"contract_approved_by": "manager@example.test",
	"contract_approved_on": "2026-01-28 14:05:00",
	"stages": [
		{
			"name": "g1",
			"stage_name": "Foundation",
			"status": "Completed",
			"planned_start": "2026-02-01",
			"planned_end": "2026-03-15",
			"actual_end": "2026-03-18",
			"completion_pct": 100,
			"certified": 1,
			"certified_by": "inspector@example.test",
			"certified_on": "2026-03-20 09:00:00",
		},
		{
			"name": "g2",
			"stage_name": "Structure",
			"status": "In Progress",
			"planned_start": "2026-03-16",
			"planned_end": "2026-08-30",
			"actual_end": None,
			"completion_pct": 62.5,
			"certified": 0,
		},
		{
			"name": "g3",
			"stage_name": "Finishes",
			"status": "Planned",
			"planned_start": "2026-09-01",
			"planned_end": "2026-12-20",
			"actual_end": None,
			"completion_pct": 0,
			"certified": 0,
		},
	],
}
CALENDAR = {
	"available": True,
	"month": "2026-11",
	"today": "2026-11-14",
	"currency": "USD",
	"company_id": COMPANY,
	"notice": "Agreed schedule before payment reconciliation. Past due dates are not verified unpaid balances.",
	"summary": {
		"month": {"amount": "6900.00", "count": 3},
		"past_due": {"amount": "2300.00", "count": 1},
		"today": {"amount": "2300.00", "count": 1},
		"upcoming": {"amount": "2300.00", "count": 1},
	},
	"days": [],
	"events": [
		{
			"id": f"e{i}",
			"contract_id": "SYN-2026-00055",
			"external_reference": "SYN-EXT-0036",
			"customer_display": "Synthetic Buyer One",
			"due_date": day,
			"amount": "2300.00",
			"row_type": "Installment",
			"currency": "USD",
			"date_state": state,
		}
		for i, (day, state) in enumerate(
			[("2026-11-05", "past_due"), ("2026-11-14", "today"), ("2026-11-25", "upcoming")]
		)
	],
}
DASHBOARD = {
	"as_of": "2026-11-14T09:15:00+03:00",
	"currency": "USD",
	"scope": {"role_label": "General Manager"},
	"summary": {
		"new_leads": 7,
		"units_available": 41,
		"active_reservations": 3,
		"confirmed_contracts": 2,
		"agreed_contract_value": "34000.00",
	},
	"property": {
		"total": 60,
		"counts": [
			{"status": "Available", "count": 41},
			{"status": "Reserved", "count": 3},
			{"status": "Under Contract", "count": 16},
		],
	},
	"schedule": {
		"available": True,
		"buckets": [
			{"label": "Due today", "amount": "2300.00"},
			{"label": "Next 30 days", "amount": "4600.00"},
			{"label": "31-60 days", "amount": None},
		],
		"upcoming": [],
	},
	"contracts": [
		{
			"id": "SYN-2026-00055",
			"reference": "SYN-EXT-0036",
			"customer_display": "Synthetic Buyer One",
			"unit_label": "SYN-A-014",
			"status": "Confirmed",
			"value": "10000.00",
			"currency": "USD",
			"signed_on": "2026-01-15",
		}
	],
	"jobs": {
		"available": True,
		"total": 1,
		"open": 1,
		"active": 1,
		"overdue_milestones": 0,
		"completed": 0,
		"items": [
			{
				"id": "SCJ-2026-00007",
				"label": "Synthetic Client",
				"status": "In Progress",
				"next_milestone": "Structure",
				"due_date": "2026-08-30",
			}
		],
	},
	"sales": {"available": False, "reason": "Your role cannot read lead activity."},
	"executive": {
		"available": True,
		"period_label": "Signed sales 2026-11-01–2026-11-14.",
		"metrics": {
			"sales_value": {"available": True, "value": "34000.00", "detail": "Not revenue."},
			"available_units": {"available": True, "value": 41},
			"due_next_30_days": {"available": True, "value": "4600.00"},
			"overdue_milestones": {"available": True, "value": 0},
			"cash_collected": {"available": False, "reason": "Payments are not recorded in ERPNext yet."},
			"overdue_balance": {"available": False, "reason": "Payments are not recorded in ERPNext yet."},
		},
		"trends": {
			"available": True,
			"period_label": "Last six months.",
			"months": [
				{"label": "Oct 2026", "sales_value": "12000.00", "received": None},
				{"label": "Nov 2026*", "sales_value": "34000.00", "received": None},
			],
		},
	},
	"payments": {
		"available": True,
		"notice": "From invoices and payments recorded in ERPNext; not contract collections.",
		"received": "48250.00",
		"overdue": "7300.00",
		"collection_rate": 86.4,
		"overdue_invoices": 2,
		"aging": [
			{"label": "1–30 days", "amount": "4300.00"},
			{"label": "31–60 days", "amount": "3000.00"},
			{"label": "61–90 days", "amount": "0.00"},
			{"label": "90+ days", "amount": "0.00"},
		],
		"cash_drilldown": {"path": "/app/payment-entry?company=Synthetic"},
		"overdue_drilldown": {"path": "/app/query-report/Accounts%20Receivable?company=Synthetic"},
	},
}
INVOICES = [
	{
		"name": "SYN-SINV-0012",
		"customer": "Synthetic Client",
		"posting_date": "2026-11-02",
		"due_date": "2026-11-30",
		"grand_total": 12500,
		"outstanding_amount": 0,
		"currency": "USD",
		"status": "Paid",
	},
	{
		"name": "SYN-SINV-0009",
		"customer": "Synthetic Client Two",
		"posting_date": "2026-10-01",
		"due_date": "2026-10-20",
		"grand_total": 4300,
		"outstanding_amount": 4300,
		"currency": "USD",
		"status": "Overdue",
	},
]
RECEIPTS = [
	{
		"name": "SYN-PAY-0031",
		"party": "Synthetic Client",
		"posting_date": "2026-11-03",
		"paid_amount": 12500,
		"paid_from_account_currency": "USD",
		"mode_of_payment": "Bank Transfer",
		"reference_no": "SYN-REF-77",
	},
]
BUYER = "Synthetic Buyer One"
QUOTATION_FORM_LAYOUT = [
	{
		"title": "Quotation",
		"fields": [
			{"fieldname": "customer", "label": "Customer", "fieldtype": "Link", "options": "Customer", "editable": True, "reqd": True},
			{"fieldname": "company", "label": "Company", "fieldtype": "Link", "options": "Company", "editable": True},
			{"fieldname": "quotation_date", "label": "Date", "fieldtype": "Date", "editable": True},
		],
	}
]
RECORDS = {
	"Sidra Construction Job": [JOB],
	"Sales Invoice": INVOICES,
	"Payment Entry": RECEIPTS,
	"Customer": [
		{
			"name": BUYER,
			"customer_name": BUYER,
			"customer_type": "Individual",
			"customer_group": "Individual",
			"territory": "Synthetic Territory",
			"mobile_no": "+000 0000 001",
			"email_id": "buyer@example.test",
			"tax_id": None,
			"disabled": 0,
		},
		{
			"name": "Synthetic Client",
			"customer_name": "Synthetic Client",
			"customer_type": "Company",
			"customer_group": "Commercial",
			"territory": "Synthetic Territory",
			"mobile_no": None,
			"email_id": None,
			"tax_id": None,
			"disabled": 0,
		},
	],
	"Sidra Customer KYC": [
		{
			"name": BUYER,
			"customer": BUYER,
			"customer_name": BUYER,
			"status": "Verified",
			"id_type": "Passport",
			"id_number": "SYN000001",
			"name_on_id": BUYER,
			"id_expiry": "2030-01-01",
			"id_document": "/private/files/syn-id.pdf",
			"phone": "+000 0000 001",
			"address": "Synthetic Road 1\nSynthetic Town",
			"verified_by": "manager@example.test",
			"verified_on": "2026-01-10 11:00:00",
			"guarantor_name": "Synthetic Guarantor",
			"guarantor_phone": None,
			"guarantor_relationship": "Brother",
			"guarantor_id_number": None,
			"guarantor_document": None,
		},
	],
	"Sidra Reservation": [
		{
			"name": "SRES-2026-00004",
			"unit": "SYN-A-014",
			"customer": BUYER,
			"company": COMPANY,
			"status": "Converted",
			"reserved_on": "2026-01-05",
			"expires_on": "2026-01-20",
			"sale_contract": "SYN-2026-00055",
			"notes": None,
		},
		{
			"name": "SRES-2026-00009",
			"unit": "SYN-B-007",
			"customer": "Synthetic Client",
			"company": COMPANY,
			"status": "Active",
			"reserved_on": "2026-11-10",
			"expires_on": "2026-11-24",
			"sale_contract": None,
			"notes": None,
		},
	],
	"Sidra Sale Quotation": [
		{
			"name": "SSQ-2026-00002",
			"customer": BUYER,
			"company": COMPANY,
			"currency": "USD",
			"status": "Issued",
			"quotation_date": "2026-01-02",
			"valid_until": "2026-01-16",
			"listed_total": 10500,
			"discount_amount": 500,
			"cash_total": 10000,
			"discount_approval": "Sidra Sales Manager",
			"discount_approved_by": "manager@example.test",
			"discount_approved_on": "2026-01-02 10:00:00",
			"contract_profile": "Profile A",
			"installments": 4,
			"installment_total": 10800,
			"down_payment": 800,
			"balance": 10000,
			"due_day": 10,
			"grace_months": 0,
			"notes": None,
			"docstatus": 1,
			"units": [
				{
					"name": "q1",
					"unit": "SYN-A-014",
					"scheme": "Synthetic Gardens",
					"listed_price": 10500,
					"cash_price": 10000,
					"installment_price": 10800,
				}
			],
			"schedule": [
				{
					"name": f"qs{i}",
					"seq": i,
					"row_type": "Installment",
					"due_date": f"2026-0{i + 1}-10",
					"amount": 2500,
				}
				for i in range(1, 5)
			],
		},
		{
			"name": "SSQ-2026-00007",
			"customer": "Synthetic Client",
			"company": COMPANY,
			"currency": "USD",
			"status": "Draft",
			"quotation_date": "2026-11-28",
			"valid_until": "2026-12-05",
			"listed_total": 9000,
			"discount_amount": 0,
			"cash_total": 9000,
			"discount_approval": "Not Needed",
			"discount_approved_by": None,
			"discount_approved_on": None,
			"contract_profile": "Profile A",
			"installments": 12,
			"installment_total": 9900,
			"down_payment": 900,
			"balance": 9000,
			"due_day": 5,
			"grace_months": 1,
			"notes": None,
			"docstatus": 0,
			"units": [
				{
					"name": "q2",
					"unit": "SYN-B-007",
					"scheme": "Synthetic Gardens",
					"listed_price": 9000,
					"cash_price": 9000,
					"installment_price": 9900,
				}
			],
			"schedule": [],
		},
	],
	"Sidra Title Transfer": [
		{
			"name": "STT-2026-00001",
			"contract": "SYN-2026-00055",
			"unit": "SYN-A-014",
			"customer": BUYER,
			"company": COMPANY,
			"status": "Awaiting Final Payment",
			"title_deadline_days": 20,
			"deadline_date": None,
			"days_overdue": 0,
			"title_term": "Title within 20 days of the final payment.",
			"documents": [],
		},
	],
	"Sidra Unit Price History": [
		{
			"name": "SUPH-2026-00011",
			"unit": "SYN-A-014",
			"scheme": "Synthetic Gardens",
			"company": COMPANY,
			"effective_from": "2026-10-01",
			"price": 10500,
			"previous_price": 10000,
			"reason": "Annual review",
			"docstatus": 1,
		},
	],
	"Sidra Construction Quotation": [
		{
			"name": "SCQ-2026-00003",
			"job": "SCJ-2026-00007",
			"customer": "Synthetic Client",
			"company": COMPANY,
			"currency": "USD",
			"status": "Contracted",
			"pricing_basis": "BOQ",
			"quoted_amount": 180000,
			"valid_until": "2026-01-31",
			"docstatus": 1,
			"boq": [
				{
					"name": "bq1",
					"cost_code": "SYN-01",
					"description": "Foundations",
					"uom": "m3",
					"qty": 120,
					"rate": 500,
					"amount": 60000,
				}
			],
		},
	],
	"Sidra BOQ Revision": [
		{
			"name": "SBR-2026-00002",
			"job": "SCJ-2026-00007",
			"customer": "Synthetic Client",
			"company": COMPANY,
			"currency": "USD",
			"revision_no": 2,
			"previous_total": 180000,
			"boq_total": 186500,
			"difference": 6500,
			"docstatus": 1,
			"boq": [],
		},
	],
	"Sidra Variation Order": [
		{
			"name": "SVO-2026-00001",
			"job": "SCJ-2026-00007",
			"customer": "Synthetic Client",
			"company": COMPANY,
			"currency": "USD",
			"amount": 6500,
			"approved_on": "2026-06-02 12:00:00",
			"docstatus": 1,
		},
	],
	"Sidra Inspection Report": [
		{
			"name": "SIR-2026-00004",
			"job": "SCJ-2026-00007",
			"customer": "Synthetic Client",
			"company": COMPANY,
			"stage": "Foundation",
			"inspection_date": "2026-03-19",
			"inspector": "inspector@example.test",
			"result": "Pass with defects",
			"defects_found": "Minor honeycombing on the north footing.",
			"next_action": "Patch and re-inspect",
			"next_action_due": "2026-03-26",
			"docstatus": 1,
			"checklist": [
				{"name": "c1", "item": "Reinforcement cover", "result": "Pass", "remarks": None},
				{"name": "c2", "item": "Concrete finish", "result": "Fail", "remarks": "Honeycombing"},
			],
			"photos": [],
		},
	],
}
RECORDS["Sidra Sale Contract"] = list(CONTRACTS.values())
RECORDS["Sidra Unit"] = [
	{
		"name": "SYN-A-014",
		"unit_code": "SYN-A-014",
		"scheme": "Synthetic Gardens",
		"company": COMPANY,
		"status": "Available",
		"cash_price": 10500,
	},
	{
		"name": "SYN-C-002",
		"unit_code": "SYN-C-002",
		"scheme": "Synthetic Gardens",
		"company": COMPANY,
		"status": "Available",
		"cash_price": 12000,
	},
]


def answer(url):
	"""(status, body) for one request; an unknown path fails loudly."""
	parsed = urlparse(url)
	path, query = unquote(parsed.path), parse_qs(parsed.query)
	if path.endswith("frappe.auth.get_logged_user"):
		return 200, {"message": BOOT["user"]["name"]}
	method = path.removeprefix("/api/method/sidra_realestate.api.")
	if method == "record_workflow.get_timeline":
		doctype, name = query["doctype"][0], query["name"][0]
		if doctype == "Sidra Sale Contract":
			return 200, {"message": timeline(name)}
		return 200, {
			"message": {
				"supported": True,
				"record": {"doctype": doctype, "name": name},
				"stages": [stage("saved", "Record created", "completed")],
				"actions": [],
			}
		}
	if method == "forms.get_form":
		doctype = query["doctype"][0]
		name = query.get("name", [None])[0]
		if not name:
			if doctype != "Sidra Sale Quotation":
				return 404, {"exception": "frappe.exceptions.DoesNotExistError: not found"}
			return 200, {
				"message": {
					"doctype": doctype,
					"name": None,
					"is_new": True,
					"modified": None,
					"values": {"company": COMPANY, "customer": BUYER, "quotation_date": "2026-12-01"},
					"actions": [],
					"permissions": {"create": True, "write": True},
					"layout": QUOTATION_FORM_LAYOUT,
					"notes": [],
				}
			}
		row = next((r for r in RECORDS[doctype] if r["name"] == name), None)
		if row is None:
			return 404, {"exception": "frappe.exceptions.DoesNotExistError: not found"}
		editable = doctype == "Sidra Sale Quotation" and row.get("docstatus") == 0
		return 200, {
			"message": {
				"doctype": doctype,
				"name": name,
				"modified": "2026-11-24 09:00:00",
				"values": row,
				"actions": [],
				"permissions": {"write": True} if editable else {},
				"layout": QUOTATION_FORM_LAYOUT if doctype == "Sidra Sale Quotation" else [],
				"notes": [],
			}
		}
	if path.endswith("frappe.client.get_doc_permissions"):
		return 200, {"message": {"read": True, "write": False}}
	read_only_responses = {
		"record_extras.get_extras": {
			"attachments": [],
			"comments": [],
			"can_attach": False,
			"can_comment": False,
		},
		"record_tools.get_tools": {"tags": [], "shares": [], "assignments": [], "versions": []},
		"conversations.messages": {"rows": [], "has_more": False, "can_send": False},
		"activity.timeline": {"rows": [], "has_more": False, "versions_visible": False},
		"customer_connections.get_connections": {"rows": [], "can_write": False},
		"locations.get_location": {
			"latitude": None,
			"longitude": None,
			"configured": True,
			"can_write": False,
			"links": None,
		},
	}
	if method == "customer_card.get_customer_card":
		customer = query["customer"][0]
		return 200, {
			"message": {
				"customer": customer,
				"customer_name": customer,
				"today": "2026-11-24",
				"contact": None,
				"contact_reason": "No primary contact is recorded for this customer.",
				"agreements": [],
				"unavailable": [],
				"truncated": [],
				"limit": 50,
			}
		}
	if method == "due_today.get_due_list":
		return 200, {
			"message": {
				"available": True,
				"company_id": query["company"][0],
				"company_display": query["company"][0],
				"currency": "USD",
				"window": query.get("window", ["today"])[0],
				"basis": "gross_schedule",
				"allocation_available": False,
				"notice": "Agreed schedule amounts before payment reconciliation.",
				"summary": {"count": 0, "amount": "0.00"},
				"rows": [],
			}
		}
	if method in read_only_responses:
		return 200, {"message": read_only_responses[method]}
	if path.endswith("get_installment_calendar"):
		return 200, {"message": {**CALENDAR, "month": query["month"][0]}}
	if path.endswith("get_dashboard"):
		return 200, {"message": DASHBOARD}
	if method in ("construction_live.get_construction_live", "realestate_live.get_realestate_live"):
		return 403, {"exception": "frappe.exceptions.PermissionError: Not permitted"}
	if path == "/api/resource/Sidra Sale Contract":
		rows = list(CONTRACTS.values())
		term = json.loads(query["or_filters"][0])[0][2].strip("%").lower() if "or_filters" in query else ""
		return 200, {"data": [r for r in rows if term in (r["name"] + r["customer"]).lower()]}
	if path == "/api/resource/Sidra Sale Contract/SYN-DENIED":
		return 403, {"exception": "frappe.exceptions.PermissionError: Not permitted"}
	if path.startswith("/api/resource/Sidra Sale Contract/"):
		return 200, {"data": CONTRACTS[path.rsplit("/", 1)[1]]}
	if path.startswith("/api/v2/doctype/") and path.endswith("/count"):
		doctype = path.split("/")[4]
		return 200, {"data": len(matching(doctype, query))}
	if path.startswith("/api/resource/"):
		parts = path.split("/")
		doctype = parts[3]
		if len(parts) == 4:
			return 200, {"data": matching(doctype, query)}
		name = "/".join(parts[4:])
		for row in RECORDS.get(doctype, []):
			if row["name"] == name:
				return 200, {"data": row}
		return 404, {"exception": "frappe.exceptions.DoesNotExistError: not found"}
	raise AssertionError(f"Unexpected request: {path}")


def matching(doctype, query):
	"""Rows of a synthetic list, with the equality filters a page sends (e.g. a customer's contracts)."""
	rows = RECORDS.get(doctype)
	if rows is None:
		raise AssertionError(f"Unexpected list: {doctype}")
	filters = json.loads(query["filters"][0]) if query.get("filters") else {}
	if isinstance(filters, dict):
		rows = [r for r in rows if all(k not in r or r[k] == v for k, v in filters.items() if k != "company")]
	return rows


def check(page, width, name, path, assertions):
	page.goto(BASE + path)
	assertions(page)
	overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
	assert overflow <= 0, f"{name} at {width}px overflows the viewport by {overflow}px"
	page.wait_for_timeout(300)  # let a drawer finish sliding before the picture
	page.screenshot(path=str(OUT / f"{name}-{width}.png"), full_page=True)
	print(f"PASS {width}px {name}")


def contracts(page):
	expect(page.get_by_role("link", name="SYN-2026-00055")).to_be_visible()
	expect(page.get_by_text("SYN-A-014")).to_be_visible()
	expect(page.locator(".bj-table td[data-label=Source]", has_text="Generated from profile")).to_be_visible()


def confirmed(page):
	expect(page.get_by_role("heading", name="SYN-2026-00055")).to_be_visible()
	expect(page.get_by_role("dialog", name="Workflow")).to_have_count(0)
	page.get_by_role("button", name="Open workflow").click()
	expect(page.get_by_role("dialog", name="Workflow")).to_be_visible()
	expect(page.get_by_text("6 of 6 stages complete")).to_be_visible()
	expect(page.locator(".stage--completed")).to_have_count(6)
	expect(page.get_by_text("USD 9,200.00").first).to_be_visible()
	page.get_by_role("button", name="Refresh", exact=True).click()
	expect(page.get_by_text("6 of 6 stages complete")).to_be_visible()
	page.keyboard.press("Escape")
	expect(page.get_by_role("dialog", name="Workflow")).to_have_count(0)
	expect(page.get_by_role("button", name="Open workflow")).to_be_focused()


def blocked(page):
	expect(page.get_by_role("heading", name="SYN-2026-00061")).to_be_visible()
	page.get_by_role("button", name="Open workflow").click()
	expect(page.get_by_text("2 of 6 stages complete")).to_be_visible()  # the skipped stage is not counted
	expect(page.get_by_text("Not verified - informational")).to_be_visible()
	expect(page.locator(".stage--skipped .lucide-circle-minus")).to_have_count(1)
	expect(page.get_by_text(BLOCK_REASON)).to_be_visible()
	expect(page.locator(".flow__spin")).to_have_count(0)  # waiting on a person is not a spinner


def generated_contract(page):
	expect(page.get_by_role("heading", name="SYN-2026-00070")).to_be_visible()
	page.get_by_role("button", name="Open workflow").click()
	expect(page.get_by_text("2 of 2 stages complete")).to_be_visible()
	expect(page.locator(".stage", has_text="Record created")).to_be_visible()
	expect(page.locator(".stage", has_text="Submitted")).to_be_visible()


def denied(page):
	expect(page.get_by_text("This contract is unavailable to you")).to_be_visible()
	expect(page.get_by_role("button", name=re.compile("workflow"))).to_have_count(0)


def collections(page):
	expect(page.get_by_role("heading", name="Collections")).to_be_visible()
	expect(page.get_by_text("USD 6,900.00")).to_be_visible()
	expect(page.get_by_text("Past due dates are not verified unpaid balances.")).to_be_visible()
	expect(page.locator(".bj-table--stack tbody tr")).to_have_count(3)
	expect(page.get_by_text("Overdue")).to_have_count(0)


def construction(page):
	expect(page.get_by_role("link", name="SCJ-2026-00007")).to_be_visible()
	expect(page.get_by_text("USD 186,500.00")).to_be_visible()


def job(page):
	expect(page.get_by_role("heading", name="SCJ-2026-00007")).to_be_visible()
	expect(page.get_by_text("1 of 3 stages recorded as completed.")).to_be_visible()
	expect(page.get_by_text("62.5%")).to_be_visible()
	expect(page.get_by_role("link", name="Open ERPNext Project")).to_have_attribute("href", "/desk/project/SYN-PROJ-001")
	page.get_by_role("button", name="Open workflow").click()
	expect(page.locator(".stage", has_text="Record created")).to_be_visible()


def finance(page):
	expect(page.get_by_text("USD 48,250.00")).to_be_visible()
	expect(page.get_by_text("86.4%")).to_be_visible()
	expect(page.get_by_role("link", name="SYN-SINV-0012")).to_be_visible()
	page.get_by_role("tab", name="Receipts").click()
	expect(page.get_by_role("link", name="SYN-PAY-0031")).to_be_visible()


def dashboard(page):
	# G46 (29 Nov 2026): the Live dashboard is folded into Executive; its old address lands there.
	expect(page).to_have_url(re.compile(r"/executive$"))
	expect(page.get_by_role("heading", name="Executive overview")).to_be_visible()
	expect(page.get_by_role("link", name="Live dashboard")).to_have_count(0)


def executive(page):
	expect(page.get_by_role("heading", name="Executive overview")).to_be_visible()
	expect(page.get_by_role("button", name="Open workflow")).to_have_count(0)
	expect(page.get_by_text("Sample data", exact=True)).to_have_count(0)
	expect(page.get_by_role("link", name="Open ERPNext Desk")).to_have_attribute("href", "/desk")
	expect(page.locator(".nav__item--active", has_text="Executive")).to_have_count(1)
	for name in ("Construction", "Real Estate", "Investment"):
		expect(page.locator(".nav__item", has_text=name)).to_have_count(1)


def construction_hub(page):
	expect(page.get_by_role("heading", name="Variation orders")).to_be_visible()
	expect(page.locator(".nav__item--active", has_text="Construction")).to_have_count(1)
	expect(page.get_by_role("heading", name="Live records could not be loaded")).to_be_visible()
	expect(page.get_by_role("button", name="Open workflow")).to_have_count(0)
	expect(page.get_by_role("link", name="Open ERPNext Desk")).to_be_visible()


def investment(page):
	expect(page.get_by_role("heading", name="Investment", exact=True)).to_be_visible()
	expect(page.get_by_text("Fictional demonstration data", exact=True)).to_be_visible()
	expect(page.get_by_role("heading", name="Remaining commitments")).to_be_visible()
	expect(page.get_by_text("USD 60,000.00", exact=True).first).to_be_visible()
	expect(page.get_by_role("cell", name="Cedar Demo Partners", exact=False)).to_be_visible()
	expect(page.get_by_role("button", name="Open workflow")).to_have_count(0)
	expect(page.get_by_role("link", name="Open ERPNext Desk")).to_be_visible()


def customers(page):
	expect(page.get_by_role("heading", name="Customers")).to_be_visible()
	expect(
		page.get_by_role("navigation", name="Lists in this section").get_by_role(
			"link", name="KYC", exact=True
		)
	).to_be_visible()
	page.get_by_role("link", name="Synthetic Buyer One").first.click()
	expect(page.get_by_role("heading", name="Synthetic Buyer One")).to_be_visible()
	expect(page.get_by_role("link", name="Edit", exact=True)).to_have_count(0)
	expect(page.get_by_role("link", name="SYN-2026-00055").first).to_be_visible()  # related contract
	expect(page.get_by_role("link", name="SRES-2026-00004")).to_be_visible()  # related reservation
	expect(page.locator(".nav__item--active", has_text="Customers")).to_have_count(1)


def kyc(page):
	expect(page.get_by_role("heading", name="Synthetic Buyer One")).to_be_visible()
	expect(page.get_by_text("SYN000001")).to_be_visible()
	expect(page.get_by_text("Verified").first).to_be_visible()


def sales(page):
	expect(page.get_by_role("heading", name="Reservations")).to_be_visible()  # /sales opens its first list
	expect(page.get_by_role("link", name="New reservation", exact=True)).to_have_attribute(
		"href", "/berjaya/sales/reservations/new"
	)
	expect(page.get_by_role("link", name="New", exact=True)).to_have_count(0)
	page.get_by_role("link", name="SRES-2026-00009").click()
	expect(page.get_by_role("heading", name="SRES-2026-00009")).to_be_visible()
	expect(page.get_by_text("Active").first).to_be_visible()


def reservation_new(page):
	expect(page.get_by_role("heading", name="New reservation")).to_be_visible()
	expect(page.get_by_text("Hold an available plot or house")).to_be_visible()
	expect(page.locator("#reserve-unit option", has_text="SYN-A-014")).to_have_count(1)
	expect(page.locator("#reserve-customer option", has_text=BUYER)).to_have_count(1)
	expect(page.get_by_role("button", name="Reserve unit")).to_be_visible()


def quotation(page):
	expect(page.get_by_role("heading", name="SSQ-2026-00002")).to_be_visible()
	expect(page.get_by_text("USD 10,000.00").first).to_be_visible()
	expect(page.locator(".bj-table--stack tbody tr")).to_have_count(5)  # 1 unit row + 4 schedule rows
	expect(page.get_by_role("link", name="New", exact=True)).to_have_count(0)
	expect(page.get_by_role("link", name="Edit", exact=True)).to_have_count(0)  # issued is frozen


def quotation_new(page):
	expect(page.get_by_role("heading", name="New sale quotation")).to_be_visible()
	expect(page.get_by_role("link", name="Quotations", exact=True)).to_have_attribute("href", "/berjaya/sales/quotations")
	expect(page.get_by_role("button", name="Create")).to_be_visible()


def quotation_edit(page):
	expect(page.get_by_role("heading", name="SSQ-2026-00007")).to_be_visible()
	expect(page.get_by_role("link", name="Edit", exact=True)).to_have_attribute(
		"href", "/berjaya/sales/quotations/SSQ-2026-00007/edit"
	)


def titles(page):
	expect(page.get_by_role("heading", name="Title transfers")).to_be_visible()
	expect(page.locator(".bj-table--stack").get_by_text("Awaiting Final Payment", exact=True)).to_be_visible()
	expect(page.get_by_role("link", name="New", exact=True)).to_have_count(
		0
	)  # no create permission in the boot


def inspection(page):
	expect(page.get_by_role("heading", name="SIR-2026-00004")).to_be_visible()
	expect(page.get_by_text("Minor honeycombing on the north footing.")).to_be_visible()
	expect(page.get_by_text("Concrete finish")).to_be_visible()
	expect(page.locator(".nav__item--active", has_text="Construction")).to_have_count(1)


def construction_tabs(page):
	tabs = page.get_by_role("navigation", name="Lists in this section")
	for name in ("Jobs", "Quotations", "BOQ revisions", "Variations", "Inspections"):
		expect(tabs.get_by_role("link", name=name, exact=True)).to_be_visible()
	tabs.get_by_role("link", name="BOQ revisions", exact=True).click()
	expect(page.get_by_text("USD 6,500.00")).to_be_visible()


def main():
	OUT.mkdir(exist_ok=True)
	with sync_playwright() as p:
		browser = p.chromium.launch(
			executable_path=shutil.which("chromium") or shutil.which("google-chrome"),
			headless=True,
		)
		for width in (1440, 390):
			page = browser.new_page(viewport={"width": width, "height": 900})
			errors = []
			page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
			page.add_init_script("window.berjaya_boot = " + json.dumps(BOOT))

			def respond(route):
				status, body = answer(route.request.url)
				route.fulfill(status=status, json=body)

			page.route("**/api/**", respond)
			check(page, width, "contracts", "/contracts", contracts)
			check(
				page,
				width,
				"contract-confirmed",
				"/contracts/SYN-2026-00055",
				confirmed,
			)
			check(
				page,
				width,
				"contract-blocked",
				"/contracts/SYN-2026-00061",
				blocked,
			)
			check(
				page,
				width,
				"contract-generated",
				"/contracts/SYN-2026-00070",
				generated_contract,
			)
			check(page, width, "contract-denied", "/contracts/SYN-DENIED", denied)
			check(page, width, "collections", "/collections", collections)
			check(page, width, "construction", "/construction", construction)
			check(
				page,
				width,
				"construction-job",
				"/construction/SCJ-2026-00007",
				job,
			)
			check(page, width, "finance", "/finance", finance)
			check(page, width, "dashboard", "/dashboard", dashboard)
			check(page, width, "executive", "/executive", executive)
			check(page, width, "construction-hub", "/build/variations", construction_hub)
			check(page, width, "investment", "/investment", investment)
			check(page, width, "customers", "/customers", customers)
			check(page, width, "kyc", "/customers/kyc/Synthetic%20Buyer%20One", kyc)
			check(page, width, "sales", "/sales", sales)
			check(page, width, "reservation-new", "/sales/reservations/new", reservation_new)
			check(page, width, "sale-quotation", "/sales/quotations/SSQ-2026-00002", quotation)
			check(page, width, "sale-quotation-new", "/sales/quotations/new", quotation_new)
			check(page, width, "sale-quotation-edit", "/sales/quotations/SSQ-2026-00007", quotation_edit)
			check(page, width, "title-transfers", "/contracts/title-transfers", titles)
			check(
				page,
				width,
				"price-history",
				"/properties/price-history/SUPH-2026-00011",
				lambda pg: expect(pg.get_by_text("USD 10,500.00").first).to_be_visible(),
			)
			check(page, width, "inspection", "/construction/inspections/SIR-2026-00004", inspection)
			check(page, width, "construction-tabs", "/construction", construction_tabs)

			assert not errors, errors
			page.close()

		# A construction role: no KYC, no Customers or Sales section (the server decides; the UI follows).
		limited = {
			**BOOT,
			"nav": [n for n in BOOT["nav"] if n["key"] not in ("customers", "sales")],
			"lists": {**BOOT["lists"], "kyc": {"read": False, "create": False}},
		}
		page = browser.new_page(viewport={"width": 1440, "height": 900})
		page.add_init_script("window.berjaya_boot = " + json.dumps(limited))

		def respond_limited(route):
			status, body = answer(route.request.url)
			route.fulfill(status=status, json=body)

		page.route("**/api/**", respond_limited)
		page.goto(BASE + "/customers/kyc")
		expect(page.get_by_text("Not available to you")).to_be_visible()
		expect(page.locator(".nav__item", has_text="Customers")).to_have_count(0)
		print("PASS 1440px a role the server does not allow KYC gets no KYC screen")
		page.close()

		page = browser.new_page(viewport={"width": 320, "height": 700})
		page.add_init_script("window.berjaya_boot = " + json.dumps(BOOT))
		page.goto(BASE + "/investment")
		expect(page.get_by_role("link", name="Open ERPNext Desk")).to_be_visible()
		# UX-11: on a phone Desk is an icon and the Berjaya wordmark keeps its place.
		expect(page.locator(".bar__wordmark")).to_be_visible()
		expect(page.locator(".bar__desk-label")).to_be_hidden()
		expect(page.get_by_role("heading", name="Investment", exact=True)).to_be_visible()
		assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
		page.close()
		print("PASS 320px the Desk entry fits in the header")
		browser.close()
	print("All browser checks passed.")


if __name__ == "__main__":
	main()
