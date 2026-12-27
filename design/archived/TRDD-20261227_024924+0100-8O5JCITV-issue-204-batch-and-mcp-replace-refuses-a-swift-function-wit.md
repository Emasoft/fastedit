---
trdd-id: 8O5JCITV
title: Issue 204 batch and MCP replace refuses a Swift function with a closure as a parameter
column: complete
status: archived
created: 2026-12-27T02:49:24+0100
updated: 2026-12-27T08:55:59+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T02:49:24+0100
implementation-commits: [d867bdd]
---

# Issue 204 batch and MCP replace refuses a Swift function with a closure as a parameter

GitHub issue 204 on Emasoft/fastedit. The library asks tldr structure for the definitions of a snippet, and tldr lists the result type of the closure as a function (Emasoft/tldr-code issue 49). The file stays as it was.

## Approval log

- 2026-12-27T02:49:24+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 213 (efb73bc). The example is replaced without the model.
- 2026-12-27T08:55:59+0100 — COMPLETE by main-agent@fastedit. merged in pull request 213, the example was checked on main.

## Acceptance checklist

- [x] The example of the issue is replaced, in the library too.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.
