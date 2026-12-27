---
trdd-id: VBXRK1K3
title: Issue 214 move-to-file writes a method at the end of another file with its indentation
column: complete
status: archived
created: 2026-12-27T08:15:24+0100
updated: 2026-12-27T13:53:21+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-27T08:15:24+0100
implementation-commits: [b66a2d9]
---

# Issue 214 move-to-file writes a method at the end of another file with its indentation

GitHub issue Emasoft/fastedit#214.

## Acceptance

- [x] The move of the issue is refused with the advice to use --after, or writes a file that parses.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by a pull request.

## Approval log

- 2026-12-27T08:15:24+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-27 — Result: merged with pull request 224 (5f8b9e5). Full suite on bfb164f: 6,324 passed, 0 failed. The examples of the issue were checked on main.
- 2026-12-27T13:53:21+0100 — COMPLETE by main-agent@fastedit. Merged with pull request 224, full suite green, examples checked on main.
