---
trdd-id: C5YFSFL8
title: Issue 142 move leaves the comment above a symbol behind above the wrong symbol
column: complete
status: archived
created: 2026-12-24T00:10:54+0100
updated: 2026-12-25T11:43:02+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T00:10:54+0100
implementation-commits: [17aa6fa, 234937e]
---

# Issue 142 move leaves the comment above a symbol behind above the wrong symbol

GitHub issue 142, https://github.com/Emasoft/fastedit/issues/142

Related to issue 135. Whether delete has the same fault is to be tried.

## Acceptance checklist
- [x] A comment directly above a symbol moves with it, and a comment apart from it stays.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T00:10:54+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 184 (0a6f0e3). Full suite on 234937e: 5,068 passed, 0 failed, 43 skipped, 64 deselected. The example of the issue works on merged main.
- 2026-12-25T11:43:02+0100 — COMPLETE by main-agent@fastedit. Fixed by pull request 184, example of the issue tried on merged main.
