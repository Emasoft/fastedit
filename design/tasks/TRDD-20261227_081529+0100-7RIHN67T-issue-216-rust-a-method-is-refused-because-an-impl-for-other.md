---
trdd-id: 7RIHN67T
title: Issue 216 Rust a method is refused because an impl for other parameters of the type has its name
column: todo
status: tasked
created: 2026-12-27T08:15:29+0100
updated: 2026-12-27T13:53:26+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:15:29+0100
---

# Issue 216 Rust a method is refused because an impl for other parameters of the type has its name

GitHub issue Emasoft/fastedit#216.

## Acceptance

- [ ] The edit of the issue is written, and a second method of that name in the same impl is still refused.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:15:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.

## Findings

- 2026-12-27 — 28 pairs of impl blocks were compared with the Rust compiler. Eight valid ones are refused, see the comment on the issue. Differently written types can be the same type (elided lifetime, path, default parameter, alias), so a comparison as text needs guards.
