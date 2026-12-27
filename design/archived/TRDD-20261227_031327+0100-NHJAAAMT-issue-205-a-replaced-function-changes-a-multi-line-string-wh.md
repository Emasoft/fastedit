---
trdd-id: NHJAAAMT
title: Issue 205 a replaced function changes a multi-line string whose closing quotes stand on their own line
column: complete
status: archived
created: 2026-12-27T03:13:27+0100
updated: 2026-12-27T08:56:06+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T03:13:27+0100
implementation-commits: [2fd957a]
---

# Issue 205 a replaced function changes a multi-line string whose closing quotes stand on their own line

GitHub issue 205 on Emasoft/fastedit. The line with the closing quotes is moved with the function, and the spaces in front of them become part of the string. Both routes, with a success message.

## Approval log

- 2026-12-27T03:13:27+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). The string keeps its value with edit and batch-edit.
- 2026-12-27T08:56:06+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.

## Acceptance checklist

- [x] The example of the issue gives the expected result on both routes.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
