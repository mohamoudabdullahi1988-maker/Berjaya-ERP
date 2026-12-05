"""Populate a private copy of the December rehearsal with actionable role exercises."""
import json
import os
import sys
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import frappe
from frappe import share
from erpnext.selling.doctype.sales_order.sales_order import make_sales_invoice
from frappe.utils import add_months, getdate
from frappe.utils.file_manager import save_file
from sidra_realestate.api import payment_notices as api
from sidra_realestate.services import agreement_invoices as links
from sidra_realestate.services import payment_notices as pay
from sidra_realestate.services.construction_projects import create_project
from sidra_realestate.sidra_construction.doctype.sidra_construction_job.sidra_construction_job import certify_stage
from sidra_realestate.sidra_construction.doctype.sidra_construction_quotation.sidra_construction_quotation import approve_contract

COMPANY = "Sidra Homes"
HOUSE = links.AGREEMENTS["sale"]
JOB = links.AGREEMENTS["construction"]
NOTICE = pay.NOTICE
PREFIX = "BJT26"
FLAGS = ("sidra_allow_demo_data", "sidra_finance_demo_site", "sidra_allow_finance_demo_vouchers")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextmanager
def as_user(user):
    previous = frappe.session.user
    frappe.set_user(user)
    try:
        yield
    finally:
        frappe.set_user(previous)


def document(doctype, **values):
    return frappe.get_doc({"doctype": doctype, **values}).insert()


def attachment(doc, field, label):
    from io import BytesIO
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    lines = ["FICTIONAL TRAINING RECORD", f"{doc.doctype} {doc.name}", *label.splitlines()]
    operators = [b"BT /F1 11 Tf 15 TL 45 785 Td"]
    for line in lines:
        operators.append(b"<" + line.encode("latin1", "replace").hex().encode() + b"> Tj T*")
    stream = DecodedStreamObject()
    stream.set_data(b"\n".join([*operators, b"ET"]))
    page[NameObject("/Contents")] = writer.add_object(stream) if hasattr(writer, "add_object") else writer._add_object(stream)
    content = BytesIO()
    writer.write(content)
    file = save_file(f"{doc.name}-{field}.pdf", content.getvalue(), doc.doctype, doc.name,
                     is_private=1, df=field)
    return file.file_url


def actors():
    recent = frappe.get_all(NOTICE, filters={"company": COMPANY, "status": "Confirmed"},
                            fields=["reported_by", "confirmed_by", "mode_of_payment"], order_by="creation desc")
    require(recent, "No confirmed rehearsal receipts to identify the collection workflow")
    def choose(roles, suggested, disallow=(), alternatives=()):
        pool = [roles[0], *alternatives]
        choices = list(suggested) + frappe.get_all("Has Role", filters={"role": ["in", pool], "parenttype": "User"},
                                                   pluck="parent", order_by="parent asc")
        for name in dict.fromkeys(choices):
            if not name or name in ("Administrator", "Guest") or not frappe.db.get_value("User", name, "enabled"):
                continue
            held = set(frappe.get_roles(name))
            if held.intersection(pool) and held.issuperset(roles[1:]) and not held.intersection(disallow):
                return name
        raise RuntimeError(f"No enabled rehearsal actor with {roles}")
    sales = choose(["Sidra Sales User"], [r.reported_by for r in recent] + ["demo.sales@example.com"],
                   ("Accounts Manager", "Sidra General Manager"), alternatives=("Sidra Sales Manager",))
    finance = choose(["Accounts Manager", "Sidra Finance Reviewer"], [r.confirmed_by for r in recent] + ["demo.finance@example.com"],
                     ("Sidra General Manager",))
    approvers = frappe.get_all(HOUSE, filters={"company":COMPANY,"docstatus":1},
                               pluck="terms_approved_by", order_by="creation desc", limit_page_length=100)
    gm = choose(["Sidra General Manager"], [*approvers, "demo.gm@example.com"])
    pm = choose(["Sidra Project Manager"], ["demo.pm@example.com"])
    require(len({sales, finance, gm, pm}) == 4, "Four distinct training actors are required")
    return dict(sales=sales, finance=finance, gm=gm, pm=pm, mode=recent[0].mode_of_payment)


def ledger():
    return frappe.db.sql("""select count(*), coalesce(sum(debit),0), coalesce(sum(credit),0)
                            from `tabGL Entry` where company=%s and is_cancelled=0""", COMPANY)[0]


def baseline():
    count, debit, credit = ledger()
    require((count, debit, credit) == (512, 1516375, 1516375),
            f"Rehearsal ledger differs from handover: {count} rows, {debit} Dr, {credit} Cr")
    for status in ("Reported", "Confirmed"):
        require(frappe.db.count(NOTICE, {"company": COMPANY, "status": status,
                                        "reported_on": ["is", "set"]}) >= 24, f"Missing baseline {status} notices")
    require(frappe.db.count("Asset", {"company": COMPANY}) >= 8, "Missing baseline assets")
    require(frappe.db.count(HOUSE, {"company": COMPANY}) + frappe.db.count(JOB, {"company": COMPANY}) >= 168,
            "Missing baseline agreements")
    links_found = frappe.get_all(links.MAPPING, filters={"company": COMPANY, "agreement_doctype": HOUSE},
                                 fields=["sales_invoice", "agreement"])
    plots = []
    for link in links_found:
        units = frappe.get_all("Sidra Contract Unit", filters={"parenttype": HOUSE, "parent": link.agreement}, pluck="unit")
        if units and all(frappe.db.get_value("Sidra Unit", u, "unit_type") == "Plot" for u in units):
            plots.append(link.sales_invoice)
    invoices = frappe.get_all("Sales Invoice", filters={"name":["in", plots], "docstatus":1}, fields=["outstanding_amount","currency"]) if plots else []
    require(len(invoices) >= 72 and all(i.currency == "USD" for i in invoices), "Missing 72 verified USD plot invoices")
    require(sum(Decimal(str(i.outstanding_amount)) for i in invoices) == 49400,
            "Verified plot balance differs from USD 49,400")


def make_terms(day):
    rows = []
    for i in range(41):
        due = getdate(add_months(day, i))
        term = document("Payment Term", payment_term_name=f"{PREFIX} house {i:02d}",
                        due_date_based_on="Day(s) after invoice date", credit_days=(due-day).days,
                        invoice_portion=50 if i == 0 else 1.25)
        rows.append(dict(payment_term=term.name, invoice_portion=term.invoice_portion,
                         due_date_based_on=term.due_date_based_on, credit_days=term.credit_days))
    return document("Payment Terms Template", template_name=f"{PREFIX} house installments",
                    allocate_payment_based_on_payment_terms=1, terms=rows).name


def house_contract(key, customer, scheme, users, day, pending=False):
    unit = document("Sidra Unit", unit_code=key, scheme=scheme, company=COMPANY, unit_type="House",
                    status="Available", offplan_status="Ready", bedrooms=3, floors=1, cash_price=24000)
    schedule = [dict(row_type="Down payment" if i == 0 else "Installment",
                     due_date=add_months(day,i), amount=12000 if i == 0 else 300) for i in range(41)]
    with as_user(users["sales"]):
        doc = document(HOUSE, company=COMPANY, customer=customer, contract_type="Installment",
                       source="External (registered)", external_reference=key, signed_on=day, agreed_price=24000,
                       down_payment_mode="Included in schedule", units=[dict(unit=unit.name, allocated_price=24000)],
                       schedule=schedule)
        doc.signed_copy = attachment(doc, "signed_copy", f"House {key}, USD 24,000\nUSD 12,000 due {day}; balance in 40 monthly installments of USD 300.")
        doc.save()
    with as_user(users["gm"]):
        doc.reload()
        doc.check_permission("submit")
        if pending:
            doc.check_external_confirmation()
        else:
            doc.submit()
    return doc


def house_invoice(contract, template, day):
    orders = frappe.get_all("Sales Order", filters={"sidra_sale_contract":contract.name, "docstatus":1}, pluck="name")
    require(len(orders) == 1, f"{contract.name}: expected one submitted ERPNext order")
    invoice = make_sales_invoice(orders[0])
    invoice.update(dict(set_posting_time=1, posting_date=day, payment_terms_template=template,
                        due_date=contract.schedule[-1].due_date))
    from erpnext.controllers.accounts_controller import get_payment_terms
    invoice.set("payment_schedule", get_payment_terms(template, day, 24000, 24000))
    invoice.insert().submit()
    expected = [(getdate(r.due_date), r.amount) for r in contract.schedule]
    actual = [(getdate(r.due_date), r.payment_amount) for r in invoice.reload().payment_schedule]
    require(actual == expected and invoice.outstanding_amount == 24000,
            f"{contract.name}: invoice does not match the 41 approved amounts and dates")
    links.verify_invoice(COMPANY, "sale", contract.name, invoice.name)
    return invoice


def construction(key, customer, users, day):
    with as_user(users["pm"]):
        job = document(JOB, company=COMPANY, customer=customer, service_type="Full Construction", plot_number=key,
                       site_location=f"Fictional training house {key}", boq=[dict(description="House construction", qty=1, rate=24000)],
                       stages=[dict(stage_name="Foundation", status="Completed", completion_pct=100, billing_pct=25,
                                    planned_start=day, planned_end=day, actual_start=day, actual_end=day),
                               dict(stage_name="Superstructure and finishes", status="Planned", billing_pct=75)])
        create_project(job.name)
        quote = document("Sidra Construction Quotation", job=job.name, company=COMPANY, pricing_basis="BOQ",
                         scope=f"Training house {key}. Foundation USD 6,000, balance USD 18,000.",
                         start_date=day, valid_until=add_months(day,1), duration_days=90, retention_pct=0)
        quote.submit()
        quote.client_accepted_by = "Fictional training client"
        quote.client_accepted_on = day
        quote.client_acceptance_document = attachment(quote, "client_acceptance_document", quote.scope)
        quote.save()
    with as_user(users["gm"]):
        approve_contract(quote.name)
    with as_user(users["pm"]):
        certify_stage(job.name, job.reload().stages[0].name)
    job.reload()
    require(job.stages[0].certified and job.stages[0].billing_amount == 6000 and job.project and job.warehouse,
            f"{key}: missing project, store or certified milestone")
    # The rehearsal Sales account gets read access only to these fictional jobs.
    for user in (users["sales"], users["finance"]):
        if not frappe.has_permission(JOB, "read", doc=job, user=user):
            share.add(JOB, job.name, user=user, read=1, write=0, share=0, notify=0)
    return job


def phase_invoice(job, item, day, submit):
    company = frappe.get_cached_doc("Company", COMPANY)
    stage = job.stages[0]
    invoice = document("Sales Invoice", company=COMPANY, customer=job.customer, project=job.project,
                       currency="USD", set_posting_time=1, posting_date=day, due_date=day,
                       remarks=f"{job.plot_number} | {job.name} | certified foundation {stage.name}",
                       debit_to=company.default_receivable_account, items=[dict(item_code=item, qty=1,
                       description=f"Certified {stage.stage_name} for {job.name}", rate=stage.billing_amount,
                       income_account=company.default_income_account, cost_center=company.cost_center)])
    require(invoice.grand_total == stage.billing_amount, "Unexpected phase invoice total")
    invoice.check_permission("submit")
    if submit:
        invoice.submit()
        links.verify_invoice(COMPANY, "construction", job.name, invoice.name)
    return invoice


def intake(doc, invoice, users, day, i):
    with as_user(users["sales"]):
        require(any(r["agreement"] == doc.name for r in api.find_agreements(doc.name)["rows"]),
                f"Sales cannot find {doc.name} in Take payment")
        terms = api.get_payable_terms(doc.doctype, doc.name)["terms"]
        term = next((r for r in terms if r["sales_invoice"] == invoice.name), None)
        require(term, f"Sales cannot collect {invoice.name}")
        if i % 3 == 0:
            return None
        amount = 300 if doc.doctype == JOB else 12000
        ref = f"{PREFIX}-{invoice.name}"
        name = api.report_payment(doc.doctype, doc.name, invoice.name, term["payment_term"], amount,
                                  users["mode"], ref, str(day))["name"]
        notice = frappe.get_doc(NOTICE, name)
        attachment(notice, "evidence", f"Fictional {users['mode']} payment of USD {amount}; reference {ref}")
        api.submit_report(name)
    with as_user(users["finance"]):
        require(any(r["name"] == name for r in api.get_notices(scope="queue", company=COMPANY)["rows"]),
                f"Finance cannot find {name}")
        if i % 3 == 2:
            draft = api.prepare_draft_payment(name)["payment_entry"]
            frappe.get_doc("Payment Entry", draft).submit()
            require(frappe.db.get_value(NOTICE, name, "status") == "Confirmed", f"{name}: receipt not confirmed")
    return name


def seed():
    baseline()
    users = actors()
    day = getdate(pay.today_local())
    template = make_terms(day)
    scheme = document("Sidra Scheme", scheme_code=PREFIX, scheme_name="Fictional house training",
                      company=COMPANY, district="Training", neighbourhood="Training", location="Training").name
    item = document("Item", item_code=f"{PREFIX}-PHASE", item_name="Training certified construction phase",
                    item_group="Services", stock_uom="Nos", is_stock_item=0).name
    # The order mirror carries a default single term. These fictional house invoices
    # use their signed contract schedule. Restore the original ERPNext setting before promotion.
    copy_order_terms = frappe.db.get_single_value("Accounts Settings", "automatically_fetch_payment_terms")
    if copy_order_terms:
        frappe.db.set_single_value("Accounts Settings", "automatically_fetch_payment_terms", 0)
    report = {"users":users, "cases":[]}
    for i in range(1,31):
        key = f"{PREFIX}-{i:02d}"
        customer = document("Customer", customer_name=f"Training household {key}", customer_type="Individual",
                            customer_group="Individual", territory="All Territories").name
        sale = house_contract(key+"-H", customer, scheme, users, day)
        gm = house_contract(key+"-GM", customer, scheme, users, day, pending=True)
        job = construction(key+"-C", customer, users, day)
        with as_user(users["finance"]):
            house_bill = house_invoice(sale, template, day)
            phase_bill = phase_invoice(job, item, day, submit=i<=20)
        house_notice = intake(sale, house_bill, users, day, i)
        phase_notice = intake(job, phase_bill, users, day, i) if phase_bill.docstatus else None
        report["cases"].append(dict(house=sale.name, gm=gm.name, job=job.name, house_invoice=house_bill.name,
                                    phase_invoice=phase_bill.name, house_notice=house_notice, phase_notice=phase_notice))
        print(f"Prepared {i}/30 training households", flush=True)
    if copy_order_terms:
        frappe.db.set_single_value("Accounts Settings", "automatically_fetch_payment_terms", copy_order_terms)
    ledger_rows, debit, credit = ledger()
    require(debit == credit and debit > 1516375, "Closing ledger imbalance or missing new postings")
    # Every added invoice and receipt posts in USD. Reconcile the expected movement separately
    # from the opening ledger, so a balanced but missing or duplicate voucher fails the gate.
    expected_sales = 30 * 24000 + 20 * 6000
    expected_collections = 10 * 12000 + 7 * 300
    require(Decimal(str(debit)) == Decimal(1516375 + expected_sales + expected_collections),
            f"Unexpected closing debit {debit}; check invoices and receipt allocations")
    report.update(ledger_rows=ledger_rows, debit=str(debit), credit=str(credit))
    return report


def main():
    site, root, destination = sys.argv[1:]
    expected = os.environ["BERJAYA_CANDIDATE_DB"]
    require(site.startswith("bjt26-") and expected == site.replace("-","_"), "Candidate identity mismatch")
    frappe.init(site=site, sites_path=root)
    try:
        frappe.connect()
        require(frappe.db.sql("select database()")[0][0] == expected and
                all(int(frappe.conf.get(f) or 0) == 1 for f in FLAGS), "Requires isolated training database")
        frappe.set_user("Administrator")
        frappe.flags.mute_emails = True
        report = seed()
        Path(destination).write_text(json.dumps(report, indent=2))
        frappe.db.commit()
    except BaseException:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
