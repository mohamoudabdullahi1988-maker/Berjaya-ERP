# Berjaya work split v0.6

29 Nov 2026 · Version 0.6 · Direction from Mohamoud Abdullahi Sheikh. Replaces the work split of [v0.5](DECISIONS-AND-GATES_v0.5.md); G39 and every decision and gate in [v0.2](DECISIONS-AND-GATES_v0.2.md), [v0.3](DECISIONS-AND-GATES_v0.3.md) and [v0.4](DECISIONS-AND-GATES_v0.4.md) are unchanged.

## G47 · Claude Code takes over Codex's scope (29 Nov 2026)

Codex is no longer on the project. **Claude Code owns all Berjaya work**: the Berjaya Vue workspaces and Home, report queries and adapters, transaction shortcuts, the workflow window and the shared Desk entry, in addition to ERPNext Desk access and the native Projects/Tasks foundation for Construction. Both lanes of the [dashboard UX benchmark](BERJAYA-DASHBOARD-UX-BENCHMARK_v0.2.md) are Claude Code's.

Claude Code may run several Claude workers in parallel. Each works on its own `feature/<module>-<item>` branch from `develop` and its own PR (CLAUDE.md rule 5). The coordinating session reviews each branch, keeps the version and `CHANGELOG.md` in step, and merges one PR at a time when CI is green (G6).

Mohamoud / Sidra management still own business decisions and final approval. No business rule, posting gate or approval limit changes with this decision.

## Work split

| Owner | Branch | Scope |
| --- | --- | --- |
| Claude Code | `feature/construction-pilot-projects` | Unchanged from v0.5 ([issue #15](https://github.com/mohamoudabdullahi1988-maker/Berjaya-ERP/issues/15)): populate the guarded test-site pilot and adopt fictional Construction jobs. |
| Claude Code | `feature/berjaya-live-workspaces` | Former Codex scope from v0.5: Berjaya Vue workspaces, workflow window, shared Desk entry and the fictional Investment presentation. |
| Claude Code | `feature/berjaya-customer-card`, `feature/berjaya-due-today`, `feature/berjaya-today` | First usability batch from the staff survey (21 Nov 2026), read-only: customer answer card with WhatsApp share, Due today list with WhatsApp click-to-chat, and a Today page per role. The plot or house number is shown beside the contract or job number. |
| Claude Code | `feature/docs-work-split-v0.6` | Draft [payment capture and Finance confirmation spec](PAYMENT-CAPTURE_v0.1.md) for approval. Nothing in it is built until Mohamoud approves it (CLAUDE.md rules 1–3). |

## Revision history

| Version | Date | Change |
| --- | --- | --- |
| 0.6 | 29 Nov 2026 | G47: Codex retired; Claude Code owns all Berjaya work and may split it across parallel workers |
| 0.5 | 25 Nov 2026 | G39 and the Claude Code / Codex work split |
