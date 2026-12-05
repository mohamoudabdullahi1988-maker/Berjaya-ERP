# Berjaya ownership and work order v0.7

1 Dec 2026 · Direction from Mohamoud Abdullahi Sheikh. Replaces the ownership and work-split parts of [v0.6](DECISIONS-AND-GATES_v0.6.md); every decision and gate in [v0.1](DECISIONS-AND-GATES_v0.1.md), [v0.2](DECISIONS-AND-GATES_v0.2.md), [v0.3](DECISIONS-AND-GATES_v0.3.md), [v0.4](DECISIONS-AND-GATES_v0.4.md), [v0.5](DECISIONS-AND-GATES_v0.5.md) and [v0.6](DECISIONS-AND-GATES_v0.6.md) otherwise remains unchanged.

| Field | Value |
| --- | --- |
| Document | `docs/DECISIONS-AND-GATES_v0.7.md` |
| Version | v0.7 |
| Date | 1 Dec 2026 |
| Owner of business decisions | Mohamoud Abdullahi Sheikh / Sidra management |

## G52 · Berjaya engineering ownership (1 Dec 2026, revised 5 Dec 2026)

Mohamoud revised the 1 December assignment on 5 December 2026. Codex owns architecture, complex implementation, debugging, tests and release engineering. OpenCode with local Qwen handles bounded tasks delegated to it. Gemini independently reviews acceptance evidence. Mohamoud retains business decisions, final approval and execution of the VPS deployment.

Use `feature/<module>-<item>` branches from `develop`. G6 requires green CI and one merge at a time. Business, posting, permission and approval rules remain in force.

`AGENTS.md`, `CLAUDE.md` and `README.md` point to this decision instead of naming Claude Code as owner.

## G53 · Next work order: make the read-only screens editable (1 Dec 2026)

The General Manager role home at `/berjaya` is already built (v0.1.84, v0.1.86, G46). The read-only Sales, Customers & KYC, Construction work, and Titles & prices screens listed in the 1 Dec handoff are already built (v0.1.24). The next deliverable is to make those screens editable so ERPNext Desk can be dropped for non-admin roles at cutover.

The first tranche is **Sales: Sidra Reservation and Sidra Sale Quotation**, following the order in the handoff. No contract, money, penalty, refund, ownership or approval rule changes with this decision. Work starts from `develop`, which is app version **v0.1.99** at commit `5ecdc25`; `main` is the released **v0.1.98** at `f09b41c`.

## G54 · Workflow stays in a window from a saved record (1 Dec 2026)

The right-hand workflow panel described in the 1 Dec handoff does not replace G39 or G46. Workflow opens in a window from an individual saved transaction, such as a sale contract, reservation, quotation or construction job. Lists, workspace dashboards and setup pages do not show the workflow drawer. The four states — completed, current, blocked and pending — and the existing read-only timeline methods are unchanged.

## G55 · Live verification for this handoff (1 Dec 2026)

For this handoff, public checks are accepted as verification of the live instance: `frappe.ping` returns `pong`, `/berjaya` sends a signed-out visitor to login with `X-Page-Name: berjaya`, and the login page loads the Berjaya stylesheet and wordmark. Signed-in screens remain subject to Moi's own Chrome review and client acceptance; no credentials or production data are added to the repository.

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.7 | 5 Dec 2026 | G52 revised to assign engineering to Codex, bounded delegated tasks to OpenCode with local Qwen and independent acceptance-evidence review to Gemini. |
| 0.7 | 1 Dec 2026 | Original handoff assigned implementation to OpenCode (G52); G53: next work order is to make the read-only screens editable, starting with Sales; G54: workflow stays in a window from a saved record; G55: public checks accepted for handoff verification. |
| 0.6 | 29 Nov 2026 | G47: Codex retired; Claude Code owned all Berjaya work. G48–G51: GM confirmation, phone numbers, payment capture and Sales balances. |
