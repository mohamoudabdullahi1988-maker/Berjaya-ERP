# G48: the General Manager confirms sale contracts, v0.1

Version 0.1, 29 Nov 2026. Branch `feature/sales-g48-gm-confirms`.

## Decision

Decision G48 (29 Nov 2026, Mohamoud): Sidra's signed agreements are confirmed by Eng. Mohamed,
the General Manager. The confirmation that decision D7 (issue #13) gave to the **Sidra Sales
Manager** role moves to the **Sidra General Manager** role. Sales still prepares the contract.

Unchanged: every confirmation gate (legal hold, KYC for generated contracts, G35 down payment,
schedule checks and tolerance, External reference, signed copy, notary and parties), the
`terms_approved_by` / `terms_approved_on` record and the frozen `terms_snapshot`. Also unchanged:
KYC verification by a Sales Manager (SAL-07 / G12), the second Sales Manager who confirms a title
transfer's final payment (SAL-18 / G12), and discount approvals.

## Permissions on Sidra Sale Contract (permlevel 0)

| Role | Before | After |
|---|---|---|
| Sidra Sales Manager | read, write, create, submit, report, export, print, email, share | read, write, create, report, export, print, email, share |
| Sidra General Manager | read, report, export, print, email | read, **write**, **submit**, report, export, print, email |
| Sidra Sales User | read, write, create, report, export, print, email, share | unchanged |
| Sidra Finance Reviewer, System Manager | read, report, export, print, email | unchanged |

The General Manager also needs `write` because Frappe checks write permission whenever a document
is saved, including at submission. That right means the General Manager can also edit a draft
contract. No role has cancel or amend (cancellation stays refused by the controller).

`submit` is DocType-wide, so the move covers every contract type: registered (External)
installment contracts, generated installment contracts and cash contracts.

## Places changed

- `sidra_sales/doctype/sidra_sale_contract/sidra_sale_contract.json`: the permission rows above;
  `modified` advanced so the DocType syncs on migrate.
- `sidra_sales/doctype/sidra_sale_contract/sidra_sale_contract.py`: module and
  `record_confirmation` docstrings cite D7 as amended by G48. No logic change.
- `api/workflow.py`: `APPROVER_ROLE` is now Sidra General Manager (stage 5 "Terms approval
  (General Manager)", "Awaiting confirmation by a Sidra General Manager."). KYC verification uses
  a new `KYC_VERIFIER_ROLE` (Sidra Sales Manager), which `APPROVER_ROLE` had served before.
- `api/contract_registration.py`: docstrings; `confirm_registration` still relies on submit
  permission, which now only the General Manager holds.
- `sidra_sales/doctype/sidra_contract_import/sidra_contract_import.py`: docstring. Imports still
  create drafts only; the General Manager confirms them.
- `demo.py`: the demo registered contracts are confirmed as `demo.gm@example.com` (was
  `demo.manager@example.com`). Amounts and dates unchanged.
- Frontend: `src/workflow.js` and `src/pages/ContractDetail.vue` comments; the stage label in
  `tests/workflow.test.mjs` and `tests/browser.py`. The label itself comes from the server.
- `patches/v0_4/move_contract_confirmation_to_gm.py` (registered in `patches.txt`).

## Migration effect

- Sites using the DocType's own permissions: the JSON sync on `bench migrate` applies the new rows.
- Sites where the DocType's permissions were customised (Custom DocPerm rows exist): Frappe ignores
  the JSON rows there, so the patch removes `submit` from the Sales Manager rows and gives the
  General Manager read, write and submit. Idempotent; does nothing without Custom DocPerm rows.
- Contracts already confirmed keep their recorded approver; nothing is re-confirmed or rewritten.
- On a demo site whose demo contracts already exist, `create_demo_data` does not recreate them, so
  they keep `demo.manager` as approver until the demo data is reloaded on a fresh site.

## Follow-ups for the integrator (not changed here)

- `docs/DEMO-SCRIPT_v0.2.md` (steps 4 and the generated-contract step) and
  `docs/DEMO-REHEARSAL-CHECKS_v0.1.md` say to confirm as `demo.manager` / "Only the Sales Manager
  confirms": now `demo.gm`.
- `docs/CONTRACT-CAPTURE_v0.3.md` and the decisions log: record G48.
