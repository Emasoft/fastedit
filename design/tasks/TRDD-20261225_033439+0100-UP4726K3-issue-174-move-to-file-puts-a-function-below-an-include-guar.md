---
trdd-id: UP4726K3
title: Issue 174 move-to-file puts a function below an include guard that is written with a value
column: todo
status: tasked
created: 2026-12-25T03:34:39+0100
updated: 2026-12-27T10:44:16+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-25T03:34:39+0100
implementation-commits: [30687ec]
---

# Issue 174 move-to-file puts a function below an include guard that is written with a value

GitHub issue 174, https://github.com/Emasoft/fastedit/issues/174

What stays open after issue 165. A guard with a value cannot be told from a default macro by its shape. Try the name of the file, else say in the answer that the function stands outside the block.

## Acceptance checklist
- [ ] The example of the issue compiles after the move, or the answer names the risk. A default such as DEBUG keeps the function outside.
- [ ] A test fails on the code before the change and passes after it.
- [ ] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T03:34:39+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
