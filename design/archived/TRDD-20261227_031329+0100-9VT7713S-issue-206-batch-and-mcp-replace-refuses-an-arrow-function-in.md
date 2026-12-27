---
trdd-id: 9VT7713S
title: Issue 206 batch and MCP replace refuses an arrow function in a const under a new name
column: complete
status: archived
created: 2026-12-27T03:13:29+0100
updated: 2026-12-27T08:56:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T03:13:29+0100
implementation-commits: [d3c41c1, 63b6734]
---

# Issue 206 batch and MCP replace refuses an arrow function in a const under a new name

GitHub issue 206 on Emasoft/fastedit. What is left of issue 196. The rename without the model asks for a function or method, and such a const has the kind constant.

## Approval log

- 2026-12-27T03:13:29+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). Written without the model. A name that anything beside the target has is refused since 63b6734.
- 2026-12-27T08:56:13+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.

## Acceptance checklist

- [x] The example of the issue gives the expected result on both routes.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
