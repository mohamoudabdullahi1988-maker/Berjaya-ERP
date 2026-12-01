# Sales editability in Berjaya

Version: v0.1
Date: 1 Dec 2026
Owner: OpenCode (implementation); Moi / Sidra management own business decisions and final approval

## Purpose

Decision G53 (`docs/DECISIONS-AND-GATES_v0.7.md`) asks for the existing read-only Berjaya screens to become editable, starting with Sales. This note records the first delivery: **Sidra Reservation** gets a Berjaya-native create screen, and **Sidra Sale Quotation** keeps and verifies its Berjaya create/edit screen. No Desk screen is needed for either task.

## Boundary

- Product name: **Berjaya**. Client/company name: **Sidra**. Brand: charcoal and terracotta.
- No Frappe or ERPNext core change. Everything is in the custom app `sidra_realestate`.
- No change to contract, money, discount, approval, posting or workflow rules.
- The transaction workflow remains a window opened from a saved record (G39/G46/G54). No right-hand workflow panel returns to lists or dashboards.

## Sidra Reservation

Sidra Reservation is deliberately a service-only DocType. Its controller refuses ordinary create/write calls, and its DocType grants no create or write permission. That protects the unit lock in `reserve_unit`: two users cannot reserve the same unit at once.

Therefore this delivery does **not** make the record itself a generic editable form. It adds `/berjaya/sales/reservations/new`, which:

1. Lists only units that are **Available** on the selected Company.
2. Lists customers the signed-in user may read.
3. Sends `unit_name`, `customer` and `days` to the existing whitelisted `sidra_realestate.services.reservations.reserve_unit`.
4. Opens the saved reservation's Berjaya detail page after the service returns.

The boot data now carries `lists.reservations.reserve`, computed from read access to reservations, units and customers **plus** the `Sidra Sales User` or `Sidra Sales Manager` role. The frontend uses that flag for the route guard and the **New reservation** button; the service still performs the authoritative checks, role test and row lock.

Cancel remains the existing record action. Direct create, direct edit, rename, duplicate and delete stay unavailable.

## Sidra Sale Quotation

The generic Berjaya form engine already serves `Sidra Sale Quotation` with create, edit, submit, cancel and the `approve_discount` action. This delivery verifies that path instead of adding a parallel form:

- The list shows **New** when the boot says the user may create; the form is the Berjaya `RecordEdit` page, not Desk.
- A draft shows **Edit** when the server form says the user may write it. An issued (submitted) quotation stays frozen.
- Unit and contract-profile pickers keep the server-provided filters.
- Discount approval remains a second-person action; it is never an editable field.

No value sent by the browser is trusted: `save_form` continues to check permissions, allowed fields, stale `expected_modified`, read-only rules and the DocType controller.

## Tests

- `sidra_realestate/api/test_berjaya_page.py`: Sales User and Sales Manager receive `reserve`; a project manager does not; DocType `create` remains false.
- `frontend/tests/browser.py`: synthetic flows cover the **New reservation** screen, quotation **New**, draft quotation **Edit**, and issued quotation with no Edit control, at desktop and phone widths.
- Existing reservation service and quotation form tests remain unchanged; they are the guard against weakening the unit lock or discount rule.

## Rollback

Revert the release commit. No migration, fixture, data change or site setting is added. Existing reservations and quotations are untouched.
