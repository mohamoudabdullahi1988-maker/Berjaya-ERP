"""Complete the restored December rehearsal with actionable role exercises."""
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
from sidra_realestate.services import agreement_invoices as links
from sidra_realestate.services.construction_projects import create_project
from sidra_realestate.sidra_construction.doctype.sidra_construction_job.sidra_construction_job import certify_stage
from sidra_realestate.sidra_construction.doctype.sidra_construction_quotation.sidra_construction_quotation import approve_contract

COMPANY = "Sidra Homes"
HOUSE = links.AGREEMENTS["sale"]
JOB = links.AGREEMENTS["construction"]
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
    file = frappe.get_doc(doctype="File", file_name=f"{doc.name}-{field}.pdf", content=content.getvalue(),
                          is_private=1, attached_to_doctype=doc.doctype, attached_to_name=doc.name,
                          attached_to_field=field).insert(ignore_permissions=True)
    return file.file_url


def actors():
    from sidra_realestate.services import payment_notices as pay

    recent = frappe.get_all(pay.NOTICE, filters={"company": COMPANY, "status": "Confirmed"},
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
                   (*pay.FINANCE_ROLES, "Sidra General Manager"), alternatives=("Sidra Sales Manager",))
    finance = choose(["Accounts Manager"], [r.confirmed_by for r in recent] + ["demo.finance@example.com"],
                     ("Sidra General Manager",))
    approvers = frappe.get_all(HOUSE, filters={"company":COMPANY,"docstatus":1},
                               pluck="terms_approved_by", order_by="creation desc", limit_page_length=100)
    gm = choose(["Sidra General Manager"], [*approvers, "demo.gm@example.com"])
    try:
        pm = choose(["Sidra Project Manager", "Projects User"], ["demo.pm@example.com"])
    except RuntimeError:
        pm = "bjt26.project.manager@example.invalid"
        require(not frappe.db.exists("User", pm), "Existing training PM has unexpected roles")
        document("User", email=pm, first_name="Training Project Manager", enabled=1, user_type="System User",
                 send_welcome_email=0, roles=[{"role":"Sidra Project Manager"}, {"role":"Projects User"}])
    require(len({sales, finance, gm, pm}) == 4, "Four distinct training actors are required")
    return dict(sales=sales, finance=finance, gm=gm, pm=pm, mode=recent[0].mode_of_payment)


def ledger():
    return frappe.db.sql("""select count(*), coalesce(sum(debit),0), coalesce(sum(credit),0)
                            from `tabGL Entry` where company=%s and is_cancelled=0""", COMPANY)[0]


def baseline():
    from sidra_realestate.services.payment_notices import NOTICE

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


def intake(doc, invoice, users, day, i, installment=False):
    from sidra_realestate.api import payment_notices as api
    from sidra_realestate.services.payment_notices import NOTICE

    with as_user(users["sales"]):
        require(any(r["agreement"] == doc.name for r in api.find_agreements(doc.name)["rows"]),
                f"Sales cannot find {doc.name} in Take payment")
        terms = api.get_payable_terms(doc.doctype, doc.name)["terms"]
        term = next((r for r in terms if r["sales_invoice"] == invoice.name and
                     (not installment or Decimal(str(r["outstanding"])) == 300)), None)
        require(term, f"Sales cannot collect {invoice.name}")
        if i % 3 == 0:
            return None
        amount = 300 if doc.doctype == JOB or installment else 12000
        ref = f"{PREFIX}-{invoice.name}" + ("-INST" if installment else "")
        name = api.report_payment(doc.doctype, doc.name, invoice.name, term["payment_term"], amount,
                                  users["mode"], ref, str(day))["name"]
        notice = frappe.get_doc(NOTICE, name)
        attachment(notice, "evidence", f"Fictional {users['mode']} payment of USD {amount}; reference {ref}")
        api.submit_report(name)
    with as_user(users["finance"]):
        require(any(r["name"] == name for r in api.get_notices(scope="queue", company=COMPANY)["rows"]),
                f"Finance cannot find {name}")
        require(any(action["action"] == "prepare_draft" for action in api.get_notice(name)["actions"]),
                f"Finance cannot prepare payment for {name}")
        if i % 3 == 2:
            draft = api.prepare_draft_payment(name)["payment_entry"]
            frappe.get_doc("Payment Entry", draft).submit()
            require(frappe.db.get_value(NOTICE, name, "status") == "Confirmed", f"{name}: receipt not confirmed")
    return name


def seed():
    from sidra_realestate.services.payment_notices import today_local

    users = actors()
    day = getdate(today_local())
    template = make_terms(day)
    scheme = document("Sidra Scheme", scheme_code=PREFIX, scheme_name="Fictional house training",
                      company=COMPANY, district="Training", neighbourhood="Training", location="Training").name
    item = document("Item", item_code=f"{PREFIX}-PHASE", item_name="Training certified construction phase",
                    item_group="Services", stock_uom="Nos", is_stock_item=0).name
    # The order mirror carries a default single term. These fictional house invoices
    # use their signed contract schedule. Restore the original ERPNext setting before committing the rehearsal transaction.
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
        installment_notice = intake(sale, house_bill, users, day, 1, installment=True) if i % 3 == 2 else None
        phase_notice = intake(job, phase_bill, users, day, i) if phase_bill.docstatus else None
        report["cases"].append(dict(house=sale.name, gm=gm.name, job=job.name, house_invoice=house_bill.name,
                                    phase_invoice=phase_bill.name, house_notice=house_notice, installment_notice=installment_notice, phase_notice=phase_notice))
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


SITE = "training-rehearsal.berjaya.local"
BENCH = Path("/home/frappe/berjaya-rehearsal-bench")
MANIFEST = "berjaya-december-rehearsal-cases-v1.json"


def check_target():
    from frappe.utils.scheduler import is_scheduler_inactive
    require(Path(frappe.get_site_path()).resolve() == BENCH / "sites" / SITE, "Unexpected site directory")
    require(all(int(frappe.conf.get(f) or 0) == 1 for f in FLAGS), "Missing rehearsal finance flags")
    socket = frappe.conf.get("db_socket")
    require(socket and Path(socket).is_socket(), "Requires the rehearsal MariaDB socket")
    database, server_socket, offline = frappe.db.sql("select database(), @@socket, @@skip_networking")[0]
    require(database == frappe.conf.db_name and Path(server_socket).resolve() == Path(socket).resolve()
            and int(offline) == 1, "Expected the configured socket-only rehearsal MariaDB")
    require(is_scheduler_inactive(verbose=False), "Rehearsal scheduler must be paused")


def audit_cases(report, initial):
    from sidra_realestate.api import payment_notices as api
    from sidra_realestate.services.payment_notices import NOTICE

    rows = report["cases"]
    require(len(rows) == 30, "Incomplete rehearsal manifest")
    for field, doctype in (("house", HOUSE), ("gm", HOUSE), ("job", JOB),
                           ("house_invoice", "Sales Invoice"), ("phase_invoice", "Sales Invoice")):
        names = {r[field] for r in rows}
        require(len(names) == 30 and frappe.db.count(doctype, {"name": ["in", list(names)]}) == 30,
                f"Missing or duplicated {field} records")
    if initial:
        for field, status, count in (("house_invoice", 1, 30), ("phase_invoice", 1, 20), ("phase_invoice", 0, 10)):
            names = [r[field] for r in rows]
            require(frappe.db.count("Sales Invoice", {"name": ["in", names], "docstatus": status}) == count,
                    f"Expected {count} {field} records with docstatus {status}")
        notices = [r[k] for r in rows for k in ("house_notice","phase_notice","installment_notice") if r[k]]
        for status, count in (("Reported", 27), ("Confirmed", 17)):
            require(frappe.db.count(NOTICE, {"name":["in",notices], "status":status}) == count,
                    f"Expected {count} new {status} notices")
        require(frappe.db.count(HOUSE, {"name":["in",[r["gm"] for r in rows]], "docstatus":0}) == 30,
                "GM drafts missing")
        with as_user(report["users"]["sales"]):
            mine = {r["name"] for r in api.get_notices(scope="mine", company=COMPANY)["rows"]}
            require(set(notices) <= mine, "Sales cannot see all new notices in My notices")
    count, debit, credit = ledger()
    require(count and debit == credit, "Rehearsal ledger is out of balance")


def load_manifest():
    names = frappe.get_all("File", filters={"file_name": MANIFEST, "is_private": 1}, pluck="name", limit=2)
    require(len(names) <= 1, "Multiple rehearsal manifests found")
    return json.loads(frappe.get_doc("File", names[0]).get_content()) if names else None


def save_manifest(report):
    # File writes the content itself and tracks it for rollback. The legacy save_file helper
    # writes the blob first, which can cause File to treat its own filename as a collision.
    manifest = document("File", file_name=MANIFEST, content=json.dumps(report, indent=2).encode(), is_private=1)
    if manifest.file_name != MANIFEST:
        # The physical path can get a suffix if a failed previous attempt left an orphan blob.
        manifest.db_set("file_name", MANIFEST, update_modified=False)
    require(load_manifest() == report, "Cannot read back the private rehearsal manifest")


def main():
    import fcntl
    import pwd
    from frappe.utils.backups import new_backup
    require(os.geteuid() == pwd.getpwnam("frappe").pw_uid, "Use the rehearsal launcher")
    sites = BENCH / "sites"
    require(sites.resolve() == sites and (sites / SITE).resolve() == sites / SITE,
            "Unexpected rehearsal path")
    os.chdir(sites)
    with (sites / SITE / "locks" / "berjaya-december-training.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        frappe.init(site=SITE, sites_path=str(sites))
        try:
            require(frappe.conf.get("db_socket"), "Rehearsal site must use a private database socket")
            frappe.connect()
            check_target()
            frappe.set_user("Administrator")
            frappe.flags.mute_emails = True
            report = load_manifest()
            if report is not None:
                audit_cases(report, initial=False)
                print("Existing training release verified. Trainee progress preserved.")
            else:
                baseline()
                backup = new_backup(ignore_files=False, force=True)
                artifacts = {"database": backup.backup_path_db, "public files": backup.backup_path_files,
                             "private files": backup.backup_path_private_files, "site config": backup.backup_path_conf}
                require(all(path and Path(path).is_file() and Path(path).stat().st_size > 0
                            for path in artifacts.values()), "Incomplete rehearsal backup")
                for label, path in artifacts.items():
                    print(f"Rehearsal backup ({label}): {path}", flush=True)
                report = seed()
                audit_cases(report, initial=True)
                save_manifest(report)
                frappe.db.commit()
                print("Rehearsal training committed. Closing ledger:", report["debit"], "USD per side.")
                print("Opening cases: 30 house invoices, 30 GM drafts, 30 certified jobs, 20 submitted and 10 draft foundation invoices.")
            first, second, last = report["cases"][0], report["cases"][1], report["cases"][-1]
            print("Sales | Take payment |", last["house"])
            print("Finance | USD 300 installment notice |", second["installment_notice"])
            print("Finance | foundation invoice |", last["phase_invoice"])
            print("GM | agreement |", first["gm"])
            print("All case IDs | private File |", MANIFEST)
        except BaseException:
            if frappe.local.db:
                frappe.db.rollback()
            raise
        finally:
            frappe.destroy()


if __name__ == "__main__":
    main()
