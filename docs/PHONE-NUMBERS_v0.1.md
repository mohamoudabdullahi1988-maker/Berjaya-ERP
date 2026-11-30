# Phone numbers in international form v0.1

29 Nov 2026 · Implements decision G49 (Mohamoud, 29 Nov 2026). Document version 0.1. Recorded by Claude Code.

Berjaya's WhatsApp (click-to-chat) and Call buttons only work with international numbers. Somaliland mobile numbers are therefore stored as **+252** followed by the 9-digit national number, both for existing records (one-time patch) and whenever a record is saved.

## 1. The rule

One pure function, `normalise_phone` in `sidra_realestate/services/phone_numbers.py` (no Frappe import; tested by `services/tests/test_engine_phone_numbers.py`).

1. Spaces, dashes, dots and parentheses are ignored. A leading `+` is kept.
2. These forms are converted, giving `+252` and the 9-digit national number:

   | Typed | Stored |
   | --- | --- |
   | `+252 63 412 3456` | `+252634123456` |
   | `00252634123456` | `+252634123456` |
   | `252634123456` | `+252634123456` |
   | `0634123456`, `063 412 3456`, `(063) 412.3456` | `+252634123456` |
   | `634123456` | `+252634123456` |

3. Only when the national number starts with **6, 7 or 9** (mobile ranges).
4. Everything else is saved **exactly as typed** and never guessed:
   - other country codes (`+254…`, `+971…`): already international, kept;
   - landlines or other ranges (`0234123456`, `+252234123456`), too short or too long (`12345`), a trunk `0` after the code (`+2520634123456`), `00` with another country code, letters or extensions: left **for review**;
   - blank values.

The function returns the value to store, whether it changed, and a status (`converted`, `international`, `other_country`, `review`, `empty`).

## 2. Fields covered

| DocType | Fields |
| --- | --- |
| Contact | `mobile_no`, `phone`, and every Contact Phone row (`phone_nos.phone`) |
| Customer | `mobile_no` (and `phone` if the site's Customer has it) |
| Lead | `mobile_no`, `phone`, `whatsapp_no` |
| Sidra Customer KYC | `phone`, `guarantor_phone` |
| Sidra Sale Contract | `buyer_agent_phone`, and every Sidra Contract Party row (`parties.phone`) |

Fields a site's DocType does not have are skipped. Not covered: Address, Opportunity, Supplier and Employee phone fields (not part of G49), and other Sidra DocTypes, which hold no phone fields.

## 3. On save

`validate` hooks (`hooks.py` → `sidra_realestate/phone_hooks.py`) run after each DocType's own `validate`:

- A Contact's `mobile_no` / `phone` still equal their primary row (`is_primary_mobile_no` / `is_primary_phone`) after conversion.
- A verified Sidra Customer KYC is compared with its saved copy before the number is reformatted, so a format-only change does not send it back to Draft. A number the user actually changes still does.
- A number that cannot be converted is saved unchanged, with no error or warning: staff are never blocked.
- Contracts are converted when saved or submitted. Contracts confirmed before G49 are frozen and keep their numbers as signed; the patch converts draft contracts only (§4).

## 4. Existing records

Patch `sidra_realestate.patches.v0_5.set_international_phone_numbers` (runs once on `bench migrate`):

- Reads each DocType and child table in batches of 500 by name, so large tables are safe.
- Writes with `frappe.db.set_value(..., update_modified=False)`: no document events, notifications, Version rows or changed modified dates. Submitted and cancelled records of a submittable DocType (signed Sidra Sale Contracts and their party rows) are left exactly as signed; only drafts are converted.
- Idempotent: a converted value is already in `+252` form, so a rerun changes nothing.

**Seeing what was left for review.** The patch prints, per DocType, how many values were converted and the record name and field of each value left for review (for example `review: Lead CRM-LEAD-2026-00012 (phone)`, `review: Contact <contact name> (phone_nos.phone)`). Phone numbers themselves are never printed. Numbers with another country code are not listed: they already work. To see the list again later, an Administrator can run in `bench --site <site> console`:

```python
from sidra_realestate.patches.v0_5.set_international_phone_numbers import convert_existing, print_summary
print_summary(convert_existing())
```

This also converts any value still in a local form, which is safe for the same reasons.

## 5. Rollback

The original values are **not kept**. Keeping them would mean a second copy of customers' phone numbers; we prefer not to. The conversion only adds the country code and removes separators, so the national number is always visible in the stored value (`+252634123456` ↔ `0634123456`). To stop conversion on save, remove the `validate` entries marked G49 from `hooks.py`; stored values stay in `+252` form. Restoring exact original formatting would need a database backup taken before migrate.

## 6. Limits

- Numbers left for review need a person to correct them; nothing is guessed.
- Frontend (`frontend/src/channels.js`) is unchanged: it already shows WhatsApp only for numbers in `+` form, which converted numbers now are.
