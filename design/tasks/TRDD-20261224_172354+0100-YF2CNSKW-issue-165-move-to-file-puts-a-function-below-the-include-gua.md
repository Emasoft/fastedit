---
trdd-id: YF2CNSKW
title: Issue 165 move-to-file puts a function below the include guard of a C or C++ header
column: dev
status: tasked
created: 2026-12-24T17:23:54+0100
updated: 2026-12-24T20:31:06+0100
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
---

# Issue 165 move-to-file puts a function below the include guard of a C or C++ header

GitHub issue 165, https://github.com/Emasoft/fastedit/issues/165

move-to-file adds the function at the end of the target. In a C or C++ header with a classic include guard that is below the closing endif, so a program that includes the header twice no longer compiles. Add it above the endif that closes the guard. Look at append too, it may do the same.

## Acceptance checklist
- [ ] The program of the issue compiles after the move and gives the same value.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-24T17:23:54+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-24T20:31:06+0100 — column → dev by main-agent@fastedit. same pull request for issues 165 and 167
