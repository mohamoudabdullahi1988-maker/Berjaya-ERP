# Berjaya payment notice screens v0.1

29 Nov 2026 · Version 0.1 · Screens for decision G50 ([payment capture v0.2](PAYMENT-CAPTURE_v0.2.md)). The server side (DocType `Sidra Payment Notice`, `api/payment_notices.py`, Payment Entry hooks) is described there and in its own PR; this note covers only what the Berjaya frontend shows.

## Screens

| Route | Who | What it does |
| --- | --- | --- |
| `/berjaya/payments` | Sales, Finance, management | Tabs **My payments** (scope `mine`), **Finance queue** (scope `queue`) and **All** (scope `all`). Each row: plot/house · contract or job · customer · amount · method · day received, with a status chip and a "Waiting N business days" badge when the server marks `needs_attention`. In the queue, ZAAD and eDahab notices are folded into one expandable line per method and day (count and total from the server); Bank and Cash stay one by one, oldest first. |
| `/berjaya/payments/new` | Sales | Step 1: one search box (name, phone, plot/house, contract number) → `find_agreements`. Step 2: the payable terms of the agreement's Finance-verified invoices (`get_payable_terms`); when unavailable, the server's reason. Step 3: amount (defaults to the term outstanding), method, payer reference, date received (defaults to today in Africa/Mogadishu), evidence (photo, screenshot or PDF; phones open the camera). Sending calls `report_payment`, uploads the evidence privately to the notice's `evidence` field with Frappe's `upload_file`, then `submit_report`. `?agreement_doctype=&agreement=` skips step 1. `?edit=<notice>` changes a Reported or Returned notice and sends it again. |
| `/berjaya/payments/<notice>` | Anyone who can read the notice | Status, figures, evidence link, return reason, history, and only the buttons the server lists in `actions`: Edit; Prepare draft payment, then **Open draft in ERPNext** (new tab, "Check it and submit it in ERPNext"); Return to Sales (reason required); Download receipt (ERPNext's standard Payment Entry print format); Send receipt on WhatsApp. |

Entry points: **Take payment** in the Collections page header and **Payments** under Real Estate in the menu (shown to users who can open Collections).

## Permissions

The screens decide nothing; every call is checked by the server.

- Tabs: a tab whose scope the server refuses (PermissionError) is hidden and the next tab is shown. When the boot data carries `lists.payment_notices`, **My payments** and **Take payment** are shown only with its create permission (Sales); without that key both are shown and the server refuses non-Sales users.
- Buttons on a notice come only from the server's `actions`.
- WhatsApp: a click-to-chat link (`https://wa.me/<digits>?text=…`) is offered only for a Confirmed notice with a Payment Entry and a customer number already in international form (`channels.js` rule). No number is guessed. Message (English): Company name from the record, "Payment received: <amount> for <contract> (<plot/house>).", "Receipt number: <Payment Entry>", "Thank you."

## Errors and typed data

Every field keeps what was typed when anything fails. If the notice was saved but the evidence upload or `submit_report` failed, the next send updates that same notice (no second notice) and retries only the missing steps. Amount checks on the page (more than zero, not above the term outstanding, at most two decimals) and the date check (not in the future) repeat the server's rules for quicker feedback; the server remains the authority.

## Limits

- Berjaya posts nothing: no Payment Entry is submitted from these screens, and no balance is computed.
- Editing uses Frappe's `frappe.client.set_value` on the notice, then `submit_report` again; the notice's own server rules refuse changes once Confirmed.
- Modes of payment are read from ERPNext's enabled Modes of Payment; if they cannot be read, the page offers Cash, Bank, ZAAD and eDahab and the server checks the choice.

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.1 | 29 Nov 2026 | First version: payments list and Finance queue, take payment, notice page |
