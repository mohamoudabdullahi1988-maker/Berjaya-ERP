# Due today, with WhatsApp reminders by hand — v0.1

Version 0.1, 29 Nov 2026. Design note for the "Due today" section of the Berjaya Collections page.

## Why

Staff survey (21 Nov 2026): Sales want installment reminders to go by WhatsApp on the due date;
Finance identify payments by plot or house number. Automatic sending is not built and would need
a WhatsApp business channel that Sidra has not chosen. This gives staff a one-tap list now.

## What the user sees

On **Collections** (`/berjaya/collections`), above the month calendar, a **Due today** section
with three tabs:

| Tab | API window | Dates (Africa/Mogadishu) |
|---|---|---|
| Today | `today` | today |
| Last 7 days | `overdue_7` | the 7 days before today (today excluded) |
| Next 7 days | `next_7` | the 7 days after today (today excluded) |

Rows are grouped by due date, each reading for example
`Plot H-112 · SSC-2026-00001 · Buyer name · USD 250.00 due 29 Nov`, with buttons:

- **Open contract** — the Berjaya contract page.
- **Call** — `tel:` link, when the number is unambiguous.
- **WhatsApp** — `https://wa.me/<digits>?text=<reminder>`; opens WhatsApp with the reminder filled
  in. Staff read it and press send themselves. Berjaya sends nothing and records nothing.

When there is no usable number the row says why (no primary contact, contact not readable,
contact unsubscribed, or the number has no country code).

## Server: `sidra_realestate.api.due_today.get_due_list(company, day=None, window="today")`

GET, read-only. Same scope as `staff_dashboard.get_installment_calendar`:

- Sidra staff or System Manager only; the Company must be one the user can see (`_companies`,
  Company User Permissions apply), otherwise `PermissionError`.
- No read access to Sidra Sale Contract → `available: false` with a reason, no rows.
- Contracts: readable (`frappe.get_list`), submitted, `contract_type` Installment, the Company's
  currency, `signed_on` on or before today in Africa/Mogadishu. Draft, cancelled and
  future-signed contracts are excluded.
- Schedule rows (`Sidra Installment Line`, `schedule`) and unit rows (`Sidra Contract Unit`) only of
  those contracts.
- `day` (YYYY-MM-DD) moves the window anchor; it defaults to today in Africa/Mogadishu. The
  signed-on rule always uses the real business day.
- Buyer name: `Customer.customer_name` through `frappe.get_list`; when the Customer is not
  readable the row shows the Customer ID already on the contract.
- Contact: the Customer's primary Contact, or its only linked Contact; several linked Contacts and
  no primary give no number (no guessing). The Contact is read through `frappe.get_list`, so an
  unreadable Contact gives `contact.available: false` with a reason and no number fields. An
  unsubscribed Contact gives no number.

Each row: `id`, `contract_id`, `external_reference`, `customer`, `customer_display`, `units`
(`unit`, `unit_type`), `unit_label`, `due_date`, `date_state`, `amount`, `currency`, `row_type`,
`contact` (`available`, `reason` or `name`, `mobile_no`, `phone`).

Response also carries `company_display` (the business name used in the reminder), `window`,
`day`, `today`, `start`, `end`, `summary` (`count`, exact `amount`; null when any row amount is
unknown), `basis: "gross_schedule"`, `allocation_available: false` and a `notice`.

## Money

Amounts are agreed schedule amounts (gross schedule). Payments are not yet allocated to
installments (D8; Finance gate), so no row is called unpaid or overdue, the response says
`allocation_available: false`, and the reminder text says "If you have already paid … please
ignore this message". "Last 7 days" lists passed dates, not verified arrears. A missing or invalid
amount is shown as unavailable, never zero. Nothing is posted, allocated or penalised (rule 3).

## Numbers and the reminder text (`frontend/src/due-today.js`)

- Numbers use the existing `channels.js` rules: spaces, dots, dashes and brackets removed, `00`
  read as `+`. **Call** needs 7–15 digits not starting with 0. **WhatsApp** needs the international
  form (`+252…`); a local number gets no WhatsApp button.
- The reminder wording lives in one place, `TEMPLATES` in `due-today.js`, one entry per language
  and date state (date passed, today, upcoming). Only English exists. Somali wording is added
  there once Sidra supplies it; it is not invented.

## Limits

- No automatic sending, no scheduler job, no message log. A WhatsApp Business channel would need a
  separate decision.
- One Company and its currency at a time, as the calendar.
- Rows are not limited; the windows are a few days long.

## Tests

- `sidra_realestate/services/tests/test_engine_due_today.py` — windows, edges across month and year
  ends, day parsing, exact amounts, contact choice (runs without Frappe).
- `sidra_realestate/api/test_due_today.py` — Frappe integration: Mogadishu windows and edges, parity
  with the calendar for today, draft / cancelled / future-signed excluded, foreign Company and
  roles refused, contact hidden when unreadable, unsubscribed or ambiguous.
- `frontend/tests/due-today.test.mjs` — row text, number normalising, WhatsApp link and reminder
  text, grouping.
