---
trdd-id: UP4726K3
title: Issue 174 move-to-file puts a function below an include guard that is written with a value
column: complete
status: archived
created: 2026-12-25T03:34:39+0100
updated: 2026-12-27T13:52:53+0100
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
- [x] The example of the issue compiles after the move, or the answer names the risk. A default such as DEBUG keeps the function outside.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-25T03:34:39+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 224 (5f8b9e5). Full suite on bfb164f: 6,324 passed, 0 failed. The examples of the issue were checked on main.
- 2026-12-27T13:52:53+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 224, full suite green, examples checked on main.
