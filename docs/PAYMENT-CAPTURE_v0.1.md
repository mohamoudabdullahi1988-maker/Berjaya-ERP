# Berjaya payment capture and Finance confirmation v0.1

29 Nov 2026 · Version 0.1 · **Draft for approval** by Mohamoud. Nothing here is built until it is approved (CLAUDE.md rules 1–3). Builds on G35 (down payment before a plot hold), G43 (verified ERPNext invoice links; Finance records payments in ERPNext) and the staff survey of 21 Nov 2026 ([v0.3](DECISIONS-AND-GATES_v0.3.md), "Sidra feedback").

## 1. Problem

The survey shows how a payment moves today:

1. The customer pays by Cash, Bank, ZAAD or eDahab and tells Sales.
2. Sales (Salman) identifies the customer by **name or phone**; Finance (Siham) identifies the balance by **plot, project or house number**.
3. The customer chooses which installment a partial payment covers.
4. Finance reconciles: bank items one by one against evidence, ZAAD/eDahab in daily batches.
5. Sales issues the receipt only **after Finance confirms**.
6. A correction or reversal is authorised by an approver assigned by amount or type.

Steps 1–5 happen over WhatsApp and phone between the two people. Nothing records that a payment was reported, by whom, against which agreement, or how long it waited.

## 2. Proposal in one line

Sales records a **payment notice**: what the customer says they paid, against which agreement and term, with the evidence. Finance confirms it by linking the ERPNext Payment Entry that Finance posts under the existing controls. Sales then sends the receipt. Berjaya posts nothing itself.

## 3. Flow

| Step | Who | What happens in Berjaya | Ledger effect |
| --- | --- | --- | --- |
| 1. Find | Sales | One search by name, phone, plot, house or contract number opens the customer card: every agreement with its plot/house and contract number, verified balance and next term (read-only; customer answer card). | None |
| 2. Report | Sales | **New payment notice**: agreement, the customer-chosen ERPNext payment term (G43), amount, method (Cash / Bank / ZAAD / eDahab), payer reference, date received, evidence (photo, screenshot or PDF, private). Status **Reported**. | None |
| 3. Queue | Finance | Finance sees notices waiting, bank notices one by one and ZAAD/eDahab grouped by method and day, oldest first, with the evidence beside each. | None |
| 4. Confirm | Finance | Finance posts the Payment Entry in ERPNext as today, allocated to the linked invoice and the chosen term, then links it to the notice. Berjaya checks that it is submitted and that its Company, customer, amount, method and allocation match the notice. Status **Confirmed**. | Only Finance's own ERPNext Payment Entry |
| 5. Return | Finance | When the payment cannot be found or does not match, Finance returns the notice with a reason. Status **Returned**; Sales sees the reason. | None |
| 6. Receipt | Sales | For a confirmed notice, Sales prints or sends the Sidra receipt for that Payment Entry (PDF, or a WhatsApp click-to-chat message with the amount, contract and remaining balance). | None |
| 7. Correct | Approver | A confirmed notice is never edited. Corrections follow ERPNext cancel-and-amend of the Payment Entry by Finance; the notice records the cancelled and replacing entries. | Finance's ERPNext actions only |

The notice is a working record, not money. Balances and statements come only from ERPNext (G43).

## 4. What stays the same

- ERPNext remains the only ledger. Berjaya creates and submits no Payment Entry, Journal Entry or invoice.
- G35: a plot is held only on a Finance-verified ERPNext receipt. A notice in Reported status does not hold a plot.
- G43: Finance verifies invoice links; partial receipts use the customer-specified term; unallocated receipts stay outside statements.
- P0 boundary (SRS v2.0 §3.3, §3.4, §9): no penalties, refunds or title transfers.

## 5. Decisions needed from Mohamoud

| # | Question | Options |
| --- | --- | --- |
| P1 | Approve the payment notice record and flow above? | Approve / change / reject |
| P2 | Who may report a payment? | Sales User and Sales Manager (proposed) / also Finance / others |
| P3 | Should Berjaya pre-fill a **draft** ERPNext Payment Entry from the notice for Finance to review and submit in ERPNext? | No, Finance enters it as today (proposed for P0) / Yes, draft only |
| P4 | Receipt corrections and reversals: who approves, by amount or type? Siham answered "an assigned approver based on amount or type", but the limits are not written. | Supply the roles and amount limits |
| P5 | How long may a notice stay Reported before it shows in Needs attention? | 1 business day (proposed) / other |
| P6 | Is a payment that cannot be matched to an agreement (unidentified money) reported here? | No, Finance handles it in ERPNext (proposed) / Yes, as "Unidentified" |
| P7 | Receipt wording and layout: Sidra's approved receipt text in Somali and English. | Sidra supplies the wording; none is invented |
| P8 | Brokerage payments: Salman said the last one "was used for office expenses"; Siham records brokerage as a sales expense tied to cost of sales. Both differ from the draft [brokerage spec](BROKERAGE_v0.1.md) and G28. Out of scope here until decided. | Separate `spec-question` |
| P9 | Salman described Eng. Mohamed confirming signed agreements; D7 names the Sales Manager. Which role confirms? Affects who sees agreements to confirm on the Today page, not this flow. | Separate `spec-question` |

## 6. Acceptance once approved

- A notice cannot be confirmed with a Payment Entry that is draft, cancelled, for another Company or customer, or allocated to an invoice not linked to the notice's agreement.
- Two agreements of one fictional customer keep separate notices and balances.
- Sales cannot confirm; Finance cannot edit a confirmed notice; evidence is private and readable only by those who can read the agreement.
- No GL Entry is created by any Berjaya code path (test asserts GL count unchanged).
- Tests use fictional customers only.

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.1 | 29 Nov 2026 | First draft from the 21 Nov 2026 staff survey, for approval |
