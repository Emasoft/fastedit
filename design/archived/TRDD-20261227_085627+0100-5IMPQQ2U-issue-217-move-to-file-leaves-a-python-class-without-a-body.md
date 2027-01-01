---
trdd-id: 5IMPQQ2U
title: Issue 217 move-to-file leaves a Python class without a body
column: complete
status: archived
created: 2026-12-27T08:56:27+0100
updated: 2026-12-27T21:10:55+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:56:27+0100
implementation-commits: [11bd16f]
---

# Issue 217 move-to-file leaves a Python class without a body

GitHub issue Emasoft/fastedit#217.

## Acceptance

- [x] The move of the issue is refused with advice, or leaves a file that Python loads. The same is tried with delete.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:56:27+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 226 (1998c08). Full suite on 26df68b: 6,371 passed, 0 failed. The examples were checked on main.
- 2026-12-27T21:10:55+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 226, full suite green, examples checked on main.
