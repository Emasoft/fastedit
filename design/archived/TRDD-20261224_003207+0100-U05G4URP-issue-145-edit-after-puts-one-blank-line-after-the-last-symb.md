---
trdd-id: U05G4URP
title: Issue 145 edit --after puts one blank line after the last symbol where the file uses two
column: complete
status: archived
created: 2026-12-24T00:32:07+0100
updated: 2026-12-25T11:43:53+0100
current-owner: main-agent@fastedit
created-by: main-agent@fastedit
task-type: bugfix
min-approval-requirement: none
assignee: main-agent@fastedit
mandate: true
mandated-by: none
approved: true
approval-judge: main-agent@fastedit
approval-datetime: 2026-12-24T00:32:07+0100
implementation-commits: [17aa6fa]
---

# Issue 145 edit --after puts one blank line after the last symbol where the file uses two

GitHub issue 145, https://github.com/Emasoft/fastedit/issues/145

## Acceptance checklist
- [x] The inserted code has the same blank lines around it as the other symbols on its level.
- [x] A test fails on the code before the change and passes after it.
- [x] The full suite is green and the issue is closed by its own pull request.

## Approval log

- 2026-12-24T00:32:07+0100 — MANDATE issued by main-agent@fastedit (min-approval-requirement: none). Pre-approved: issuer authority >= required approver. No approval request was sent.
- 2026-12-25 — Result: merged with pull request 184 (0a6f0e3). Full suite on 234937e: 5,068 passed, 0 failed, 43 skipped, 64 deselected. The example of the issue works on merged main.
- 2026-12-25T11:43:53+0100 — COMPLETE by main-agent@fastedit. Fixed by pull request 184, example of the issue tried on merged main.
