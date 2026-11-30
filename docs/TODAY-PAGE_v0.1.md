# Berjaya Today page — v0.1

Version 0.1 · 29 Nov 2026 · design note for `/berjaya/today` (branch `feature/berjaya-today`).

## Purpose

One short page per person: what to do today. Staff asked for this in the 21 Nov 2026 survey
(Sales follow-ups and due dates, Finance's first three reports). It complements Home
(`DeliveryDashboard.vue`, UX-07) and My work (`/my-work`, UX-12); it does not replace either.

## What the user sees

A "Today" menu item right after Home. The page shows the date, a one-line summary ("4 things are
waiting for you."), a Company picker and up to four panels, in this order:

| Panel | Shown to | Items (each a count that opens the matching list) |
|---|---|---|
| My tasks | every staff user | Open ToDos assigned to you; those due today or earlier; the next five tasks with a link to their record |
| Approvals | whoever may approve each record | Contracts awaiting confirmation (submit permission on Sidra Sale Contract); quotation discounts to approve (Sales Manager: Sales-Manager-level discounts; General Manager: all; never your own quotation); construction stages to certify (Sidra Project Manager); BOQ revisions, variation orders (not your own) and inspection reports in draft (submit permission); Buyer KYC to verify (Sidra Sales Manager); KYC access requests pending (Sidra General Manager) |
| Sales | Sidra Sales User, Sidra Sales Manager | My open leads (Lead owner = you, status Lead/Open/Replied/Interested); reservations expiring in the next 3 days; issued quotations valid until the next 3 days; my draft contracts not yet confirmed; installments due today (from the Collections calendar, opens `/berjaya/collections`) |
| Finance | Sidra Finance Reviewer, Accounts User, Accounts Manager | Overdue invoice terms (opens Home's Overdue installments report); bank statement lines not yet matched (opens Cashbook & Reconciliation); shortcuts to Customer statement by contract, Overdue installments and Supplier balances on Home |

A readable zero is shown as "None" in a grey badge, so the person knows nothing is waiting.

Lead follow-up: ERPNext v16 Lead has no next-contact date. If a `contact_date` field exists on the
site, the item becomes "My leads to follow up" (date today or earlier); otherwise it lists your
open leads.

## Permissions

- Server method `sidra_realestate.api.today.get_today(company=None)`, GET, Sidra staff only
  (`staff_dashboard._staff_only`). A Company the user cannot see is refused (PermissionError).
- Every count is `frappe.get_list` under the user's role and User Permissions (`shell._count`), the
  native Accounts Receivable report through its report permission (`delivery_dashboard.overdue_term_rows`),
  the installment calendar (`staff_dashboard.get_installment_calendar`) or the work queue
  (`work_queue.get_queue`). Nothing uses `ignore_permissions`.
- A count the user cannot read is omitted, never sent as 0. A panel with nothing readable is
  omitted. The role gates on Sales and Finance only decide which panels are relevant; each item
  still needs its own read permission.
- Company scoping: every record type with a `company` field is filtered to the chosen Company.
  KYC, KYC access requests and ToDos have no Company and are not scoped. Installments due today and
  overdue terms need a Company and are omitted without one.

## Links

Items open the Desk list pre-filtered with the same filters as the count (as the old `/sidra` front
page did), or a Berjaya page where one exists (Collections, Cashbook, My work, Home reports). Berjaya
record lists do not yet accept filters in the URL, so pre-filtered lists open in Desk.

## Limits

- Read-only: no record is created or changed, no voucher posted, no approval given. Approving still
  happens on the record itself.
- No money amounts are shown; counts only. "Installments due today" is the agreed schedule, not a
  verified unpaid amount (same notice as Collections). Overdue terms come from posted invoices only.
- "Statement lines to match" counts submitted Bank Transactions with an unallocated amount for the
  Company; the cashbook API itself exposes no count.
- Construction stages to certify link to at most 100 jobs by name.
- Dates use Mogadishu time as the dashboards do; the overdue count uses the site date, as its report.

## Files

- `sidra_realestate/api/today.py` (API), `sidra_realestate/services/today.py` (pure rules)
- `sidra_realestate/api/delivery_dashboard.py`: `overdue_term_rows` extracted from
  `overdue_installments` (behaviour unchanged) so the count and the report share one source
- `frontend/src/pages/Today.vue`, `frontend/src/today.js`, route in `router.js`, menu item in `AppShell.vue`
- Tests: `sidra_realestate/api/test_today.py` (Frappe), `sidra_realestate/services/tests/test_engine_today.py`,
  `frontend/tests/today.test.mjs`

## Changes

| Version | Date | Change |
|---|---|---|
| v0.1 | 29 Nov 2026 | First version |
