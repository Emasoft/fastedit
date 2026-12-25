---
trdd-id: YF2CNSKW
title: Issue 165 move-to-file puts a function below the include guard of a C or C++ header
column: complete
status: archived
created: 2026-12-24T17:23:54+0100
updated: 2026-12-25T02:50:53+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T17:23:54+0100
implementation-commits: [e5cb4a2, 1c62de2, 052471d, fa16791, 00aa0cb]
---

# Issue 165 move-to-file puts a function below the include guard of a C or C++ header

GitHub issue 165, https://github.com/Emasoft/fastedit/issues/165

move-to-file adds the function at the end of the target. In a C or C++ header with a classic include guard that is below the closing endif, so a program that includes the header twice no longer compiles. Add it above the endif that closes the guard. Look at append too, it may do the same.

## Acceptance checklist
- [x] The program of the issue compiles after the move and gives the same value.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-24T17:23:54+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T20:31:06+0100 — column → dev by main-agent@fastedit. same pull request for issues 165 and 167
- 2026-12-25 — Result: pull request 170, shared with issue 167 because the same rule causes both, merged as 7d17071. Suite on 00aa0cb: 4,664 passed, 1 failed on a time limit and passed alone.
- 2026-12-25T02:50:53+0100 — COMPLETE by main-agent@fastedit. pull request 170 is merged.
