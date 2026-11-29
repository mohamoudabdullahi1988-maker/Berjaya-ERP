# Berjaya payment notices: backend v0.1

29 Nov 2026 · Version 0.1 · Builds decision **G50** ([payment capture spec v0.2](PAYMENT-CAPTURE_v0.2.md), approved by Mohamoud on 29 Nov 2026). Branch `feature/installments-payment-notice`.

This note describes what the backend does, who may do what, the one narrow permission exception and what a site needs on migrate. The Berjaya screens are built separately against the same API.

## 1. What was built

| Part | Where |
| --- | --- |
| DocType **Sidra Payment Notice** (Sidra Installments; `SPN-.YYYY.-.#####`; not submittable; track changes) and child **Sidra Payment Notice Event** | `sidra_installments/doctype/sidra_payment_notice*/` |
| Custom Field on Payment Entry: `sidra_payment_notice` (Link, read-only, no copy, indexed) | `services/payment_notices.py` `CUSTOM_FIELDS`, created by `ensure_payment_notice_fields` in `after_install` / `after_migrate` |
| Payment Entry events: `validate`, `before_submit`, `on_submit`, `before_cancel`, `on_cancel` | `payment_entry_hooks.py`, registered in `hooks.py` |
| Rules without Frappe: business days, matching, ZAAD/eDahab grouping, +252 WhatsApp number, receipt text | `services/payment_notice_rules.py` (tests: `services/tests/test_engine_payment_notices.py`) |
| Record rules, agreement and invoice lookups, draft preparation, transitions, permission hooks | `services/payment_notices.py` |
| Whitelisted API | `api/payment_notices.py` |
| Needs attention item | `api/attention.py` (`payment_notice_items`, `get_payment_notice_attention`) |

The notice is a working record, not money. Balances and statements still come only from ERPNext (G43).

## 2. Flow and statuses

| Step | Who | Call | Result |
| --- | --- | --- | --- |
| Find the agreement | Sales | `find_agreements(query)` | Readable confirmed contracts and approved jobs matching the customer's name, ID or mobile number, a plot / house number or the contract / job number; at most 20, each with its plot/house label |
| Choose the term | Sales | `get_payable_terms(agreement_doctype, agreement)` | Open terms of the agreement's **Finance-verified** invoices (`Sidra Agreement Invoice`), read under the user's permissions; otherwise `available: false` with a plain reason |
| Report | Sales | `report_payment(...)` | Notice saved, status **Reported**, not yet sent (`reported_on` empty, `submitted: false`) |
| Evidence | Sales | Frappe `upload_file` (doctype Sidra Payment Notice, field `evidence`, private) | File attached to the notice |
| Send | Sales | `submit_report(name)` | Requires a **private** file attached to the `evidence` field; sets `reported_on`, adds the *Reported* event (or *Re-reported* for a Returned notice) and puts it in the Finance queue |
| Prepare | Finance | `prepare_draft_payment(name)` | A **draft** Payment Entry (Receive, the customer, the notice amount, method, payer reference and date, one reference row to the invoice and term with the whole amount, `sidra_payment_notice` set), inserted under Finance's own permissions; event *Draft prepared*. A second call returns the same draft |
| Confirm | Finance, in ERPNext | Payment Entry submit | `before_submit` checks the entry against the notice; `on_submit` sets **Confirmed**, `payment_entry`, `confirmed_by`, `confirmed_on` and the *Confirmed* event |
| Return | Finance | `return_notice(name, reason)` | **Returned** with the reason; refused while a draft Payment Entry exists (delete the draft in ERPNext first) |
| Correct | Sales | `frappe.client.set_value` / form save, then `submit_report` | Allowed while Reported or Returned; refused once Confirmed and while a draft Payment Entry exists |
| Receipt | anyone who can read the notice | `download_receipt(name)`; `whatsapp` action in `get_notice` | PDF of the confirmed entry in ERPNext's **Standard** Payment Entry print format (P7); WhatsApp click-to-chat text (English; Somali deferred) |
| Reverse | General Manager, in ERPNext | Payment Entry cancel | `before_cancel` refuses anyone else; `on_cancel` sets the notice back to **Reported**, clears the entry and confirmation, restarts the waiting clock and adds *Entry cancelled* with the entry's name. Finance can then prepare a new draft |

A Payment Entry is refused at submission when it is not a Receive payment, or its Company, customer, paid amount, currency or mode of payment differ from the notice, or it does not allocate exactly the notice amount to the notice's invoice and term in a single row and nothing else. A notice has at most one Payment Entry that is not cancelled (checked on every Payment Entry save).

Report checks (every save by Sales): the agreement must be readable and eligible (confirmed contract; job Contracted / In Progress / On Hold / Completed / Defects Period); the invoice and term must be an open term of a Finance-verified invoice of that agreement as the reporter can read it; amount above zero and not above the term's current outstanding; date received not after today in Africa/Mogadishu; a mode of payment. Company, customer, currency and plot/house label are taken from the agreement and invoice, never from the form. The agreement cannot change after the notice is made.

Invoices: a term-based invoice (G43: named, distinct terms; *allocate payment based on payment terms* on its template) gives one choice per open term. An invoice with a single schedule row and no term-based allocation gives one "whole invoice" choice (`payment_term` empty). An invoice with several terms but no term-based allocation, or not in the customer's account currency, is not offered and the reason says why.

## 3. Permissions

| Role | Notice (DocType) | Actions |
| --- | --- | --- |
| Sidra Sales User | read, write, create — **own notices only** (`if_owner`) | report, send, correct |
| Sidra Sales Manager | read, write, create | report, send, correct |
| Sidra Finance Reviewer, Accounts User, Accounts Manager | read, write | prepare draft, return; confirm by submitting in ERPNext (needs ERPNext's own Payment Entry rights) |
| Sidra General Manager | read, write | cancel a linked Payment Entry in ERPNext (also needs ERPNext's cancel right on Payment Entry) |
| System Manager | read | — |

- No one may delete a notice.
- A user who cannot read the agreement cannot read or change its notices (`has_permission` hook); list views leave out notices of agreement types the user's roles cannot read at all (`permission_query_conditions`), and the API lists filter each row by the agreement's own read permission.
- `write` on the notice is only the door: the controller lets Sales change the report fields and nothing else. Status, history, confirmation and return fields are set by the server only (`flags.payment_notice_system` / `flags.reporting`, which a client cannot set). Finance saving a notice from a form is refused.
- Evidence is a private File attached to the notice, so Frappe serves it only to users who can read the notice.
- Role checks for the API: Sales = Sidra Sales User / Sidra Sales Manager; Finance = Sidra Finance Reviewer / Accounts User / Accounts Manager; General Manager = Sidra General Manager (Administrator also passes, for maintenance and tests).
- **Sales and Sales Invoice read.** `get_payable_terms` and the report checks read invoices under the reporter's own permissions, like the customer answer card. ERPNext does not give Sales roles Sales Invoice read, and G44 adds none, so on a standard site a Sales user sees "Your role does not include sales invoices." and cannot report until a Sales Invoice read rule is granted to the Sales roles. That grant is a permission decision for Sidra management; it is **not** made by this change.

### Narrow exception: the receipt

`download_receipt(name)` renders the notice's one **submitted** Payment Entry with ERPNext's **Standard** print format, for any user who can read the notice, even if their role cannot open Payment Entries. It is allowed only when the notice is Confirmed and the entry is submitted and links back to the notice. Print permission is lifted only around that one `frappe.get_print` call (`frappe.flags.ignore_print_permissions`, restored afterwards). Nothing else about the entry is returned and no other entry can be printed this way. Every other read and write runs under the user's own permissions, and no Berjaya code uses `ignore_permissions` for them.

## 4. Ledger boundary

Berjaya inserts draft Payment Entries only and never submits or cancels one. The tests assert the GL Entry count is unchanged from report through prepared draft. Submission (posting) and cancellation are Finance's and the General Manager's own actions in ERPNext, under ERPNext's controls, as G43 and G50 decide. Unidentified money stays in ERPNext (P6).

## 5. Needs attention (P5)

A notice sent to Finance and still **Reported** needs attention once it has waited **more than one business day**: business days are counted from the day after it was sent (or re-sent, or its entry cancelled) up to today, in Africa/Mogadishu dates, skipping the dates in the Company's default Holiday List (which includes its weekly offs). With no Holiday List every day counts. Example: sent Monday, no Holiday List — Tuesday is one business day (not yet), Wednesday is two (needs attention).

`attention.payment_notice_items(company)` returns items in the UX-12 shape (`id`, `reference`, `doctype` = Sidra Payment Notice, `title`, `priority`, `priority_label`, `impact`, `owner`, `due_date`, `next_action`, `drilldown.path` = `/berjaya/payments/<name>`, `assigned_to`, `assigned_names`) for Finance roles only; Assign, Snooze and Resolve accept the notice DocType. `get_payment_notice_attention(company)` returns them on their own. Merging them into Home's Needs attention list (`executive_dashboard.executive_snapshot` decisions) is left to the integrator, because that file is being changed in another branch.

## 6. API (as built)

All under `sidra_realestate.api.payment_notices`.

| Method | HTTP | Returns |
| --- | --- | --- |
| `find_agreements(query)` | GET | `{rows: [{agreement_doctype, agreement, unit_label, customer, customer_name, company, status}]}` |
| `get_payable_terms(agreement_doctype, agreement)` | GET | `{available, reason, currency, terms: [{sales_invoice, payment_term, due_date, outstanding, invoice_outstanding}]}`; amounts are exact decimal strings |
| `report_payment(agreement_doctype, agreement, sales_invoice, payment_term, amount, mode_of_payment, payer_reference, received_on)` | POST | `{name}` |
| `submit_report(name)` | POST | `{name, status}` |
| `get_notices(scope, company=None, status=None)` | GET | `{rows, groups}`; `scope` = `mine` (own notices) / `queue` (Finance only: sent, Reported, oldest first) / `all`; `groups` only for `queue`: `[{mode_of_payment, day, currency, count, total, names}]` for ZAAD / eDahab |
| `get_notice(name)` | GET | row fields + `evidence`, `confirmed_by`, `confirmed_on`, `owner`, `modified`, `events: [{event, user, at, payment_entry, note}]`, `actions` |
| `prepare_draft_payment(name)` | POST | `{payment_entry, desk_url}` |
| `return_notice(name, reason)` | POST | `{name, status}` |
| `download_receipt(name)` | GET | PDF download |

Row fields: `name, agreement_doctype, agreement, unit_label, customer, customer_name, company, sales_invoice, payment_term, amount, currency, mode_of_payment, payer_reference, received_on, status, submitted, reported_by, reported_on, payment_entry, return_reason, is_batch, waiting_business_days, needs_attention`.

`actions` is a list of objects `{action, ...}`: `edit`; `submit` (send, or send again after a return — an addition to the contract); `prepare_draft`; `open_draft` with `payment_entry` and `desk_url`; `return`; `receipt` with `url`; `whatsapp` with `phone` (+252 form), `text` and `url` (`https://wa.me/<digits>?text=…`), only when Confirmed and the customer's mobile number is readable and already in +252 form.

## 7. Migration

`bench migrate` creates both DocTypes; `after_migrate` then creates the Payment Entry Custom Field (`ensure_payment_notice_fields`, idempotent, as the app already does for its other Custom Fields). No data patch is needed: there are no existing notices.

## 8. Limits

- Payments in a currency other than the customer's account currency, or into a bank / cash account in another currency, are not prepared by Berjaya; Finance records them in ERPNext.
- The Mode of Payment's default account for the Company is used for the draft; without one, ERPNext's Company default bank / cash account is used and Finance can change it before submitting.
- A notice records one term of one invoice. A payment covering several terms is reported as several notices.

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.1 | 29 Nov 2026 | First backend for G50: notice, Payment Entry link and checks, Finance queue, draft preparation, receipt, Needs attention |
