# UX audit records

One record per frontend audit. Tier A is a scripted live pass against production
with console and network capture. Tier B, a moderated think-aloud with recruited
participants, is out of scope for this portfolio stage and is not planned.

| Date | Ticket | Kind | Record |
|---|---|---|---|
| 2026-12-06 | #385 | Tier A live frontend audit (24 checks, no blockers) | [Tier A live audit](2026-12-06-tier-a-live-audit.md) |

The audit is evidence, not a CI gate. The contract suite in `e2e/` stays the
pull-request gate. A repeatable check that the audit justifies can become a
Playwright case in a follow-up.
