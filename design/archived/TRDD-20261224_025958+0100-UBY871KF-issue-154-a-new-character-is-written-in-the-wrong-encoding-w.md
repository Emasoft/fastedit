---
trdd-id: UBY871KF
title: Issue 154 a new character is written in the wrong encoding when a file has a coding line
column: complete
status: archived
created: 2026-12-24T02:59:58+0100
updated: 2026-12-27T08:55:41+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T02:59:58+0100
implementation-commits: [6593123, 63b6734]
---

# Issue 154 a new character is written in the wrong encoding when a file has a coding line

GitHub issue 154, https://github.com/Emasoft/fastedit/issues/154

## Acceptance checklist
- [x] The examples of the issue give the expected result.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request, or by the one of issue 149 when the cause is the same line.

## Approval log

- 2026-12-24T02:59:58+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). The latin-1 example is read right by Python. A refused character ends in a traceback, issue 218.
- 2026-12-27T08:55:41+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.
