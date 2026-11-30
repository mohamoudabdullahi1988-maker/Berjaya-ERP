# Berjaya work split v0.6

29 Nov 2026 · Version 0.6 · Direction from Mohamoud Abdullahi Sheikh. Replaces the work split of [v0.5](DECISIONS-AND-GATES_v0.5.md); G39 and every decision and gate in [v0.2](DECISIONS-AND-GATES_v0.2.md), [v0.3](DECISIONS-AND-GATES_v0.3.md) and [v0.4](DECISIONS-AND-GATES_v0.4.md) are unchanged.

## G47 · Claude Code takes over Codex's scope (29 Nov 2026)

Codex is no longer on the project. **Claude Code owns all Berjaya work**: the Berjaya Vue workspaces and Home, report queries and adapters, transaction shortcuts, the workflow window and the shared Desk entry, in addition to ERPNext Desk access and the native Projects/Tasks foundation for Construction. Both lanes of the [dashboard UX benchmark](BERJAYA-DASHBOARD-UX-BENCHMARK_v0.2.md) are Claude Code's.

Claude Code may run several Claude workers in parallel. Each works on its own `feature/<module>-<item>` branch from `develop` and its own PR (CLAUDE.md rule 5). The coordinating session reviews each branch, keeps the version and `CHANGELOG.md` in step, and merges one PR at a time when CI is green (G6).

Mohamoud / Sidra management still own business decisions and final approval. No business rule, posting gate or approval limit changes with this decision.

## G48 · The General Manager confirms signed agreements (29 Nov 2026)

Mohamoud, answering the staff survey (Salman Q5) and payment spec question P9. **Eng. Mohamed is the General Manager** and he confirms the signed agreements Sales prepares. The confirmation that decision D7 (issue #13) gave to the **Sidra Sales Manager** role moves to the **Sidra General Manager** role. This covers generated, registered External and imported contracts. Sales still prepares the contract. The validation gates, the `terms_approved_by` / `terms_approved_on` record and the frozen terms snapshot are unchanged. The title transfer's second Sales Manager check (SAL-18 / G12) is unchanged.

The General Manager also:

- **approves receipt corrections and reversals** (payment spec P4). No amount limits were given, so every correction goes to the General Manager;
- **decides how brokerage payments are accounted for** (payment spec P8). The rule itself is still to be supplied; nothing is built for it until then.

## G49 · Phone numbers in international form (29 Nov 2026)

Mohamoud. Somaliland phone numbers are stored as **+252…**, in existing records (one-time patch) and when records are saved. A local mobile number such as `063…` becomes `+25263…`. A number that does not fit the rule (another country, a landline, too short or long) is left unchanged and listed for review; it is never guessed. This lets the WhatsApp and Call buttons work. Details: `docs/PHONE-NUMBERS_v0.1.md`.

## G50 · Payment capture approved (29 Nov 2026)

Mohamoud approved the [payment capture spec](PAYMENT-CAPTURE_v0.2.md): Sales reports a payment notice; Finance prepares a **draft** ERPNext Payment Entry from it and submits it in ERPNext; a matching submission confirms the notice; Sales then gives the receipt (ERPNext's standard Payment Entry print format until Sidra supplies its own). Only the General Manager cancels a linked Payment Entry (G48). A notice waiting more than one business day needs attention. Unidentified money stays with Finance in ERPNext.

This is the first Berjaya code path that creates a Payment Entry. It creates **drafts only**, under the Finance user's own permissions; a voucher is posted only when Finance submits it in ERPNext, as today (G43). CLAUDE.md rule 3 is otherwise unchanged.

**Brokerage (P8):** **commission Sidra pays** to outside brokers or agents on its own sales is recorded as **a sales expense tied to cost of sales**, as Siham answered in the survey (Mohamoud, 29 Nov 2026). This does **not** cover fees Sidra **earns** when it brokers another owner's plot: that stays as the [draft brokerage spec](BROKERAGE_v0.1.md) and G28 describe, still to be approved. Nothing is built for either until the brokerage spec is approved.

## G51 · Sales sees balances through its agreements (29 Nov 2026)

Mohamoud. Sales roles have no read access to ERPNext Sales Invoices or Payment Entries, and none is added. Instead, Berjaya shows Sales the terms, outstanding amounts and allocated receipts of the invoices Finance has linked (G43) to an agreement the user can already open: on the customer answer card and when taking a payment. Sales still cannot open the Sales Invoice list or any other invoice.

## Language

Somali wording for reminders and messages is deferred (Mohamoud, 29 Nov 2026). Messages are in English for now; the single template place is kept so Somali can be added later.

## Work split

| Owner | Branch | Scope |
| --- | --- | --- |
| Claude Code | `feature/construction-pilot-projects` | Unchanged from v0.5 ([issue #15](https://github.com/mohamoudabdullahi1988-maker/Berjaya-ERP/issues/15)): populate the guarded test-site pilot and adopt fictional Construction jobs. |
| Claude Code | `feature/berjaya-live-workspaces` | Former Codex scope from v0.5: Berjaya Vue workspaces, workflow window, shared Desk entry and the fictional Investment presentation. |
| Claude Code | `feature/berjaya-customer-card`, `feature/berjaya-due-today`, `feature/berjaya-today` | First usability batch from the staff survey (21 Nov 2026), read-only: customer answer card with WhatsApp share, Due today list with WhatsApp click-to-chat, and a Today page per role. The plot or house number is shown beside the contract or job number. |
| Claude Code | `feature/sales-g48-gm-confirms`, `feature/crm-phone-international` | G48 confirmation role and G49 phone numbers. |
| Claude Code | `feature/docs-work-split-v0.6` | [Payment capture and Finance confirmation spec](PAYMENT-CAPTURE_v0.2.md), approved (G50). |
| Claude Code | `feature/installments-payment-notice` | Build G50: payment notice, Finance queue, draft Payment Entry, confirmation and receipt. |

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.6 | 29 Nov 2026 | G47: Codex retired; Claude Code owns all Berjaya work and may split it across parallel workers. G48: the General Manager confirms agreements, approves receipt corrections and decides brokerage accounting. G49: phone numbers in +252 form. Somali deferred. G50: payment capture approved; brokerage as a sales expense tied to cost of sales. G51: Sales sees balances through its agreements |
| 0.5 | 25 Nov 2026 | G39 and the Claude Code / Codex work split |
