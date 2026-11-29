# Berjaya payment capture and Finance confirmation v0.2

29 Nov 2026 · Version 0.2 · **Approved** by Mohamoud on 29 Nov 2026 (decision G50; answers in §5). Builds on G35 (down payment before a plot hold), G43 (verified ERPNext invoice links; Finance records payments in ERPNext) and the staff survey of 21 Nov 2026 ([v0.3](DECISIONS-AND-GATES_v0.3.md), "Sidra feedback").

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
| 4. Confirm | Finance | Finance opens the notice and chooses **Prepare draft payment** (P3): Berjaya creates a **draft** ERPNext Payment Entry, under Finance's own permissions, allocated to the linked invoice and the chosen term, and linked to the notice. Finance checks it against the bank or mobile-money record and **submits it in ERPNext**. On submission Berjaya checks that its Company, customer, amount, method and allocation match the notice; if they do, the notice becomes **Confirmed**, otherwise submission is refused with the reason. | Only Finance's own submission in ERPNext |
| 5. Return | Finance | When the payment cannot be found or does not match, Finance returns the notice with a reason. Status **Returned**; Sales sees the reason. | None |
| 6. Receipt | Sales | For a confirmed notice, Sales prints the receipt for that Payment Entry with ERPNext's standard Payment Entry print format (P7, until Sidra supplies its own), as PDF, or sends a WhatsApp click-to-chat message with the amount, contract and remaining balance. | None |
| 7. Correct | General Manager (G48) | A confirmed notice is never edited. Only the General Manager may cancel a Payment Entry linked to a notice (P4); the notice goes back to **Reported**, keeps the cancelled entry in its history and can be confirmed again with a new entry. | ERPNext cancellation by the General Manager |

The notice is a working record, not money. Balances and statements come only from ERPNext (G43).

## 4. What stays the same

- ERPNext remains the only ledger. Berjaya creates and submits no Payment Entry, Journal Entry or invoice.
- G35: a plot is held only on a Finance-verified ERPNext receipt. A notice in Reported status does not hold a plot.
- G43: Finance verifies invoice links; partial receipts use the customer-specified term; unallocated receipts stay outside statements.
- P0 boundary (SRS v2.0 §3.3, §3.4, §9): no penalties, refunds or title transfers.

## 5. Decisions (Mohamoud, 29 Nov 2026)

| # | Question | Decision |
| --- | --- | --- |
| P1 | The payment notice record and flow | **Approved** |
| P2 | Who may report a payment | **Sales**: Sidra Sales User and Sidra Sales Manager. Finance does not report notices |
| P3 | Pre-fill a draft ERPNext Payment Entry | **Yes, draft only.** Finance prepares it from the notice and submits it in ERPNext; Berjaya never submits it |
| P4 | Who approves corrections and reversals | The **General Manager**, every one, no amount limits (G48) |
| P5 | When a waiting notice needs attention | After **1 business day** in Reported. Business days follow the Company's default Holiday List; with none set, every day counts |
| P6 | Unidentified money as a notice | **No.** Finance handles it in ERPNext |
| P7 | Receipt wording and layout | **ERPNext's standard Payment Entry print format for now**, until Sidra supplies its own; no wording is invented |
| P8 | How brokerage payments are recorded | **Commission Sidra pays** to brokers on its own sales: a sales expense tied to cost of sales (Siham's answer). Fees Sidra earns as a broker are not covered. Not part of this flow (see G50) |
| P9 | Who confirms signed agreements | The **General Manager** (G48) |

## 6. Acceptance

- A notice cannot be confirmed with a Payment Entry that is draft, cancelled, for another Company or customer, or allocated to an invoice not linked to the notice's agreement.
- Two agreements of one fictional customer keep separate notices and balances.
- Sales cannot confirm; Finance cannot edit a confirmed notice; evidence is private and readable only by those who can read the agreement.
- No GL Entry is created by any Berjaya code path: Berjaya creates only draft Payment Entries (test asserts GL count unchanged).
- Only Sales may report; only Finance may prepare the draft or return a notice; only the General Manager may cancel a linked Payment Entry.
- A notice Reported for more than 1 business day appears in Needs attention.
- Tests use fictional customers only.

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.2 | 29 Nov 2026 | Approved (G50): P1–P3 and P5–P8 answered; Berjaya prepares draft Payment Entries; standard print format for receipts; the General Manager alone cancels linked entries |
| 0.1 | 29 Nov 2026 | First draft from the 21 Nov 2026 staff survey, for approval. P4 and P9 decided and P8's owner named (G48); Somali deferred |
