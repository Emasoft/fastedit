---
trdd-id: V79UO4YW
title: Issue 139 YAML replacing a key goes to the model because the check misses its first line
column: todo
status: tasked
created: 2026-12-23T23:32:13+0100
updated: 2026-12-23T23:32:13+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-23T23:32:13+0100
---

# Issue 139 YAML replacing a key goes to the model because the check misses its first line

GitHub issue 139, https://github.com/Emasoft/fastedit/issues/139

The text match has the right result, then _deterministic_result_unfaithful_reason discards it. The cause is not traced.

## Acceptance checklist
- [ ] The example of the issue is written without the model, on the command line and in the library, and a result that really lost a line is still discarded.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-23T23:32:13+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
