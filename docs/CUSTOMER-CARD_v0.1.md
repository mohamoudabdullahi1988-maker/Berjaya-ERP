# Customer answer card — v0.1

Version 0.1 · 29 Nov 2026 · read-only feature, no posting (CLAUDE.md rule 3).

## Why

Staff survey, 21 Nov 2026: customers phone or message Sales asking *what do I owe, when is the
next payment, did you get my money, how is my house?*. Finance identifies payments by plot, project
or house number. The card answers all four questions from one place, and always shows the plot or
house number beside the contract or job number so Sales and Finance quote the same reference.

## Where

At the top of the Customer record page in Berjaya (`/berjaya/…/customers/<name>`), above the
record's actions. Component `frontend/src/components/CustomerCard.vue`, mounted by
`pages/RecordDetail.vue` for the `customers` record type only.

## What it shows

One row per agreement the user can read, newest first:

    Plot H-112 · SSC-2026-00057 · Installment · Confirmed

| Line | Sale contract | Construction job |
|---|---|---|
| Reference | Contract units (`Sidra Contract Unit`: unit type + unit code) | `plot_number` ("Plot …"), else `site_location` |
| Status | Draft / Confirmed (docstatus); cancelled contracts are not listed | Job status; cancelled jobs are not listed |
| Agreed value | `agreed_price` | `current_contract_value`, only once a quotation is approved |
| Remaining balance | Finance-verified invoice links only (below) | same |
| Next payment | First `Sidra Installment Line` due on or after today | not applicable (milestone billing) |
| Scheduled before today | Count and scheduled total of earlier rows; never called unpaid | — |
| Last receipt | Latest submitted receipt allocated to the linked invoices | same |
| House progress | — | Average recorded stage completion, current stage (first not Completed), latest certified stage and date |

"Today" is the Africa/Mogadishu business date (`executive_dashboard.snapshot_time`), the same
date the dashboards use.

## Money sources

Remaining balance and last receipt come only from `services.agreement_invoices.account_statement`
— the same permission-checked source as the Delivery dashboard's *ERPNext invoices and receipts*
panel (`AgreementAccounting.vue`, v0.1.66/67): submitted Sales Invoices linked to the agreement in
`Sidra Agreement Invoice` by an Accounts Manager, and the Payment Entry allocations against them.
Nothing is computed from the schedule. When the source is not available the value is `null` with a
plain reason:

- the role cannot read Sales Invoices / Payment Entries;
- no Finance-verified invoice is linked yet (the usual case before Finance links one);
- the contract is not confirmed, or the job has no approved construction contract;
- linked invoices are in more than one currency, or an outstanding amount is missing.

The card never shows zero for something unknown. Schedule rows due before today are reported as
*scheduled*, and the card says the balance is where to see what is still owed.

## Send on WhatsApp

The user chooses an agreement (radio button) and taps **Send on WhatsApp**. This opens
`https://wa.me/<digits>?text=…` in WhatsApp with a short message, for example:

    Hello Amina. This is Sidra Homes about Plot H-112 (SSC-2026-00057).
    Remaining balance: USD 4,500.00.
    Next payment: USD 500.00 due on 5 Dec 2026.
    Thank you.

- The message names the business (the agreement's Company), not the software.
- Only available figures are included; there is no "Unavailable" text and no zero.
- For a construction job it adds "House progress: 70%, current stage Structure." when recorded.
- The number is the customer's primary Contact `mobile_no` (else `phone`), or the Customer's
  `mobile_no` when no primary Contact is set. It must already be in international form (`+252…`
  or `00252…`); a local number is not guessed and the button is not shown. An unsubscribed
  Contact gets no button.
- Nothing is sent by Berjaya, stored or synced; the user checks and sends it in WhatsApp.

Pure helpers: `frontend/src/customer-card.js` (title, message, link) and the shared normaliser
`dialNumber` / `whatsappDigits` in `frontend/src/channels.js` (also used by `contactLinks`).

## Permissions

API: `sidra_realestate.api.customer_card.get_customer_card(customer)` (GET, read only).

- The Customer must be readable (`record_extras._record`), otherwise `PermissionError`.
- Agreements are listed with `frappe.get_list` (role permissions and User Permissions apply), then
  each record is re-checked with its own read permission and field-level read permissions are
  applied. An agreement the user cannot read is left out.
- A role that cannot read sale contracts or construction jobs gets that group listed in
  `unavailable` with a reason, not an empty list.
- Schedule, units and stages are used only when their table's permission level is readable.
- The primary Contact is read only with Contact read permission.
- No read uses `ignore_permissions`. Nothing is written, posted or allocated.

## Limits

- Up to 50 agreements of each type per customer (`truncated` tells the page when there are more).
- No per-installment paid/unpaid status: that needs the receipt-to-installment mapping, which is
  not approved for the P0 prototype. Balance is per agreement, from linked invoices.
- Construction payments are stage milestones; the card does not show a "next due" for jobs.
- WhatsApp is click-to-chat only (no API, no token, no delivery record).

## Tests

- `sidra_realestate/api/test_customer_card.py` (Frappe integration): Customer read required,
  next due chosen on/after a pinned business date, null balance without a verified link,
  balance and last receipt taken from the account statement, unreadable contract left out,
  construction stage progress and latest certificate, primary contact number.
- `frontend/tests/customer-card.test.mjs` (node): title, number normalising, message text with
  and without figures, link encoding, and unchanged `contactLinks` behaviour.

## Sales access to balances (decision G51, 29 Nov 2026)

Balance and last receipt are read through the agreement: once the user can read the contract or job, its own Finance-verified invoice links and the receipts allocated to them are read for it (`account_statement(doc, through_agreement=True)`). Sales sees its customers' balances without read access to Sales Invoice or Payment Entry. The dashboard's statement panel keeps reading with the user's own permissions.
